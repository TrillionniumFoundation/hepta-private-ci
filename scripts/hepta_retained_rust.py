"""Verify retained Rust data against its original qualification, without writing it."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import runpy

POLICY = Path(__file__).with_name("format_provenance") / "retained_rust.json"
POLICY_SHA256 = "297c9433259161d5612b9de59850416cba0a325274df98019f0c280a515d7980"
PREFORMAT = "research/rrsnn_v4/hepta/bootstrap_runtime_preformat.rs"
SUPERSESSION = "research/rrsnn_v4/hepta/bootstrap_format_supersession.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_policy() -> dict:
    data = POLICY.read_bytes()
    if sha(data) != POLICY_SHA256:
        raise ValueError("retained Rust source inventory changed")
    return json.loads(data)


INVENTORY = read_policy()


def checked_bytes(root: Path, relative: str, expected: str) -> bytes:
    source = root / relative
    try:
        if (
            not source.is_relative_to(root)
            or source.resolve(strict=True) != source
            or not source.is_file()
        ):
            raise ValueError(f"retained Rust source escapes or aliases: {relative}")
        data = source.read_bytes()
    except (OSError, RuntimeError) as error:
        raise ValueError(f"cannot read retained Rust source: {relative}") from error
    if sha(data) != expected:
        raise ValueError(f"retained Rust source changed: {relative}")
    return data


def verify_preformat(source: bytes, receipt: dict) -> None:
    """Reconstruct the exact recorded successor in memory using the published hunk."""
    before = source.decode().splitlines(keepends=True)
    patch = receipt["diff"].splitlines(keepends=True)
    match = re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", patch[2])
    if not match or patch[:2] != ["--- tested-preformat\n", "+++ final-rustfmt\n"]:
        raise ValueError("invalid retained pre-format successor hunk")
    offset, length, new_offset, new_length = map(int, match.groups())
    lines = patch[3:]
    previous = [line[1:] for line in lines if line.startswith((" ", "-"))]
    updated = [line[1:] for line in lines if line.startswith((" ", "+"))]
    start = offset - 1
    if (
        len(previous) != length
        or len(updated) != new_length
        or new_offset != offset
        or before[start : start + length] != previous
    ):
        raise ValueError("retained pre-format successor context differs")
    final = "".join(before[:start] + updated + before[start + length :]).encode()
    if (
        sha(source) != receipt["preformat_source_sha256"]
        or sha(final) != receipt["final_source_sha256"]
        or receipt["rustfmt_check_code"] != 0
    ):
        raise ValueError("retained pre-format and final source identities differ")


def verify_all(root: Path) -> None:
    root = root.resolve()
    companions = {
        p: checked_bytes(root, p, digest)
        for p, digest in INVENTORY["companions"].items()
    }
    for relative, row in INVENTORY["archived"].items():
        data = checked_bytes(root, relative, row["sha256"])
        if relative == PREFORMAT:
            receipt = json.loads(companions[SUPERSESSION])
            verify_preformat(data, receipt)
            for name, key in (
                ("bootstrap_recovery_preformat.patch", "preformat_patch_sha256"),
                ("bootstrap_recovery.patch", "final_patch_sha256"),
            ):
                if (
                    sha(
                        companions[
                            str(Path(PREFORMAT).with_name(name)).replace("\\", "/")
                        ]
                    )
                    != receipt[key]
                ):
                    raise ValueError(
                        f"retained bootstrap patch identity differs: {name}"
                    )


def builder_edition(root: Path, relative: str) -> str:
    """Read the declared edition from a maintained source's code-generating build driver."""
    builder = INVENTORY["maintained_builders"][relative]
    tree = ast.parse((root / builder).read_text(encoding="utf-8"))
    editions = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for flag, manifest in re.findall(
                r'--edition=(\d{4})\b|\bedition\s*=\s*"(\d{4})"', node.value
            ):
                editions.add(flag or manifest)
    if len(editions) != 1 or not editions <= {"2015", "2018", "2021", "2024"}:
        raise ValueError(
            f"cannot determine the single Rust edition in build driver {builder}"
        )
    return editions.pop()


# These records remain historical source evidence, not a new native qualification.
COMPANION_STORAGE_INDEX = "qa/repository-consolidation/formatter-companion-source-v1/raw-evidence-storage.json"
COMPANION_STORAGE_SHA256 = (
    "2a66ce2ff8904abcac635b9437bede2162af4cfc3bee09267a70d8820773690c"
)
COMPANION_STORAGE_BYTES = 4354
RAW_EVIDENCE_RESTORER = "qa/repository-consolidation/20261115/restore_raw_evidence.py"
PREFORMAT_BYTES = 18942
HISTORICAL_FIXTURE_MANIFEST = (
    "qualification/hcsn_training/HISTORICAL_RUST_FIXTURES.json"
)
HISTORICAL_FIXTURE_MANIFEST_SHA256 = (
    "163bfef34098629c4a682e7fce446add803b3f106dcef75f14c465d14353afc1"
)
HISTORICAL_FIXTURE_MANIFEST_BYTES = 1003
HISTORICAL_FIXTURE_EDITION = "2024"
HISTORICAL_FIXTURE_PATHS = frozenset(
    (
        "qualification/hcsn_training/native_fixture.rs",
        "qualification/hcsn_training/supervisor_fixture.rs",
    )
)


def _current_storage(root: Path) -> dict:
    return runpy.run_path(str(root / RAW_EVIDENCE_RESTORER))


def verify_companion_storage(root: Path, preformat_source: bytes | None = None) -> None:
    """Verify all original companions and the original in-memory successor."""
    root = root.resolve()
    storage = _current_storage(root)
    raw = storage["read_regular"](
        root, COMPANION_STORAGE_INDEX, COMPANION_STORAGE_BYTES
    )
    if len(raw) != COMPANION_STORAGE_BYTES or sha(raw) != COMPANION_STORAGE_SHA256:
        raise ValueError("retained companion storage inventory changed")
    document = json.loads(raw)
    if document["schema"] != "hepta.raw-evidence.storage.v1":
        raise ValueError("unsupported retained companion storage schema")
    entries = {}
    for row in document["files"]:
        name = row["original_path"]
        if name in entries or row["stored_path"] != name + ".evidence.gz":
            raise ValueError("duplicate or inconsistent retained companion storage")
        entries[name] = row
    if set(entries) != set(INVENTORY["companions"]):
        raise ValueError("retained companion set changed")
    companions = {}
    for name, expected in INVENTORY["companions"].items():
        row = entries[name]
        if row["original_sha256"] != expected:
            raise ValueError("retained companion identity differs from original policy")
        # Guard the container even when a caller has an expanded original copy.
        compressed = storage["read_regular"](
            root, row["stored_path"], row["stored_bytes"]
        )
        if (
            len(compressed) != row["stored_bytes"]
            or sha(compressed) != row["stored_sha256"]
        ):
            raise ValueError("retained companion container changed")
        companions[name] = storage["read_verified"](
            root, name, row["original_bytes"], expected, index=entries
        )
    if preformat_source is None:
        preformat_source = storage["read_verified"](
            root,
            PREFORMAT,
            PREFORMAT_BYTES,
            INVENTORY["archived"][PREFORMAT]["sha256"],
            index={},
        )
    if (
        not isinstance(preformat_source, bytes)
        or len(preformat_source) != PREFORMAT_BYTES
    ):
        raise ValueError("retained pre-format source length changed")
    receipt = json.loads(companions[SUPERSESSION])
    verify_preformat(preformat_source, receipt)
    for name, key in (
        ("bootstrap_recovery_preformat.patch", "preformat_patch_sha256"),
        ("bootstrap_recovery.patch", "final_patch_sha256"),
    ):
        if (
            sha(companions[str(Path(PREFORMAT).with_name(name)).replace("\\", "/")])
            != receipt[key]
        ):
            raise ValueError(f"retained bootstrap patch identity differs: {name}")


def verify_historical_fixture(root: Path, relative: str) -> str:
    """Keep retired Rust fixtures read-only under their declared 2024 context."""
    if relative not in HISTORICAL_FIXTURE_PATHS:
        raise ValueError("unregistered historical Rust fixture")
    root = root.resolve()
    storage = _current_storage(root)
    raw = storage["read_regular"](
        root, HISTORICAL_FIXTURE_MANIFEST, HISTORICAL_FIXTURE_MANIFEST_BYTES
    )
    if (
        len(raw) != HISTORICAL_FIXTURE_MANIFEST_BYTES
        or sha(raw) != HISTORICAL_FIXTURE_MANIFEST_SHA256
    ):
        raise ValueError("historical Rust fixture manifest changed")
    document = json.loads(raw)
    rows = {row["path"]: row for row in document["files"]}
    if set(rows) != HISTORICAL_FIXTURE_PATHS or len(document["files"]) != len(rows):
        raise ValueError("historical Rust fixture membership changed")
    row = rows[relative]
    data = storage["read_regular"](root, relative, row["bytes"])
    if len(data) != row["bytes"] or sha(data) != row["sha256"]:
        raise ValueError("historical Rust fixture bytes changed")
    if row["mode"] != "100644" or (root / relative).stat().st_mode & 0o111:
        raise ValueError("historical Rust fixture mode changed")
    return HISTORICAL_FIXTURE_EDITION


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--historical-fixture", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    relative = args.source.relative_to(root).as_posix()
    if args.historical_fixture:
        edition = verify_historical_fixture(root, relative)
        print(f"{relative}: historical Rust edition {edition} original bytes verified")
        return 0
    row = INVENTORY["archived"][relative]
    checked_bytes(root, relative, row["sha256"])
    if row["role"] == "preformat":
        receipt = checked_bytes(
            root, SUPERSESSION, INVENTORY["companions"][SUPERSESSION]
        )
        verify_preformat((root / relative).read_bytes(), json.loads(receipt))
    print(f"{relative}: {row['role']} original bytes verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
