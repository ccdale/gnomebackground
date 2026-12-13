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


def test_release_snapshot_uses_only_committed_sources_and_is_reproducible(
    tmp_path: Path, repositories: dict[str, Path]
) -> None:
    revisions = {}
    for name, root in repositories.items():
        subprocess.run(["git", "-C", str(root), "add", "."], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "-qm",
                "Initial",
            ],
            check=True,
        )
        revisions[name] = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        (root / "src" / f"{name}.py").write_text("uncommitted change\n")
        (root / "src" / "new.py").write_text("untracked\n")

    first, second = tmp_path / "one.tar.gz", tmp_path / "two.tar.gz"
    snapshot.create_release_snapshot(first, repositories, revisions)
    snapshot.create_release_snapshot(second, repositories, revisions)
    assert first.read_bytes() == second.read_bytes()
    with tarfile.open(first) as archive:
        contents = archive.extractfile(
            "gnomebackground-suite-0.1.0/watcher/src/watcher.py"
        )
        assert contents is not None and contents.read() == b"value = 1\n"
        assert (
            "gnomebackground-suite-0.1.0/watcher/src/new.py" not in archive.getnames()
        )
        metadata = archive.extractfile("gnomebackground-suite-0.1.0/REVISIONS")
        assert metadata is not None and revisions["watcher"].encode() in metadata.read()


def test_release_snapshot_requires_full_commit_ids(
    tmp_path: Path, repositories: dict[str, Path]
) -> None:
    with pytest.raises(ValueError, match="full lowercase commit ID"):
        snapshot.create_release_snapshot(
            tmp_path / "source.tar.gz",
            repositories,
            dict.fromkeys(repositories, "main"),
        )


def test_snapshot_cli_requires_all_release_revisions(tmp_path: Path) -> None:
    output = tmp_path / "source.tar.gz"
    result = subprocess.run(
        ["python3", str(SCRIPT), str(output), "--watcher-revision", ""],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "all three --*-revision arguments are required" in result.stderr
    assert not output.exists()
