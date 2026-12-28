# Contributing

Please keep changes small and include a regression test. Report your OS, Chrome version, CLI version and a minimal example with synthetic data. Remove usernames, personal paths, browser profiles, receipts and screenshots before sharing.

```bash
uv sync --python 3.13
uv run ruff check src tests
uv run ruff format --check src tests
uv run python -m unittest discover -s tests -v
uv run sh examples/preview.sh
uv build
```

Unit tests use temporary files and mocks. The optional `uv run python tests/browser_smoke.py` opens an isolated local Chrome tab with a synthetic form. It needs Chrome and does not sign into the platform. Never use a real account for CI.

Keep the prepare and submit steps separate. A failed account, visibility, media or topic check must stop the action. Changes to the browser adapter must retain its [license](src/rednote_cli/vendor/LICENSE).
