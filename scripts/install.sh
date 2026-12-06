#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -eq 0 ]]; then
    echo "Run this installer as the desktop user, not root." >&2
    exit 1
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
uv=$(command -v uv)
cd "$root"
"$uv" sync --locked

mkdir -p "$HOME/.config/systemd/user"
if [[ ! -e "$HOME/.config/gnomebackground" ]]; then
    cp "$root/configs/gnomebackground" "$HOME/.config/gnomebackground"
fi

python3 - "$root" "$uv" "$HOME/.config/systemd/user/gnomebackground.service" <<'PY'
from pathlib import Path
import sys

root, uv, destination = sys.argv[1:]
def quote(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'

if any(char in root for char in "\r\n") or root != root.rstrip():
    raise SystemExit("Checkout path cannot contain a newline or end in whitespace")
template = (Path(root) / "configs/gnomebackground.service").read_text()
unit = template.replace("@WORKDIR@", root.replace("%", "%%")).replace("@UV@", quote(uv))
Path(destination).write_text(unit)
PY

systemctl --user daemon-reload
systemctl --user enable gnomebackground.service
systemctl --user restart gnomebackground.service
