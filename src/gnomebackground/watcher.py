import logging
import os
import queue
import stat
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from gnomebackground.config import Config
from gnomebackground.wallpaper import Wallpaper

LOG = logging.getLogger(__name__)
EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp"}
RESCAN_SECONDS = 60
DEBOUNCE_SECONDS = 0.5


def scan(directory: Path) -> list[Path]:
    def raise_error(error: OSError) -> None:
        raise error

    try:
        directory_stat = directory.stat()
    except FileNotFoundError:
        return []
    if not stat.S_ISDIR(directory_stat.st_mode):
        raise NotADirectoryError(directory)
    images = []
    for root, dirs, files in os.walk(directory, onerror=raise_error, followlinks=False):
        dirs.sort()
        for name in files:
            path = Path(root) / name
            if path.suffix.lower() in EXTENSIONS:
                try:
                    file_stat = path.stat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(file_stat.st_mode):
                    images.append(path)
    return sorted(images)


class Changes(FileSystemEventHandler):
    def __init__(self, directory: Path, changes: queue.Queue[bool]):
        self.directory = directory
        self.changes = changes

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.event_type not in {"created", "deleted", "moved", "modified", "closed"}:
            return
        paths = (event.src_path, getattr(event, "dest_path", ""))
        for name in paths:
            if not name:
                continue
            path = Path(os.fsdecode(name))
            if path == self.directory or self.directory in path.parents or path in self.directory.parents:
                self.changes.put(
                    event.event_type == "closed"
                    and not event.is_directory
                    and path.suffix.lower() in EXTENSIONS
                )
                return


def start_observer(directory: Path, changes: queue.Queue[bool]) -> Observer:
    observer = Observer()
    handler = Changes(directory, changes)
    ancestor = directory.parent
    while not ancestor.is_dir():
        if ancestor == ancestor.parent:
            raise FileNotFoundError(f"No existing parent for {directory}")
        ancestor = ancestor.parent
    observer.schedule(handler, str(ancestor), recursive=False)
    if directory.is_dir():
        observer.schedule(handler, str(directory), recursive=True)
    observer.start()
    return observer


def run(config: Config, wallpaper: Wallpaper) -> None:
    changes: queue.Queue[bool] = queue.Queue()
    observer = start_observer(config.directory, changes)
    deadline = time.monotonic() + RESCAN_SECONDS
    try:
        wallpaper.update(scan(config.directory), config.hold_seconds, config.transition_seconds)
        LOG.info("Watching %s recursively", config.directory)
        while True:
            force = False
            event_received = False
            try:
                force = changes.get(timeout=max(0, deadline - time.monotonic()))
                event_received = True
                settle_deadline = time.monotonic() + 2
                while time.monotonic() < settle_deadline:
                    try:
                        closed = changes.get(
                            timeout=min(DEBOUNCE_SECONDS, settle_deadline - time.monotonic())
                        )
                        force = force or closed
                    except queue.Empty:
                        break
            except queue.Empty:
                pass

            # Reinstall watches before scanning so deleted/recreated directories and
            # events lost to an inotify overflow are recovered by the next scan.
            observer.stop()
            observer.join()
            observer = start_observer(config.directory, changes)
            images = scan(config.directory)
            wallpaper.update(
                images,
                config.hold_seconds,
                config.transition_seconds,
                force=force,
            )
            if event_received:
                LOG.info("Directory change processed; %d image(s) found", len(images))
            deadline = time.monotonic() + RESCAN_SECONDS
    finally:
        observer.stop()
        observer.join()
