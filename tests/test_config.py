from pathlib import Path

import pytest

from gnomebackground.config import load_config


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
    [("relative", "60", "0"), ("/tmp", "0", "0"), ("/tmp", "nan", "0"),
     ("/tmp", "60", "-1"), ("/tmp", "60", "inf")],
)
def test_rejects_invalid_values(tmp_path: Path, directory: str, hold: str, transition: str) -> None:
    path = tmp_path / "config"
    path.write_text(
        f"[slideshow]\ndirectory = {directory}\n"
        f"hold_seconds = {hold}\ntransition_seconds = {transition}\n"
    )
    with pytest.raises(ValueError):
        load_config(path)
