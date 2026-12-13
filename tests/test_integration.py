import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


def wait_for(predicate, process: subprocess.Popen, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"Watcher exited with status {process.returncode}")
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("Timed out waiting for the watcher")


@pytest.mark.parametrize("scheduled", [False, True])
def test_real_watcher_updates_and_restores_backgrounds(
    tmp_path: Path, scheduled: bool
) -> None:
    home = tmp_path / "home"
    pictures = home / "pictures"
    nested = pictures / "nested"
    nested.mkdir(parents=True)
    image = nested / "first.jpg"
    image.touch()
    config = home / ".config/gnomebackground"
    config.parent.mkdir()
    default = home / "unused" if scheduled else pictures
    content = f"[slideshow]\ndirectory = {default}\nhold_seconds = 10\ntransition_seconds = 0\n"
    if scheduled:
        content += f"[schedule only]\nstart = 2359\ndirectory = {pictures}\n"
    config.write_text(content)
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps({"picture-uri": "old-light", "picture-uri-dark": "old-dark"})
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "gsettings"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "p = Path(os.environ['FAKE_SETTINGS'])\n"
        "data = json.loads(p.read_text())\n"
        "if sys.argv[1] == 'get':\n"
        "    print(repr(data[sys.argv[3]]))\n"
        "else:\n"
        "    data[sys.argv[3]] = sys.argv[4]\n"
        "    tmp = p.with_suffix('.tmp')\n"
        "    tmp.write_text(json.dumps(data))\n"
        "    tmp.replace(p)\n"
    )
    fake.chmod(0o755)
    env = os.environ | {
        "HOME": str(home),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FAKE_SETTINGS": str(settings),
    }
    output = home / ".local/share/gnome-wallpaper-slideshows/gnomebackground.xml"
    log_path = tmp_path / "watcher.log"
    log = log_path.open("w")
    process = subprocess.Popen(
        [sys.executable, "-c", "from gnomebackground.main import main; main()"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=log,
        text=True,
    )
    try:

        def values():
            return json.loads(settings.read_text())

        def initial_applied():
            current = values()
            return (
                output.exists()
                and current["picture-uri"].startswith("file:")
                and (current["picture-uri"] == current["picture-uri-dark"])
            )

        wait_for(initial_applied, process)
        first_uri = values()["picture-uri"]
        second = nested / "second.png"
        second.touch()
        wait_for(lambda: values()["picture-uri"] != first_uri, process)
        root = ET.parse(output).getroot()
        assert [node.findtext("file") for node in root.findall("static")] == [
            str(image),
            str(second),
        ]
        wait_for(
            lambda: (
                "Directory change processed; 2 image(s) found" in log_path.read_text()
            ),
            process,
        )
        image.unlink()
        second.unlink()
        wait_for(
            lambda: (
                values() == {"picture-uri": "old-light", "picture-uri-dark": "old-dark"}
                and not output.exists()
            ),
            process,
        )
        wait_for(
            lambda: (
                "Directory change processed; 0 image(s) found" in log_path.read_text()
            ),
            process,
        )
    finally:
        process.terminate()
        process.wait(timeout=5)
        log.close()
