"""Short lessons. Each finding points to one of these by its key."""

LESSONS = {
    "path": ("What PATH is, and why the wrong Python starts", """\
When you type `python`, Windows does not search your whole computer. It goes
through a list of folders called PATH, from top to bottom, and runs the first
python.exe it finds. Every other Python is ignored.

So the order matters. Installers add folders to PATH, and uninstallers sometimes
forget to remove them, which leaves entries that lead nowhere.

There are two saved lists: one for the system and one for your user. Windows puts
the system list first. A terminal reads them when it opens, so open a new one
after changing PATH.

Try it:  where.exe python"""),
    "pip": ("Why pip can install into the wrong Python", """\
pip is not one program for the whole computer. Each Python has its own copy, and
it installs packages for that Python only.

`pip` and `python` are looked up on PATH separately, so they can come from two
different installs. Then `pip install requests` succeeds, and `import requests`
still fails with ModuleNotFoundError.

`python -m pip` means "run the pip that belongs to this python", so the two can
never disagree.

Try it:  python -m pip --version"""),
    "launcher": ("What the `py` command does", """\
`py` is a small Windows program that starts Python for you. It keeps its own list
of installed versions and does not follow the PATH order, which is why `py` and
`python` can start different versions.

Its strength is that you can say which one you want: `py -3.12` always starts 3.12.
That also works with pip: `py -3.12 -m pip install requests`.

Try it:  py -0p   (lists every version; * marks the default)"""),
    "venv": ("What a virtual environment is", """\
A virtual environment is a folder with its own packages. Project A can use one
version of a library and project B another, without a conflict.

It is not a full copy of Python. The file pyvenv.cfg inside it points back to the
Python that made it. If you uninstall that Python, the environment breaks.

Environments are meant to be thrown away. Keep a list of your packages, not the
folder itself, and never put the folder in git.

Try it:  python -m venv .venv
         .venv\\Scripts\\activate
         python -m pip freeze > requirements.txt"""),
    "versions": ("Which Python version to use", """\
A new Python 3 version comes out every October and gets security fixes for five
years. After that it still runs, but problems found in it are not fixed.

Having several versions is normal, since an old project may need an old one. For
new work, the second newest is a safe choice, because most packages support it.

Use 64-bit unless you have a special reason. Many packages no longer publish
32-bit versions, so pip tries to build them from source and usually fails.

Try it:  python -c "import sys; print(sys.version)\""""),
    "store": ("Why `python` can open the Microsoft Store", """\
Windows comes with an empty python.exe in a folder called WindowsApps. It is not
Python, only a shortcut that offers to install it from the Store.

If that folder comes before your real Python on PATH, or you have no Python there,
the shortcut wins. If you installed Python from the Store, or use the Python
install manager, the same kind of shortcut starts a real Python.

You can turn them off: Settings > Apps > Advanced app settings > App execution aliases."""),
}
