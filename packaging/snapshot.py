import argparse
import subprocess
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRECTORIES = {"src", "tests", "scripts", "configs", "data"}
SOURCE_FILES = {"pyproject.toml", "README.md", "LICENSE"}


def source_files(repository: Path) -> list[Path]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        check=True,
        stdout=subprocess.PIPE,
    )
    paths = []
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        path = Path(raw.decode("utf-8"))
        if path.parts[0] in SOURCE_DIRECTORIES or path.as_posix() in SOURCE_FILES:
            if not (repository / path).exists():
                raise FileNotFoundError(repository / path)
            paths.append(path)
    return sorted(set(paths))


def create_snapshot(output: Path, repositories: dict[str, Path]) -> None:
    versions = {
        tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"]
        for repository in repositories.values()
    }
    if len(versions) != 1:
        raise ValueError("All three projects must have the same version")
    version = versions.pop()
    files = {
        name: source_files(repository) for name, repository in repositories.items()
    }
    with tarfile.open(output, "x:gz") as archive:
        for name, repository in repositories.items():
            for path in files[name]:
                archive.add(
                    repository / path,
                    arcname=str(Path(f"gnomebackground-suite-{version}") / name / path),
                    recursive=False,
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a source snapshot of the suite"
    )
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--picker", type=Path, default=ROOT.parent / "gnomebackground-picker"
    )
    parser.add_argument(
        "--aspect", type=Path, default=ROOT.parent / "gnome-background-aspect"
    )
    args = parser.parse_args()
    create_snapshot(
        args.output,
        {
            "watcher": ROOT,
            "picker": args.picker.resolve(),
            "aspect": args.aspect.resolve(),
        },
    )


if __name__ == "__main__":
    main()
