"""EPOSTESTS task-id validation."""

import re

PREFIX = "EPOSTESTS"
TASK_RE = re.compile(rf"^\s*{PREFIX}-(\d+)\s*$", re.IGNORECASE)


class InvalidTaskId(ValueError):
    pass


def validate_task_id(value: str) -> str:
    """Return the normalized ``EPOSTESTS-<n>`` id or raise InvalidTaskId."""
    m = TASK_RE.match(value or "")
    if not m:
        raise InvalidTaskId(
            f"{value!r} is not a valid task id; only {PREFIX}-<number> is supported")
    return f"{PREFIX}-{int(m.group(1))}"


def task_number(task_id: str) -> int:
    return int(validate_task_id(task_id).split("-", 1)[1])
