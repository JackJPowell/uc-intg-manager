# Code Style

Python tooling is configured in `pyproject.toml`, following uc-intg-demo:
Ruff targets Python 3.11 with a 120-character line length and checks E4, E7, E9,
F and I rules. Ruff also formats Python and sorts imports. Black, isort, flake8,
and pylint are replaced by Ruff.

## Dependency groups

- `test`: pytest and coverage.
- `lint`: Ruff.
- `typing`: ty and request type stubs.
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
uv run --locked ty check
uv run --locked pytest
```

Pytest discovers `intg-manager/tests` and adds `intg-manager` to its import path.
ty checks application source in `intg-manager` against Python 3.11, the minimum
supported version. The nested test directory is excluded because its fixtures use
deliberately partial mocks. `tool.ty.environment.root` makes the application's
direct module imports resolvable. Configuration lives in `pyproject.toml`, and
both CI workflows select ty from the `typing` dependency group.

Fix typing errors in code where possible. When a library annotation makes a
suppression necessary, use a rule-specific `# ty: ignore[rule-name]` with an
adjacent comment explaining the limitation. Unused suppressions fail the check;
avoid blanket rule exclusions or file-wide ignores. See the
[ty configuration reference](https://docs.astral.sh/ty/reference/configuration/).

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
