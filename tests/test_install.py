import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(os.geteuid() == 0, reason="installer must run as a normal user")
def test_installer_creates_valid_unit_with_space_in_checkout_path(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[1]
    root = tmp_path / "checkout with spaces"
    shutil.copytree(source / "scripts", root / "scripts")
    shutil.copytree(source / "configs", root / "configs")
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("uv", "systemctl"):
        command = bin_dir / name
        command.write_text("#!/bin/sh\nexit 0\n")
        command.chmod(0o755)
    env = os.environ | {"HOME": str(home), "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    subprocess.run(["bash", str(root / "scripts/install.sh")], env=env, check=True)
    config = home / ".config/gnomebackground"
    assert config.read_text() == (root / "configs/gnomebackground").read_text()
    unit = home / ".config/systemd/user/gnomebackground.service"
    assert f"WorkingDirectory={root}" in unit.read_text()
    subprocess.run(["systemd-analyze", "--user", "verify", str(unit)], check=True)

    config.write_text("custom configuration")
    subprocess.run(["bash", str(root / "scripts/install.sh")], env=env, check=True)
    assert config.read_text() == "custom configuration"
