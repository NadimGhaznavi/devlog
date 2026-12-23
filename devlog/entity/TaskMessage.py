"""Completion text shared by Git operations and descriptive task closure."""

from devlog.constants.DTracking import DTracking


def valid_task_message(message):
    if not isinstance(message, str) or not message.strip():
        return False
    try:
        return len(message.encode("utf-8")) <= DTracking.MAX_TASK_MESSAGE
    except UnicodeEncodeError:
        return False
