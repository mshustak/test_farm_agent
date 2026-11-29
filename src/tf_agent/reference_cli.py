"""Guarded RenameUtil and SetFileMaturity workflow for EPOS references."""

import argparse
import os
import shlex
import subprocess
import sys
from urllib.parse import urlsplit

FILE_TYPES = ("trace", "tomo", "tt")
MATURITIES = ("Draft", "In Review", "Obsolete", "Approved", "Gold")
RENAME_SUCCESS_TEXT = "was renamed to"


def _survey(value: str) -> str:
    survey, marker, suffix = value.rpartition("@")
    if not marker or not survey or not suffix:
        raise argparse.ArgumentTypeError(
            "survey must include its PNS host suffix, for example SurveyName@giga-tlv")
    return value


def _pns_host(survey: str) -> str:
    suffix = survey.rpartition("@")[2]
    if suffix.startswith("postgresql://"):
        return urlsplit(suffix).hostname or suffix
    return suffix


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--survey", required=True, type=_survey,
                        help="Survey including PNS host suffix, e.g. SurveyName@giga-tlv.")
    parser.add_argument("--epos-user", required=True, help="EPOS user used for the operation.")
    parser.add_argument("--file-type", required=True, choices=FILE_TYPES,
                        help="EPOS file type (trace, tomo, or tt).")
    parser.add_argument("--line-id", help="Line ID when required by this file type.")
    parser.add_argument("--apply", action="store_true", help="Apply after explicit confirmation.")
    parser.add_argument("--confirm", help="Exact confirmation phrase printed by the dry-run plan.")


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="tf-reference",
        description="Plan or apply guarded EPOS file rename and maturity operations.")
    commands = parser.add_subparsers(dest="operation", required=True)

    rename = commands.add_parser("rename", help="Rename one EPOS data file.")
    _add_common(rename)
    rename.add_argument("--old-name", required=True)
    rename.add_argument("--new-name", required=True)

    maturity = commands.add_parser("maturity", help="Change one EPOS file's maturity.")
    _add_common(maturity)
    maturity.add_argument("--file-name", required=True)
    maturity.add_argument("--maturity", required=True, choices=MATURITIES)

    promote = commands.add_parser(
        "promote", help="Rename a validated run output to a reference and set its maturity.")
    _add_common(promote)
    promote.add_argument("--old-name", required=True)
    promote.add_argument("--new-name", required=True)
    promote.add_argument("--maturity", default="Gold", choices=MATURITIES)
    return parser.parse_args(argv)


def _rename_command(args) -> list[str]:
    command = ["RenameUtil", "-sn", args.survey, "-epos_user", args.epos_user]
    if args.line_id:
        command.extend(["-lid", args.line_id])
    command.extend(["-old_name", args.old_name, "-new_name", args.new_name,
                    "-file_type", args.file_type, "-report"])
    return command


def _maturity_command(args, file_name: str, maturity: str) -> list[str]:
    command = ["SetFileMaturity", "-sn", args.survey, "-epos_user", args.epos_user]
    if args.line_id:
        command.extend(["-lid", args.line_id])
    command.extend(["-file_name", file_name, "-maturity", maturity,
                    "-file_type", args.file_type, "-report"])
    return command


def build_plan(args) -> tuple[list[list[str]], str, str]:
    """Return commands, required confirmation phrase, and scoped PNS_HOST value."""
    if args.operation == "rename":
        if args.old_name == args.new_name:
            raise ValueError("old and new file names must differ")
        commands = [_rename_command(args)]
        confirmation = f"RENAME {args.old_name} TO {args.new_name} IN {args.survey}"
    elif args.operation == "maturity":
        commands = [_maturity_command(args, args.file_name, args.maturity)]
        confirmation = f"SET {args.file_name} MATURITY {args.maturity} IN {args.survey}"
    else:
        if args.old_name == args.new_name:
            raise ValueError("old and new file names must differ")
        commands = [_rename_command(args),
                    _maturity_command(args, args.new_name, args.maturity)]
        confirmation = (f"PROMOTE {args.old_name} TO {args.new_name} AND SET MATURITY "
                        f"{args.maturity} IN {args.survey}")
    return commands, confirmation, _pns_host(args.survey)


def _print_output(result: subprocess.CompletedProcess[str]) -> str:
    output = (result.stdout or "") + (result.stderr or "")
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tf-reference")
    args = parse_args(argv)
    try:
        commands, confirmation, pns_host = build_plan(args)
    except ValueError as exc:
        parser.error(str(exc))

    if args.confirm and not args.apply:
        parser.error("--confirm requires --apply")
    if args.apply and args.confirm != confirmation:
        print("ERROR: --apply requires the exact confirmation phrase shown by the dry run.",
              file=sys.stderr)
        print(f"Confirmation phrase: {confirmation}", file=sys.stderr)
        return 2

    print(f"Survey: {args.survey}")
    print(f"PNS_HOST (child process only): {pns_host}")
    print(f"EPOS user: {args.epos_user}")
    print(f"File type: {args.file_type}")
    if args.line_id:
        print(f"Line ID: {args.line_id}")
    print("Planned commands:")
    for command in commands:
        print(f"  {shlex.join(command)}")
    if not args.apply:
        print("Dry run only; no changes made.")
        print(f"Apply only after user approval with: --apply --confirm {shlex.quote(confirmation)}")
        return 0

    env = os.environ.copy()
    env["PNS_HOST"] = pns_host
    for index, command in enumerate(commands):
        print(f"Running: {shlex.join(command)}")
        try:
            result = subprocess.run(command, env=env, text=True, capture_output=True,
                                   check=False)
        except OSError as exc:
            print(f"ERROR: could not start {command[0]}: {exc}", file=sys.stderr)
            return 1
        output = _print_output(result)

        if command[0] == "RenameUtil":
            renamed = RENAME_SUCCESS_TEXT in output.lower() and args.new_name in output
            if not renamed:
                print("ERROR: rename success was not confirmed; stopping before maturity change.",
                      file=sys.stderr)
                return result.returncode or 1
        elif result.returncode != 0:
            print(f"ERROR: {command[0]} exited with code {result.returncode}.", file=sys.stderr)
            return result.returncode

        if index < len(commands) - 1:
            print("Rename confirmed; proceeding to set maturity.")

    print("Reference operation completed.")
    return 0
