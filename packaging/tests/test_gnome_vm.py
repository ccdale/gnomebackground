import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent / "gnome-vm/run.py"
spec = importlib.util.spec_from_file_location("gnome_vm", SCRIPT)
assert spec is not None and spec.loader is not None
gnome_vm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gnome_vm)


@pytest.mark.parametrize(
    ("distro", "suffix"),
    [("debian", "_0.1.0-1_all.deb"), ("fedora", "-0.1.0-1.fc44.noarch.rpm")],
)
def test_selects_exactly_one_of_each_package(tmp_path, distro, suffix):
    for package in gnome_vm.PACKAGES:
        (tmp_path / f"{package}{suffix}").touch()
    result = gnome_vm.select_packages(tmp_path, distro)
    assert [path.name for path in result] == [
        f"{package}{suffix}" for package in gnome_vm.PACKAGES
    ]
    (tmp_path / f"gnomebackground-picker{suffix}").unlink()
    with pytest.raises(ValueError, match="gnomebackground-picker"):
        gnome_vm.select_packages(tmp_path, distro)
