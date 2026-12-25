# DrAbdou4Python

Dr. Abdou checks your Python setup on Windows, tells you what is wrong with it, and teaches you why.

![The welcome screen of the abdou command](docs/welcome.png)

Most of us, especially students, don't have a clean Python setup. We install a few versions, make
a lot of virtual environments, and after a while we don't know which `python` or `pip` we are
using. I wanted something that shows the mess and also explains it, so you learn from it.

He only looks. He doesn't install, change or delete anything.

## How to use it

You need Windows, Git and Python (3.9 or newer, but so far I only tested it on 3.14).

```powershell
git clone https://github.com/AbdouPrognoz/DrAbdou4Python.git
cd DrAbdou4Python
python -m venv .venv
.venv\Scripts\activate
python -m pip install .
abdou
```

If PowerShell doesn't let you run `activate`, skip that line and write `.venv\Scripts\python` and
`.venv\Scripts\abdou` instead of `python` and `abdou`.

### Get a checkup

```powershell
abdou checkup
```

You get a health score out of 100, then every problem with its fix. A problem costs 15 points and
a note costs 3.

![Result of abdou checkup: a health score, then problems and notes, each with a fix](docs/checkup.png)

### See everything you have

```powershell
abdou scan
```

![Result of abdou scan: three Pythons and three virtual environments, one of them broken](docs/scan.png)

### Understand a problem

```powershell
abdou explain launcher
```

![Result of abdou explain launcher: a short lesson, then the same problem on my computer](docs/explain.png)

Run `abdou explain` alone to see all the topics.

### Test yourself

```powershell
abdou quiz
```

Five questions. If you have more than one Python, some of them are about your own computer, so you
can't just search for the answer.

![A quiz with four right answers out of five](docs/quiz.png)

`checkup` and `scan` look through your whole home folder, so they can take a few minutes. You can
give them one folder instead, like `abdou checkup C:\code`.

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
- `checks.py` decides what is a problem and gives the score
- `lessons.py` has the explanations
- `quiz.py` makes the questions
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
