import configparser
import math
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path


@dataclass(frozen=True)
class Schedule:
    start: time
    directory: Path


@dataclass(frozen=True)
class Config:
    directory: Path
    hold_seconds: float
    transition_seconds: float
    schedules: tuple[Schedule, ...] = ()


def parse_directory(value: str) -> Path:
    directory = Path(value).expanduser()
    if not directory.is_absolute():
        raise ValueError("directory must be an absolute path or start with ~/")
    return directory.resolve()


def parse_start(value: str) -> time:
    match = re.fullmatch(r"([0-9]{1,2}):?([0-9]{2})", value)
    if match is None:
        raise ValueError(f"Invalid schedule start: {value!r}")
    try:
        return time(int(match[1]), int(match[2]))
    except ValueError as error:
        raise ValueError(f"Invalid schedule start: {value!r}") from error


def load_config(path: Path) -> Config:
    parser = configparser.ConfigParser(interpolation=None)
    with path.open(encoding="utf-8") as file:
        parser.read_file(file)
    section = parser["slideshow"]
    directory = parse_directory(section["directory"])
    hold = section.getfloat("hold_seconds")
    transition = section.getfloat("transition_seconds")
    if not math.isfinite(hold) or hold <= 0:
        raise ValueError("hold_seconds must be a finite positive number")
    if not math.isfinite(transition) or transition < 0:
        raise ValueError("transition_seconds must be a finite non-negative number")
    schedules = []
    for name in parser.sections():
        if name == "schedule" or name.startswith("schedule "):
            if not name.removeprefix("schedule").strip():
                raise ValueError("Schedule sections must have a name")
            schedule = parser[name]
            schedules.append(
                Schedule(
                    parse_start(schedule["start"]),
                    parse_directory(schedule["directory"]),
                )
            )
    return Config(directory, hold, transition, tuple(schedules))
