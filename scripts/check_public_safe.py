#!/usr/bin/env python3
"""Fail if a tracked file is private or holds data that must not be published.

Run: python3 scripts/check_public_safe.py [--self-test]
"""
import os
import re
import subprocess
import sys
import tempfile

PRIVATE = re.compile(
    r"(^|/)CLAUDE(\.local)?\.md$|(^|/)[^/]*_WORKFLOW[^/]*\.md$|^docs/superpowers/"
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}")
DIGITS = re.compile(r"\d{9,}")
# Made-up test references go here.
ALLOWED_DIGITS = {"100000000001", "100000000002"}


def check(root, paths):
    """Return the problems found in `paths`, relative to `root`."""
    problems = []
    for path in paths:
        if PRIVATE.search(path):
            problems.append(f"{path}: private file")
            continue
        full = os.path.join(root, path)
        if path == "LICENSE" or not os.path.isfile(full):
            continue
        with open(full, "rb") as handle:
            data = handle.read()
        if b"\0" in data:  # binary
            continue
        lines = data.decode("utf-8", errors="replace").splitlines()
        for number, line in enumerate(lines, 1):
            # The value is not printed: CI logs of a public repository are public.
            if EMAIL.search(line):
                problems.append(f"{path}:{number}: email address")
            if any(run not in ALLOWED_DIGITS for run in DIGITS.findall(line)):
                problems.append(f"{path}:{number}: run of 9 or more digits")
    return problems


def self_test():
    with tempfile.TemporaryDirectory() as root:

        def run(name, data):
            full = os.path.join(root, name)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as handle:
                handle.write(data)
            return check(root, [name])

        # Built at run time so this file passes its own check.
        email = b"someone" + b"@" + b"example.com"
        digits = b"1" * 9
        assert run("a.txt", b"checkout@v7 and 12345678\n") == []
        assert run("b.txt", b"ok\n" + email) == ["b.txt:2: email address"]
        assert run("c.txt", digits) == ["c.txt:1: run of 9 or more digits"]
        assert run("d.bin", b"\0" + digits) == []
        assert run("LICENSE", email) == []
        for name in (
            "CLAUDE.md",
            "sub/CLAUDE.local.md",
            "x_WORKFLOW.v1.md",
            "docs/superpowers/plans/p.md",
        ):
            assert run(name, b"") == [f"{name}: private file"], name
        ALLOWED_DIGITS.add(digits.decode())
        assert run("c.txt", digits) == []
        ALLOWED_DIGITS.remove(digits.decode())
    print("self-test passed")


def main():
    if "--self-test" in sys.argv[1:]:
        return self_test()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    listed = subprocess.run(
        ["git", "-C", root, "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    paths = [os.fsdecode(path) for path in listed.split(b"\0") if path]
    problems = check(root, paths)
    print("\n".join(problems) or f"public-safe: {len(paths)} tracked files checked")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
