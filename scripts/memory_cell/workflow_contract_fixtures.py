"""Read exact retired scheduling fixtures without enabling their workflows.

The four manual workflows remain live inputs at their original paths. This
module only serves the named historical branch / PR scheduling tests. It never
substitutes an archive for an arbitrary missing active workflow.
"""

import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile


SOURCE_COMMIT = "16d1daa65192b152b232d3536f0a87d1fea7b11f"
CARRIER = (
    "archive/branch-convergence-20261113/"
    "retained-16d-branch-workflows/originals"
)
HISTORICAL = {
    ".github/workflows/hepta-memory-qwen-source-parity.yml": (
        "3cf79162d5491ee37a14050d42f1e5f08e7cac506d51c93f0b4300261e1d335e"
    ),
    ".github/workflows/hepta-memory-stem-current-source-gate.yml": (
        "2d627edfc433eadeb867d9eb9f077cc7ea891ccc28bdc4f3f8c212dac3a2fc4c"
    ),
    ".github/workflows/hepta-memory-strong-rag.yml": (
        "246248406a8eb23e29c1f1398302416bc8007dcaf1d24c9acc11bf753bf5a219"
    ),
    ".github/workflows/hepta-memory-review-format-final.yml": (
        "a8da1d805b3ae0af49558f95ea66e76057737c50a26fddaa66dca529a45780fe"
    ),
}
STRICT_WORKFLOW = ".github/workflows/hepta-memory-stem-current-source-gate.yml"
STRICT_SOURCE_INPUTS = (
    "scripts/memory_cell/stem_current_strict_readout_audit.py",
    "scripts/memory_cell/test_stem_current_strict_readout_audit.py",
    "scripts/memory_cell/stem_native_reader_stratification.py",
    "scripts/memory_cell/test_stem_native_reader_stratification.py",
    "scripts/memory_cell/stem_native_oracle_reader_capacity.py",
    "scripts/memory_cell/test_stem_native_oracle_reader_capacity.py",
    "scripts/memory_cell/test_stem_current_workflow_path_gates.py",
)
MAX_INPUT_BYTES = 1024 * 1024


class WorkflowFixtureError(ValueError):
    """A historical fixture or a real checkout dependency is invalid."""


def _identity(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _regular_bytes(root, relative, expected_sha256=None):
    parts = PurePosixPath(relative)
    if (
        not relative
        or parts.is_absolute()
        or str(parts) != relative
        or any(part in (".", "..") for part in parts.parts)
        or "\\" in relative
    ):
        raise WorkflowFixtureError("invalid registered relative input")
    root = Path(root)
    parents = []
    parent = root
    for part in ("", *parts.parts[:-1]):
        if part:
            parent /= part
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise WorkflowFixtureError(
                "fixture parent must be a real directory"
            )
        parents.append((parent, (info.st_dev, info.st_ino)))
    path = root / relative
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or not 0 < before.st_size <= MAX_INPUT_BYTES
    ):
        raise WorkflowFixtureError("fixture must be one bounded regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        if _identity(os.fstat(stream.fileno())) != _identity(before):
            raise WorkflowFixtureError("fixture changed before reading")
        data = stream.read(MAX_INPUT_BYTES + 1)
        after = os.fstat(stream.fileno())
    if (
        len(data) != before.st_size
        or _identity(before) != _identity(after)
        or _identity(before) != _identity(path.lstat())
    ):
        raise WorkflowFixtureError("fixture changed while reading")
    for parent, identity in parents:
        current = parent.lstat()
        if (
            not stat.S_ISDIR(current.st_mode)
            or (current.st_dev, current.st_ino) != identity
        ):
            raise WorkflowFixtureError("fixture directory changed")
    if (
        expected_sha256 is not None
        and hashlib.sha256(data).hexdigest() != expected_sha256
    ):
        raise WorkflowFixtureError("historical workflow bytes differ")
    return data


def historical_workflow_path(root, relative):
    """Return one explicitly registered, verified historical workflow path."""
    if relative not in HISTORICAL:
        raise WorkflowFixtureError("unregistered historical workflow")
    root = Path(root)
    names = [relative]
    if relative.endswith("/hepta-memory-strong-rag.yml"):
        names.append(".github/workflows/hepta-memory-review-format-final.yml")
    for name in names:
        if os.path.lexists(root / name):
            raise WorkflowFixtureError("retired workflow unexpectedly active")
        _regular_bytes(
            root, f"{CARRIER}/{name}", expected_sha256=HISTORICAL[name]
        )
    return root / CARRIER / relative


def strict_source_snapshot(root):
    """Copy the exact historical YAML and seven real checkout files.

    The original path-filter assertions run against physical files in this
    private fixture. Every source input must exist in the real checkout first;
    none is fabricated. This fixture does not claim that its old branch trigger
    is an active main-branch workflow.
    """
    root = Path(root)
    historical_workflow_path(root, STRICT_WORKFLOW)
    payloads = {
        STRICT_WORKFLOW: _regular_bytes(
            root,
            f"{CARRIER}/{STRICT_WORKFLOW}",
            expected_sha256=HISTORICAL[STRICT_WORKFLOW],
        )
    }
    for relative in STRICT_SOURCE_INPUTS:
        payloads[relative] = _regular_bytes(root, relative)
    fixture = tempfile.TemporaryDirectory(prefix="mc-wf-")
    try:
        for relative, data in payloads.items():
            path = Path(fixture.name) / relative
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor = os.open(
                path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
            )
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
        return fixture
    except BaseException:
        fixture.cleanup()
        raise
