"""
The /api/v2 blueprint and its conventions, shared by every v2 endpoint:

- Errors return JSON with a stable `code` and a plain-language `message` that says what to do next.
- State-changing requests must send `Content-Type: application/json`, which forces a CORS preflight;
  with SameSite=Lax cookies and the CORS allow-list, that's the CSRF protection.
- Responses are never cached, since they're per-user.
- A database outage returns 503 `service_unavailable` with Retry-After; anything unexpected returns 500
  `internal_error`. No v2 error is ever an HTML page.
- The contract is frozen and documented in docs/api-v2.md (breadsheet#32): it only grows.

Plain Flask views, not Flask-RESTful (unmaintained); v1 keeps Flask-RESTful.
"""
import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import OperationalError
from werkzeug.exceptions import HTTPException

from backend.database import db

logger = logging.getLogger(__name__)

api_v2 = Blueprint('api_v2', __name__, url_prefix='/api/v2')

STATE_CHANGING_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}
DB_RETRY_AFTER_SECONDS = 30


class ApiError(Exception):
    """An error response. `fields` optionally maps request fields to what's wrong with each, for forms."""

    def __init__(self, status: int, code: str, message: str, headers: dict | None = None,
                 fields: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.headers, self.fields = headers or {}, fields


def error_response(status: int, code: str, message: str, headers: dict | None = None, fields: dict | None = None):
    body = {'code': code, 'message': message}
    if fields:
        body['fields'] = fields
    response = jsonify(body)
    response.status_code = status
    response.headers.update(headers or {})
    response.headers['Cache-Control'] = 'no-store'
    return response


def json_body() -> dict:
    """The request's JSON object, or a 400 error."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, 'body_invalid', "Send a JSON object in the request body.")
    return data


@api_v2.before_request
def require_json_for_state_changes():
    if request.method in STATE_CHANGING_METHODS and not request.is_json:
        raise ApiError(415, 'json_required', "Send this request with Content-Type: application/json.")


@api_v2.after_request
def never_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v2.errorhandler(ApiError)
def handle_api_error(e: ApiError):
    return error_response(e.status, e.code, e.message, e.headers, e.fields)


@api_v2.errorhandler(OperationalError)
def handle_database_outage(e: OperationalError):
    logger.error("Database unavailable", exc_info=e)
    db.session.rollback()
    return error_response(503, 'service_unavailable',
                          "Breadsheet can't reach its database right now. Try again shortly.",
                          {'Retry-After': str(DB_RETRY_AFTER_SECONDS)})


@api_v2.errorhandler(Exception)
def handle_unexpected_error(e: Exception):
    """Anything else a v2 view raises: HTTP errors keep their status; true surprises become a JSON 500."""
    if isinstance(e, HTTPException):
        return http_error_response(e)
    logger.exception("Unexpected error in %s %s", request.method, request.path)
    db.session.rollback()
    return error_response(500, 'internal_error',
                          "Something went wrong on breadsheet's side. Try again, and if it keeps happening, "
                          "report it on GitHub (brystmar/breadsheet).")


def http_error_response(e: HTTPException):
    """A JSON body for an HTTP error (unknown path, wrong method, oversized body), with a next step."""
    allowed = sorted(getattr(e, 'valid_methods', None) or [])
    if e.code == 404:
        code, message = 'not_found', "Nothing is at this address. Check the path against docs/api-v2.md."
    elif e.code == 405:
        code, message = 'method_not_allowed', f"This address doesn't accept {request.method}. Use {', '.join(allowed)}."
    elif e.code == 413:
        code, message = 'body_too_large', "The request body is too large. Send at most 1 MB."
    else:
        code, message = 'http_error', e.description or e.name
    return error_response(e.code, code, message, {'Allow': ', '.join(allowed)} if allowed else None)


def register_v2_http_errors(app):
    """JSON bodies for routing errors under /api/v2 (unknown paths and wrong methods), which happen
    before the blueprint is chosen, so the blueprint's own handlers can't catch them."""

    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        if not request.path.startswith(api_v2.url_prefix + '/'):
            return e
        return http_error_response(e)
