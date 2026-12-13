from pathlib import Path

import pytest

from gnomebackground.wallpaper import COPY_PREFIX, KEYS, Wallpaper


class Settings:
    def __init__(self) -> None:
        self.values = {
            KEYS[0]: "file:///original-light",
            KEYS[1]: "file:///original-dark",
        }
        self.fail_key: str | None = None

    def get(self, key: str) -> str:
        return self.values[key]

    def set(self, key: str, value: str) -> None:
        if key == self.fail_key:
            raise RuntimeError("gsettings failed")
        self.values[key] = value


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Wallpaper, Settings, Path, Path]:
    output = tmp_path / "slides" / "gnomebackground.xml"
    state = tmp_path / "state" / "state.json"
    settings = Settings()
    return Wallpaper(output, state, settings), settings, output, state


def test_update_reloads_with_unique_uri_and_restores_originals(setup) -> None:
    wallpaper, settings, output, state = setup
    images = [Path("/a.jpg"), Path("/b.png")]
    wallpaper.update(images, 60, 0)
    first = settings.get(KEYS[0])
    assert first == settings.get(KEYS[1])
    assert first != output.as_uri()
    assert len(list(output.parent.glob(f"{COPY_PREFIX}*.xml"))) == 1

    wallpaper.update(images, 60, 0)
    assert settings.get(KEYS[0]) == first
    wallpaper.update(images[:1], 60, 0)
    assert settings.get(KEYS[0]) != first
    assert len(list(output.parent.glob(f"{COPY_PREFIX}*.xml"))) == 1

    wallpaper.update([], 60, 0)
    assert settings.values == {
        KEYS[0]: "file:///original-light",
        KEYS[1]: "file:///original-dark",
    }
    assert not output.exists()
    assert not state.exists()
    assert not list(output.parent.glob(f"{COPY_PREFIX}*.xml"))


def test_manual_background_is_not_overwritten_or_restored(setup) -> None:
    wallpaper, settings, _, _ = setup
    wallpaper.update([Path("/a.jpg")], 60, 0)
    settings.set(KEYS[0], "file:///manual")
    wallpaper.update([Path("/b.jpg")], 60, 0)
    assert settings.get(KEYS[0]) == "file:///manual"
    wallpaper.update([], 60, 0)
    assert settings.get(KEYS[0]) == "file:///manual"
    assert settings.get(KEYS[1]) == "file:///original-dark"


def test_recovers_interrupted_setting_update(setup) -> None:
    wallpaper, settings, _, _ = setup
    settings.fail_key = KEYS[1]
    with pytest.raises(RuntimeError):
        wallpaper.update([Path("/a.jpg")], 60, 0)
    settings.fail_key = None
    wallpaper.update([Path("/a.jpg")], 60, 0)
    assert settings.get(KEYS[0]) == settings.get(KEYS[1])
    wallpaper.update([], 60, 0)
    assert settings.values == {
        KEYS[0]: "file:///original-light",
        KEYS[1]: "file:///original-dark",
    }


def test_recreates_deleted_active_copy(setup) -> None:
    wallpaper, settings, output, _ = setup
    wallpaper.update([Path("/a.jpg")], 60, 0)
    old_uri = settings.get(KEYS[0])
    next(output.parent.glob(f"{COPY_PREFIX}*.xml")).unlink()
    wallpaper.update([Path("/a.jpg")], 60, 0)
    assert settings.get(KEYS[0]) != old_uri
    assert len(list(output.parent.glob(f"{COPY_PREFIX}*.xml"))) == 1


def test_force_reload_when_image_contents_change(setup) -> None:
    wallpaper, settings, _, _ = setup
    wallpaper.update([Path("/a.jpg")], 60, 0)
    old_uri = settings.get(KEYS[0])
    wallpaper.update([Path("/a.jpg")], 60, 0, force=True)
    assert settings.get(KEYS[0]) != old_uri
