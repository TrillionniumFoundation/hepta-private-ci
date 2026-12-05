"""Name exact declaration domains; behavioral qualification is separate."""
import hashlib
import json
from pathlib import Path

ORIGINAL = "original"
CURRENT = "current-lock-20261205"
CHOICES = (ORIGINAL, CURRENT)
FILES = ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
         "codex-rs/apply-patch/Cargo.toml")
DECLARATIONS = {
    "codex-rs/Cargo.toml": {
        "original": "344073ad2f842700540b6b76a412740dbca7453c9303c94cc1ab60979665e1b7",
        "current": "98060794c2dca51858d03c5392147e3ab45df9009c9c8083514948d53ac92a3e",
    },
    "codex-rs/Cargo.lock": {
        "original": "70e7aaa26f47946700fd8d2bc8dfdcbd9458fbf56891826a32b168cd24fbc955",
        "current": "89c6b8fd5bbe8699b587936455aa78786281b6caa84e6938f2a1a0d399c3d007",
    },
}
SOURCE_CATALOG_SHA = "e5417b091ce37861c38d93f410e9b7919de1de462e210d52e8b0969e055f9af9"


def catalog():
    path = Path(__file__).with_name("dependency_sources_20261205.json")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_CATALOG_SHA:
        raise RuntimeError("the exact dependency source catalog changed")
    return path, json.loads(raw)


def source_inputs(producer, original_commit):
    """Bind both complete path-source domains; do not claim equal behavior."""
    from . import identity
    path, table = catalog()
    originals = table["original_package_trees"].get(original_commit)
    currents = table["current_package_trees"]
    if originals is None or set(originals) != set(currents) or len(currents) != 34:
        raise RuntimeError("unknown complete historical path-source domain")
    records = {}
    for relative, expected in sorted(currents.items()):
        actual = identity.git(producer, "rev-parse", "HEAD:" + relative).decode().strip()
        if actual != expected:
            raise RuntimeError("unreviewed complete current path-source tree: " + relative)
        records[relative] = {"original_tree": originals[relative], "current_tree": actual,
                             "equal": actual == originals[relative]}
    return {"catalog": {"path": str(path), **fingerprint(path.read_bytes())},
            "original_commit": original_commit, "path_packages": records,
            "historical_complete_source_execution_required": True,
            "behavior_qualified_by_source_admission": False}


def type_inputs(producer, original_root, relative, domain):
    if domain not in CHOICES:
        raise RuntimeError("unknown complete dependency/type source domain")
    original = (original_root / relative).read_bytes()
    current = (producer / relative).read_bytes()
    if domain == ORIGINAL:
        if current != original:
            raise RuntimeError("original dependency/type declaration changed: " + relative)
    else:
        _, table = catalog()
        expected = table["type_sources"].get(relative)
        if expected is None or (hashlib.sha256(original).hexdigest(), hashlib.sha256(current).hexdigest()) != (
                expected["original"], expected["current"]):
            raise RuntimeError("unreviewed complete dependency/type source pair: " + relative)
    return {"original": fingerprint(original), "current": fingerprint(current), "equal": original == current}


def fingerprint(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def admit(producer, original_files, domain):
    """Keep strict equality by default; a new domain requires a third owner.

    These declarations only identify the inputs. CURRENT callers must also
    build the complete original-lock dependencies and compare the complete
    original public matrix against the current-lock original owner.
    """
    if domain not in CHOICES or set(original_files) != set(FILES):
        raise RuntimeError("unknown or incomplete original dependency domain")
    records = {}
    for relative in FILES:
        original = original_files[relative]
        current = (Path(producer) / relative).read_bytes()
        before, after = fingerprint(original), fingerprint(current)
        if domain == ORIGINAL or relative not in DECLARATIONS:
            if current != original:
                raise RuntimeError("original dependency declaration changed: " + relative)
        else:
            expected = DECLARATIONS[relative]
            if (before["sha256"], after["sha256"]) != (expected["original"], expected["current"]):
                raise RuntimeError("unreviewed complete dependency declaration pair: " + relative)
        records[relative] = {"original": before, "current": after, "equal": current == original}
    return {"schema": "codex.hia.original-dependency-domains.v1", "domain": domain,
            "declarations": records, "whole_declarations_equal": all(r["equal"] for r in records.values()),
            "historical_owner_execution_required": domain == CURRENT,
            "behavior_qualified_by_declaration_admission": False}
