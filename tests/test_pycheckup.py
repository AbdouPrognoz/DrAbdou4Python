import json
import os
import subprocess
import sys
from datetime import date

import pytest

from pycheckup import checks, scanner
from pycheckup.lessons import LESSONS
from pycheckup.scanner import Env, PathEntry, Python, Setup

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
TODAY = date(2026, 12, 25)


def python(version=(3, 12, 1), folder=r"C:\Py312", **extra):
    return Python(folder + r"\python.exe", folder, folder, version, **extra)


def titles(setup, envs=()):
    findings = checks.check(setup, envs, TODAY)
    assert all(f.topic in LESSONS for f in findings)
    return " | ".join(f.title for f in findings)


def test_healthy_setup_has_no_findings():
    p = python()
    assert titles(Setup(path_pythons=[(p.exe, p)], installs=[p], pip_file=r"C:\Py312\Scripts\pip.exe",
                        pip_exe=sys.executable, pip_python=p, py_default=p)) == ""


def test_pip_and_launcher_mismatch():
    p, other = python(), python((3, 14, 0), r"C:\Py314")
    found = titles(Setup(path_pythons=[(p.exe, p)], installs=[p, other], pip_file="pip.exe",
                         pip_exe=sys.executable, pip_python=other, py_default=other))
    assert "`pip` and `python` are not the same" in found
    assert "`python` and `py` start different" in found


def test_pip_whose_python_is_gone():
    p = python()
    assert "Python that is gone" in titles(
        Setup(path_pythons=[(p.exe, p)], pip_file="pip.exe", pip_exe=r"C:\gone\python.exe"))


def test_python_missing_from_path():
    assert "No Python found" in titles(Setup())
    assert "does not work" in titles(Setup(installs=[python()]))


def test_dead_and_empty_path_folders(tmp_path):
    empty, scripts = tmp_path / "Python314-32", tmp_path / "Python312" / "Scripts"
    empty.mkdir()
    scripts.mkdir(parents=True)
    p = python()
    found = titles(Setup(path_pythons=[(p.exe, p)], entries=[
        PathEntry(str(tmp_path / "Python39"), "user PATH"), PathEntry(str(empty), "user PATH"),
        PathEntry(str(scripts), "user PATH")]))
    assert "1 PATH folder(s) for Python no longer exist" in found
    assert "1 Python folder(s) on PATH contain no Python" in found


@pytest.mark.parametrize("version, old", [((3, 8, 0), True), ((3, 10, 0), True), ((3, 11, 0), False), ((3, 16, 0), False)])
def test_end_of_life(version, old):
    p = python(version)
    assert ("no longer gets security fixes" in titles(Setup(path_pythons=[(p.exe, p)], installs=[p]))) == old


def test_finds_working_and_broken_envs(tmp_path):
    for name, home in (("good", os.path.dirname(sys._base_executable)), ("bad", r"C:\gone"), ("msys", "/ucrt64/bin")):
        (tmp_path / name / "Lib/site-packages/requests-2.0.dist-info").mkdir(parents=True)
        (tmp_path / name / "pyvenv.cfg").write_text(f"home = {home}\nversion = 3.12.1\n")
    (tmp_path / "node_modules/hidden").mkdir(parents=True)
    (tmp_path / "node_modules/hidden/pyvenv.cfg").write_text("")
    envs = {os.path.basename(e.path): e for e in scanner.find_envs(tmp_path)}
    assert {name: env.broken for name, env in envs.items()} == {"good": False, "bad": True, "msys": False}
    assert (envs["good"].version, envs["good"].packages) == ("3.12.1", 1)


def test_walk_does_not_follow_junctions(tmp_path):
    loop = tmp_path / "loop"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(loop), str(tmp_path)], check=True, capture_output=True)
    try:
        assert scanner.find_envs(tmp_path) == []
        assert scanner.folder_size(str(tmp_path)) == 0
    finally:
        os.rmdir(loop)  # removes only the link


def test_pip_interpreter(tmp_path):
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    pip = scripts / "pip.exe"
    pip.write_bytes(b"MZ\0stub\0#!C:\\Some Folder\\python.exe\r\nPK")
    assert scanner.pip_interpreter(str(pip)) == r"C:\Some Folder\python.exe"
    pip.write_bytes(b"MZ no path inside")
    assert scanner.pip_interpreter(str(pip)) is None
    (tmp_path / "python.exe").touch()
    assert scanner.pip_interpreter(str(pip)) == str(tmp_path / "python.exe")


def test_probe_reads_a_real_interpreter_and_survives_a_fake_one(tmp_path):
    assert scanner.probe(sys.executable).version == sys.version_info[:3]
    fake = tmp_path / "python.exe"
    fake.write_text("not a program")
    assert scanner.probe(str(fake)) is None


def test_msys2_is_recognised_despite_forward_slashes(monkeypatch):
    answer = {"exe": "C:/msys64/ucrt64/bin/python.exe", "prefix": "C:/msys64/ucrt64", "base": "C:/msys64/ucrt64",
              "version": [3, 14, 3], "bits": 64, "packages": []}
    monkeypatch.setattr(scanner, "run", lambda args: json.dumps(answer))
    assert scanner.probe("python.exe").source == "MSYS2"
