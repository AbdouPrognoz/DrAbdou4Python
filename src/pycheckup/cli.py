"""The `pycheckup` command."""
import argparse
import sys
import textwrap
from datetime import date
from pathlib import Path

from pycheckup.checks import check
from pycheckup.lessons import LESSONS
from pycheckup.scanner import find_envs, is_store_shortcut, norm, scan_setup


def colour(code, text):
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def heading(text):
    print("\n" + colour("1", text))


def megabytes(size):
    return f"{size / 1024**2:,.0f} MB"


def print_scan(setup, envs):
    heading(f"Pythons installed: {len(setup.installs)}")
    for python in setup.installs:
        users = sum(1 for env in envs if env.home and norm(env.home) in (norm(python.base), norm(str(Path(python.exe).parent))))
        print(f"  {python.version_text:<9} {python.bits}-bit  {python.source}, {len(python.packages)} packages, "
              f"used by {users} environment(s) below\n            {python.exe}")

    heading("What your commands start")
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
        print(f"  {megabytes(env.size):>9}  {env.kind} {env.version}, {env.packages} packages, "
              f"changed {date.fromtimestamp(env.changed)}{state}\n             {env.path}")


def print_findings(findings):
    for number, finding in enumerate(findings, 1):
        mark = colour("31", "PROBLEM") if finding.serious else colour("33", "NOTE")
        print(f"\n{number}. {mark}  {colour('1', finding.title)}")
        print(textwrap.indent(finding.detail, "   "))
        print(f"   {colour('32', 'Fix:')} {finding.fix}")
        print(f"   Learn why: pycheckup explain {finding.topic}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pycheckup", description="Find out what is wrong with your Python setup, and learn why. Changes nothing.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("scan", "list your Pythons and virtual environments"),
                       ("doctor", "find problems and how to fix them")):
        command = commands.add_parser(name, help=text)
        command.add_argument("folder", nargs="?", type=Path,
                             help="where to look for virtual environments (default: your home folder)")
    explain = commands.add_parser("explain", help="learn a topic, with your own setup as the example")
    explain.add_argument("topic", nargs="?", choices=LESSONS, help="leave out to list the topics")
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        parser.exit(1, "PyCheckup only supports Windows for now.\n")
    sys.stdout.reconfigure(errors="replace")  # old consoles cannot print every character in a path

    if args.command == "explain":
        if not args.topic:
            for topic, (title, _) in LESSONS.items():
                print(f"  {topic:<10} {title}")
            return
        title, text = LESSONS[args.topic]
        heading(title)
        print("\n" + text)
        mine = [finding for finding in check(scan_setup()) if finding.topic == args.topic]
        heading("On your computer" if mine else "On your computer: nothing to report about this")
        print_findings(mine)
        return

    if args.folder and not args.folder.is_dir():
        parser.error(f"{args.folder} is not a folder")
    print(f"Looking through {args.folder or 'your home folder'}. This can take a few minutes...", file=sys.stderr)
    setup, envs = scan_setup(), find_envs(args.folder and args.folder.resolve())
    if args.command == "scan":
        print_scan(setup, envs)
        return
    findings = check(setup, envs)
    problems = sum(finding.serious for finding in findings)
    heading(f"{problems} problem(s), {len(findings) - problems} note(s)")
    print_findings(findings)
