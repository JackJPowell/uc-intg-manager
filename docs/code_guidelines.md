# Code Style

- Code line length: 120
- Use double quotes as default (don't mix and match for simple quoting, checked with pylint).
- Configuration:
    - `.pylint.rc` for pylint
    - `setup.cfg` for flake8 and isort

## Tooling

Install all code linting tools:

```shell
uv sync --locked
```

### Verify

CI runs pytest and mypy alongside UI checks. Run these locally:

```shell
uv run --locked pytest intg-manager/tests -q
uv run --locked mypy intg-manager
```

Additional style checks:

```shell
uv run --locked python -m pylint intg-manager
uv run --locked python -m flake8 intg-manager --count --show-source --statistics
uv run --locked python -m isort intg-manager/. --check --verbose
uv run --locked python -m black intg-manager --check --verbose --line-length 120
```

Linting integration in PyCharm/IntelliJ IDEA:
1. Install plugin [Pylint](https://plugins.jetbrains.com/plugin/11084-pylint)
2. Open Pylint window and run a scan: `Check Module` or `Check Current File`

### Format Code
```shell
uv run --locked python -m black intg-manager --line-length 120
```

PyCharm/IntelliJ IDEA integration:
1. Go to `Preferences or Settings -> Tools -> Black`
2. Configure:
- Python interpreter
- Use Black formatter: `On code reformat` & optionally `On save`
- Arguments: `--line-length 120`

### Sort Imports

```shell
uv run --locked python -m isort intg-manager/.
```
