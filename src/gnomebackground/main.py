import logging
from pathlib import Path

from gnomebackground.config import load_config
from gnomebackground.wallpaper import GSettings, Wallpaper
from gnomebackground.watcher import run


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    home = Path.home()
    config = load_config(home / ".config/gnomebackground")
    output = home / ".local/share/gnome-wallpaper-slideshows/gnomebackground.xml"
    state = home / ".local/state/gnomebackground/state.json"
    directories = (
        config.directory,
        *(schedule.directory for schedule in config.schedules),
    )
    for directory in directories:
        if directory in output.parents or directory in state.parents:
            raise ValueError(
                "The watched directory must not contain slideshow or state files"
            )
    wallpaper = Wallpaper(
        output,
        state,
        GSettings(),
    )
    run(config, wallpaper)
