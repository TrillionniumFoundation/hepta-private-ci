"""Current-dependency v2 admission; the frozen v1 dependency domain is unchanged."""
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tomllib

from file_update_oracle import identity
from patch_effects_oracle.admission import PROFILE, require

PACKAGE = "registry+https://github.com/rust-lang/crates.io-index#serde_json@1.0.157"
LOCK_ENTRY = {
    "name": "serde_json", "version": "1.0.157",
    "source": "registry+https://github.com/rust-lang/crates.io-index",
    "checksum": "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc",
    "dependencies": ["foldhash 0.2.0", "indexmap 2.14.2", "itoa", "memchr",
                     "serde", "serde_core", "zmij"],
}
SOURCE_TREE_SHA256 = "5dd65d0ca7754f3c9ad7edc018bab53a7333abce4da2c451c985da83b535505c"


def admit_source(producer, packages):
    """Bind the actual lock, registry archive and every compiled source byte."""
    lock = producer / "codex-rs/Cargo.lock"
    entries = [row for row in tomllib.loads(lock.read_text())["package"]
               if row["name"] == "serde_json"]
    require(entries == [LOCK_ENTRY], "v2 locked serde_json package or dependencies differ")
    package = packages[PACKAGE]
    require((package["name"], package["version"], package["source"]) ==
            (LOCK_ENTRY["name"], LOCK_ENTRY["version"], LOCK_ENTRY["source"]),
            "v2 metadata package differs from the exact lock entry")
    manifest = Path(package["manifest_path"])
    root = manifest.parent
    require(manifest == manifest.resolve(strict=True) and manifest.name == "Cargo.toml" and
            root.name == "serde_json-1.0.157" and root.parent.parent.name == "src" and
            root.parent.parent.parent.name == "registry",
            "v2 package source is not the actual canonical registry source directory")
    targets = [target for target in package["targets"] if target["kind"] == ["lib"]]
    require(len(targets) == 1 and targets[0]["src_path"] == str(root / "src/lib.rs"),
            "v2 metadata library source escaped the admitted package")
    archive = root.parent.parent.parent / "cache" / root.parent.name / (root.name + ".crate")
    require(not archive.is_symlink() and identity.sha(archive) == LOCK_ENTRY["checksum"],
            "v2 registry archive differs from the locked package checksum")
    records = {}
    with tarfile.open(archive, "r:gz") as packed:
        for member in packed.getmembers():
            name = member.name.removeprefix(root.name + "/")
            relative = Path(name)
            require(member.isfile() and member.name.startswith(root.name + "/") and
                    not relative.is_absolute() and ".." not in relative.parts and
                    relative.as_posix() == name and name not in records,
                    "v2 registry archive has an unsupported or duplicate source member")
            raw = packed.extractfile(member).read()
            path = root / relative
            require(not path.is_symlink() and path.read_bytes() == raw,
                    "v2 actual package source differs from its original archive: " + name)
            records[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    actual = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "v2 package source contains a symlink")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    require(actual == set(records) | {".cargo-ok"} and
            (root / ".cargo-ok").read_bytes() == b'{"v":1}',
            "v2 package inventory differs beyond the exact Cargo extraction marker")
    tree = hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(len(records) == 91 and tree == SOURCE_TREE_SHA256,
            "v2 complete package source tree differs")
    return {"package_id": PACKAGE, "lock_path": str(lock), "lock_sha256": identity.sha(lock),
            "lock_entry": LOCK_ENTRY, "archive_path": str(archive),
            "archive_sha256": identity.sha(archive), "archive_bytes": archive.stat().st_size,
            "source_root": str(root), "source_files": records, "source_tree_sha256": tree,
            "metadata_target": targets[0], "historical_dependency_equivalence_claimed": False}


def shared_serde(graph, packages):
    """Retain the v1 real fingerprint chain for the separately admitted v2 package."""
    records = {}
    cache = {}

    def fingerprint(unit):
        key = (unit["package_id"], tuple(unit["files"]))
        if key in cache:
            return cache[key]
        names = [name for name in unit["files"] if name.endswith(".rlib")]
        require(len(names) == 1, "fingerprint unit must identify one real rlib")
        file = graph["files"][names[0]]
        require(file["package_id"] == unit["package_id"], "unit/file package differs")
        source = Path(file["source"]).resolve(strict=True)
        package = packages[unit["package_id"]]
        suffix = source.stem.rsplit("-", 1)[-1]
        require(re.fullmatch(r"[0-9a-f]{16}", suffix) is not None,
                "actual Cargo artifact suffix differs")
        base = source.parent.parent / ".fingerprint" / (
            package["name"] + "-" + suffix) / ("lib-" + unit["target"]["name"])
        json_path = base.with_suffix(".json")
        require(identity.sha(json_path) == unit["fingerprint_sha256"],
                "fingerprint JSON differs from actual admitted artifact")
        raw = base.read_bytes()
        require(re.fullmatch(rb"[0-9a-f]{16}", raw) is not None,
                "Cargo fingerprint identity is not exactly 16 hex bytes")
        value = int.from_bytes(bytes.fromhex(raw.decode()), "little")
        body = json.loads(json_path.read_text())
        require(json.loads(body["features"]) == unit["features"],
                "actual fingerprint features differ")
        deps = {}
        for dep in body["deps"]:
            require(len(dep) == 4 and isinstance(dep[1], str) and
                    type(dep[3]) is int and 0 <= dep[3] < 2**64 and dep[1] not in deps,
                    "ambiguous or invalid Cargo fingerprint dependency")
            deps[dep[1]] = dep[3]
        for path in (base, json_path):
            records[str(path)] = identity.sha(path)
        result = {"identity": value, "deps": deps, "unit": unit}
        cache[key] = result
        return result

    def dependency(target, expected):
        matches = []
        for unit in graph["units"]:
            if unit["target"]["name"] == target:
                record = fingerprint(unit)
                if record["identity"] == expected:
                    matches.append(record)
        require(len(matches) == 1, "missing/ambiguous real dependency identity: " + target)
        return matches[0]

    execute = fingerprint(graph["direct"]["codex_exec_server"]["unit"])
    filesystem = dependency("codex_file_system", execute["deps"]["codex_file_system"])
    json_unit = dependency("serde_json", execute["deps"]["serde_json"])
    serde = dependency("serde", filesystem["deps"]["serde"])
    require(serde["identity"] == execute["deps"]["serde"],
            "exec-server and file-system select different serde identities")
    require(serde["deps"]["serde_core"] == json_unit["deps"]["serde_core"],
            "FileSystemSandboxContext and serde_json have different serde_core identities")
    core = dependency("serde_core", json_unit["deps"]["serde_core"])
    unit = json_unit["unit"]
    require(unit["package_id"] == PACKAGE, "v2 locked serde_json package differs")
    require(unit["profile"] == PROFILE, "actual serde_json profile differs")
    names = [name for name in unit["files"] if name.endswith(".rlib")]
    require(len(names) == 1, "actual serde_json library is ambiguous")
    library = graph["files"][names[0]]
    require(identity.sha(library["path"]) == library["sha256"],
            "selected real serde_json library changed")
    return {"library": library, "unit": unit,
            "shared_serde_core_identity": core["identity"],
            "filesystem_identity": filesystem["identity"],
            "serde_identity": serde["identity"], "serde_json_identity": json_unit["identity"],
            "fingerprint_inputs": records,
            "chain": [execute, filesystem, serde, json_unit, core]}
