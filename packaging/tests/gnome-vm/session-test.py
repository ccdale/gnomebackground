#!/usr/bin/python3
import json
import os
import subprocess
import time
import traceback
import xml.etree.ElementTree as ET
from functools import partial
from pathlib import Path

RESULT = Path("/dev/ttyS1")
SCHEMA = "org.gnome.desktop.background"
KEYS = ("picture-uri", "picture-uri-dark")


def wait_for(description, predicate, timeout=90):
    from gi.repository import GLib

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        if predicate():
            return
        time.sleep(0.25)
    raise TimeoutError(f"Timed out waiting for {description}")


def has_owner(bus, app_id):
    from gi.repository import Gio, GLib

    value = bus.call_sync(
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        "NameHasOwner",
        GLib.Variant("(s)", (app_id,)),
        None,
        Gio.DBusCallFlags.NONE,
        -1,
        None,
    )
    return value.unpack()[0]


def main():
    import gi

    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, Gio

    if "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        raise RuntimeError("Not running in a GNOME desktop session")
    subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "gnome-shell"], check=True)
    wait_for(
        "graphical session target",
        lambda: (
            subprocess.run(
                [
                    "systemctl",
                    "--user",
                    "is-active",
                    "--quiet",
                    "graphical-session.target",
                ],
                check=False,
            ).returncode
            == 0
        ),
    )
    settings = Gio.Settings.new(SCHEMA)
    previous = {key: settings.get_string(key) for key in KEYS}
    home = Path.home()
    pictures = home / "Pictures/gnomebackground"
    pictures.mkdir(parents=True)
    config = home / ".config/gnomebackground"
    config.write_text(
        f"[slideshow]\ndirectory = {pictures}\nhold_seconds = 3\ntransition_seconds = 0\n"
    )
    image = pictures / "first.png"
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 320, 180)
    pixbuf.fill(0x55AAFFFF)
    pixbuf.savev(str(image), "png", [], [])
    output = home / ".local/share/gnome-wallpaper-slideshows/gnomebackground.xml"
    subprocess.run(
        ["systemctl", "--user", "enable", "--now", "gnomebackground.service"],
        check=True,
    )
    wait_for(
        "slideshow selected in GNOME",
        lambda: (
            output.exists()
            and all(
                "gnomebackground-active-" in settings.get_string(key) for key in KEYS
            )
        ),
    )
    first_uri = settings.get_string(KEYS[0])
    if settings.get_string(KEYS[1]) != first_uri:
        raise AssertionError("Light and dark backgrounds do not use the same slideshow")
    second = pictures / "second.png"
    pixbuf.savev(str(second), "png", [], [])
    wait_for(
        "updated slideshow",
        lambda: (
            settings.get_string(KEYS[0]) != first_uri
            and settings.get_string(KEYS[1]) == settings.get_string(KEYS[0])
            and output.exists()
            and [
                node.findtext("file")
                for node in ET.parse(output).getroot().findall("static")
            ]
            == [str(image), str(second)]
        ),
    )
    for application in ("GnomebackgroundPicker", "GnomebackgroundAspect"):
        app_id = f"io.github.ccdale.{application}"
        subprocess.run(
            ["gio", "launch", f"/usr/share/applications/{app_id}.desktop"], check=True
        )
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        wait_for(f"{application} application", partial(has_owner, bus, app_id))
    image.unlink()
    second.unlink()
    wait_for(
        "original backgrounds restored",
        lambda: all(settings.get_string(k) == v for k, v in previous.items()),
    )
    subprocess.run(
        ["systemctl", "--user", "is-active", "--quiet", "gnomebackground.service"],
        check=True,
    )


try:
    main()
except Exception:  # noqa: BLE001 - report the complete failure to the VM host
    result = {"status": "failed", "error": traceback.format_exc()}
else:
    result = {"status": "passed"}
RESULT.write_text(json.dumps(result) + "\n")
