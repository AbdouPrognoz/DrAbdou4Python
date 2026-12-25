# DrAbdou4Python

A small tool that checks your Python setup on Windows and tells you what is wrong with it.

Most of us, especially students, don't have a clean Python setup. We install a few versions, make
a lot of virtual environments, and after a while we don't know which `python` or `pip` we are
using. I wanted something that shows the mess and also explains it, so you learn from it.

It only looks. It doesn't install, change or delete anything.

## How to use it

You need Windows, Git and Python (3.9 or newer, but so far I only tested it on 3.14).

```powershell
git clone https://github.com/AbdouPrognoz/DrAbdou4Python.git
cd DrAbdou4Python
python -m venv .venv
.venv\Scripts\activate
python -m pip install .
```

If PowerShell doesn't let you run `activate`, skip that line and write `.venv\Scripts\python` and
`.venv\Scripts\pycheckup` instead of `python` and `pycheckup`.

Then you have three commands.

### 1. Find the problems

```powershell
pycheckup doctor
```

![Result of pycheckup doctor: three problems and three notes, each with a fix](docs/doctor.png)

### 2. See everything you have

```powershell
pycheckup scan
```

![Result of pycheckup scan: three Pythons and three virtual environments, one of them broken](docs/scan.png)

### 3. Understand a problem

```powershell
pycheckup explain launcher
```

![Result of pycheckup explain launcher: a short lesson, then the same problem on my computer](docs/explain.png)

Run `pycheckup explain` alone to see all the topics.

`doctor` and `scan` look through your whole home folder, so they can take a few minutes. You can
give them one folder instead, like `pycheckup doctor C:\code`.

The Pythons in the screenshots are the ones on my computer. The `demo` folder is just an example I
made, with one environment broken on purpose.

## What I learned

About Python:

- Windows runs the first `python.exe` it finds in PATH. The others are ignored.
- Uninstalling Python doesn't always clean PATH. I still had two folders there that don't exist anymore.
- Every Python has its own `pip`. This is why you can install a package and still get
  `ModuleNotFoundError`. Using `python -m pip` fixes it.
- `python` and `py` are not the same thing. On my computer one starts 3.12 and the other 3.14.
- A virtual environment still needs the Python that created it. Remove that Python and it breaks.
- Some `python.exe` files on Windows are only shortcuts to the Microsoft Store.

About making the tool:

- It's safer to make a tool that only reads first, and think about deleting later.
- The first idea was to use Typer and Rich, but a tool that checks broken setups should work
  without installing other packages.
- Folders on Windows can link back to themselves, so a search can run forever if you follow the links.
- The tests passed, but running it on a real computer still showed a bug. The Python from MSYS2 uses
  `/` in its paths, and the tool gave it the wrong name.

## The code

- `scanner.py` finds the Pythons and the environments
- `checks.py` decides what is a problem
- `lessons.py` has the explanations
- `cli.py` is the command line

To run the tests:

```powershell
python -m pip install pytest
python -m pytest
```

## Not done yet

- Try the search on a full home folder. I only tested it on small folders.
- A `clean` command that removes old environments safely
- Support for pyenv-win
- Mac and Linux
