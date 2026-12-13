import argparse
import gzip
import io
import re
import subprocess
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRECTORIES = {"src", "tests", "scripts", "configs", "data"}
SOURCE_FILES = {"pyproject.toml", "README.md", "LICENSE"}


def is_source_file(path: Path) -> bool:
    return path.parts[0] in SOURCE_DIRECTORIES or path.as_posix() in SOURCE_FILES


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
        if is_source_file(path):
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


def create_release_snapshot(
    output: Path, repositories: dict[str, Path], revisions: dict[str, str]
) -> None:
    versions = set()
    archives = {}
    for name, repository in repositories.items():
        revision = revisions[name]
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
            raise ValueError(f"{name} revision must be a full lowercase commit ID")
        git = ["git", "-C", str(repository)]
        resolved = subprocess.check_output(
            [*git, "rev-parse", "--verify", f"{revision}^{{commit}}"], text=True
        ).strip()
        if resolved != revision:
            raise ValueError(f"{name} revision is not a commit ID")
        project = subprocess.check_output([*git, "show", f"{revision}:pyproject.toml"])
        versions.add(tomllib.loads(project.decode("utf-8"))["project"]["version"])
        paths = subprocess.check_output(
            [*git, "ls-tree", "-r", "-z", "--name-only", revision]
        ).split(b"\0")
        files = [
            p.decode("utf-8")
            for p in paths
            if p and is_source_file(Path(p.decode("utf-8")))
        ]
        archives[name] = (git, revision, files)
    if len(versions) != 1:
        raise ValueError("All three projects must have the same version")
    version = versions.pop()
    with (
        output.open("xb") as file,
        gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as archive,
    ):
        for name, (git, revision, files) in archives.items():
            data = subprocess.check_output(
                [
                    *git,
                    "archive",
                    "--format=tar",
                    f"--prefix=gnomebackground-suite-{version}/{name}/",
                    revision,
                    "--",
                    *files,
                ]
            )
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as source:
                for member in source:
                    archive.addfile(
                        member,
                        source.extractfile(member) if member.isfile() else None,
                    )
        contents = "".join(
            f"{name} {revisions[name]}\n" for name in repositories
        ).encode()
        info = tarfile.TarInfo(f"gnomebackground-suite-{version}/REVISIONS")
        info.size = len(contents)
        info.mode = 0o644
        archive.addfile(info, io.BytesIO(contents))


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
    for name in ("watcher", "picker", "aspect"):
        parser.add_argument(f"--{name}-revision")
    args = parser.parse_args()
    repositories = {
        "watcher": ROOT,
        "picker": args.picker.resolve(),
        "aspect": args.aspect.resolve(),
    }
    revisions = {name: getattr(args, f"{name}_revision") for name in repositories}
    if any(revision is not None for revision in revisions.values()):
        if any(revision is None for revision in revisions.values()):
            parser.error("all three --*-revision arguments are required")
        create_release_snapshot(
            args.output,
            repositories,
            {
                name: revision
                for name, revision in revisions.items()
                if revision is not None
            },
        )
    else:
        create_snapshot(args.output, repositories)


if __name__ == "__main__":
    main()
