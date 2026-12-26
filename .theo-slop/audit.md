# Stage 1 audit

All source and test files reviewed in full, including empty markers. See `audit.json` for the inventory. Findings await independent verification.

Ten runs passed all 49 tests each. Median wall time was 7.199 s (range 5.282 to 9.484 s). No flakes observed.

## 1. Oversized repeat counts bypass argument errors

`src/pype_bin/__main__.py:144-148` (bug)

Run `.venv/bin/pype --run -a -F 'a{4294967296}' </dev/null`. CPython 3.12 raises OverflowError and exits 1 with a traceback. The handler catches only re.error. Compare with `-F '['`, which reports an invalid field separator and exits 2. Check both cases before extending the handler.

## 2. Regex cases share an input that hides differences

`test/test_main.py:81-85` (coverage)

The first four patterns all see `a,,b`. A splitter that treats them all as a literal comma passes those four cases. The separate pipeline test exercises quotes and tabs. Keep the different argument spellings and try inputs with tabs, quotes and spaces after commas in direct mode.

## 3. Pipeline command construction appears twice

`test/test_main.py:33-51,174-192` (duplication)

The same Bash pipefail command, interpreter and positional argument ordering occur in pipeline() and the streaming test. A shared argv builder could keep the two commands aligned. Preserve the separate Popen session and pre-EOF assertion.

## 4. Two tests dispatch the same pair of modes

`test/test_main.py:62-66,335-339` (duplication)

Chomp and multiline tests both select pipeline() or invoke() with --run. A shared parametrized fixture could select the runner. Retain both modes and every flag combination.

## No findings

No evidence of tests that cannot fail, redundant wrappers, comments repeating code, dead legacy paths or fixed sleeps. The FIFO path supports documented pipeline usage. The subprocess helpers enforce timeouts and capture output. The streaming test waits for readiness with a deadline. No victim sleeps are flagged.
