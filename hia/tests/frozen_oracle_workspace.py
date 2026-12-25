"""Materialize complete historical library sources with an independent Cargo lock."""

from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
import tomllib

FIXTURES = Path(__file__).resolve().parent / "fixtures/oracle_dependencies"
PROFILES = {
    "objective": ("7ba7163d0fe4ff23a81fd524befe83e218017133", "codex-hepta-objective",
                  "aaa912816d35579feaa122e16d4eec2ac5942983a155b93ce0afdd3f8bce428c",
                  "2996c4457683821f4fb01a881718e8e16f26e6ccf89389ebb39d1c91b893e272"),
    "cognitive": ("de690add2c00700ce33deb34c41469599966f5c8", "codex-hepta-contracts",
                  "9c6308073c832bf2bbf2a3025b234f5da410f1ce762185d7233d67688316161a",
                  "15c0c8f103241647a2bc430d2e777e056c8bab26dcad1fefd25b2d29563bd662"),
    "ledger": ("63a335b4773019e3f5c6ab191503427ed6dcc0d1", "codex-hepta-types",
               "25a6246d73952095a22e1463d416e988174004c7f943b51ca4ec24333dc67bbd",
               "1827098919f6cc55097569becb2ef920969e224746dc99badc5fc7d102ad8343"),
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frozen_sources(profile, fixtures=FIXTURES):
    revision, package, archive_sha, manifest_sha = PROFILES[profile]
    archive, manifest = (Path(fixtures) / (profile + ending) for ending in (".tar.gz", ".json"))
    packed, raw_manifest = archive.read_bytes(), manifest.read_bytes()
    require(sha(packed) == archive_sha and sha(raw_manifest) == manifest_sha,
            "complete historical dependency source authority differs")
    inventory = json.loads(raw_manifest)
    require(inventory["schema"] == "codex.hia.frozen-oracle-dependency-sources.v1"
            and inventory["revision"] == revision and inventory["root_packages"] == [package]
            and inventory["archive_bytes"] == len(packed) and inventory["archive_sha256"] == archive_sha,
            "historical dependency source binding differs")
    sources = {}
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as stream:
        for member in stream:
            require(member.name in inventory["files"] and member.name not in sources
                    and member.isfile() and not Path(member.name).is_absolute()
                    and ".." not in Path(member.name).parts, "unexpected historical dependency file")
            expected = inventory["files"][member.name]
            require(member.size == expected["bytes"] and member.mode == int(expected["mode"], 8) & 0o777
                    and member.uid == member.gid == member.mtime == 0, "historical dependency metadata differs")
            raw = stream.extractfile(member).read()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"]
                    and blob == expected["git_blob"], "historical dependency bytes differ: " + member.name)
            sources[member.name] = raw
    require(sources.keys() == inventory["files"].keys(), "incomplete historical dependency sources")
    return sources, {str(archive): archive_sha, str(manifest): manifest_sha,
                     str(Path(__file__).resolve()): sha(Path(__file__).read_bytes())}


def package_key(row):
    return tuple(row.get(key) for key in ("name", "version", "source", "checksum"))


def resolve_dependency(name, packages):
    parts = name.split(" ", 2)
    rows = [row for row in packages if row["name"] == parts[0]
            and (len(parts) < 2 or row["version"] == parts[1])
            and (len(parts) < 3 or row.get("source") == parts[2].strip("()"))]
    require(len(rows) == 1, "historical dependency is missing or ambiguous: " + name)
    return rows[0]


def complete_closure(packages, root):
    pending, selected = [root], {}
    while pending:
        row = resolve_dependency(pending.pop(), packages)
        key = package_key(row)
        if key not in selected:
            selected[key] = row
            pending.extend(row.get("dependencies", []))
    return selected


def toml_value(value):
    if isinstance(value, dict):
        return "{ " + ", ".join(json.dumps(k) + " = " + toml_value(v) for k, v in value.items()) + " }"
    require(isinstance(value, (str, int, bool, list)), "unsupported frozen TOML value")
    return json.dumps(value)


def project_workspace(raw, sources, closure):
    original = tomllib.loads(raw.decode())
    packages = {}
    for path, content in sources.items():
        if path.endswith("/Cargo.toml"):
            declaration = tomllib.loads(content.decode()).get("package")
            if declaration is not None:
                packages.setdefault(declaration["name"], []).append((path, declaration))
    local_paths = {}
    for row in closure.values():
        if row.get("source"):
            continue
        matches = packages.get(row["name"], [])
        require(len(matches) == 1, "complete original local package missing: " + row["name"])
        path, declaration = matches[0]
        version = declaration["version"]
        if version == {"workspace": True}:
            version = original["workspace"]["package"]["version"]
        require(version == row["version"], "original local package version differs")
        local_paths[row["name"]] = str(Path(path).parent.relative_to("codex-rs"))
    members = [path for path in original["workspace"]["members"] if path in local_paths.values()]
    patches = {registry: {name: value for name, value in entries.items()
                          if any(row["name"] == name for row in closure.values())}
               for registry, entries in original.get("patch", {}).items()}
    patches = {registry: rows for registry, rows in patches.items() if rows}
    patched_paths = {row["path"] for entries in patches.values() for row in entries.values() if "path" in row}
    require(set(local_paths.values()) <= set(members) | patched_paths,
            "historical local package is outside the original workspace and patches")
    projected, count = re.subn(r"(?ms)^members\s*=\s*\[.*?^\]", "members = " + json.dumps(members), raw.decode())
    require(count == 1, "original workspace member declaration differs")
    projected = re.sub(r"(?ms)^\[patch(?:\.[^\n]*)?\]\n.*?(?=^\[|\Z)", "", projected)
    for registry, entries in patches.items():
        projected += "\n[patch." + json.dumps(registry) + "]\n"
        projected += "".join(json.dumps(name) + " = " + toml_value(value) + "\n" for name, value in entries.items())
    expected = deepcopy(original)
    expected["workspace"]["members"] = members
    if patches:
        expected["patch"] = patches
    else:
        expected.pop("patch", None)
    require(tomllib.loads(projected) == expected, "workspace projection changed another original declaration")
    return projected.encode(), local_paths


def prepare(profile, originals, output):
    additional, fixture_inputs = frozen_sources(profile)
    sources = dict(originals)
    for name, raw in additional.items():
        require(name not in sources or sources[name] == raw, "conflicting historical source bytes")
        sources[name] = raw
    lock = sources["codex-rs/Cargo.lock"]
    packages = tomllib.loads(lock.decode())["package"]
    closure = complete_closure(packages, PROFILES[profile][1])
    workspace, local_paths = project_workspace(sources["codex-rs/Cargo.toml"], sources, closure)
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    expected = {}
    for name, raw in sources.items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "invalid historical source path")
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name == "codex-rs/Cargo.toml":
            raw = workspace
        path.write_bytes(raw)
        expected[str(path)] = sha(raw)
    state = {"revision": PROFILES[profile][0], "source": str(output), "fixture_inputs": fixture_inputs,
             "root_package": PROFILES[profile][1],
             "files": expected, "original_lock_sha256": sha(lock), "original_lock": packages,
             "original_workspace_sha256": sha(sources["codex-rs/Cargo.toml"]),
             "workspace_sha256": sha(workspace), "local_packages": local_paths,
             "complete_dependency_packages": list(closure.values()), "resolved_lock_sha256": None}
    return output, state


def seal_lock(state):
    path = Path(state["source"]) / "codex-rs/Cargo.lock"
    raw = path.read_bytes()
    selected = tomllib.loads(raw.decode())["package"]
    originals = {package_key(row): row for row in state["original_lock"]}
    require(len(originals) == len(state["original_lock"]), "ambiguous original dependency authority")
    keys = {package_key(row) for row in selected}
    allowed = {package_key(row) for row in state["complete_dependency_packages"]}
    require(len(keys) == len(selected) and keys <= allowed, "resolved lock is not the original dependency closure")
    require(package_key(resolve_dependency(state["root_package"], selected)) in keys,
            "resolved original root package is missing")
    for row in selected:
        key = package_key(row)
        require(key in originals, "resolved dependency is outside the complete original lock: " + row["name"])
        if not row.get("source"):
            require(row["name"] in state["local_packages"], "resolved non-frozen local package")
        actual_edges = {package_key(resolve_dependency(name, selected)) for name in row.get("dependencies", [])}
        old_edges = {package_key(resolve_dependency(name, state["original_lock"]))
                     for name in originals[key].get("dependencies", [])}
        require(actual_edges <= old_edges, "resolved dependency edge differs from the original lock")
    state["resolved_lock_sha256"] = sha(raw)
    state["files"][str(path)] = sha(raw)
    return state


def recheck(state):
    require(state["resolved_lock_sha256"] is not None, "historical dependency lock was not admitted")
    for path, expected in {**state["fixture_inputs"], **state["files"]}.items():
        require(sha(Path(path).read_bytes()) == expected, "historical dependency input changed: " + path)
