# AGENTS.md

## Scope and architecture

- This standalone repository is `pitblu-app`, the platform-neutral Cook application. Verify the canonical repository and current base before editing; preserve unrelated changes.
- The typed Python backend owns Cooks, cooker profiles, measurements, time-bound assignments, history, targets, alerts, events and sharing. pitblu-core owns hardware and raw thermometer telemetry; integrate through its REST/SSE contract, not direct BLE, GPIO or hardware dependencies.
- Backend: `src/pitblu_app/` (FastAPI routes in `api.py`, domain logic in `service.py` and `models.py`, SQLite and migrations in `store.py`, gateway adapter in `core_client.py`). Keep domain logic independent of that adapter.
- A physical probe is identified by device ID and channel. Preserve assignment intervals, observation timestamps and unavailable readings; never relabel historical data using the current assignment. Reconcile REST state on SSE reconnect, as replay is unsupported.
- React/TypeScript in `frontend/src/` owns presentation, form state and invalidation only. Keep domain decisions on the backend and API types aligned. Do not introduce fake telemetry or simulator-specific domain logic in the app.
- Generate production assets in `src/pitblu_app/static/` from frontend sources; do not edit bundles by hand. Rebuild before packaging frontend changes. Production serves the PWA through FastAPI without Node.

## Development and verification

Use [README.md](README.md) for configuration, API semantics, deployment and recovery. The [CI workflow](.github/workflows/ci.yml) defines the current validation matrix. Python 3.11–3.13 and Node 24 are tested. Use a disposable local virtual environment; run the following from the repository root with its Python interpreter:

```sh
python -m pip install -e ".[dev]"
python -m pip check
python -m ruff check src tests .github/scripts
python -m ruff format --check src tests .github/scripts
python -m mypy src
python -m pytest -q --cov=pitblu_app --cov-report=term-missing -o faulthandler_timeout=30
```

From `frontend/`:

```sh
npm ci
npm test
npm run build
npx playwright install chromium
npm run test:visual -- --ignore-snapshots --workers=2 --forbid-only --fail-on-flaky-tests
```

For meaningful new behaviour or a regression fix, define observable acceptance criteria; where feasible, write a focused test first and confirm it fails for the intended reason. Make the smallest complete change, rerun to confirm it passes, then broaden checks for the risk. Never weaken tests to make them pass. If a test cannot be written first (such as physical or subjective visual acceptance), record why and provide alternative evidence. Documentation-only edits need proportionate documentation checks. The browser smoke uses mock data and loopback. Run `npm run test:visual` separately for screenshot comparisons; do not rebaseline merely to hide a failure. For wheel or installation changes, use the isolated wheel smoke steps in CI.

## Security and scope

- Keep tests isolated from live hosts, real thermometers and production data using temporary SQLite state, test clients and mock gateways. Bind any local test service to loopback; disabled test auth is not a production setting.
- Keep Core credentials on the backend; preserve distinct operator, display and integration scopes and revocable read-only follower capabilities. Never commit credentials, private operational data or logs. Do not expose services or follower links to the internet.
- Preserve relevant validation, including authentication and architecture tests. Treat dependency advisories and screenshot mismatches as distinct from functional test passes; a green CI run is not proof of security or physical acceptance.
- Keep changes within the approved scope. Update affected UI and documentation together; use clear British English, friendly but not familiar, and established product names and branding. Follow existing typed code and migration patterns.
- Inspect the final diff and report checks actually performed, failures and gaps. Obtain explicit owner authorisation for opening/publishing PRs, merging, release/version changes, deployment or live hardware testing. This file grants no additional permissions.
