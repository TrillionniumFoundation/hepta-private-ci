"""Read-only TOML/filename inventory, not Cargo resolution or source execution."""

import hashlib
import json
import posixpath
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
payload = json.loads((ROOT / "cargo_manifest_payloads.json").read_text())
files = json.loads((ROOT / "derived_files.json").read_text())["files"]
by_path = {x["path"]: x for x in files}
rows = payload["manifests"]
root_row = next(x for x in rows if x["path"] == "codex-rs/Cargo.toml")
workspace = tomllib.loads(root_row["content"])["workspace"]
members = {"codex-rs/" + x + "/Cargo.toml" for x in workspace["members"]}
workspace_deps = workspace["dependencies"]
parsed = []
all_edges = []


def git_hash(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def dependencies(data, origin, table, target=None):
    result = []
    for alias, entry in data.get(table, {}).items():
        options = {"version": entry} if isinstance(entry, str) else entry
        inherited = bool(options.get("workspace", False))
        base = workspace_deps.get(alias, {}) if inherited else options
        base = {"version": base} if isinstance(base, str) else base
        path = base.get("path")
        resolved = None
        if path is not None:
            anchor = "codex-rs" if inherited else posixpath.dirname(origin)
            resolved = posixpath.normpath(posixpath.join(anchor, path, "Cargo.toml"))
        result.append({
            "alias": alias, "package": base.get("package", alias),
            "kind": table, "target": target, "workspace_inherited": inherited,
            "manifest": resolved, "declared_options": options,
            "workspace_options": base if inherited else None,
            "exists_in_tree": resolved in by_path if resolved else None,
        })
    return result


for source in rows:
    raw = source["content"].encode()
    if git_hash(raw) != source["sha"]:
        raise ValueError("GIT_IDENTITY: " + source["path"])
    data = tomllib.loads(source["content"])
    path = source["path"]
    prefix = posixpath.dirname(path) + "/"
    is_member = path in members
    is_hepta = is_member and (prefix.startswith("codex-rs/hepta-") or prefix.startswith("codex-rs/ext/hepta-"))
    category = "workspace_member" if is_member else "other_first_party_manifest"
    if "/third_party/" in path:
        category = "vendored_manifest"
    elif "/evidence/" in path:
        category = "archived_source_snapshot"
    elif path == "codex-rs/Cargo.toml":
        category = "workspace_root"
    elif "/fuzz/" in path:
        category = "first_party_fuzz"
    elif path.startswith("qualification/"):
        category = "first_party_qualification"
    deps = []
    for table in ("dependencies", "dev-dependencies", "build-dependencies"):
        deps.extend(dependencies(data, path, table))
    for target, spec in data.get("target", {}).items():
        for table in ("dependencies", "dev-dependencies", "build-dependencies"):
            deps.extend(dependencies(spec, path, table, target))
    src = [x for x in files if x["path"].startswith(prefix) and x["path"].endswith(".rs")]
    roots = [x for x in src if x["path"] in (prefix + "src/lib.rs", prefix + "src/main.rs") or x["path"].startswith(prefix + "src/bin/")]
    targets = {key: data[key] for key in ("lib", "bin", "example", "test", "bench") if key in data}
    parsed.append({
        "manifest": path, "git_blob": source["sha"], "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(), "category": category,
        "workspace_member": is_member, "hepta_member": is_hepta,
        "package": data.get("package"), "features": data.get("features", {}),
        "explicit_targets": targets, "entry_path_candidates": roots,
        "rust_file_count_under_prefix": len(src),
        "rust_files": src if is_hepta else None, "dependencies": deps,
    })
    all_edges.extend({"from": path, **d} for d in deps)

hepta_paths = {x["manifest"] for x in parsed if x["hepta_member"]}
reverse = {path: [] for path in hepta_paths}
for edge in all_edges:
    if edge["manifest"] in reverse:
        reverse[edge["manifest"]].append({key: edge[key] for key in ("from", "alias", "kind", "target")})
result = {
    "schema": "static-workspace-manifest-inventory-v1", "fixed_main": payload["ref"],
    "method": "All 239 raw manifest Git identities checked; parsed with Python stdlib tomllib. No Cargo invocation, feature resolution, build, source import, or tests.",
    "reading_scope": "Mechanical TOML interpretation and complete path metadata; semantic source reading is recorded separately.",
    "counts": {"all_manifests": len(parsed), "workspace_members": len(members),
               "hepta_members": len(hepta_paths), "declared_dependency_edges": len(all_edges)},
    "manifests": parsed, "reverse_hepta_dependencies": reverse,
}
(ROOT / "cargo_inventory.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result["counts"]))
for row in parsed:
    if row["hepta_member"]:
        own = [d["package"] for d in row["dependencies"] if d["manifest"] in hepta_paths and d["kind"] == "dependencies"]
        print(json.dumps({"member": row["manifest"], "name": row["package"]["name"], "rs": row["rust_file_count_under_prefix"], "deps": own, "reverse": len(reverse[row["manifest"]])}))
