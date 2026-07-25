# Contributing to InsightDispatch

Thanks for helping improve InsightDispatch. Keep changes focused, testable, and respectful of the project's local-first privacy boundary.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[ai,slack,dev]"
```

## Before opening a pull request

Run the same checks as CI:

```bash
ruff format --check .
ruff check .
pytest
```

Please also confirm that:

- new behavior has offline tests;
- error messages never contain API keys, tokens, environment dumps, or raw sensitive rows;
- network access remains opt-in and is called out in the README;
- fixtures contain fictional, non-sensitive data;
- generated files and local datasets have not been committed; and
- documentation matches actual CLI behavior.

## Design guidelines

- Keep analysis deterministic so identical input and options produce equivalent statistics.
- Put provider-specific behavior behind a small adapter that can be replaced with a fake.
- Raise an `InsightDispatchError` subtype for expected user-facing failures.
- Avoid adding an external service when the same work can happen locally.

## Reporting security issues

Do not include credentials or private datasets in a public issue. Rotate an exposed credential first, then use private vulnerability reporting on GitHub if it is enabled for the repository.
