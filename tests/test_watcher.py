import queue
from datetime import datetime, time
from pathlib import Path

import pytest

from gnomebackground.config import Config, Schedule
from gnomebackground.wallpaper import Wallpaper
from gnomebackground.watcher import (
    active_schedule,
    scan,
    seconds_until_next_schedule,
    start_observer,
)


def test_scan_recursive_and_missing_directory(tmp_path: Path) -> None:
    assert scan(tmp_path / "missing") == []
    subdir = tmp_path / "nested"
    subdir.mkdir()
    (subdir / "b.PNG").touch()
    (tmp_path / "a.jpg").touch()
    (tmp_path / "ignored.txt").touch()
    (tmp_path / "symlink").symlink_to(subdir, target_is_directory=True)
    assert scan(tmp_path) == [tmp_path / "a.jpg", subdir / "b.PNG"]


def test_scan_does_not_treat_a_file_as_an_empty_directory(tmp_path: Path) -> None:
    path = tmp_path / "file"
    path.touch()
    with pytest.raises(NotADirectoryError):
        scan(path)


def test_inotify_detects_nested_picture_and_root_recreation(tmp_path: Path) -> None:
    root = tmp_path / "pictures"
    nested = root / "nested"
    nested.mkdir(parents=True)
    changes: queue.Queue[bool] = queue.Queue()
    observer = start_observer(root, changes)
    try:
        (nested / "new.jpg").touch()
        changes.get(timeout=5)
        assert scan(root) == [nested / "new.jpg"]
    finally:
        observer.stop()
        observer.join()

    (nested / "new.jpg").unlink()
    nested.rmdir()
    root.rmdir()
    changes = queue.Queue()
    observer = start_observer(root, changes)
    try:
        root.mkdir()
        changes.get(timeout=5)
    finally:
        observer.stop()
        observer.join()


def test_schedule_selection_wraps_and_last_duplicate_wins() -> None:
    morning = Schedule(time(9), Path("/morning"))
    evening = Schedule(time(18), Path("/evening"))
    replacement = Schedule(time(9), Path("/replacement"))
    schedules = (morning, evening, replacement)
    assert active_schedule((), datetime(2026, 1, 1, 12)) is None
    assert active_schedule((morning,), datetime(2026, 1, 1, 3)) == morning
    assert active_schedule(schedules, datetime(2026, 1, 1, 8, 59)) == evening
    assert active_schedule(schedules, datetime(2026, 1, 1, 9)) == replacement
    assert active_schedule(schedules, datetime(2026, 1, 1, 18)) == evening
    assert (
        seconds_until_next_schedule(schedules, datetime(2026, 1, 1, 8, 59, 59, 500000))
        == 0.5
    )
    assert seconds_until_next_schedule(schedules, datetime(2026, 1, 1, 18)) == 15 * 3600


def test_run_switches_watches_and_updates_wallpaper_on_clock_changes(
    tmp_path: Path, monkeypatch
) -> None:
    import gnomebackground.watcher as watcher

    morning = tmp_path / "morning"
    evening = tmp_path / "evening"
    (morning / "nested").mkdir(parents=True)
    evening.mkdir()
    morning_image = morning / "nested" / "morning.jpg"
    evening_image = evening / "evening.jpg"
    morning_image.touch()
    evening_image.touch()
    config = Config(
        tmp_path / "default",
        60,
        0,
        (
            Schedule(time(6), morning),
            Schedule(time(10), evening),
            Schedule(time(11), evening),
        ),
    )

    class Settings:
        values = {"picture-uri": "old-light", "picture-uri-dark": "old-dark"}

        def get(self, key):
            return self.values[key]

        def set(self, key, value):
            self.values[key] = value

    settings = Settings()
    wallpaper = Wallpaper(tmp_path / "output.xml", tmp_path / "state.json", settings)
    current_time = datetime(2026, 1, 1, 9, 59, 59)
    calls = 0
    updates = []
    observers = []

    class FakeDateTime:
        @classmethod
        def now(cls):
            return current_time

    class FakeQueue:
        def get(self, timeout):
            nonlocal calls, current_time
            calls += 1
            if calls == 1:
                assert 0 < timeout <= 1
                current_time = datetime(2026, 1, 1, 10)
            elif calls == 2:
                (evening / "second.png").touch()
                return True
            elif calls == 4:
                current_time = datetime(2026, 1, 1, 11)
            elif calls == 5:
                settings.set("picture-uri", "manual")
                current_time = datetime(2026, 1, 1, 8)
            elif calls == 6:
                evening_image.unlink()
                (evening / "second.png").unlink()
                current_time = datetime(2026, 1, 1, 12)
            raise queue.Empty

    class FakeObserver:
        def __init__(self, directory):
            self.directory = directory
            self.stopped = False

        def stop(self):
            self.stopped = True

        def join(self):
            pass

    def fake_start(directory, changes):
        observer = FakeObserver(directory)
        observers.append(observer)
        return observer

    class Done(Exception):
        pass

    class RecordingWallpaper:
        def update(self, images, hold, transition, *, force=False):
            wallpaper.update(images, hold, transition, force=force)
            updates.append((images, settings.values.copy(), force))
            if len(updates) == 6:
                raise Done

    monkeypatch.setattr(watcher, "datetime", FakeDateTime)
    monkeypatch.setattr(watcher.queue, "Queue", FakeQueue)
    monkeypatch.setattr(watcher, "start_observer", fake_start)
    with pytest.raises(Done):
        watcher.run(config, RecordingWallpaper())

    assert [update[0] for update in updates] == [
        [morning_image],
        [evening_image],
        [evening_image, evening / "second.png"],
        [evening_image, evening / "second.png"],
        [morning_image],
        [],
    ]
    assert all(update[2] for update in updates[1:])
    assert updates[0][1]["picture-uri"] != updates[1][1]["picture-uri"]
    assert updates[2][1]["picture-uri"] != updates[3][1]["picture-uri"]
    assert updates[4][1]["picture-uri"] == "manual"
    assert updates[5][1] == {"picture-uri": "manual", "picture-uri-dark": "old-dark"}
    assert not wallpaper.output.exists()
    assert [observer.directory for observer in observers] == [
        morning,
        evening,
        evening,
        evening,
        morning,
        evening,
    ]
    assert all(observer.stopped for observer in observers)
