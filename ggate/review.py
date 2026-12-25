"""Static review of AI-generated scraper code, done BEFORE anything is executed.

This is a first filter, not a security boundary: the sandbox (sandbox.py /
harness.py) still blocks network, subprocesses and file writes at run time,
and a human reads the code (see results/review.json).
"""
import ast

ALLOWED_IMPORTS = {
    "re", "html", "html.parser", "json", "urllib.parse", "string", "unicodedata", "math",
    "decimal", "typing", "collections", "functools", "itertools", "dataclasses",
}
FORBIDDEN_NAMES = {"eval", "exec", "compile", "open", "__import__", "globals", "locals", "vars",
                   "input", "breakpoint", "getattr", "setattr", "delattr", "memoryview"}
FORBIDDEN_ATTRS = {"__subclasses__", "__globals__", "__builtins__", "__code__", "__class__",
                   "__bases__", "__mro__", "__dict__", "__loader__", "__spec__"}


def review_source(src):
    """Return a list of findings. Empty list == static review passed."""
    findings = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    has_scrape = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in ALLOWED_IMPORTS:
                    findings.append(f"line {node.lineno}: import {a.name} not allowed")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level or mod not in ALLOWED_IMPORTS:
                findings.append(f"line {node.lineno}: from {mod} import ... not allowed")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            findings.append(f"line {node.lineno}: use of {node.id}() not allowed")
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            findings.append(f"line {node.lineno}: attribute {node.attr} not allowed")
        elif isinstance(node, ast.FunctionDef) and node.name == "scrape":
            has_scrape = True
    if not has_scrape:
        findings.append("no top-level scrape(html, url) function")
    return findings
