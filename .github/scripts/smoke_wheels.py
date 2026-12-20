#!/usr/bin/env python3
"""Install and import each built wheel with its matching interpreter."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

TAGS = (
    ("cp310-abi3", "PY312"),
    ("cp314-cp314t", "PY314T"),
    ("cp315-abi3.abi3t", "PY315T"),
)


def find_wheel(tag: str) -> Path:
    matches = [
        wheel
        for wheel in sorted(Path("dist").glob("*.whl"))
        if f"-{tag}-" in wheel.name
    ]
    if len(matches) != 1:
        raise SystemExit(
            f"expected one wheel tagged {tag}, got: {[wheel.name for wheel in matches]}"
        )
    return matches[0]


def main() -> int:
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("usage: smoke_wheels.py <module> [--with-deps]", file=sys.stderr)
        return 2

    module = sys.argv[1]
    with_deps = sys.argv[2:] == ["--with-deps"]
    if sys.argv[2:] and not with_deps:
        print("usage: smoke_wheels.py <module> [--with-deps]", file=sys.stderr)
        return 2

    for tag, env_name in TAGS:
        python = os.environ.get(env_name)
        if not python:
            print(f"{env_name} is not set", file=sys.stderr)
            return 2
        wheel = find_wheel(tag)
        install = [python, "-m", "pip", "install"]
        if not with_deps:
            install.append("--no-deps")
        install.append(str(wheel))
        subprocess.run(install, check=True)
        subprocess.run(
            [
                python,
                "-c",
                f"import {module}; print({module}.__version__)",
            ],
            check=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
