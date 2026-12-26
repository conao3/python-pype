# CI execution time

Verified savings per run are 0 s. Leave the workflow and actions.lock unchanged.

The single check job in `.github/workflows/ci.yml` cancels superseded runs by ref and has a 15 minute timeout. All three actions use release tags. setup-uv provides automatic caching on GitHub-hosted runners. Cache hits are unverified. The job uses no Nix, Cargo, forced serial jobs or explicit source builds of CI tools. Ruff installs once through uv. The distribution build checks packaging separately from the editable test install.

After `uv sync --locked`, compare `uv run --locked python -c pass` with `uv run --no-sync python -c pass` to isolate repeated environment checks. One warmup per command and 12 alternating pairs in Cloud exclude queue time. Median paired saving was 0.003085 s, ranging from -0.115835 to +0.037451 s. The noise exceeds the estimated gain. Local Python 3.12 and uv 0.13.9 differ from CI Python 3.14 and uv 0.14.0.
