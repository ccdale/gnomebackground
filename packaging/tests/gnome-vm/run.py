#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGES = (
    "gnomebackground",
    "gnomebackground-picker",
    "gnomebackground-aspect",
    "gnomebackground-suite",
)


def select_packages(directory: Path, distro: str) -> list[Path]:
    result = []
    for package in PACKAGES:
        pattern = (
            rf"{re.escape(package)}_[^/]+_all\.deb"
            if distro == "debian"
            else rf"{re.escape(package)}-[0-9][^/]*\.noarch\.rpm"
        )
        matches = [p for p in directory.iterdir() if re.fullmatch(pattern, p.name)]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {package} package in {directory}")
        result.append(matches[0])
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Test packages in an isolated GNOME VM"
    )
    parser.add_argument("distro", choices=("debian", "fedora"))
    parser.add_argument("image", type=Path, help="Verified cloud image in qcow2 format")
    parser.add_argument(
        "packages", type=Path, help="Directory containing four packages"
    )
    parser.add_argument("workdir", type=Path, help="New directory for the VM and logs")
    parser.add_argument("--sha256", required=True, help="Expected image SHA-256")
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args()
    image = args.image.resolve(strict=True)
    packages = select_packages(args.packages.resolve(strict=True), args.distro)
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        parser.error("--sha256 must be a lowercase SHA-256 digest")
    with image.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != args.sha256:
        parser.error("cloud image SHA-256 does not match")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    workdir = args.workdir.resolve()
    if "," in str(workdir):
        parser.error("workdir cannot contain a comma")
    workdir.mkdir(mode=0o700)
    seed = workdir / "seed"
    seed.mkdir()
    (seed / "meta-data").write_text("instance-id: gnomebackground-test\n")
    (seed / "user-data").write_text(
        "#cloud-config\n"
        "bootcmd:\n"
        "  - [ systemctl, mask, 'serial-getty@ttyS0.service' ]\n"
        "runcmd:\n"
        "  - [ bash, -c, 'mkdir -p /mnt/test-input && "
        "mount -o ro /dev/disk/by-label/cidata /mnt/test-input && "
        f"exec bash /mnt/test-input/provision.sh {args.distro}' ]\n"
    )
    shutil.copyfile(HERE / "provision.sh", seed / "provision.sh")
    shutil.copyfile(HERE / "session-test.py", seed / "session-test.py")
    for package in packages:
        shutil.copyfile(package, seed / package.name)
    subprocess.run(
        [
            "genisoimage",
            "-quiet",
            "-output",
            str(workdir / "seed.iso"),
            "-volid",
            "cidata",
            "-joliet",
            "-rock",
            str(seed),
        ],
        check=True,
    )
    disk = workdir / "overlay.qcow2"
    subprocess.run(
        [
            "qemu-img",
            "create",
            "-f",
            "qcow2",
            "-F",
            "qcow2",
            "-b",
            str(image),
            str(disk),
        ],
        check=True,
    )
    subprocess.run(["qemu-img", "resize", str(disk), "24G"], check=True)
    command = [
        "qemu-system-x86_64",
        "-enable-kvm",
        "-m",
        "4096",
        "-smp",
        "4",
        "-drive",
        f"file={disk},format=qcow2,if=virtio",
        "-cdrom",
        str(workdir / "seed.iso"),
        "-vga",
        "virtio",
        "-display",
        "none",
        "-monitor",
        "none",
        "-serial",
        "stdio",
        "-serial",
        f"file:{workdir / 'result.jsonl'}",
        "-netdev",
        "user,id=net0",
        "-device",
        "virtio-net-pci,netdev=net0",
    ]
    result_file = workdir / "result.jsonl"
    print(f"Starting VM; serial log: {workdir / 'serial.log'}", flush=True)
    with (workdir / "serial.log").open("wb") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + args.timeout
            while True:
                contents = result_file.read_text() if result_file.exists() else ""
                if "\n" in contents:
                    break
                if process.poll() is not None:
                    raise RuntimeError(f"VM exited with status {process.returncode}")
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"VM timed out; inspect {workdir / 'serial.log'}"
                    )
                time.sleep(2)
            result = json.loads(contents.splitlines()[0])
            print(json.dumps(result, indent=2))
            if result.get("status") != "passed":
                raise RuntimeError(f"GNOME test failed; inspect {workdir}")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
