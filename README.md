<p align="center"><img src="docs/assets/banner.png" alt="pype: Perl-style one-liners for processing text lines with Python code" width="880"></p>

<p align="center"><strong>Perl-style one-liners for processing text lines with Python code</strong></p>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/github/license/conao3/python-pype" alt="License"></a> <a href="https://github.com/conao3/python-pype/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-pype?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#examples">Examples</a> | <a href="#license">License</a></p>

<h1>pype</h1>

A Perl-like one-liner processor for Python. Write quick command-line data transformations using Python syntax with the convenience of Perl's `-n`, `-p`, and `-a` flags.

## Features

- **Line-by-line processing** with automatic input handling
- **Auto-split mode** for easy field extraction
- **Flexible module imports** with aliasing support
- **Direct execution** and reusable Python source generation
- **File input and text decoding** without an extra shell command
- Familiar interface for anyone who has used Perl one-liners

## Installation

### pip

```bash
pip install pype-bin
```

### Nix

```bash
# Run directly
nix run github:conao3/python-pype

# Install to profile
nix profile install github:conao3/python-pype
```

## Quick Start

```bash
# Print each line with line numbers
pype --run -nl -e 'print(NR, line)' < file.txt

# Convert a named file to uppercase
pype --run --input file.txt -nlp -e 'line = line.upper()'

# Extract the second field from whitespace-separated data
printf '%s\n' 'a b c' | pype --run -na -e 'print(F[1])'
```

## Usage

```bash
pype --run [options] < input.txt
pype [options] < input.txt | python
```

Use `--run` to execute directly or pipe the generated program to Python as before.
The pipeline that relays stdin through a FIFO requires a POSIX system. With
`--input FILE`, the generated program opens the named file itself and stdin
is not read. On either path, pype executes ordinary Python code; only run code
you trust.

### Options

| Option | Description |
|--------|-------------|
| `-e CODE [CODE ...]` | Add Python code; repeat the flag or pass multiple fragments |
| `-n` | Run the code once per record; otherwise, run it once on the whole input |
| `-l` | Remove one final record separator, not spaces or tabs; `-p` then prints a newline |
| `-a` | Auto-split mode: split each line into `words` / `F` list |
| `-F REGEX` | Split `-a` fields with a regular expression instead of whitespace; empty fields are omitted |
| `-p` | Auto-print the result; combine with `-n` for per-record output |
| `-0`, `--zero` | Use NUL instead of newline as the record separator |
| `-m MODULE` | Import module (e.g., `-m json`, `-m os.path=p`, `-m pathlib[Path]`) |
| `-M MODULE` | Import all from module (e.g., `-M pathlib`) |
| `--run` | Run the program directly instead of printing source |
| `--input FILE` | Read data from a named file rather than stdin |
| `--encoding NAME` | Decode input with a named text encoding; otherwise use Python's default |
| `--errors POLICY` | Choose `strict` (default), `replace`, `ignore`, or `surrogateescape` for input decoding errors |
| `-c` | Print reusable Python source without opening the input or running the code |

### Built-in Variables

| Variable | Description |
|----------|-------------|
| `line` | Current line content |
| `L` / `_` | Alias for `line` |
| `NR` | Record number (1-indexed, available with `-n`) |
| `words` / `F` | Split fields (available with `-a`) |

With `-n`, ordinary lines include their newline unless you add `-l`. NUL records
(`-n0`) do not include the delimiter in `line`; `-n0p` writes it back when it
was present, including for empty records. Use `-n0lp` to produce newline-separated
output instead. Both modes process a last record without a separator.

## Examples

### Field Extraction

Use a custom separator in the legacy pipeline:

```bash
printf '%s\n' 'a:b:c' | pype -nlaF: -e 'print(F[1])' | python
```

### Legacy File Encodings

```bash
pype --run --input legacy.csv --encoding latin-1 -nlp
```

### Working with Modules

Parse JSON:

```bash
echo '{"a": 1}' | pype -m json -e 'print(json.loads(line))' | python
```

### Debugging

Save the generated Python program and run it later with its own stdin:

```bash
pype -c -nlp -e 'line = line.upper()' > transform.py
python transform.py < input.txt
```

## Development

With the dependencies already cached, `uv run --offline --locked pytest` runs the
suite against the installed `pype` console script. Use `ruff check .` and
`ruff format --check .` for linting and formatting checks.

## License

See [LICENSE](LICENSE) for details.
