"""Pick a Python interpreter that can build/verify Python artifacts.

On Windows the MSYS2 Python distribution often ships a venv without a working
ensurepip, and may lack the `build` module. The official launcher (`py -3.13`)
usually has both. Release scripts re-exec themselves with the first capable
interpreter so `python tools/…` works regardless of which Python is first on
PATH. Override with QUIREWISE_RELEASE_PYTHON.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

REEXEC_FLAG = "QUIREWISE_RELEASE_REEXEC"


def select_python() -> list[str]:
    override = os.environ.get("QUIREWISE_RELEASE_PYTHON")
    if override:
        return [override]
    if os.name == "nt":
        launcher = shutil.which("py")
        if launcher:
            try:
                probe = subprocess.run(
                    [launcher, "-3.13", "-c", "import build, venv, ensurepip, sys; sys.exit(0 if build.__file__ else 1)"],
                    capture_output=True,
                )
                if probe.returncode == 0:
                    return [launcher, "-3.13"]
            except OSError:
                pass
    return [sys.executable]


def ensure_python(script: str, argv: list[str]) -> None:
    """Re-exec `script` with a capable interpreter before doing any work."""
    if os.environ.get(REEXEC_FLAG) == "1":
        return
    chosen = select_python()
    if chosen == [sys.executable]:
        return
    env = os.environ.copy()
    env[REEXEC_FLAG] = "1"
    rc = subprocess.call(chosen + [script] + argv, env=env)
    raise SystemExit(rc)
