"""The `abdou` command."""
import argparse
import sys
import textwrap
from datetime import date
from pathlib import Path

from drabdou.checks import check, count, health
from drabdou.lessons import LESSONS
from drabdou.quiz import ask, pick_questions
from drabdou.scanner import find_envs, is_store_shortcut, norm, scan_setup

BANNER = r"""
    .---.
   ( o.o )    Dr. Abdou
    )-+-(     Checkups for messy Python setups
   /|   |\
"""


def colour(code, text):
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def heading(text):
    print("\n" + colour("1", text))


def megabytes(size):
    return f"{size / 1024**2:,.0f} MB"


def welcome():
    print(colour("36", BANNER))
    print("  abdou checkup   find what is wrong and how to fix it")
    print("  abdou scan      list every Python and virtual environment you have")
    print("  abdou explain   learn why these problems happen")
    print("  abdou quiz      test yourself, with questions about your own computer")
    print("\nNew here? Start with: abdou checkup")


def print_scan(setup, envs):
    heading(f"Pythons installed: {len(setup.installs)}")
    for python in setup.installs:
        folders = (norm(python.base), norm(str(Path(python.exe).parent)))
        users = sum(1 for env in envs if env.home and norm(env.home) in folders)
        print(f"  {python.version_text:<9} {python.bits}-bit  {python.source}, {count(len(python.packages), 'package')}, "
              f"used by {count(users, 'environment')} below\n            {python.exe}")

    heading("What your commands start, when no virtual environment is active")
    if setup.path_pythons:
        file, python = setup.path_pythons[0]
        problem = "a Windows shortcut" if is_store_shortcut(file) else "does not run"
        print(f"  python -> {python.version_text if python else problem}  ({file})")
    else:
        print("  python -> not found")
    print(f"  pip    -> {'Python ' + setup.pip_python.version_text if setup.pip_python else 'unknown'}  ({setup.pip_file})"
          if setup.pip_file else "  pip    -> not found")
    print(f"  py     -> {setup.py_default.version_text if setup.py_default else 'not found'}")

    heading(f"Virtual environments: {len(envs)}, using {megabytes(sum(env.size for env in envs))}")
    for env in envs:
        state = colour("31", "  BROKEN") if env.broken else ""
        print(f"  {megabytes(env.size):>9}  {env.kind} {env.version}, {count(env.packages, 'package')}, "
              f"changed {date.fromtimestamp(env.changed)}{state}\n             {env.path}")


def print_findings(findings):
    for number, finding in enumerate(findings, 1):
        mark = colour("31", "PROBLEM") if finding.serious else colour("33", "NOTE")
        print(f"\n{number}. {mark}  {colour('1', finding.title)}")
        print(textwrap.indent(finding.detail, "   "))
        print(f"   {colour('32', 'Fix:')} {finding.fix}")
        print(f"   Learn why: abdou explain {finding.topic}")


def print_checkup(findings):
    score, verdict = health(findings)
    problems = sum(finding.serious for finding in findings)
    code = "32" if score >= 70 else "33" if score >= 40 else "31"
    filled = score // 5
    print(colour("36", BANNER))
    print(f"  Health  {colour(code, '[' + '#' * filled + '-' * (20 - filled) + ']')}  {colour('1', f'{score}/100')}")
    print(f"  {verdict} {count(problems, 'problem')}, {count(len(findings) - problems, 'note')}.")
    print_findings(findings)


def print_lesson(topic):
    title, text = LESSONS[topic]
    heading(title)
    print("\n" + text)
    mine = [finding for finding in check(scan_setup()) if finding.topic == topic]
    heading("On your computer" if mine else "On your computer: nothing to report about this")
    print_findings(mine)


def run_quiz():
    print("Dr. Abdou is looking at your computer to prepare your questions...", file=sys.stderr)
    questions = pick_questions(scan_setup())
    right = 0
    for number, question in enumerate(questions, 1):
        print(f"\n{number}. {colour('1', question.text)}")
        if ask(question):
            right += 1
            print(f"   {colour('32', 'Right!')} {question.why}")
        else:
            print(f"   {colour('31', 'Not quite.')} The answer is: {question.answer}\n   {question.why}")
            print(f"   Learn why: abdou explain {question.topic}")
    heading(f"You got {right} out of {len(questions)}.")
    if right == len(questions):
        print("You could be the doctor now.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="abdou", description="Dr. Abdou finds what is wrong with your Python setup and teaches you why. "
                                  "He only looks, and never changes anything.")
    commands = parser.add_subparsers(dest="command")
    for name, text in (("checkup", "find what is wrong and how to fix it"),
                       ("scan", "list every Python and virtual environment you have")):
        command = commands.add_parser(name, help=text)
        command.add_argument("folder", nargs="?", type=Path,
                             help="where to look for virtual environments (default: your home folder)")
    explain = commands.add_parser("explain", help="learn a topic, with your own setup as the example")
    explain.add_argument("topic", nargs="?", choices=LESSONS, help="leave out to list the topics")
    commands.add_parser("quiz", help="test yourself, with questions about your own computer")
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        parser.exit(1, "Dr. Abdou only treats Windows for now.\n")
    sys.stdout.reconfigure(errors="replace")  # old consoles cannot print every character in a path

    if args.command is None:
        welcome()
    elif args.command == "quiz":
        try:
            run_quiz()
        except (EOFError, KeyboardInterrupt):
            print("\nQuiz stopped. Come back any time.")
    elif args.command == "explain":
        if args.topic:
            print_lesson(args.topic)
        else:
            for topic, (title, _) in LESSONS.items():
                print(f"  {topic:<10} {title}")
    else:
        if args.folder and not args.folder.is_dir():
            parser.error(f"{args.folder} is not a folder")
        print(f"Dr. Abdou is looking through {args.folder or 'your home folder'}. This can take a few minutes...",
              file=sys.stderr)
        setup, envs = scan_setup(), find_envs(args.folder and args.folder.resolve())
        if args.command == "scan":
            print_scan(setup, envs)
        else:
            print_checkup(check(setup, envs))
