# Code Style

Python tooling is configured in `pyproject.toml`, following uc-intg-demo:
Ruff targets Python 3.11 with a 120-character line length and checks E4, E7, E9,
F and I rules. Ruff also formats Python and sorts imports. Black, isort, flake8,
and pylint are replaced by Ruff.

## Dependency groups

- `test`: pytest and coverage.
- `lint`: Ruff.
- `typing`: mypy and request type stubs.
- `build`: PyInstaller and license tooling.
- `dev`: includes all four groups, matching the demo's development setup.

Install the locked development environment with `uv sync --locked`.
To add a tool, use `uv add --group test TOOL`, `uv add --group lint TOOL`,
`uv add --group typing TOOL`, or `uv add --group build TOOL`, and commit both
`pyproject.toml` and `uv.lock`. Use `uv add LIBRARY` for runtime dependencies.

## Checks

Run the same checks as the shared workflow:

```shell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
```

Pytest discovers `intg-manager/tests` and adds `intg-manager` to its import path.
Mypy checks application source in `intg-manager`; the nested test directory is
excluded to mirror the demo's separation of application and test code. Application
functions require annotations, untyped function bodies are checked, and unused
ignores are reported. The pinned UC libraries are analyzed from source because
they do not advertise their inline types with `py.typed` markers.

CI can install individual groups with `uv run --locked --no-dev --group GROUP`.
Production Docker images continue to install runtime dependencies only.
Development images include all dev tools and must be rebuilt when dependencies change.

## Formatting

```shell
uv run --locked ruff check --select I --fix .
uv run --locked ruff format .
```

Configure editors to use Ruff for formatting and import organization, and select
the project's `.venv/bin/python` interpreter for Python tooling.
