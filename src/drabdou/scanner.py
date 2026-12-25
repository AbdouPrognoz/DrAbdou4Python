"""Collects facts about the Python setup. Nothing here writes, installs or deletes."""
import json
import os
import re
import stat
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    import winreg
except ImportError:  # not Windows: cli.main() refuses to run, but tests can still import us
    winreg = None

# Runs inside each interpreter found, so it must work on old versions too.
PROBE = """
import json, site, struct, sys
try:
    from importlib import metadata
    dists = list(metadata.distributions()) + list(metadata.distributions(path=[site.getusersitepackages()]))
    packages = sorted({(d.metadata["Name"] or "").lower() for d in dists} - {""})
except Exception:
    packages = []
print(json.dumps({"exe": sys.executable, "prefix": sys.prefix, "base": sys.base_prefix,
    "version": list(sys.version_info[:3]), "bits": struct.calcsize("P") * 8, "packages": packages}))
"""

SKIP_FOLDERS = {"appdata", "node_modules", ".git", "__pycache__", "$recycle.bin"}


@dataclass
class Python:
    exe: str
    prefix: str
    base: str
    version: tuple
    bits: int = 64
    packages: list = field(default_factory=list)

    @property
    def version_text(self):
        return ".".join(map(str, self.version))

    @property
    def is_venv(self):
        return norm(self.prefix) != norm(self.base)

    @property
    def source(self):
        exe = self.exe.lower()
        if os.path.isdir(os.path.join(self.base, "conda-meta")):
            return "conda"
        for marker, name in (("\\msys", "MSYS2"), ("\\windowsapps\\", "Microsoft Store"),
                             ("\\uv\\python\\", "uv"), ("\\pythoncore-", "Python install manager"),
                             ("\\.pyenv\\", "pyenv")):
            if marker in exe:
                return name
        return "standard installer"


@dataclass
class PathEntry:
    folder: str
    origin: str  # where the user has to go to edit it


@dataclass
class Setup:
    entries: list = field(default_factory=list)
    # (file, Python or None) in PATH order. None means it did not run, or is a Windows shortcut.
    path_pythons: list = field(default_factory=list)
    installs: list = field(default_factory=list)
    pip_file: Optional[str] = None
    pip_exe: Optional[str] = None  # the Python that pip.exe says it belongs to
    pip_python: Optional[Python] = None
    py_default: Optional[Python] = None
    store_app: bool = False
    variables: dict = field(default_factory=dict)


@dataclass
class Env:
    path: str
    kind: str
    home: Optional[str]  # folder of the Python it was made from
    version: str
    packages: int
    size: int
    changed: float

    @property
    def broken(self):
        # MSYS2 writes homes like "/ucrt64/bin", which cannot be checked from Windows.
        if not self.home or not os.path.splitdrive(self.home)[0]:
            return False
        return not os.path.exists(os.path.join(self.home, "python.exe"))


def norm(path):
    return os.path.normcase(os.path.normpath(os.path.expandvars(path.strip().strip('"'))))


def is_store_shortcut(file):
    """True for the python.exe that Windows itself puts in WindowsApps. Running it may start an install."""
    if os.path.basename(os.path.dirname(file)).lower() != "windowsapps":
        return False
    try:
        return os.lstat(file).st_reparse_tag == stat.IO_REPARSE_TAG_APPEXECLINK
    except (OSError, AttributeError):
        return False


def run(args):
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("VIRTUAL_ENV", "__PYVENV_LAUNCHER__")}
    try:
        done = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, env=env,
                              text=True, encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout


def probe(exe):
    """Ask an interpreter about itself. -I keeps it from loading code from the current folder."""
    try:
        info = json.loads(run([exe, "-I", "-c", PROBE]))
    except ValueError:
        return None
    # MSYS2 answers with forward slashes.
    exe, prefix, base = (os.path.normpath(info[key]) for key in ("exe", "prefix", "base"))
    return Python(exe, prefix, base, tuple(info["version"]), info["bits"], info["packages"])


def saved_path(root, key):
    try:
        with winreg.OpenKey(root, key) as handle:
            return winreg.QueryValueEx(handle, "Path")[0].split(";")
    except OSError:
        return []


def path_entries():
    saved = {}
    for origin, root, key in (
        ("user", winreg.HKEY_CURRENT_USER, "Environment"),
        ("system", winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    ):
        for folder in saved_path(root, key):
            saved.setdefault(norm(folder), {})[origin] = True

    # `uv run` and `uvx` put our own environment first on PATH. That is not the user's setup.
    own = norm(os.path.dirname(sys.executable)) if sys.prefix != sys.base_prefix else None
    entries, seen = [], {own}
    for folder in os.environ.get("PATH", "").split(";"):
        key = norm(folder)
        if not folder.strip() or key in seen:
            continue
        seen.add(key)
        origin = " and ".join(saved[key]) + " PATH" if key in saved else "only in this terminal, not saved"
        entries.append(PathEntry(os.path.expandvars(folder.strip().strip('"')), origin))
    return entries


def on_path(name, entries):
    # shortcut: only .exe files, so pyenv-win's python.bat is missed; add .bat when pyenv users need it
    files = (os.path.join(e.folder, name + ".exe") for e in entries)
    return [f for f in files if os.path.lexists(f)]


def registered_pythons():
    """Installers record themselves in the registry (PEP 514): Software\\Python\\<company>\\<version>."""
    found = []

    def subkeys(handle):
        return [winreg.EnumKey(handle, i) for i in range(winreg.QueryInfoKey(handle)[0])]

    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            access = winreg.KEY_READ | view
            try:
                with winreg.OpenKey(root, r"Software\Python", 0, access) as top:
                    tags = []
                    for company in subkeys(top):
                        with winreg.OpenKey(top, company, 0, access) as handle:
                            tags += [f"{company}\\{tag}" for tag in subkeys(handle)]
                    for tag in tags:
                        try:
                            with winreg.OpenKey(top, tag + r"\InstallPath", 0, access) as handle:
                                found.append(os.path.join(winreg.QueryValueEx(handle, "")[0], "python.exe"))
                        except OSError:
                            continue
            except OSError:
                continue
    return found


def well_known_pythons():
    home, local = Path.home(), Path(os.environ.get("LOCALAPPDATA", ""))
    places = [(local / "Programs/Python", "Python*/python.exe"),
              (Path(os.environ.get("APPDATA", "")) / "uv/python", "*/python.exe"),
              (home / ".pyenv/pyenv-win/versions", "*/python.exe")]
    places += [(home, f"{name}/python.exe") for name in ("anaconda3", "miniconda3", "miniforge3")]
    return [str(exe) for folder, pattern in places if folder.is_absolute() for exe in folder.glob(pattern)]


def launcher_default(entries):
    """The Python that a bare `py` starts, from the line marked * in `py -0p`."""
    launchers = on_path("py", entries)
    if not launchers:
        return None
    match = re.search(r"\*\s+(\S.*\.exe)", run([launchers[0], "-0p"]))
    return match.group(1) if match else None


def pip_interpreter(pip_file):
    """pip.exe is a small launcher with the path of its Python written inside it."""
    try:
        data = Path(pip_file).read_bytes()
    except OSError:
        data = b""
    for raw in reversed(re.findall(rb'#!\s*"?([^"\r\n\0]+?\.exe)', data)):
        exe = raw.decode("utf-8", "replace")
        if os.path.isabs(exe):
            return exe
    folder = os.path.dirname(pip_file)
    for candidate in (folder, os.path.dirname(folder)):
        if os.path.exists(os.path.join(candidate, "python.exe")):
            return os.path.join(candidate, "python.exe")
    return None


def scan_setup():
    entries = path_entries()
    path_files = on_path("python", entries)
    pip_file = next(iter(on_path("pip", entries)), None)
    pip_exe = pip_interpreter(pip_file) if pip_file else None
    py_exe = launcher_default(entries)

    wanted = {}
    for exe in [*path_files, *registered_pythons(), *well_known_pythons(), pip_exe, py_exe]:
        if exe and os.path.exists(exe) and not is_store_shortcut(exe):
            wanted.setdefault(norm(exe), exe)
    with ThreadPoolExecutor() as pool:
        probed = dict(zip(wanted, pool.map(probe, wanted.values())))

    def look_up(exe):
        return probed.get(norm(exe)) if exe else None

    installs = {}
    for python in probed.values():
        if python and not python.is_venv:
            installs.setdefault(norm(os.path.realpath(python.exe)), python)

    apps = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WindowsApps"
    return Setup(
        entries=entries,
        path_pythons=[(file, look_up(file)) for file in path_files],
        installs=sorted(installs.values(), key=lambda p: p.version, reverse=True),
        pip_file=pip_file,
        pip_exe=pip_exe,
        pip_python=look_up(pip_exe),
        py_default=look_up(py_exe),
        store_app=any(apps.glob("PythonSoftwareFoundation.*")),
        variables={k: os.environ[k] for k in ("PYTHONHOME", "PYTHONPATH") if os.environ.get(k)},
    )


def list_folder(folder):
    try:
        with os.scandir(folder) as items:
            return list(items)
    except OSError:  # no permission, or it vanished while we were looking
        return []


def real_folder(item):
    """A folder that is not a link, so a walk can neither loop nor leave its starting point."""
    try:
        if not item.is_dir(follow_symlinks=False):
            return False
        tag = getattr(item.stat(follow_symlinks=False), "st_reparse_tag", 0)
        return tag != getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)
    except OSError:
        return False


def folder_size(folder):
    total, todo = 0, [folder]
    while todo:
        for item in list_folder(todo.pop()):
            if real_folder(item):
                todo.append(item.path)
            else:
                try:
                    total += item.stat(follow_symlinks=False).st_size
                except OSError:
                    pass
    return total


def read_env(folder, kind="venv"):
    config = {}
    try:
        for line in Path(folder, "pyvenv.cfg").read_text("utf-8", "replace").splitlines():
            key, _, value = line.partition("=")
            config[key.strip().lower()] = value.strip()
    except OSError:
        pass
    packages = Path(folder, "Lib", "site-packages")
    return Env(
        path=str(folder), kind=kind, home=config.get("home"),
        version=config.get("version") or config.get("version_info") or "?",
        packages=sum(1 for item in list_folder(packages) if item.name.endswith(".dist-info")),
        size=folder_size(folder),
        changed=os.path.getmtime(packages if packages.exists() else folder),
    )


def find_envs(root=None):
    """Virtual environments under root, or under the home folder plus the places tools hide them."""
    home = Path.home()
    todo = [str(root or home)]
    envs = []
    if root is None:
        todo += [os.path.join(os.environ.get("LOCALAPPDATA", ""), r"pypoetry\Cache\virtualenvs"),
                 os.path.join(os.environ.get("APPDATA", ""), r"uv\tools")]
        try:
            listed = (home / ".conda/environments.txt").read_text("utf-8", "replace").splitlines()
        except OSError:
            listed = []
        envs += [read_env(p, "conda") for p in listed if Path(p).parent.name == "envs" and Path(p).is_dir()]
    while todo:
        folder = todo.pop()
        items = list_folder(folder)
        if any(item.name.lower() == "pyvenv.cfg" for item in items):
            envs.append(read_env(folder))
            continue
        todo += [i.path for i in items if i.name.lower() not in SKIP_FOLDERS and real_folder(i)]
    return sorted(envs, key=lambda env: env.size, reverse=True)
