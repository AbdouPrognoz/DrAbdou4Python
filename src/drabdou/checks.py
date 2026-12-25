"""Turns facts from the scanner into findings a beginner can act on."""
import os
import re
from dataclasses import dataclass
from datetime import date

from drabdou.scanner import is_store_shortcut, norm

# First day without security fixes: https://devguide.python.org/versions/
END_OF_LIFE = {
    (3, 9): date(2025, 11, 1), (3, 10): date(2026, 11, 1), (3, 11): date(2027, 11, 1),
    (3, 12): date(2028, 11, 1), (3, 13): date(2029, 11, 1), (3, 14): date(2030, 11, 1),
    (3, 15): date(2031, 11, 1),
}
MANY_PACKAGES = 10
BASICS = {"pip", "setuptools", "wheel"}
# Lowest score for each verdict, best first.
VERDICTS = ((90, "Healthy. Keep it like this."), (70, "Just a small cold."),
            (40, "Needs some treatment."), (0, "Straight to the emergency room!"))


@dataclass
class Finding:
    topic: str  # a key of lessons.LESSONS
    title: str
    detail: str
    fix: str
    serious: bool = True


def count(number, word):
    return f"{number} {word}{'' if number == 1 else 's'}"


def health(findings):
    """A score out of 100 and what Dr. Abdou thinks of it. Problems cost 15 points, notes 3."""
    score = max(0, 100 - sum(15 if finding.serious else 3 for finding in findings))
    return score, next(verdict for lowest, verdict in VERDICTS if score >= lowest)


def check(setup, envs=(), today=None):
    today = today or date.today()
    return sorted([*check_python(setup), *check_pip(setup), *check_launcher(setup), *check_path(setup),
                   *check_installs(setup, today), *check_envs(envs)], key=lambda f: not f.serious)


def check_python(setup):
    if not setup.path_pythons:
        if setup.installs:
            yield Finding("path", "Typing `python` does not work",
                          f"Installed: {count(len(setup.installs), 'Python')}. On PATH: none.",
                          "Start Python with `py`, or add its folder to PATH.")
        else:
            yield Finding("path", "No Python found", "Nothing is installed in the usual places.",
                          "Install one from https://www.python.org/downloads/")
        return
    file, python = setup.path_pythons[0]
    if is_store_shortcut(file):
        if setup.store_app:
            yield Finding("store", "`python` goes through a Windows shortcut",
                          f"{file}\nDr. Abdou does not run these, so he cannot tell which version starts.",
                          "Run `python --version` to see it.", serious=False)
        else:
            yield Finding("store", "`python` opens the Microsoft Store instead of Python",
                          f"{file} is only a shortcut to the Store.",
                          "Settings > Apps > Advanced app settings > App execution aliases: turn off python.exe.")
    elif python is None:
        yield Finding("path", "The first `python` on PATH does not run", file,
                      "Reinstall it, or remove its folder from PATH.")
    others = [f"{f}  ({p.version_text if p else 'Windows shortcut' if is_store_shortcut(f) else 'does not run'})"
              for f, p in setup.path_pythons]
    if len(others) > 1:
        yield Finding("path", f"{len(others)} different `python.exe` files are on PATH",
                      "Windows always runs the first one:\n" + "\n".join(others),
                      "Nothing is broken. Just know that the top one wins.", serious=False)
    for name, value in setup.variables.items():
        yield Finding("path", f"{name} is set", f"{name}={value}\nEvery Python on this machine is affected by it.",
                      f"Delete the {name} environment variable unless you set it on purpose.")


def check_pip(setup):
    if not setup.pip_file:
        return
    if setup.pip_exe and not os.path.exists(setup.pip_exe):
        yield Finding("pip", "`pip` belongs to a Python that is gone",
                      f"{setup.pip_file}\nlooks for {setup.pip_exe}", "Use `python -m pip install ...` instead.")
    python = setup.path_pythons[0][1] if setup.path_pythons else None
    if python and setup.pip_python and norm(python.prefix) != norm(setup.pip_python.prefix):
        yield Finding("pip", "`pip` and `python` are not the same Python",
                      f"python runs    {python.version_text}  {python.exe}\n"
                      f"pip installs to {setup.pip_python.version_text}  {setup.pip_python.prefix}\n"
                      "Packages you install will seem to be missing when you run your code.",
                      "Use `python -m pip install ...`, which always matches your `python`.")


def check_launcher(setup):
    python = setup.path_pythons[0][1] if setup.path_pythons else None
    if python and setup.py_default and norm(python.base) != norm(setup.py_default.base):
        wanted = "py -{}.{}".format(*python.version[:2])
        yield Finding("launcher", "`python` and `py` start different versions",
                      f"python runs {python.version_text}\npy runs     {setup.py_default.version_text}\n"
                      "A package installed with one is missing in the other.",
                      f"Say the version you want: `{wanted}` is the same version as your `python`.")


def check_path(setup):
    dead = [e for e in setup.entries if re.search("python", e.folder, re.I) and not os.path.isdir(e.folder)]
    if dead:
        yield Finding("path", f"Python folders on PATH that no longer exist: {len(dead)}",
                      "\n".join(f"{e.folder}  ({e.origin})" for e in dead),
                      'Search Windows for "environment variables", open Path, and remove these lines.')
    empty = [e for e in setup.entries if re.search(r"\\Python[\d.-]+\\?$", e.folder, re.I)
             and os.path.isdir(e.folder) and not os.path.exists(os.path.join(e.folder, "python.exe"))]
    if empty:
        yield Finding("path", f"Python folders on PATH with no Python inside: {len(empty)}",
                      "\n".join(f"{e.folder}  ({e.origin})" for e in empty),
                      "Probably left by an uninstall. Look inside before removing anything.", serious=False)


def check_installs(setup, today):
    for python in setup.installs:
        name = f"Python {python.version_text}"
        ends = END_OF_LIFE.get(python.version[:2])
        if python.version[:2] < min(END_OF_LIFE) or (ends and today >= ends):
            yield Finding("versions", f"{name} no longer gets security fixes", python.exe,
                          "Use a newer version for new projects. Check which environments need this one first.")
        if python.bits == 32:
            yield Finding("versions", f"{name} is 32-bit",
                          f"{python.exe}\nMany packages, such as numpy, are hard to install on it.",
                          "Install the 64-bit version of Python.", serious=False)
        extra = [p for p in python.packages if p not in BASICS]
        # conda and MSYS2 fill their own Python with packages; that is normal there.
        if len(extra) > MANY_PACKAGES and python.source not in ("conda", "MSYS2"):
            yield Finding("venv", f"{len(extra)} packages are installed directly into {name}",
                          f"{python.exe}\nAll your projects share them, so upgrading for one can break another.",
                          "Give each new project its own environment: `python -m venv .venv`", serious=False)


def check_envs(envs):
    broken = [e for e in envs if e.broken]
    if broken:
        yield Finding("venv", f"Broken virtual environments: {len(broken)}",
                      "\n".join(f"{e.path}\n  needs Python in {e.home}, which is gone" for e in broken),
                      "Recreate them from the project's requirements.txt. They cannot be repaired by moving files.")
