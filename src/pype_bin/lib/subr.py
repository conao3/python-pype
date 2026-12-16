import contextlib
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path


@contextlib.contextmanager
def NamedTemporaryFifo() -> Iterator[str]:
    with tempfile.TemporaryDirectory(prefix="pype-") as directory:
        path = str(Path(directory) / "input")
        os.mkfifo(path, 0o600)
        yield path
