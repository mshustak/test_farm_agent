import subprocess

import pytest

from tf_agent import reference_cli as cli


def rename_args(*extra):
    return ["rename", "--survey", "Survey@giga-tlv", "--epos-user", "farmer",
            "--file-type", "trace", "--old-name", "candidate name", "--new-name",
            "reference name", *extra]


def test_rename_plan_is_dry_run_and_quotes_names(capsys, monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("must remain dry-run"))
    assert cli.main(rename_args()) == 0
    output = capsys.readouterr().out
    assert "PNS_HOST (child process only): giga-tlv" in output
    assert "-old_name 'candidate name'" in output
    assert "-new_name 'reference name'" in output
    assert "Dry run only; no changes made." in output
    assert "RENAME candidate name TO reference name IN Survey@giga-tlv" in output


def test_apply_requires_exact_confirmation(capsys, monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("must not execute"))
    args = rename_args("--apply", "--confirm", "wrong phrase")
    assert cli.main(args) == 2
    assert "exact confirmation phrase" in capsys.readouterr().err


def test_promote_sets_pns_and_runs_maturity_after_confirmed_rename(monkeypatch, capsys):
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs["env"]["PNS_HOST"]))
        output = "candidate was renamed to reference" if len(calls) == 1 else "maturity set"
        code = 1 if len(calls) == 1 else 0
        return subprocess.CompletedProcess(command, code, output, "")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    args = ["promote", "--survey", "Survey@giga-tlv", "--epos-user", "farmer",
            "--file-type", "tomo", "--line-id", "1", "--old-name", "candidate",
            "--new-name", "reference", "--maturity", "Gold", "--apply", "--confirm",
            "PROMOTE candidate TO reference AND SET MATURITY Gold IN Survey@giga-tlv"]
    assert cli.main(args) == 0
    assert [call[0][0] for call in calls] == ["RenameUtil", "SetFileMaturity"]
    assert [call[1] for call in calls] == ["giga-tlv", "giga-tlv"]
    assert "-lid" in calls[0][0] and "-lid" in calls[1][0]
    assert "Reference operation completed." in capsys.readouterr().out


def test_promote_stops_if_rename_not_confirmed(monkeypatch, capsys):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, "rename failed", "")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    args = ["promote", "--survey", "Survey@giga-tlv", "--epos-user", "farmer",
            "--file-type", "tomo", "--old-name", "candidate", "--new-name", "reference",
            "--apply", "--confirm",
            "PROMOTE candidate TO reference AND SET MATURITY Gold IN Survey@giga-tlv"]
    assert cli.main(args) == 1
    assert len(calls) == 1
    assert calls[0][0] == "RenameUtil"
    assert "stopping before maturity change" in capsys.readouterr().err


def test_survey_requires_pns_host_suffix():
    args = ["rename", "--survey", "Survey", "--epos-user", "farmer", "--file-type", "trace",
            "--old-name", "candidate", "--new-name", "reference"]
    with pytest.raises(SystemExit) as exc:
        cli.parse_args(args)
    assert exc.value.code == 2
