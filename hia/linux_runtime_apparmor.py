"""Verify Ubuntu's directly installed bwrap AppArmor conffile provenance."""

import hashlib
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess


def _probe(receipt, label, argv):
    result = subprocess.run(
        argv, capture_output=True, text=True, timeout=10, check=False
    )
    receipt[label] = {
        "argv": argv,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }
    if result.returncode:
        raise RuntimeError(f"{label} probe failed: {result.returncode}")
    return result.stdout


def verify_ubuntu26_apparmor_conffile(installed, receipt):
    """Match the installed profile to the owning installed package's conffile.

    Ubuntu 26.04 ships this path in the base apparmor package. This check
    supplies the package identity required before the caller's unchanged
    namespace and loopback probes. It does not load or alter system policy.
    """
    release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and key in ("ID", "VERSION_ID"):
            values = shlex.split(value, comments=True)
            if key in release or len(values) != 1:
                raise RuntimeError("ambiguous Ubuntu release identity")
            release[key] = values[0]
    receipt["apparmor_distribution"] = release
    if release != {"ID": "ubuntu", "VERSION_ID": "26.04"}:
        raise RuntimeError("the packaged bwrap profile is required on this release")

    owner = _probe(
        receipt,
        "apparmor_profile_owner",
        ["dpkg-query", "-S", str(installed)],
    )
    if owner.splitlines() != [f"apparmor: {installed}"]:
        raise RuntimeError("bwrap profile is not owned exclusively by apparmor")
    package = _probe(
        receipt,
        "apparmor_package",
        [
            "dpkg-query",
            "-W",
            "-f=${Package}\t${Version}\t${Status}\n${Conffiles}\n",
            "apparmor",
        ],
    )
    lines = package.splitlines()
    identity = lines[0].split("\t") if lines else []
    if (
        len(identity) != 3
        or identity[0] != "apparmor"
        or not identity[1]
        or identity[2] != "install ok installed"
    ):
        raise RuntimeError("apparmor is not an identified installed package")
    entries = [
        fields
        for line in lines[1:]
        if (fields := line.split()) and fields[0] == str(installed)
    ]
    if (
        len(entries) != 1
        or len(entries[0]) != 2
        or re.fullmatch(r"[0-9a-f]{32}", entries[0][1]) is None
    ):
        raise RuntimeError("bwrap profile has no unique active package conffile checksum")

    # Match dpkg's conffile checksum without following a replacement symlink.
    descriptor = os.open(installed, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as profile:
        metadata = os.fstat(profile.fileno())
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != 0
            or metadata.st_gid != 0
            or metadata.st_mode & 0o022
            or metadata.st_nlink != 1
        ):
            raise RuntimeError("bwrap profile lacks protected package-file ownership")
        content = profile.read()
    actual = hashlib.md5(content, usedforsecurity=False).hexdigest()
    if actual != entries[0][1]:
        raise RuntimeError("installed bwrap AppArmor conffile differs from the package")
    receipt["apparmor_profile_provenance"] = {
        "layout": "ubuntu26_apparmor_conffile",
        "package": identity[0],
        "version": identity[1],
        "path": str(installed),
        "conffile_md5": actual,
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
    }
