import ast
import hashlib
import json
import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Protocol

from gnomebackground.xml import generate_gnome_slideshow_xml

SCHEMA = "org.gnome.desktop.background"
KEYS = ("picture-uri", "picture-uri-dark")
COPY_PREFIX = "gnomebackground-active-"


def atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary = file.name
            file.write(data)
        os.replace(temporary, path)
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)


class Settings(Protocol):
    def get(self, key: str) -> str: ...

    def set(self, key: str, value: str) -> None: ...


class GSettings:
    def get(self, key: str) -> str:
        result = subprocess.run(
            ["gsettings", "get", SCHEMA, key],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        value = ast.literal_eval(result.stdout.strip())
        if not isinstance(value, str):
            raise ValueError(f"Unexpected gsettings value for {key}")
        return value

    def set(self, key: str, value: str) -> None:
        subprocess.run(["gsettings", "set", SCHEMA, key, value], check=True)


class Wallpaper:
    def __init__(self, output: Path, state_path: Path, settings: Settings):
        self.output = output
        self.state_path = state_path
        self.settings = settings

    def _save(self, state: dict) -> None:
        atomic_write(self.state_path, json.dumps(state, indent=2) + "\n")

    def _load(self) -> dict | None:
        if not self.state_path.exists():
            return None
        with self.state_path.open(encoding="utf-8") as file:
            state = json.load(file)
        if (
            not isinstance(state, dict)
            or not isinstance(state.get("previous"), dict)
            or not all(isinstance(state["previous"].get(k), str) for k in KEYS)
            or not isinstance(state.get("owned"), list)
            or not all(isinstance(uri, str) for uri in state["owned"])
            or not isinstance(state.get("pending"), dict)
            or any(
                k not in KEYS or not isinstance(v, str)
                for k, v in state["pending"].items()
            )
        ):
            raise ValueError(f"Invalid wallpaper state: {self.state_path}")
        return state

    def _finish_pending(self, state: dict) -> None:
        for key, target in list(state["pending"].items()):
            current = self.settings.get(key)
            if current in state["owned"] or current == state["previous"][key]:
                self.settings.set(key, target)
            del state["pending"][key]
            self._save(state)

    def _cleanup(self, state: dict) -> None:
        current = {self.settings.get(key) for key in KEYS}
        keep = current | set(state["pending"].values())
        retained = []
        for uri in state["owned"]:
            if uri in keep:
                retained.append(uri)
                continue
            # Only remove files with our exact generated name in our output directory.
            for path in self.output.parent.glob(f"{COPY_PREFIX}*.xml"):
                if path.as_uri() == uri:
                    path.unlink(missing_ok=True)
                    break
        state["owned"] = retained
        self._save(state)

    def update(
        self, images: list[Path], hold: float, transition: float, *, force: bool = False
    ) -> None:
        state = self._load()
        if state is not None:
            self._finish_pending(state)

        if not images:
            if state is not None:
                for key in KEYS:
                    if self.settings.get(key) in state["owned"]:
                        self.settings.set(key, state["previous"][key])
                self._cleanup(state)
                self.state_path.unlink()
            self.output.unlink(missing_ok=True)
            return

        xml = generate_gnome_slideshow_xml(images, hold, transition)
        digest = hashlib.sha256(xml.encode("utf-8")).hexdigest()
        unchanged = (
            self.output.exists() and self.output.read_text(encoding="utf-8") == xml
        )
        current = {key: self.settings.get(key) for key in KEYS}
        missing_active = state is not None and any(
            uri in state["owned"]
            and not any(
                path.as_uri() == uri
                for path in self.output.parent.glob(f"{COPY_PREFIX}*.xml")
            )
            for uri in current.values()
        )
        if (
            unchanged
            and state is not None
            and state.get("content") == digest
            and not missing_active
            and not force
        ):
            self._cleanup(state)
            return

        atomic_write(self.output, xml)
        if state is None:
            state = {"previous": current.copy(), "owned": [], "pending": {}}
            eligible = list(KEYS)
        else:
            eligible = [key for key in KEYS if current[key] in state["owned"]]

        if eligible:
            active = self.output.parent / f"{COPY_PREFIX}{uuid.uuid4().hex}.xml"
            atomic_write(active, xml)
            uri = active.as_uri()
            state["owned"].append(uri)
            state["pending"] = {key: uri for key in eligible}
            self._save(state)
            self._finish_pending(state)
        state["content"] = digest
        self._cleanup(state)
