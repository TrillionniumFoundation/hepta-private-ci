"""Read the exact historical producer without relabelling the current model.

The retained 2026-11 dense records bind SHA256 54d2a29c... . That original
producer already exists in the scale-intent source snapshot. The current
joint-DDE model has a later identity and remains at its normal source path.
Only the explicitly named historical producer can use this snapshot.
"""

import hashlib
from pathlib import Path
from pathlib import PurePosixPath
import stat

JOINT_DDE_SOURCE = "qualification/hcsn_joint_dde/model.py"
JOINT_DDE_SOURCE_SHA256 = (
    "54d2a29ca32685182f94282ae953b1d866b4fc4486d68bf02d8f959de7b5d0a4"
)
JOINT_DDE_SNAPSHOT = (
    "qualification/hcsn_currentstate_scale_spec/sources/" + JOINT_DDE_SOURCE
)


def _regular_source(repo: Path, relative: str) -> Path:
    parsed = PurePosixPath(relative)
    if parsed.is_absolute() or parsed.as_posix() != relative or ".." in parsed.parts:
        raise ValueError(
            "retained source must have a canonical repository-relative path"
        )
    root = repo.resolve(strict=True)
    path = root
    for part in parsed.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("retained source must not use a symbolic link")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("retained source must be a regular file")
    return path


def retained_source_path(repo: Path, relative: str, expected_sha256: str) -> Path:
    """Resolve one recorded source; reject missing, changed or unrecorded inputs."""
    current = _regular_source(repo, relative)
    if relative == JOINT_DDE_SOURCE:
        if expected_sha256 != JOINT_DDE_SOURCE_SHA256:
            raise ValueError("unrecorded joint-DDE historical producer")
        selected = _regular_source(repo, JOINT_DDE_SNAPSHOT)
    else:
        selected = current
    if hashlib.sha256(selected.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("retained source bytes differ from the original record")
    return selected
