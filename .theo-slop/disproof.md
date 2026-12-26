# Stage 2 independent disproof

Reviewed 28ead640422f333d9264c02a8ec1002f16bb34ba.

1 survived, 3 disproved, 0 vetoed.

## 1. Oversized repeat counts bypass argument errors (survived)

src/pype_bin/__main__.py:144-148

On CPython 3.12.14, `pype --run -a -F 'a{4294967296}' </dev/null` exits 1 with an OverflowError traceback. Replacing the pattern with `[` gives exit 2 and `invalid field separator`. Both leave stdout empty. The same difference occurs with no mode flag, with `-c` and with `--input /dev/null`. Validation runs before rendering or FIFO setup. OverflowError escapes the re.error handler.

Catch OverflowError alongside re.error around the separator compile only. Add the oversized case beside `[` in test_argument_errors_fail_before_waiting_for_input and check for no traceback. Preserve the -a guard. Without -a, `--run -F 'a{4294967296}' -p` passed input through and exited 0.

## 2. Regex cases share an input that hides differences (disproved)

test/test_main.py:81-85

The first four cases yield the same fields for `a,,b`, but they exercise distinct argument spellings and empty-field removal. The adjacent pipeline test requires splitting on quotes and tabs. Both modes use render_source and the same template expression `__fs.split(line)`. A general comma-only replacement fails that pipeline assertion.

I passed `a'b\tc,,  d` with a real tab through `--run -nla`. Both character classes produced four fields, preserving two spaces before d. A comma produced two fields with those spaces intact, while `,\s*` consumed them. The hyphen case split `a--b` correctly. The existing direct test misses the whitespace distinction, but the behavior matches README.md. Expanding inputs is optional coverage work. No bug or dead test was established.

## 3. Pipeline command construction appears twice (disproved)

test/test_main.py:33-51,174-192

Both sites use the same Bash positional arguments and pipefail. The pipeline helper sends all input through subprocess.run and checks completion. The streaming test holds stdin open, checks an early flushed record with select, then closes stdin and manages process-group cleanup. Reusing the completed-process helper would lose the pre-EOF check. Extracting only argv leaves both lifecycles and the same process count in place. There is no divergent command or demonstrated speedup.

## 4. Two tests dispatch the same pair of modes (disproved)

test/test_main.py:62-66,335-339

The chomp test passes -nlp and whitespace-sensitive data. The multiline test passes a code fragment with -e, -ne and -n0e. Each exercises both the FIFO pipeline and direct execution with different assertions. A fixture would move the mode selection and retain all eight cases and subprocess calls. Both helpers are live and the selection is consistent. There is no redundant execution or measured gain.

## Verification and constraints

On the pinned revision, uv run --locked pytest -q passed all 49 tests in 3.23 s. This single run checks correctness only.

Keep the pype console entry point, CLI options, generated bindings, module functions, subr export and NamedTemporaryFifo intact. The sole surviving change concerns the diagnostic and exit status for invalid separators. Preserve valid generated programs and FIFO consumers.

No finding targets a victim sleep. Keep the five-second subprocess, select and wait limits and process-group cleanup unchanged.

The recorded comma benchmark gives 1.112x with a 1.011x lower bound. Both fall below 1.5x. The CI timing range crosses zero and the local interpreter differs from CI. Neither lead qualifies. Leave ci.yml and actions.lock unchanged.
