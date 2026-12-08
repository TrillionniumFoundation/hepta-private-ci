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
    result = subprocess.run(
        argv,
        cwd=cwd,
        capture_output=True,
        timeout=remaining,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    )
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


def native_c_elf(raw, arch):
    require(
        arch in ("amd64", "arm64") and len(raw) >= 64 and raw[:6] == b"\x7fELF\x02\x01",
        "C fixture must be a native 64-bit little-endian ELF",
    )
    kind, machine = struct.unpack("<HH", raw[16:20])
    require(
        machine == {"amd64": 62, "arm64": 183}[arch] and kind in (2, 3),
        "C fixture ELF architecture or type differs",
    )
    return {
        "bytes": len(raw),
        "sha256": sha(raw),
        "elf_machine": machine,
        "elf_type": kind,
    }


def c_fixture_smoke(temporary, arch):
    source = temporary / "c11-fixture.c"
    executable = temporary / "c11-fixture"
    preload_source = temporary / "c11-preload.c"
    library = temporary / "c11-preload.so"
    source.write_text(
        "#include <stdio.h>\n"
        "#include <stdlib.h>\n"
        "int main(void) {\n"
        '  const char *value = getenv("HEPTA_RBE_C11_PRELOAD");\n'
        '  return puts(value == NULL ? "hepta-rbe-c11" : value) < 0;\n'
        "}\n"
    )
    preload_source.write_text(
        "#define _POSIX_C_SOURCE 200809L\n"
        "#include <stdlib.h>\n"
        "__attribute__((constructor)) static void injected(void) {\n"
        '  if (setenv("HEPTA_RBE_C11_PRELOAD", "hepta-rbe-c11-preloaded", 1) != 0)\n'
        "    _Exit(91);\n"
        "}\n"
    )
    command(
        [
            "/usr/bin/cc",
            "-std=c11",
            "-O0",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(source),
            "-o",
            str(executable),
        ]
    )
    command(
        [
            "/usr/bin/cc",
            "-std=c11",
            "-shared",
            "-fPIC",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(preload_source),
            "-o",
            str(library),
        ]
    )
    executable_elf = native_c_elf(executable.read_bytes(), arch)
    library_elf = native_c_elf(library.read_bytes(), arch)
    require(library_elf["elf_type"] == 3, "C preload must be a shared ELF")
    plain = command([str(executable)])
    preloaded = command(
        [
            "/usr/bin/env",
            "LD_PRELOAD=" + str(library),
            str(executable),
        ]
    )
    require(plain == b"hepta-rbe-c11\n", "compiled C11 executable smoke failed")
    require(
        preloaded == b"hepta-rbe-c11-preloaded\n",
        "compiled C11 shared-library smoke failed",
    )
    compiler = Path("/usr/bin/cc").resolve(strict=True)
    fd = os.open(compiler, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        meta = os.fstat(stream.fileno())
        require(
            stat.S_ISREG(meta.st_mode)
            and meta.st_uid == meta.st_gid == 0
            and stat.S_IMODE(meta.st_mode) == 0o755,
            "compiler must remain a root-owned regular executable",
        )
        compiler_raw = stream.read()
    return {
        "schema": "hepta.rbe-c11-fixture-smoke.v1",
        "architecture": arch,
        "executable_smoke_passed": True,
        "shared_library_smoke_passed": True,
        "executable": executable_elf,
        "shared_library": library_elf,
        "compiler": {
            "logical": "/usr/bin/cc",
            "resolved": str(compiler),
            "bytes": len(compiler_raw),
            "sha256": sha(compiler_raw),
            "uid": meta.st_uid,
            "gid": meta.st_gid,
            "mode": stat.S_IMODE(meta.st_mode),
        },
        "original_test_fixtures_replaced": False,
        "original_tests_qualified": False,
    }


def smoke():
    require(os.geteuid() == os.getegid() == 1000, "real UID/GID1000 smoke required")
    lock, arch = identity()
    require(Path.cwd() == Path("/workspace"), "image workdir mismatch")
    versions = {
        "dotslash": command(["/usr/local/bin/dotslash", "--version"]).decode().strip(),
        "git": command(["/usr/bin/git", "--version"]).decode().strip(),
        "curl": command(["/usr/bin/curl", "--version"]).decode().splitlines()[0],
        "python3": command(["/usr/bin/python3", "--version"]).decode().strip(),
        "cc": command(["/usr/bin/cc", "--version"]).decode().splitlines()[0],
    }
    require(versions["dotslash"] == "DotSlash 0.5.8", "dotslash version mismatch")
    baseline = json.loads((ROOT / "baseline.json").read_text())
    require(
        packages() == baseline["installed_packages"],
        "new baseline package inventory changed",
    )
    with tempfile.TemporaryDirectory(prefix="hepta-new-baseline-") as directory:
        temporary = Path(directory)
        c11 = c_fixture_smoke(temporary, arch)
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
            "c11_toolchain": c11,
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
