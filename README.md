# gnomebackground

Keep a GNOME wallpaper slideshow in sync with a directory of pictures. The
watcher scans recursively and updates the slideshow when pictures are added,
removed or renamed. Pictures are shown in sorted path order.

## Requirements

- Linux with GNOME, GSettings and a systemd user manager
- Python 3.13 or newer
- [uv](https://docs.astral.sh/uv/) for checkout installation and development
- A local filesystem with inotify support

## Install

For checkout installation, from a GNOME graphical session, run:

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

### Arch Linux / Manjaro

The [Arch PKGBUILD](packaging/arch/PKGBUILD) builds separate watcher, picker,
and aspect packages plus a `gnomebackground-suite` metapackage. It currently
uses pinned commits from the three repositories, since there are no release
tags yet. These pinned snapshots still require Python 3.14. From this checkout,
with `base-devel` installed:

```sh
cd packaging/arch
makepkg -s
sudo pacman -U gnomebackground{,-picker,-aspect,-suite}-0.1.0-1-any.pkg.tar.zst
```

The package has not yet been published to the AUR. When updating the pinned
commits or package metadata, update the checksums and regenerate the AUR
metadata with `makepkg --printsrcinfo > .SRCINFO` in `packaging/arch`.

### Debian 13 and Fedora 44

The [Debian packaging](packaging/debian/) and
[Fedora spec](packaging/fedora/gnomebackground.spec) build separate watcher,
picker and aspect packages and a `gnomebackground-suite` metapackage. These
are local packaging prototypes, not published distribution packages. The
packages have not yet been published or signed.

Both builds need a combined source archive. Check out the picker and aspect
repositories alongside this checkout (or pass `--picker` and `--aspect` to
the snapshot script). All three project versions must match. The snapshot
contains tracked and non-ignored untracked source files from the **working
trees**, including uncommitted changes; it is not a pinned release archive.
The following examples use version 0.1.0; update the version in the paths and
packaging metadata together for later releases. Use fresh output directories:
the snapshot script refuses to overwrite an existing archive.

On Debian 13, with the three repositories checked out:

```sh
sudo apt install build-essential devscripts equivs
mkdir -p ../gnomebackground-deb-build
python3 packaging/snapshot.py ../gnomebackground-deb-build/gnomebackground-suite_0.1.0.orig.tar.gz
tar -xzf ../gnomebackground-deb-build/gnomebackground-suite_0.1.0.orig.tar.gz -C ../gnomebackground-deb-build
cp -a packaging/debian ../gnomebackground-deb-build/gnomebackground-suite-0.1.0/debian
cd ../gnomebackground-deb-build
sudo mk-build-deps -i -r -t 'apt-get -y --no-install-recommends' gnomebackground-suite-0.1.0/debian/control
cd gnomebackground-suite-0.1.0
dpkg-buildpackage -us -uc
sudo apt install ../gnomebackground{,-picker,-aspect,-suite}_0.1.0-1_all.deb
```

On Fedora 44:

```sh
sudo dnf install rpm-build dnf5-plugins
sudo dnf builddep packaging/fedora/gnomebackground.spec
mkdir -p ~/rpmbuild/SOURCES
python3 packaging/snapshot.py ~/rpmbuild/SOURCES/gnomebackground-suite-0.1.0.tar.gz
rpmbuild -ba packaging/fedora/gnomebackground.spec
sudo dnf install ~/rpmbuild/RPMS/noarch/gnomebackground{,-picker,-aspect,-suite}-0.1.0-1.*.noarch.rpm
```

Builds run the application tests under Xvfb and validate desktop entries.
After installing, `packaging/tests/test-installed.sh EXTRACTED-SUITE-SOURCE`
also tests the installed modules, user unit and desktop entries. Run it as an
ordinary user with pytest, Xvfb, xauth, D-Bus and desktop-file-utils installed.
These checks do not replace testing in a real GNOME session.

#### Publication preparation

For publication, generate the combined source archive from three **full Git
commit IDs**, rather than from working trees. The archive is deterministic
for the same inputs and toolchain and contains a `REVISIONS` file recording
its inputs. Push the chosen commits before publishing, and use matching project
versions:

```sh
python3 packaging/snapshot.py gnomebackground-suite-0.1.0.tar.gz \
  --watcher-revision "$(git rev-parse HEAD)" \
  --picker-revision "$(git -C ../gnomebackground-picker rev-parse HEAD)" \
  --aspect-revision "$(git -C ../gnome-background-aspect rev-parse HEAD)"
sha256sum gnomebackground-suite-0.1.0.tar.gz
```

For Debian, use this archive as
`gnomebackground-suite_0.1.0.orig.tar.gz` in the build instructions above.
For Fedora, use it as `~/rpmbuild/SOURCES/gnomebackground-suite-0.1.0.tar.gz`.
Keep the archive and its checksum with the release. A Fedora COPR project can
build the source RPM produced by `rpmbuild -ba` with `copr-cli build
OWNER/PROJECT PATH-TO-SOURCE-RPM`; configuring a COPR account and submitting
it are separate steps.

The [Debian repository configuration template](packaging/debian-repository/distributions.in)
is for a `reprepro` repository targeting Debian 13. Copy it to
`conf/distributions` in a new repository, replace the signing-key placeholder
with your own GPG key fingerprint, and configure hosting and client key
distribution before publishing. The unsigned local builds above are not an
authenticated package repository.

```sh
mkdir -p REPOSITORY/conf
cp packaging/debian-repository/distributions.in REPOSITORY/conf/distributions
# Edit REPOSITORY/conf/distributions to set the signing key fingerprint.
reprepro -b REPOSITORY includedeb trixie PATH-TO-PACKAGES/*.deb
reprepro -b REPOSITORY includedsc trixie PATH-TO-PACKAGES/*.dsc
reprepro -b REPOSITORY check trixie
```

The Arch `.SRCINFO` describes the existing pinned, published commits; update
the pins and checksums to the intended pushed release commits and regenerate
`.SRCINFO` before an AUR submission.

#### GNOME session testing

`packaging/tests/gnome-vm/run.py` boots a fresh QEMU/KVM overlay of a verified
Debian 13 or Fedora 44 cloud image, installs the four built packages and GNOME,
and runs tests in an automatic-login GNOME session. It checks the user service,
real GSettings changes and restoration, slideshow updates, and application
launches. It does not assess visual smoothness or image rendering.

The VM downloads distribution packages, needs network access and substantial
disk space, and uses an intentionally passwordless test account. It is
disposable; do not use it as a general-purpose machine. QEMU user networking
has no host-forwarded ports. The original image is never modified.

Install QEMU/KVM and `genisoimage`. Download an x86-64 cloud image from
[Debian](https://cloud.debian.org/images/cloud/trixie/latest/) (the `generic`,
not `genericcloud`, image, which lacks the needed graphics driver) or
[Fedora](https://fedoraproject.org/cloud/download), and verify its published
signed checksum separately. The runner's SHA-256 check detects a mismatched
input but does not authenticate the checksum. Each VM uses 4 GiB of RAM and
a 24 GiB virtual disk. From the checkout, run:

```sh
python3 packaging/tests/gnome-vm/run.py debian IMAGE.qcow2 PACKAGE_DIRECTORY NEW_WORK_DIRECTORY --sha256 IMAGE_SHA256
python3 packaging/tests/gnome-vm/run.py fedora IMAGE.qcow2 PACKAGE_DIRECTORY NEW_WORK_DIRECTORY --sha256 IMAGE_SHA256
```

Run each command with its own image, package directory and new work directory.
The directory retains the overlay, seed ISO, serial log and result for
inspection. Delete it when finished; the runner never changes existing VMs or
the host user service.

### Using distribution packages

The packages install a systemd user unit and desktop entries but do not
enable or start the service or change any user's configuration.

If you previously used the checkout installers, your user-local service and
desktop entries take precedence over the packaged files. Stop and disable the
old service, then move or remove the user-local
`~/.config/systemd/user/gnomebackground.service` and the two
`~/.local/share/applications/io.github.ccdale.Gnomebackground*.desktop` entries
before enabling the packaged service. Keep your existing configuration.

In a GNOME session, create the configuration if needed and enable the service:

```sh
mkdir -p ~/.config
cp -n /usr/share/gnomebackground/gnomebackground.conf ~/.config/gnomebackground
systemctl --user daemon-reload
systemctl --user enable --now gnomebackground.service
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
```

For a checkout installation, also remove the user-local unit:

```sh
rm ~/.config/systemd/user/gnomebackground.service
systemctl --user daemon-reload
```

For a distribution package installation, remove the installed packages with
the distribution's package manager instead.

The configuration and any remaining slideshow and state files are not removed
automatically.

## Development

```sh
uv sync --locked
uv run ruff format --check .
uv run pytest
```

Pushes run these checks with Python 3.13 and 3.14 in an Arch Linux container on
GitHub Actions. The checkout defaults to Python 3.14; use `uv run --python
3.13 pytest` to test with Python 3.13.

For branch coverage and an HTML report at `htmlcov/index.html`:

```sh
uv run pytest --cov --cov-report=term-missing --cov-report=html
```

Coverage measures the application package, including watcher subprocesses
started by the integration tests; installer scripts and tests are excluded.

## License

GPL-3.0-or-later; see [LICENSE](LICENSE).
