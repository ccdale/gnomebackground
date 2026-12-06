import queue
from pathlib import Path

import pytest

from gnomebackground.watcher import scan, start_observer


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
