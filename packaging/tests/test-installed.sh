#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 EXTRACTED-SUITE-SOURCE" >&2
    exit 2
fi

source_dir=$(realpath "$1")
unset PYTHONPATH
cd "${TMPDIR:-/tmp}"

/usr/bin/python3 -c '
from pathlib import Path
import gnomebackground, gnomebackground_picker, gnomebackground_aspect
for module in (gnomebackground, gnomebackground_picker, gnomebackground_aspect):
    path = Path(module.__file__).resolve()
    if not path.is_relative_to("/usr/lib"):
        raise SystemExit(f"Not using installed package: {path}")
    print(path)
'

for executable in gnomebackground gnomebackground-picker gnomebackground-aspect; do
    test -x "/usr/bin/$executable"
done
grep -Fxq 'ExecStart=/usr/bin/gnomebackground' /usr/lib/systemd/user/gnomebackground.service
desktop-file-validate \
    /usr/share/applications/io.github.ccdale.GnomebackgroundPicker.desktop \
    /usr/share/applications/io.github.ccdale.GnomebackgroundAspect.desktop

for executable in gnomebackground-picker gnomebackground-aspect; do
    GDK_BACKEND=x11 GSK_RENDERER=cairo xvfb-run -a dbus-run-session -- \
        "/usr/bin/$executable" --help > /dev/null
done

for test in watcher/tests/test_integration.py picker/tests/test_app.py aspect/tests/test_app.py; do
    GDK_BACKEND=x11 GSK_RENDERER=cairo xvfb-run -a dbus-run-session -- \
        /usr/bin/python3 -m pytest -q -p no:cacheprovider "$source_dir/$test"
done
