from datetime import time
from pathlib import Path

import pytest

from gnomebackground.config import Schedule, load_config


def test_loads_configuration(tmp_path: Path) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {tmp_path}/pictures\n"
        "hold_seconds = 12.5\ntransition_seconds = 0\n"
    )
    config = load_config(path)
    assert config.directory == tmp_path / "pictures"
    assert config.hold_seconds == 12.5
    assert config.transition_seconds == 0


@pytest.mark.parametrize(
    ("directory", "hold", "transition"),
    [
        ("relative", "60", "0"),
        ("/tmp", "0", "0"),
        ("/tmp", "nan", "0"),
        ("/tmp", "60", "-1"),
        ("/tmp", "60", "inf"),
    ],
)
def test_rejects_invalid_values(
    tmp_path: Path, directory: str, hold: str, transition: str
) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {directory}\n"
        f"hold_seconds = {hold}\ntransition_seconds = {transition}\n"
    )
    with pytest.raises(ValueError):
        load_config(path)


@pytest.mark.parametrize("start", ["900", "0900", "9:00", "09:00"])
def test_loads_schedule_start_formats(tmp_path: Path, start: str) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {tmp_path}/default\n"
        f"hold_seconds = 60\ntransition_seconds = 0\n"
        f"[schedule morning]\nstart = {start}\ndirectory = {tmp_path}/morning\n"
    )
    assert load_config(path).schedules == (Schedule(time(9), tmp_path / "morning"),)


def test_loads_duplicate_start_times_in_file_order(tmp_path: Path) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {tmp_path}/default\nhold_seconds = 60\n"
        f"transition_seconds = 0\n"
        f"[schedule first]\nstart = 0000\ndirectory = {tmp_path}/first\n"
        f"[schedule last]\nstart = 0:00\ndirectory = {tmp_path}/last\n"
    )
    assert load_config(path).schedules == (
        Schedule(time(0), tmp_path / "first"),
        Schedule(time(0), tmp_path / "last"),
    )


@pytest.mark.parametrize(
    "start", ["", "90", "00900", "9:0", "090:0", "24:00", "12:60", "-100"]
)
def test_rejects_invalid_schedule_starts(tmp_path: Path, start: str) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {tmp_path}\nhold_seconds = 60\ntransition_seconds = 0\n"
        f"[schedule morning]\nstart = {start}\ndirectory = {tmp_path}\n"
    )
    with pytest.raises(ValueError, match="Invalid schedule start"):
        load_config(path)


def test_rejects_invalid_schedule_directory_and_unnamed_section(tmp_path: Path) -> None:
    path = tmp_path / "config"
    base = f"[slideshow]\ndirectory = {tmp_path}\nhold_seconds = 60\ntransition_seconds = 0\n"
    path.write_text(base + "[schedule morning]\nstart = 900\ndirectory = relative\n")
    with pytest.raises(ValueError, match="directory"):
        load_config(path)
    path.write_text(base + f"[schedule]\nstart = 900\ndirectory = {tmp_path}\n")
    with pytest.raises(ValueError, match="name"):
        load_config(path)


@pytest.mark.parametrize("directory", [".local/share", ".local/state"])
def test_main_rejects_unsafe_inactive_schedule_directory(
    tmp_path: Path, monkeypatch, directory: str
) -> None:
    from gnomebackground.main import main

    config = tmp_path / ".config/gnomebackground"
    config.parent.mkdir()
    config.write_text(
        f"[slideshow]\ndirectory = {tmp_path}/pictures\nhold_seconds = 60\n"
        f"transition_seconds = 0\n[schedule unsafe]\nstart = 900\n"
        f"directory = {tmp_path / directory}\n"
    )
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match="must not contain"):
        main()
