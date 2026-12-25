"""A short quiz. Some questions are about the computer it runs on."""
import random
from dataclasses import dataclass

QUESTIONS_PER_QUIZ = 5


@dataclass
class Question:
    topic: str  # a key of lessons.LESSONS
    text: str
    answer: str
    others: list
    why: str


GENERAL = [
    Question("path", "Three folders on PATH have a python.exe. Which one runs when you type `python`?",
             "The one in the first folder", ["The newest version", "The one you installed last"],
             "Windows reads PATH from top to bottom and stops at the first match."),
    Question("pip", "`pip install requests` worked, but `import requests` fails. What should you try first?",
             "python -m pip install requests", ["Reinstall Windows", "Restart the computer"],
             "`pip` probably belongs to another Python. `python -m pip` always matches your `python`."),
    Question("venv", "You uninstall the Python that made a virtual environment. What happens to the environment?",
             "It breaks", ["Nothing, it has its own full Python", "It moves to another Python by itself"],
             "The environment only points back to the Python that made it."),
    Question("venv", "You share a project on GitHub. How do others get the same packages?",
             "You add a requirements.txt", ["You upload the .venv folder", "They guess from the errors"],
             "An environment only works on the computer that made it. A list of packages works anywhere."),
    Question("versions", "How long does a Python 3 version get security fixes?",
             "About 5 years", ["1 year", "Forever"],
             "After that it still runs, but new security problems in it are not fixed."),
    Question("launcher", "Which command always starts Python 3.12, whatever the PATH order is?",
             "py -3.12", ["python", "python 3.12"],
             "`py` has its own list of versions, so PATH does not matter to it."),
]


def personal_questions(setup):
    """Questions whose answer depends on this computer. They need at least two versions to choose from."""
    versions = list(dict.fromkeys(python.version_text for python in setup.installs))
    typed = setup.path_pythons[0][1] if setup.path_pythons else None
    for topic, text, python, why in (
        ("path", "With no environment active, which version does `python` start on THIS computer?", typed,
         "It is the first one on your PATH."),
        ("launcher", "With no environment active, which version does `py` start on THIS computer?", setup.py_default,
         "It is the default of the `py` launcher, which does not follow PATH."),
        ("pip", "With no environment active, where does `pip install` put packages on THIS computer?", setup.pip_python,
         "It is the Python that the first `pip` on your PATH belongs to."),
    ):
        others = [version for version in versions if python and version != python.version_text]
        if others:
            yield Question(topic, text, python.version_text, others, why)


def pick_questions(setup):
    personal = list(personal_questions(setup))
    return personal + random.sample(GENERAL, QUESTIONS_PER_QUIZ - len(personal))


def ask(question):
    """Show one question and return whether the answer was right."""
    options = [question.answer, *question.others]
    random.shuffle(options)
    for number, option in enumerate(options, 1):
        print(f"   {number}) {option}")
    while True:
        reply = input("   Your answer: ").strip()
        if reply in map(str, range(1, len(options) + 1)):
            return options[int(reply) - 1] == question.answer
        print(f"   Type a number from 1 to {len(options)}.")
