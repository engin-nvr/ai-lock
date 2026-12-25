"""Run the real tool in throwaway projects: python3 test.py"""
from pathlib import Path
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().with_name("ai-lock")
HOLD = """import runpy, sys, time, types
m = runpy.run_path(sys.argv[1])
with m['locked'](m['target'](sys.argv[2]), types.SimpleNamespace(owner='Claude', wait=0)):
    print('ready', flush=True)
    time.sleep(10)
"""

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder).resolve() / "project"
    tool = root / ".ai-tools/ai-lock"
    tool.parent.mkdir(parents=True)
    shutil.copy(source, tool)
    a, b = root / "a", root / "b"

    def run(*args, changes=None, fail=False, exe=tool):
        result = subprocess.run([sys.executable, exe, *args], input=json.dumps(changes), text=True,
                                cwd=root, capture_output=True, timeout=8)
        assert bool(result.returncode) == fail, result
        return result.stderr if fail else result.stdout

    assert "copy this file" in run("status", fail=True, exe=source)
    for path in (a, b):
        run("edit", path, "missing", changes=[["", "one"]])
    umask = os.umask(0)
    os.umask(umask)
    assert stat.S_IMODE(a.stat().st_mode) == 0o666 & ~umask
    version = run("read", a).splitlines()[0]
    change = [["one", "two"]]

    # Another process holds the lock on a: only a is busy.
    with subprocess.Popen([sys.executable, "-c", HOLD, tool, a], stdout=subprocess.PIPE) as holder:
        try:
            assert holder.stdout.readline() == b"ready\n"
            assert "Claude" in run("status")
            for name in (a, "../project/a", root / "A"):
                assert "busy" in run("--wait", "0", "edit", name, version, changes=change, fail=True)
            run("--wait", "0", "edit", b, version, changes=change)
            assert b.read_text() == "two" and a.read_text() == "one"
        finally:
            holder.kill()
    assert "Claude" not in run("status")

    # The lock is free after a crash. A stale version is refused.
    run("--wait", "0", "edit", a, version, changes=change)
    for old in (version, "missing"):
        assert "file changed" in run("edit", a, old, changes=change, fail=True)
    version = run("read", a).splitlines()[0]
    assert "one exact match" in run("edit", a, version, changes=[["none", "x"]], fail=True)
    assert a.read_text() == "two"

    # Paths outside the project, symlinks and the lock folder are refused.
    assert "active project" in run("read", root / "../outside", fail=True)
    assert "reserved" in run("read", root / ".ai-locks/test", fail=True)
    (root / "link").symlink_to(a)
    assert "symlink" in run("read", root / "link", fail=True)

    # Three writers start from the same version: exactly one wins.
    writers = [subprocess.Popen([sys.executable, tool, "--owner", name, "edit", a, version],
                                stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
               for name in ("Claude", "Codex", "Gemini")]
    for writer, value in zip(writers, ("abc", "def", "ghi")):
        writer.stdin.write(json.dumps([["two", value]]))
        writer.stdin.close()
    assert sorted(p.wait(timeout=8) for p in writers) == [0, 1, 1]
    assert a.read_text() in ("abc", "def", "ghi")
    assert "".join(p.stderr.read() for p in writers).count("file changed") == 2

    # git runs under the repository lock and keeps its exit code.
    subprocess.run(["git", "init", "-q", root], check=True)
    assert "?? a" in run("git", root, "status", "--short")
    run("git", root, "rev-parse", "--verify", "-q", "nothing", fail=True)
    print("PASS")
