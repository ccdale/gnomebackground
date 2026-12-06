import configparser
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    directory: Path
    hold_seconds: float
    transition_seconds: float


def load_config(path: Path) -> Config:
    parser = configparser.ConfigParser(interpolation=None)
    with path.open(encoding="utf-8") as file:
        parser.read_file(file)
    section = parser["slideshow"]
    directory = Path(section["directory"]).expanduser()
    if not directory.is_absolute():
        raise ValueError("directory must be an absolute path or start with ~/")
    hold = section.getfloat("hold_seconds")
    transition = section.getfloat("transition_seconds")
    if not math.isfinite(hold) or hold <= 0:
        raise ValueError("hold_seconds must be a finite positive number")
    if not math.isfinite(transition) or transition < 0:
        raise ValueError("transition_seconds must be a finite non-negative number")
    return Config(directory.resolve(), hold, transition)
