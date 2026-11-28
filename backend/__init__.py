"""Initialization file that creates the app and applies our config object."""
import logging
from os import path

from flask import Flask
from flask_cors import CORS
from flask_restful import Api

from backend.config import Config
from backend.database import db, migrate
from backend.logging_setup import configure_logging

logger = logging.getLogger(__name__)


def create_app(config_class=Config):
    configure_logging()
    breadapp = Flask(__name__)
    breadapp.config.from_object(config_class)

    # A doubled slash (/api/v2/recipes//publish) is a 404, not a redirect to the merged path. Werkzeug's
    #   merge-slashes redirect crashed Flask-RESTful's error router into a 500, and silently redirecting a
    #   POST to a different endpoint is never what an API client meant anyway.
    breadapp.url_map.merge_slashes = False
    if not breadapp.config.get('SECRET_KEY'):
        raise RuntimeError("SECRET_KEY isn't set; it signs session cookies, so the app won't start without it.")

    # Attach the database and Alembic migrations (via Flask-Migrate) to the app
    db.init_app(breadapp)
    migrate.init_app(breadapp, db, directory=path.join(path.dirname(path.dirname(__file__)), 'migrations'))

    # Credentialed CORS for breadsheet-ui's origins only, so browsers can send cookies (M2's session)
    #   https://flask-cors.readthedocs.io/en/latest/
    CORS(breadapp, resources={r'/api/*': {'origins': breadapp.config['CORS_ORIGINS']}}, supports_credentials=True)

    register_endpoints(Api(breadapp))
    register_v2(breadapp)

    # `flask --app main metrics` prints the usage metrics (breadsheet#34)
    from backend.metrics import metrics_command
    breadapp.cli.add_command(metrics_command)

    # `flask --app main test-users` creates, lists and deletes test users
    from backend.smoke_users import users_command
    breadapp.cli.add_command(users_command)

    # `flask --app main admins` grants and revokes admin, and creates users signup refuses (breadsheet#86)
    from backend.admin_users import admins_command
    breadapp.cli.add_command(admins_command)
    logger.debug("App created")

    return breadapp


def register_endpoints(api: Api):
    """Define the functional and meta endpoints."""
    from backend.meta_routes import ReadmeApi
    from backend.recipe_routes import RecipeApi, RecipeCollectionApi
    from backend.replacement_routes import ReplacementCollectionApi

    api.add_resource(RecipeCollectionApi, '/api/v1/recipes')
    api.add_resource(RecipeApi, '/api/v1/recipe/<recipe_id>')
    api.add_resource(ReplacementCollectionApi,
                     '/api/v1/replacements/<scope>',
                     '/api/v1/replacements/<scope>/<old_value>')

    api.add_resource(ReadmeApi, '/api/v1/readme')
    logger.debug("API v1 endpoints registered")


def register_v2(app: Flask):
    """The /api/v2 blueprint (plain Flask views; see backend/api_v2.py)."""
    import backend.admin_routes  # noqa: F401
    import backend.admin_user_routes  # noqa: F401
    import backend.bake_routes  # noqa: F401
    import backend.connection_routes  # noqa: F401
    import backend.event_routes  # noqa: F401
    import backend.identity_routes  # noqa: F401 (registers its routes on the blueprint)
    import backend.recipe_routes_v2  # noqa: F401
    from backend.api_v2 import api_v2, register_v2_http_errors

    app.register_blueprint(api_v2)
    register_v2_http_errors(app)
    logger.debug("API v2 endpoints registered")
