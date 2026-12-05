#!/usr/bin/python3
"""Prepare and exercise an explicitly new Ubuntu RBE baseline inside its image."""

import hashlib
import json
import os
from pathlib import Path
import pwd
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path("/usr/local/share/hepta-rbe-baseline-v2")
LOCK = ROOT / "inputs.json"
LOGS = []
DEADLINE = time.monotonic() + 120


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def command(argv, *, cwd=None):
    remaining = DEADLINE - time.monotonic()
    require(remaining > 0, "new-baseline helper deadline exhausted")
    result = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=remaining)
    LOGS.append(
        {
            "argv": argv,
            "exit_code": result.returncode,
            "stdout": result.stdout.decode("utf-8", "replace"),
            "stderr": result.stderr.decode("utf-8", "replace"),
        }
    )
    require(result.returncode == 0, "command failed: " + repr(argv))
    return result.stdout


def identity():
    require(
        Path(__file__).resolve() == ROOT / "prepare_baseline.py", "image path mismatch"
    )
    lock = json.loads(LOCK.read_text())
    require(
        lock["schema"] == "hepta.rbe-new-baseline.inputs.v1", "input schema mismatch"
    )
    require(
        lock["original_baseline_equivalence"] is False, "new baseline must be explicit"
    )
    arch = command(["/usr/bin/dpkg", "--print-architecture"]).decode().strip()
    require(arch in ("amd64", "arm64"), "unexpected architecture")
    user = pwd.getpwnam("ubuntu")
    require(user.pw_uid == user.pw_gid == 1000, "ubuntu UID/GID changed")
    release = dict(
        line.split("=", 1)
        for line in Path("/etc/os-release").read_text().splitlines()
        if "=" in line
    )
    require(
        release["ID"] == "ubuntu" and release["VERSION_ID"].strip('"') == "24.04",
        "Ubuntu release mismatch",
    )
    return lock, arch


def packages():
    fmt = "-f=${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n"
    result = {}
    for line in command(["/usr/bin/dpkg-query", "-W", fmt]).decode().splitlines():
        name, version, arch, state = line.split("\t")
        if state.strip() == "ii":
            key = name.split(":", 1)[0] + ":" + arch
            require(key not in result, "duplicate package identity")
            result[key] = version
    require(result, "empty package inventory")
    return result


def write_receipt(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def install():
    require(os.geteuid() == os.getegid() == 0, "image root stage required")
    lock, arch = identity()
    expected = lock["architectures"][arch]["dotslash"]
    archive = Path("/tmp/hepta-dotslash.tar.gz")
    require(
        sha(archive.read_bytes()) == expected["archive_sha256"],
        "dotslash archive changed",
    )
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        require(len(members) == 1, "unexpected dotslash archive members")
        member = members[0]
        require(
            member.name == "dotslash" and member.isfile() and not member.sparse,
            "dotslash must be one regular archive member",
        )
        require(
            member.mode == 0o755 and member.size <= 8 * 1024 * 1024,
            "dotslash metadata mismatch",
        )
        binary = bundle.extractfile(member).read()
    require(
        len(binary) == expected["executable_bytes"]
        and sha(binary) == expected["executable_sha256"],
        "dotslash executable changed",
    )
    require(
        binary[:6] == b"\x7fELF\x02\x01"
        and struct.unpack("<H", binary[18:20])[0] == {"amd64": 62, "arm64": 183}[arch],
        "dotslash native ELF mismatch",
    )
    path = Path("/usr/local/bin/dotslash")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755)
    with os.fdopen(fd, "wb") as stream:
        os.fchmod(stream.fileno(), 0o755)
        stream.write(binary)
        stream.flush()
        os.fsync(stream.fileno())
    require(
        stat.S_IMODE(path.stat().st_mode) == 0o755, "dotslash executable mode mismatch"
    )
    releases = {}
    for suite, value in lock["apt_snapshot"]["releases"].items():
        files = list(Path("/var/lib/apt/lists").glob("*_dists_" + suite + "_InRelease"))
        require(len(files) == 1, "signed snapshot metadata missing: " + suite)
        releases[suite] = sha(files[0].read_bytes())
        require(
            releases[suite] == value["sha256"],
            "signed snapshot metadata changed: " + suite,
        )
    write_receipt(
        ROOT / "baseline.json",
        {
            "schema": "hepta.rbe-new-baseline.inventory.v1",
            "status": "new-baseline-inventory-not-original-tests-qualified",
            "original_baseline_equivalence": False,
            "architecture": arch,
            "uid": 1000,
            "gid": 1000,
            "inputs_sha256": sha(LOCK.read_bytes()),
            "ubuntu_manifest": lock["architectures"][arch]["ubuntu_manifest"],
            "installed_packages": packages(),
            "apt_release_sha256": releases,
            "dotslash": expected,
            "commands": LOGS,
        },
    )
    os.chmod(ROOT / "baseline.json", 0o444)


def smoke():
    require(os.geteuid() == os.getegid() == 1000, "real UID/GID1000 smoke required")
    lock, arch = identity()
    require(Path.cwd() == Path("/workspace"), "image workdir mismatch")
    versions = {
        "dotslash": command(["/usr/local/bin/dotslash", "--version"]).decode().strip(),
        "git": command(["/usr/bin/git", "--version"]).decode().strip(),
        "curl": command(["/usr/bin/curl", "--version"]).decode().splitlines()[0],
        "python3": command(["/usr/bin/python3", "--version"]).decode().strip(),
    }
    require(versions["dotslash"] == "DotSlash 0.5.8", "dotslash version mismatch")
    baseline = json.loads((ROOT / "baseline.json").read_text())
    require(
        packages() == baseline["installed_packages"],
        "new baseline package inventory changed",
    )
    with tempfile.TemporaryDirectory(prefix="hepta-new-baseline-") as directory:
        temporary = Path(directory)
        command(["/usr/bin/git", "init", "--quiet", str(temporary / "repo")])
        repository = temporary / "repo"
        payload = b"hepta RBE new baseline\n"
        (repository / "probe").write_bytes(payload)
        command(["/usr/bin/git", "add", "probe"], cwd=repository)
        command(
            [
                "/usr/bin/git",
                "-c",
                "user.name=RBE qualification",
                "-c",
                "user.email=rbe@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "native smoke",
            ],
            cwd=repository,
        )
        require(
            command(["/usr/bin/git", "show", "HEAD:probe"], cwd=repository) == payload,
            "git roundtrip mismatch",
        )
        release = lock["apt_snapshot"]["releases"]["noble"]
        downloaded = command(
            [
                "/usr/bin/curl",
                "--fail",
                "--silent",
                "--show-error",
                "--max-time",
                "30",
                release["url"],
            ]
        )
        require(
            sha(downloaded) == release["sha256"], "real curl HTTPS snapshot mismatch"
        )
    write_receipt(
        Path("/tmp/hepta-rbe-new-baseline-smoke.json"),
        {
            "schema": "hepta.rbe-new-baseline.smoke.v1",
            "architecture": arch,
            "uid": 1000,
            "gid": 1000,
            "versions": versions,
            "git_roundtrip_passed": True,
            "curl_https_snapshot_passed": True,
            "original_tests_qualified": False,
            "commands": LOGS,
        },
    )


if __name__ == "__main__":
    require(
        len(sys.argv) == 2 and sys.argv[1] in ("install", "smoke"),
        "explicit helper action required",
    )
    try:
        (install if sys.argv[1] == "install" else smoke)()
    except BaseException as error:
        print(
            json.dumps(
                {
                    "status": "failed-not-qualified",
                    "exception": str(error),
                    "commands": LOGS,
                }
            ),
            file=sys.stderr,
            flush=True,
        )
        raise
