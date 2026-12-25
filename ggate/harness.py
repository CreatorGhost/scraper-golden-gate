"""Child-process harness. Started by sandbox.py as:  python3 -I harness.py SCRAPER.py

Reads {"pages":[{"id","url","html"}]} as JSON on stdin, writes
{"results":{id:{"output","error","ms"}}} as JSON on stdout.

Before the generated code is executed, an audit hook is installed that makes
any socket use, subprocess / exec / fork, ctypes, or file open other than
read-only access to the Python standard library raise PermissionError.
Each page gets its own wall-clock alarm.
"""
import json
import signal
import sys
import time
import sysconfig

# Pre-import everything a scraper is allowed to use, while imports are still unrestricted.
import re, html, html.parser, json as _json, urllib.parse, string, unicodedata, math, decimal  # noqa: E401,F401
import typing, collections, functools, itertools, dataclasses  # noqa: E401,F401

PER_PAGE_SECONDS = 2
STDLIB_DIRS = tuple({sysconfig.get_paths()["stdlib"], sysconfig.get_paths()["platstdlib"]})
BLOCKED_PREFIXES = ("socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
                    "os.fork", "os.forkpty", "os.kill", "os.remove", "os.rename", "os.rmdir", "os.mkdir",
                    "os.chmod", "os.truncate", "shutil.", "ctypes.", "urllib.Request", "http.client.",
                    "ftplib.", "smtplib.", "webbrowser.", "pty.")


def _hook(event, args):
    if event == "open":
        path, mode = args[0], args[1] or "r"
        if isinstance(path, int):
            return
        if any(m in str(mode) for m in "wax+") or not str(path).startswith(STDLIB_DIRS):
            raise PermissionError(f"sandbox: open({path!r}, {mode!r}) blocked")
        return
    if event == "import":
        # only fires for modules not already loaded: everything allowed was pre-imported above
        raise PermissionError(f"sandbox: import of {args[0]} blocked (not pre-approved)")
    if event.startswith(BLOCKED_PREFIXES):
        raise PermissionError(f"sandbox: {event} blocked")


class PageTimeout(Exception):
    pass


def _alarm(signum, frame):
    raise PageTimeout(f"page exceeded {PER_PAGE_SECONDS}s")


def main():
    src = open(sys.argv[1], encoding="utf-8").read()
    payload = json.loads(sys.stdin.read())
    code = compile(src, "generated_scraper.py", "exec")
    out_stream = sys.stdout
    sys.addaudithook(_hook)
    signal.signal(signal.SIGALRM, _alarm)
    module = {"__name__": "generated_scraper"}
    results = {}
    try:
        signal.alarm(PER_PAGE_SECONDS)
        exec(code, module)
        signal.alarm(0)
        scrape = module["scrape"]
    except BaseException as e:  # noqa: BLE001
        signal.alarm(0)
        err = f"module load failed: {type(e).__name__}: {e}"
        for p in payload["pages"]:
            results[p["id"]] = {"output": None, "error": err, "ms": 0}
        out_stream.write(json.dumps({"results": results}))
        return
    for p in payload["pages"]:
        t0 = time.perf_counter()
        try:
            signal.alarm(PER_PAGE_SECONDS)
            res = scrape(p["html"], p["url"])
            signal.alarm(0)
            json.dumps(res)  # must be JSON-serialisable
            results[p["id"]] = {"output": res, "error": None}
        except BaseException as e:  # noqa: BLE001
            signal.alarm(0)
            results[p["id"]] = {"output": None, "error": f"{type(e).__name__}: {str(e)[:200]}"}
        results[p["id"]]["ms"] = round((time.perf_counter() - t0) * 1000, 2)
    out_stream.write(json.dumps({"results": results}, default=str))


if __name__ == "__main__":
    main()
