"""Run a generated scraper on cached HTML in a restricted child process.

Layers (outer to inner):
  1. static review (review.py) must pass, otherwise the code is never run
  2. `python3 -I` child: isolated mode, no site-packages, no env vars, no cwd on sys.path
  3. empty temporary working directory, empty environment
  4. rlimits: CPU seconds, address space, file size 0 (no writes), 1 process
  5. audit hook in harness.py: no sockets, subprocesses, new imports or file writes
  6. per-page alarm plus an overall wall-clock timeout
HTML is passed on stdin; nothing is fetched. The scraper never sees the golden set.
"""
import json
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

HARNESS = Path(__file__).with_name("harness.py")


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
    except (ValueError, OSError):
        pass


def run_scraper(scraper_path, pages, timeout=60):
    """pages: list of {id, url, html}. Returns {id: {output, error, ms}}."""
    payload = json.dumps({"pages": pages})
    with tempfile.TemporaryDirectory() as cwd:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(HARNESS), str(Path(scraper_path).resolve())],
                input=payload, capture_output=True, text=True, timeout=timeout,
                cwd=cwd, env={}, preexec_fn=_limits,
            )
        except subprocess.TimeoutExpired:
            return {p["id"]: {"output": None, "error": f"overall timeout {timeout}s", "ms": None} for p in pages}
    if proc.returncode != 0 or not proc.stdout:
        err = (proc.stderr or "").strip().splitlines()[-1:] or ["no output"]
        return {p["id"]: {"output": None, "error": f"harness exit {proc.returncode}: {err[0][:200]}", "ms": None}
                for p in pages}
    return json.loads(proc.stdout)["results"]
