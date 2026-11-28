# Contributing to Breadsheet

Thanks for helping. Breadsheet (breadsheet.com) schedules long recipes like sourdough: give it a start or finish
time and it works out when each step happens, then tracks a live bake and reminds you when steps are due. It's
a small project with one maintainer, so a little up-front coordination goes a long way.

## The three repositories

| Repo | What it is | Language |
|---|---|---|
| [brystmar/breadsheet](https://github.com/brystmar/breadsheet) | The API (`/api/v1`, `/api/v2`) and database | Python, Flask, Postgres |
| [brystmar/breadsheet-ui](https://github.com/brystmar/breadsheet-ui) | The website, breadsheet.com | React, Vite, Sass |
| [brystmar/breadsheet-hass](https://github.com/brystmar/breadsheet-hass) | The Home Assistant integration and its notification blueprint | Python, Home Assistant |

The design for all three lives in one place: [`docs/second-rise.md`](https://github.com/brystmar/breadsheet/blob/main/docs/second-rise.md)
in the breadsheet repo. The API contract the website and Home Assistant depend on is
[`docs/api-v2.md`](https://github.com/brystmar/breadsheet/blob/main/docs/api-v2.md).

## Before you start

- **Small fixes** (typos, an obvious bug, a broken link): just open a pull request.
- **Anything bigger** (a feature, a behavior change, a new dependency, a refactor): open an issue first, or comment
  on an existing one, and wait for a thumbs-up before writing much code. The spec makes deliberate choices, and
  it's easier to talk about a change before it's built than to turn down a finished one.
- **Questions** are welcome as issues too.
- Issues are the backlog. Look for `good first issue` and `help wanted`. Issues labeled `parked` are ideas set aside
  on purpose; `decision` marks open questions.
- A change that crosses repos (say, a new API field the website uses) gets an issue in each repo it touches, and its
  pull requests land in dependency order: the backend first, then the website or the integration.

## Making a change

1. Fork the repo and branch from `main`. Name the branch after the issue, such as `42-skip-step-button`.
2. Keep the change focused: one issue per pull request.
3. Add or update tests for what you changed, run the whole suite, and run the formatter (see "This repo" below). CI
   checks both on your pull request.
4. Update the docs in the same pull request: the README for anything users see, and `docs/api-v2.md` for any API
   change.
5. Open the pull request against `main`. Say what changed and why, link the issue ("For #42"), and list how you
   tested it, including anything you checked by hand. Don't use closing keywords like "Closes #42": issues are
   closed once the change is released, not when it merges.
6. The maintainer reviews it, usually within a couple of days, may ask for changes, and merges with a merge commit.
   Please don't force-push after a review has started; add commits instead.

## Ground rules

- **The API contract only grows.** Endpoints and fields in `docs/api-v2.md` never change or disappear, because
  installed Home Assistant integrations and open browser tabs depend on them. Additions are fine; update the doc and
  `backend/contract_test.py` in the same pull request.
- **Schedules are worked out in three places that must agree:** the backend's `Bake.project()`, the website's
  `src/helpers/bake.js`, and the integration's `steps.with_check_off()`. A change to how steps are scheduled
  changes all three.
- **No secrets, ever.** Never commit keys, tokens, passwords, connection strings, `.env` files, or personal
  details (hostnames, IP addresses, email addresses, phone or device names). Use made-up values in tests and
  examples.
- **Recipe text is untrusted.** Community recipes are written by strangers. Treat names, steps and notes as plain
  text: never render them as HTML or pass them anywhere they could run.
- **Don't log sensitive data:** keys, cookies, tokens, webhook URLs, database URLs, or users' recipe text. Log ids.
- **Keep it simple.** Breadsheet is built for a few hundred users and one maintainer. A simpler, lower-maintenance
  approach wins over a more scalable one.

## Using AI tools

AI coding assistants are welcome; this project is built with them, and each repo has a `CLAUDE.md` describing how
it works. You're still the author: read and understand every line you submit, run the tests, and say in the pull
request if a large part was generated.

## Reporting security issues

Please don't open a public issue for a security problem. Report it privately through the repo's **Security** tab
("Report a vulnerability"). See [SECURITY.md](SECURITY.md).

## License

By contributing, you agree that your contribution is licensed under the repository's MIT license.

## Code of conduct

Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## This repo: breadsheet

**You'll need:** Python 3.14 and Docker.

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env                     # then set SECRET_KEY: python3 -c "import secrets; print(secrets.token_hex(32))"
docker compose up -d breadsheet-dev-db   # a local Postgres that keeps its data
.venv/bin/flask db upgrade               # create the tables
.venv/bin/python main.py                 # the API on http://127.0.0.1:5050
```

Your local database starts empty. Sign up through the website running locally (see breadsheet-ui), or with
`POST /api/v2/users`. To add some of breadsheet.com's default recipes, make a local admin key with
`python3 etc/admin_recipes.py new-key` (the hash goes in `.env` as `ADMIN_KEY_HASH`; restart the API), then for each
recipe:

```bash
python3 etc/admin_recipes.py export <slug> > recipe.json      # reads breadsheet.com; no key needed
BREADSHEET_API=http://localhost:5050 ADMIN_KEY=<your local key> python3 etc/admin_recipes.py create recipe.json
```

**Tests** use a separate throwaway database:

```bash
docker compose up -d breadsheet-db
REQUIRE_TEST_DATABASE=1 .venv/bin/python -m pytest
```

**Before you commit:** `.venv/bin/ruff check --fix . && .venv/bin/ruff format .`

**Things specific to this repo:**
- Database changes are Alembic migrations (`flask db migrate -m "..."`, then review the generated file). They must be
  **expand-then-contract**: add tables and nullable (or defaulted) columns freely; drop, rename or tighten columns
  only in a later release, once no running version uses the old shape. Never rename a column in one step.
- Errors return JSON with a stable `code` and a plain-language `message`; add new codes to `docs/api-v2.md`.
- State-changing requests must require `Content-Type: application/json`.
- Times are stored in UTC, durations in seconds. Ids are UUIDv7, made by the server; never accept them from clients.
- Logging: `logger = logging.getLogger(__name__)`, `%s` arguments rather than f-strings, and `logger.exception()` in
  `except` blocks for server-side failures.
- `/api/v1` is frozen and only kept for old clients; new work goes in `/api/v2`.

## Coding standards

Formatting is automatic: Ruff in the Python repos and Prettier in the website. CI fails if a file isn't formatted.
These are the rules the tools don't cover.

### All languages
- Clear names over short ones. Comment the *why* of anything non-obvious; keep existing comments when you refactor,
  unless the code they describe is gone.
- Separate functional blocks with a blank line.
- Write user-facing text plainly, in the product's words: "Start Recipe", "Done With This Step", "Finish Recipe",
  "Make It Mine".

### Python
- Ruff handles layout (120-character lines, double quotes, sorted imports) and catches unused names.
- Type hints on new functions.
- Docstrings on modules, classes and any function whose behavior isn't obvious from its name.
- f-strings for building strings, except in log calls, which use `%s` arguments.
- Tests are pytest. In breadsheet they sit next to the code as `*_test.py`; in breadsheet-hass they're in `tests/`.
