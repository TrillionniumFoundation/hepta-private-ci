"""Pin the original two Windows production controls after repository formatting."""

import difflib
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
NATIVE = "codex-rs/state/src/sqlite_recovery_windows.rs"
CONTENT = "codex-rs/state/src/sqlite_recovery_windows_content.rs"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def mutate(lane, path, source):
    if lane == "shared-source" and path == NATIVE:
        pattern = r"SourceSharing::Frozen\s*=>\s*FILE_SHARE_READ\s*,"
        changed, count = re.subn(
            pattern,
            "SourceSharing::Frozen => FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,",
            source,
        )
        if count != 1:
            raise RuntimeError("frozen source sharing boundary is missing or ambiguous")
    elif lane == "skip-snapshot" and path == NATIVE:
        pattern = r"(fn check_object\(.*?\) -> Result<\(\), SqliteRecoveryError> \{)\n.*?\n\}"
        match = re.search(pattern, source, re.DOTALL)
        if not match or match.group().count("!= object.snapshot") != 2:
            raise RuntimeError("retained and named metadata comparisons changed")
        changed, count = re.subn(
            pattern,
            r"\1\n    let _ = (object, directory);\n    Ok(())\n}",
            source,
            flags=re.DOTALL,
        )
        if count != 1:
            raise RuntimeError("metadata comparison boundary is ambiguous")
    elif lane == "skip-snapshot" and path == CONTENT:
        # The current content reader independently checks the same full metadata
        # before and after its read. The negative lane must remove both fences,
        # retaining the byte digest and bounds, to test the original omission.
        block = (
            "        if identity::snapshot(&self.descriptor, Kind::File)? != self.snapshot {\n"
            "            return Err(SqliteRecoveryError::Indeterminate);\n"
            "        }\n"
        )
        if source.count(block) != 2:
            raise RuntimeError("content reader metadata fences changed")
        changed = source.replace(block, "")
        for line in ("use super::Kind;\n", "use super::identity;\n"):
            if changed.count(line) != 1:
                raise RuntimeError("metadata-only import is missing or ambiguous")
            changed = changed.replace(line, "")
    else:
        raise RuntimeError("unknown production control boundary")
    if changed == source:
        raise RuntimeError("control must change the reviewed production boundary")
    return changed


def main():
    controls = []
    for lane, paths in [
        ("shared-source", [NATIVE]),
        ("skip-snapshot", [NATIVE, CONTENT]),
    ]:
        sources = []
        patch = ""
        for path in paths:
            data = (ROOT / path).read_bytes()
            source = data.decode()
            changed = mutate(lane, path, source)
            patch += f"diff --git a/{path} b/{path}\n" + "".join(difflib.unified_diff(
                source.splitlines(keepends=True), changed.splitlines(keepends=True),
                fromfile=f"a/{path}", tofile=f"b/{path}", n=0,
            ))
            sources.append({
                "production_path": path, "source_sha256": sha(data),
                "mutated_sha256": sha(changed.encode()),
            })
        patch_path = HERE / f"{lane}.patch"
        patch_path.write_bytes(patch.encode())
        controls.append({
            "lane": lane, **sources[0], "additional_sources": sources[1:],
            "patch": patch_path.name, "patch_sha256": sha(patch.encode()),
        })
    (HERE / "controls.json").write_bytes((json.dumps(controls, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
