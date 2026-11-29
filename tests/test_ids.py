import pytest

from tf_agent.cli import parse_args
from tf_agent.ids import InvalidTaskId, validate_task_id


@pytest.mark.parametrize("raw, expected", [
    ("EPOSTESTS-123", "EPOSTESTS-123"),
    ("epostests-7", "EPOSTESTS-7"),
    ("  EPOSTESTS-0042 ", "EPOSTESTS-42"),
])
def test_valid_ids(raw, expected):
    assert validate_task_id(raw) == expected


@pytest.mark.parametrize("raw", ["SKUATESTS-123", "EPOSTESTS-", "EPOSTESTS-12a", "123", "",
                                 "EPOSTESTS-1 SKUATESTS-2"])
def test_invalid_ids(raw):
    with pytest.raises(InvalidTaskId):
        validate_task_id(raw)


def test_cli_rejects_skuatests():
    with pytest.raises(SystemExit) as exc:
        parse_args(["status", "SKUATESTS-1"])
    assert exc.value.code == 2


def test_cli_normalizes_task():
    assert parse_args(["status", "epostests-5"]).task == "EPOSTESTS-5"
