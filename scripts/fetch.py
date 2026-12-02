#!/usr/bin/env python3
"""Fetch the original LuST static-signal DUE scenario files and verify SHA-256."""
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REVISION = "5edb7ecb9ad196c39172b6eb95d19ed789f4b1a6"
SOURCE = f"https://raw.githubusercontent.com/lcodeca/LuSTScenario/{REVISION}"
DESTINATION = ROOT / "data" / "lust"


def digest(path):
    with path.open("rb") as stream:
        result = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def fetch(name, expected):
    path = DESTINATION / name
    if path.is_file() and digest(path) == expected:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"{SOURCE}/{name}" if name == "LICENSE.md" else f"{SOURCE}/scenario/{name}"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
    try:
        with urlopen(url, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        if digest(temporary) != expected:
            raise ValueError(f"SHA-256 verification failed for {name}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    for line in (ROOT / "inputs" / "lust.sha256").read_text().splitlines():
        checksum, filename = line.split(maxsplit=1)
        fetch(filename, checksum)
        print(f"Verified {filename}")
