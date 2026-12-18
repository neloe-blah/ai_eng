from pathlib import Path

from gateway.audit import append, verify


def write_log(tmp_path: Path, entry_count: int = 3) -> Path:
    log_path = tmp_path / "audit.jsonl"
    for index in range(entry_count):
        append(log_path, {"tool": "account_summary", "decision": "allow", "index": index})
    return log_path


def test_clean_log_verifies(tmp_path):
    result = verify(write_log(tmp_path))
    assert result.ok
    assert result.entries_checked == 3


def test_edited_line_detected(tmp_path):
    log_path = write_log(tmp_path)
    lines = log_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace('"decision":"allow"', '"decision":"deny"')
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = verify(log_path)
    assert not result.ok
    assert result.first_bad_line == 2


def test_deleted_line_detected(tmp_path):
    log_path = write_log(tmp_path)
    lines = log_path.read_text(encoding="utf-8").splitlines()
    del lines[1]
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = verify(log_path)
    assert not result.ok
    assert result.first_bad_line == 2
