# gnomebackground

Keep a GNOME wallpaper slideshow in sync with a directory of pictures. The
watcher scans recursively and updates the slideshow when pictures are added,
removed or renamed. Pictures are shown in sorted path order.

## Requirements

- Linux with GNOME, GSettings and a systemd user manager
- Python 3.14 and [uv](https://docs.astral.sh/uv/)
- A local filesystem with inotify support

## Install

From a GNOME graphical session, run:

```sh
bash scripts/install.sh
```

The installer uses `uv sync --locked`, creates the configuration if absent,
installs a user service pointing to this checkout, and enables and starts it.
If you move the checkout, run the installer again. The service is associated
with `graphical-session.target`; verify that your desktop starts this target:

```sh
systemctl --user is-active graphical-session.target
systemctl --user status gnomebackground.service
```

## Configuration

Edit `~/.config/gnomebackground`:

```ini
[slideshow]
directory = ~/Pictures/gnomebackground
hold_seconds = 60
transition_seconds = 0
```

The directory must be absolute or start with `~/`. Times are in seconds:
the hold must be positive, and the transition must be non-negative. Changes
take effect after restarting the service. The watched directory must not
contain the slideshow output or state directories:

```sh
systemctl --user restart gnomebackground.service
```

Supported filename extensions are JPG, JPEG, PNG, GIF, BMP, TIFF and WebP;
actual image support depends on GNOME's installed image loaders. Subdirectories
are included, but directory symlinks are not traversed. A missing or empty
directory is treated as empty.

### Scheduled directories

Add a named section for each daily schedule:

```ini
[schedule morning]
start = 9:00
directory = ~/Pictures/morning

[schedule evening]
start = 1800
directory = ~/Pictures/evening
```

Start times use local 24-hour time, with three or four digits and an optional
colon (for example `900`, `0900`, `9:00` or `09:00`). Each schedule runs
until the next start, including across midnight. If starts are equal, the last
section in the file wins. One schedule runs continuously; with no schedules,
the `[slideshow]` directory is used. The slideshow settings and directory
rules above apply to every scheduled directory. All directories must be safe
to watch, including those not currently active.

At a switch, the watcher replaces the slideshow using pictures from the new
directory and watches it for changes. A missing or empty active directory
restores the previous background as usual; it does not fall back to another
schedule. Only the active directory is watched. The local clock is checked
at least on each periodic rescan, including after daylight-saving time changes.
GNOME controls the visual transition when the slideshow changes.

## Operation

The canonical slideshow is
`~/.local/share/gnome-wallpaper-slideshows/gnomebackground.xml`. GNOME can
cache a slideshow at its existing URI, so each changed slideshow is also written
to a uniquely named file in that directory and selected for both light and dark
backgrounds. Previous background URIs are saved in
`~/.local/state/gnomebackground/state.json`. When no pictures remain, the
original URI is restored for each setting still pointing to a managed file.
If you independently choose a different background, subsequent updates leave
that setting alone.

Inotify provides prompt updates; the watcher also reinstalls its watches and
rescans every minute to recover from missed events, including queue overflow.
Each batch of directory events is logged after it has been processed, with the
number of images found.
Watch limit, permission, config and GSettings failures are logged rather than
silently treated as an empty directory.

```sh
journalctl --user -u gnomebackground.service -f
```

Stopping the service leaves the current background and slideshow in place.
To restore the previous backgrounds, empty or temporarily move the active
watched directory while the service is running, then stop it. To remove the service:

```sh
systemctl --user disable --now gnomebackground.service
rm ~/.config/systemd/user/gnomebackground.service
systemctl --user daemon-reload
```

The configuration and any remaining slideshow and state files are not removed
automatically.

## Development

```sh
uv sync --locked
uv run pytest
```

## License

GPL-3.0-or-later; see [LICENSE](LICENSE).
