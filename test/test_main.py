import os
import select
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from pype_bin.lib.subr import NamedTemporaryFifo


@pytest.fixture
def pype():
    command = shutil.which("pype")
    assert command is not None, "install pype and put its console script on PATH"
    return command


@pytest.fixture(autouse=True)
def utf8_io(monkeypatch):
    monkeypatch.setenv("PYTHONUTF8", "1")
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")


def invoke(pype, *args, data=b"", check=True):
    return subprocess.run(
        [pype, *args], input=data, capture_output=True, check=check, timeout=5
    )


def pipeline(pype, *args, data=b"", check=True):
    return subprocess.run(
        [
            "bash",
            "-o",
            "pipefail",
            "-c",
            '"${@:2}" | "$1"',
            "_",
            sys.executable,
            pype,
            *args,
        ],
        input=data,
        capture_output=True,
        check=check,
        timeout=5,
    )


def test_existing_pipeline_uses_numbered_lines_and_aliases(pype):
    proc = pipeline(pype, "-ne", "print(NR, line is L is _, repr(line))", data=b"a\nb")
    assert proc.stdout == b"1 True 'a\\n'\n2 True 'b'\n"


@pytest.mark.parametrize("mode", ["pipeline", "direct"])
def test_chomp_only_removes_line_separator(pype, mode):
    args = ("-nlp",)
    data = b" \talpha  \r\n \tbeta \t"
    proc = (
        pipeline(pype, *args, data=data)
        if mode == "pipeline"
        else invoke(pype, "--run", *args, data=data)
    )
    assert proc.stdout == b" \talpha  \n \tbeta \t\n"


def test_plain_p_keeps_whole_stream_behavior(pype):
    assert invoke(pype, "--run", "-p", data=b"a\nb").stdout == b"a\nb"
    proc = invoke(pype, "--run", "-le", "print(repr(line))", data=b"a\n\n")
    assert proc.stdout == b"'a\\n'\n"


def test_auto_split_defaults_to_whitespace(pype):
    proc = pipeline(pype, "-nae", "print(F is words, F)", data=b"\ta  b\tc\n\n")
    assert proc.stdout == b"True ['a', 'b', 'c']\nTrue []\n"


@pytest.mark.parametrize("pattern", ["[,\t']", r"[,\t']", r",\s*", ",", "-"])
def test_custom_regex_is_preserved_and_empty_fields_omitted(pype, pattern):
    data = b"a" + (b"-" if pattern == "-" else b",") * 2 + b"b\n"
    proc = invoke(pype, "--run", "-nla", "-F", pattern, "-e", "print(F)", data=data)
    assert proc.stdout == b"['a', 'b']\n"


def test_quote_and_tab_as_separators_in_generated_source(pype, monkeypatch):
    monkeypatch.setenv("PYTHONWARNINGS", "error::SyntaxWarning")
    proc = pipeline(pype, "-nla", "-F", r"['\t]", "-e", "print(F)", data=b"a'b\tc")
    assert proc.stdout == b"['a', 'b', 'c']\n"


def test_grouped_and_repeated_code_fragments_are_all_used(pype):
    proc = invoke(pype, "--run", "-e", "value = 2", "value += 3", "-e", "print(value)")
    assert proc.stdout == b"5\n"


def test_import_forms_and_repeated_groups(pype):
    proc = pipeline(
        pype,
        "-m",
        "decimal",
        "math",
        "-m",
        "datetime=dt",
        "os.path[join=jn,basename]",
        "-M",
        "re",
        "-M",
        "fractions",
        "-ne",
        "print(decimal.Decimal(line), math.isqrt(4), dt.date(2020, 1, 2), "
        "basename(jn('a', 'b')), escape('.'), Fraction(1, 2))",
        data=b"42\n",
    )
    assert proc.stdout == b"42 2 2020-01-02 b \\. 1/2\n"


def test_bracket_star_import_and_multiline_code(pype):
    proc = invoke(
        pype,
        "--run",
        "-m",
        "math[*]",
        "-nle",
        "if line:\n    print(isqrt(int(line)))",
        data=b"16\n\n25",
    )
    assert proc.stdout == b"4\n5\n"


@pytest.mark.parametrize(
    ("source", "output"),
    [
        (b"", b""),
        (b"\0", b"1 ''\n"),
        (b"\0a\0\0", b"1 ''\n2 'a'\n3 ''\n"),
        (b"a\r\nb\0last", b"1 'a\\r\\nb'\n2 'last'\n"),
    ],
)
def test_nul_records_are_delimiter_free_with_empty_records(pype, source, output):
    proc = pipeline(pype, "-n0e", "print(NR, repr(line))", data=source)
    assert proc.stdout == output


def test_nul_autoprint_preserves_delimiter_and_missing_final_delimiter(pype):
    args = ("--zero", "-npe", "line = line.upper()")
    assert invoke(pype, "--run", *args, data=b"a\0\0b").stdout == b"A\0\0B"
    assert invoke(pype, "--run", *args, data=b"a\0\0b\0").stdout == b"A\0\0B\0"


def test_nul_chomp_keeps_embedded_line_breaks(pype):
    proc = invoke(pype, "--run", "-n0lp", data=b" \r\nx\t\0z")
    assert proc.stdout == b" \r\nx\t\nz\n"


def test_nul_decoder_handles_a_split_multibyte_character(pype, tmp_path):
    filename = tmp_path / "records"
    filename.write_bytes(b"a" * 65535 + "猫".encode() + b"\0z")
    proc = invoke(
        pype,
        "--run",
        "--input",
        str(filename),
        "--encoding",
        "utf-8",
        "-n0e",
        "print(NR, len(line), line[-1])",
    )
    assert proc.stdout.decode() == "1 65536 猫\n2 1 z\n"


def test_legacy_pipeline_streams_nul_records_before_input_eof(pype):
    with subprocess.Popen(
        [
            "bash",
            "-o",
            "pipefail",
            "-c",
            '"${@:2}" | "$1"',
            "_",
            sys.executable,
            pype,
            "-n0e",
            "print(line, flush=True)",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    ) as proc:
        try:
            proc.stdin.write(b"early\0")
            proc.stdin.flush()
            assert select.select([proc.stdout], [], [], 5)[0], (
                "record was held until EOF"
            )
            assert proc.stdout.readline() == b"early\n"
            proc.stdin.close()
            assert proc.wait(timeout=5) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)


def test_explicit_input_file_supports_non_utf8_and_quoted_path(pype, tmp_path):
    file = tmp_path / "café's records.txt"
    file.write_bytes(b"caf\xe9\n")
    args = ("--input", str(file), "--encoding", "latin-1", "-nlp")
    proc = invoke(pype, "--run", *args, data=b"ignored\n")
    assert proc.stdout.decode() == "café\n"
    assert pipeline(pype, *args, data=b"ignored\n").stdout == proc.stdout


def test_legacy_pipeline_relay_preserves_bytes_for_requested_encoding(pype):
    proc = pipeline(pype, "--encoding", "latin-1", "-nlp", data=b"caf\xe9\n")
    assert proc.stdout.decode() == "café\n"


def test_output_source_is_utf8_even_with_another_stdio_encoding(pype, monkeypatch):
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    proc = pipeline(pype, "-e", 'print(len("猫"))')
    assert proc.stdout == b"1\n"


def test_decoder_is_strict_by_default_with_an_opt_in_replacement(pype):
    opts = ("--encoding", "utf-8", "-nlp")
    strict = pipeline(pype, *opts, data=b"\xff\n", check=False)
    assert strict.returncode != 0
    assert b"UnicodeDecodeError" in strict.stderr
    assert pipeline(pype, "--errors", "replace", *opts, data=b"\xff\n").stdout == (
        "\ufffd\n".encode()
    )


def test_missing_input_file_is_reported(pype, tmp_path):
    file = tmp_path / "not-there"
    proc = invoke(pype, "--run", "--input", str(file), "-p", check=False)
    assert proc.returncode != 0
    assert b"not-there" in proc.stderr
    assert not file.exists()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("-e", "print("), b"invalid Python code"),
        (("-a", "-F", "["), b"invalid field separator"),
        (("-a", "-F", "a{4294967296}"), b"invalid field separator"),
        (("--encoding", "not-a-codec"), b"unknown text encoding"),
        (("--encoding", "hex"), b"unknown text encoding"),
        (("--run", "-c"), b"not allowed with argument"),
    ],
)
def test_argument_errors_fail_before_waiting_for_input(pype, args, message):
    proc = invoke(pype, *args, check=False)
    assert proc.returncode == 2
    assert proc.stdout == b""
    assert message in proc.stderr
    assert b"Traceback" not in proc.stderr


def test_failed_user_import_does_not_leave_fifo_writer_waiting(pype):
    proc = pipeline(
        pype,
        "-m",
        "pype_demo_nonexistent_module",
        "-np",
        data=b"x" * 131072,
        check=False,
    )
    assert proc.returncode != 0
    assert b"ModuleNotFoundError" in proc.stderr


def test_legacy_early_consumer_exit_leaves_no_fifo(pype, tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    proc = pipeline(
        pype, "-nle", "print(line); break", data=b"first\n" + b"filler\n" * 100000
    )
    assert proc.stdout == b"first\n"
    assert proc.stderr == b""
    assert list(tmp_path.iterdir()) == []


def test_source_only_mode_can_be_saved_and_run_later(pype, tmp_path, monkeypatch):
    temp_root = tmp_path / "temp"
    temp_root.mkdir()
    monkeypatch.setenv("TMPDIR", str(temp_root))
    source = invoke(
        pype, "-c", "-nlp", "-e", "line = line[::-1]", data=b"unused"
    ).stdout
    assert source.startswith(b"# pype\n")
    assert b"with open(0, closefd=False) as f:" in source
    assert list(temp_root.iterdir()) == []
    script = tmp_path / "generated.py"
    script.write_bytes(source)
    proc = subprocess.run(
        [sys.executable, str(script)],
        input=b"abc\n",
        capture_output=True,
        check=True,
        timeout=5,
    )
    assert proc.stdout == b"cba\n"


def test_fifo_is_private_and_cleaned_on_exception(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    with pytest.raises(RuntimeError, match="fixture"), NamedTemporaryFifo() as filename:
        fifo = Path(filename)
        assert fifo.is_fifo()
        assert fifo.parent.stat().st_mode & 0o077 == 0
        assert fifo.stat().st_mode & 0o077 == 0
        raise RuntimeError("fixture")
    assert not fifo.parent.exists()


MULTILINE_CODE = '''\
if line:
    print("""a
  b

c""", f"""d
{line!r}
e""", 'f\\
g', ("h"
"i"), sep="|")
print("j")'''


@pytest.mark.parametrize("flags", ["-e", "-ne", "-n0e"])
@pytest.mark.parametrize("mode", ["pipeline", "direct"])
def test_multiline_literals_keep_their_exact_text(pype, mode, flags):
    proc = (
        pipeline(pype, flags, MULTILINE_CODE, data=b"x")
        if mode == "pipeline"
        else invoke(pype, "--run", flags, MULTILINE_CODE, data=b"x")
    )
    assert proc.stdout == b"a\n  b\n\nc|d\n'x'\ne|fg|hi\nj\n"


@pytest.mark.parametrize("char", ["\f", "\v", "\x1c", "\x85", "\u2028", "\u2029"])
def test_unicode_line_boundaries_do_not_split_code(pype, char):
    proc = invoke(pype, "--run", "-ne", f"print(ascii('a{char}b'))", data=b"x\n")
    assert proc.stdout.decode() == ascii(f"a{char}b") + "\n"


def test_block_spanning_code_fragments_can_contain_multiline_literals(pype):
    fragments = ("for word in ('a', 'b'):", "    print(word + '''", " end''')")
    proc = invoke(pype, "--run", "-ne", *fragments, "-p", data=b"x\n")
    assert proc.stdout == b"a\n end\nb\n end\nx\n"
