import importlib.util
import subprocess
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "snapshot.py"
spec = importlib.util.spec_from_file_location("suite_snapshot", SCRIPT)
assert spec is not None and spec.loader is not None
snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshot)


@pytest.fixture
def repositories(tmp_path: Path) -> dict[str, Path]:
    result = {}
    for name in ("watcher", "picker", "aspect"):
        root = tmp_path / name
        root.mkdir()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n')
        (root / ".gitignore").write_text("ignored.py\n")
        (root / "src").mkdir()
        (root / "src" / f"{name}.py").write_text("value = 1\n")
        (root / "src" / "ignored.py").write_text("ignored\n")
        result[name] = root
    return result


def test_snapshot_contains_working_sources_but_not_ignored_files(
    tmp_path: Path, repositories: dict[str, Path]
) -> None:
    output = tmp_path / "source.tar.gz"
    snapshot.create_snapshot(output, repositories)
    with tarfile.open(output) as archive:
        names = archive.getnames()
    assert len(names) == 6
    assert "gnomebackground-suite-0.1.0/aspect/src/aspect.py" in names
    assert not any(name.endswith("ignored.py") for name in names)
    with pytest.raises(FileExistsError):
        snapshot.create_snapshot(output, repositories)


def test_snapshot_rejects_mismatched_versions(
    tmp_path: Path, repositories: dict[str, Path]
) -> None:
    (repositories["picker"] / "pyproject.toml").write_text(
        '[project]\nversion = "0.2.0"\n'
    )
    with pytest.raises(ValueError, match="same version"):
        snapshot.create_snapshot(tmp_path / "source.tar.gz", repositories)
