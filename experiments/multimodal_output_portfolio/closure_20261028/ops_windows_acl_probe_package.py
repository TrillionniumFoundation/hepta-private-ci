"""Package the unchanged Windows crate and its reviewed local dependency closure."""

import copy
import hashlib
import json
from pathlib import Path
import posixpath
import re
import tomllib


if __package__:
    from . import ops_windows_acl_probe_package_source16d_v1 as source16d_v1
else:
    import ops_windows_acl_probe_package_source16d_v1 as source16d_v1

PACKAGE_DIRS = {
    "codex-api": "codex-api",
    "codex-async-utils": "async-utils",
    "codex-client": "codex-client",
    "codex-execpolicy": "execpolicy",
    "codex-extension-items": "ext/items",
    "codex-http-client": "http-client",
    "codex-network-proxy": "network-proxy",
    "codex-otel": "otel",
    "codex-protocol": "protocol",
    "codex-utils-absolute-path": "utils/absolute-path",
    "codex-utils-cache": "utils/cache",
    "codex-utils-cargo-bin": "utils/cargo-bin",
    "codex-utils-home-dir": "utils/home-dir",
    "codex-utils-image": "utils/image",
    "codex-utils-path-uri": "utils/path-uri",
    "codex-utils-pty": "utils/pty",
    "codex-utils-redacted-string": "utils/redacted-string",
    "codex-utils-rustls-provider": "utils/rustls-provider",
    "codex-utils-stable-hash": "utils/stable-hash",
    "codex-utils-string": "utils/string",
    "codex-utils-time": "utils/time",
    "codex-utils-windows-private-state": "utils/windows-private-state",
    "codex-websocket-client": "websocket-client",
    "codex-windows-sandbox": "windows-sandbox-rs",
    "getrandom": "third_party/getrandom-0.2.17",
    "native-tls": "third_party/native-tls-0.2.14-source-chain",
    "pagable": "third_party/pagable-0.4.2-postcard-std",
    "paste": "third_party/paste-compat",
    "rama-crypto": "third_party/rama-crypto-0.3.0-time-backport",
    "starlark": "third_party/starlark-0.14.2-blake3-backport",
    "starlark_map": "third_party/starlark_map-0.14.2-stable-hash",
    "starlark_syntax": "third_party/starlark_syntax-0.14.2-maintained"
}
PACKAGE_ROOTS = tuple(f"codex-rs/{path}" for path in PACKAGE_DIRS.values())
BINARY_NAME = "hepta-windows-acl-native-probe"

LOCK_PROFILE_INPUT_SHA256 = "0eb3982070556cab2f54e3f0869de120d66f67b47b87c6773c95bbc9f5f4d7b9"
LOCK_PROFILE_RECORDS_SHA256 = "1bec255c37ebd18366d9d957c54c81a70d1868a30c4cfeab1e139e115d597300"
LOCK_PROFILE_OUTPUT_SHA256 = "fbdc9bba4a859f45552268addf736d7f41ca420ba965b53c5be033a7c76bb249"
# This resource is the complete unedited output of the reviewed Cargo 1.99 resolver.
LOCK_PROFILE_PATH = 'experiments/multimodal_output_portfolio/closure_20261028/ops_windows_acl_current_v1.lock'


def source_entries(root, git, controls):
    entries = {}
    controls = set(controls)
    for row in git(root, "ls-tree", "-rz", "HEAD", "--", *PACKAGE_ROOTS, *sorted(controls)).split(b"\0"):
        if not row:
            continue
        metadata, raw_path = row.split(b"\t", 1)
        mode, kind, blob = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if (kind != "blob" or mode not in ("100644", "100755") or path in entries
                or (path in controls and mode != "100644")
                or not re.fullmatch(r"[0-9a-f]{40}", blob)
                or Path(path).is_absolute() or ".." in Path(path).parts):
            raise ValueError(f"unexpected committed source kind/mode/path: {path}")
        entries[path] = (mode, blob)
    required = set(controls) | {f"{path}/Cargo.toml" for path in PACKAGE_ROOTS}
    if not required.issubset(entries):
        raise ValueError(f"missing source inventory: {sorted(required - set(entries))}")
    return dict(sorted(entries.items()))


def dependency_closure(lock_bytes):
    lock = tomllib.loads(lock_bytes.decode())
    if lock.get("version") != 4:
        raise ValueError("unexpected production lock version")
    packages = lock["package"]

    def resolve(dependency):
        match = re.fullmatch(r"([^ ]+)(?: ([^ ]+))?(?: \((.+)\))?", dependency)
        if match is None:
            raise ValueError(f"invalid locked dependency: {dependency}")
        name, version, source = match.groups()
        found = [p for p in packages if p["name"] == name
                 and (version is None or p["version"] == version)
                 and (source is None or p.get("source") == source)]
        if len(found) != 1:
            raise ValueError(f"ambiguous locked dependency: {dependency}")
        return found[0]

    pending, selected = [resolve("codex-windows-sandbox")], {}
    while pending:
        package = pending.pop()
        key = (package["name"], package["version"], package.get("source", ""))
        if key in selected:
            continue
        source = package.get("source")
        if source == "registry+https://github.com/rust-lang/crates.io-index":
            if not re.fullmatch(r"[0-9a-f]{64}", package.get("checksum", "")):
                raise ValueError(f"missing registry checksum: {key}")
        elif source is None:
            if package["name"] not in PACKAGE_DIRS:
                raise ValueError(f"unreviewed local package: {key}")
        elif not re.fullmatch(r"git\+https://[^?#]+\?rev=([0-9a-f]{40})#\1", source):
            raise ValueError(f"Git dependency is not pinned to its exact requested revision: {key}")
        selected[key] = package
        pending.extend(resolve(dependency) for dependency in package.get("dependencies", []))
    local = {p["name"] for p in selected.values() if "source" not in p}
    if local != set(PACKAGE_DIRS):
        raise ValueError("reviewed local package inventory differs from the locked closure")
    return [selected[key] for key in sorted(selected)]


def toml_value(value):
    if isinstance(value, (str, bool, int)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    raise ValueError(f"unsupported generated TOML value: {type(value).__name__}")


def toml_document(document):
    lines = []

    def table(path, values):
        if path:
            lines.extend(("[" + ".".join(json.dumps(part) for part in path) + "]",))
        for key, value in values.items():
            if not isinstance(value, dict):
                lines.append(f"{json.dumps(key)} = {toml_value(value)}")
        lines.append("")
        for key, value in values.items():
            if isinstance(value, dict):
                table((*path, key), value)

    table((), document)
    encoded = ("\n".join(lines) + "\n").encode()
    if tomllib.loads(encoded.decode()) != document:
        raise ValueError("generated workspace manifest changed TOML meaning")
    return encoded


def workspace_manifest(blobs, packages):
    document = tomllib.loads(blobs["codex-rs/Cargo.toml"].decode())
    workspace = document["workspace"]
    locals_by_name = {p["name"]: p for p in packages if "source" not in p}
    for name, path in PACKAGE_DIRS.items():
        package = tomllib.loads(blobs[f"codex-rs/{path}/Cargo.toml"].decode())
        version = package["package"]["version"]
        if version == {"workspace": True}:
            version = workspace["package"]["version"]
        if package["package"]["name"] != name or version != locals_by_name[name]["version"]:
            raise ValueError(f"local package identity differs from production lock: {path}")
        groups = [package, *package.get("target", {}).values()]
        for group in groups:
            for kind in ("dependencies", "dev-dependencies", "build-dependencies"):
                for alias, spec in group.get(kind, {}).items():
                    if not isinstance(spec, dict):
                        continue
                    inherited = spec.get("workspace", False)
                    resolved = workspace["dependencies"][alias] if inherited else spec
                    if not isinstance(resolved, dict) or "path" not in resolved:
                        continue
                    base = "" if inherited else path
                    destination = posixpath.normpath(posixpath.join(base, resolved["path"]))
                    dependency_name = resolved.get("package", alias)
                    if PACKAGE_DIRS.get(dependency_name) != destination:
                        raise ValueError(f"local path dependency escapes reviewed closure: {path}: {alias}")
    document = copy.deepcopy(document)
    document["workspace"]["members"] = sorted(path for path in PACKAGE_DIRS.values() if not path.startswith("third_party/"))
    document["workspace"]["exclude"] = sorted(path for path in PACKAGE_DIRS.values() if path.startswith("third_party/"))
    selected = {p["name"] for p in packages}
    document["patch"] = {
        registry: {name: spec for name, spec in patches.items() if spec.get("package", name) in selected}
        for registry, patches in document.get("patch", {}).items()
    }
    for patches in document["patch"].values():
        for alias, spec in patches.items():
            if "path" in spec and PACKAGE_DIRS.get(spec.get("package", alias)) != spec["path"]:
                raise ValueError(f"patch path escapes reviewed closure: {alias}")
    return toml_document(document)


def isolated_lock(packages, blobs):
    # Current32 and source16d_v1 retain separately fixed input and output profiles.
    input_paths = ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
                   "codex-rs/.cargo/config.toml", "codex-rs/rust-toolchain.toml",
                   *(f"codex-rs/{path}/Cargo.toml" for path in PACKAGE_DIRS.values()))
    inputs = {path: hashlib.sha256(blobs[path]).hexdigest() for path in input_paths}
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if fingerprint != LOCK_PROFILE_INPUT_SHA256:
        raise ValueError("unreviewed isolated lock profile inputs")
    record_fingerprint = hashlib.sha256(
        json.dumps(packages, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if record_fingerprint != LOCK_PROFILE_RECORDS_SHA256:
        raise ValueError("production lock records differ from the reviewed profile")
    encoded = blobs[LOCK_PROFILE_PATH]
    if hashlib.sha256(encoded).hexdigest() != LOCK_PROFILE_OUTPUT_SHA256:
        raise ValueError("isolated lock differs from Cargo's reviewed standard output")
    document = tomllib.loads(encoded.decode())
    if set(document) != {"version", "package"} or document["version"] != 4:
        raise ValueError("unexpected reviewed isolated lock document")

    def key(package):
        return (package["name"], package["version"], package.get("source", ""))

    original = {key(package): package for package in packages}
    observed = {key(package): package for package in document["package"]}
    if (len(observed) != 703 or len(observed) != len(document["package"])
            or not observed.keys() <= original.keys()
            or {p["name"] for p in observed.values() if "source" not in p} != set(PACKAGE_DIRS)):
        raise ValueError("isolated dependency projection differs from Cargo's reviewed graph")

    def resolve(dependency, records):
        match = re.fullmatch(r"([^ ]+)(?: ([^ ]+))?(?: \((.+)\))?", dependency)
        if match is None:
            raise ValueError(f"invalid production dependency: {dependency}")
        name, version, source = match.groups()
        found = [identity for identity in records if identity[0] == name
                 and (version is None or identity[1] == version)
                 and (source is None or identity[2] == source)]
        if len(found) != 1:
            raise ValueError(f"ambiguous production dependency: {dependency}")
        return found[0]

    for identity, package in observed.items():
        if {k: v for k, v in package.items() if k != "dependencies"} != {
                k: v for k, v in original[identity].items() if k != "dependencies"}:
            raise ValueError("isolated package identity or checksum differs from production")
        edges = {resolve(dep, observed) for dep in package.get("dependencies", [])}
        production_edges = {resolve(dep, original) for dep in original[identity].get("dependencies", [])}
        if not edges <= production_edges:
            raise ValueError("isolated dependency edge is absent from production")
    return encoded


def prepare(crate, blobs, relative):
    packages = dependency_closure(blobs["codex-rs/Cargo.lock"])
    manifest = workspace_manifest(blobs, packages)
    locked = isolated_lock(packages, blobs)
    copies = {path.removeprefix("codex-rs/"): data for path, data in blobs.items()
              if any(path.startswith(prefix + "/") for prefix in PACKAGE_ROOTS)}
    windows = "windows-sandbox-rs/"
    binary = windows + "src/isolated_acl_probe_main.rs"
    observer = windows + "src/isolated_acl_probe/observer.rs"
    support = windows + "src/isolated_acl_probe/support.rs"
    if any(path in copies for path in (binary, observer, support)):
        raise ValueError("generated probe paths collide with production sources")
    probe = blobs[(relative / "ops_windows_acl_probe.rs").as_posix()]
    declarations = (b"mod acl;\nmod elevated_admission;\nmod legacy_admission;\n"
                    b"mod support;\nmod token;\nmod winutil;\n")
    imports = (b"use crate::acl;\nuse crate::legacy_admission;\nuse crate::token;\n"
               b"use crate::winutil;\n#[path = \"support.rs\"]\nmod support;\n")
    if probe.count(declarations) != 1:
        raise ValueError("probe module declarations differ from the reviewed binding")
    copies[observer] = probe.replace(declarations, imports, 1) + (
        b"\npub(super) fn run() -> anyhow::Result<()> { main() }\n")
    copies[support] = blobs[(relative / "ops_windows_acl_probe_support.rs").as_posix()]
    copies[binary] = copies[windows + "src/lib.rs"] + (
        b"\n#[path = \"isolated_acl_probe/observer.rs\"]\nmod isolated_acl_probe_observer;\n"
        b"fn main() -> anyhow::Result<()> { isolated_acl_probe_observer::run() }\n")
    copies[windows + "Cargo.toml"] += (
        f'\n[[bin]]\nname = "{BINARY_NAME}"\npath = "src/isolated_acl_probe_main.rs"\n'.encode())
    copies.update({"Cargo.toml": manifest, "Cargo.lock": locked,
                   ".cargo/config.toml": blobs["codex-rs/.cargo/config.toml"],
                   "rust-toolchain.toml": blobs["codex-rs/rust-toolchain.toml"]})
    if any(Path(path).is_absolute() or ".." in Path(path).parts for path in copies):
        raise ValueError("copied source path escapes the isolated package")
    crate.mkdir(parents=True, exist_ok=False)
    for path, content in copies.items():
        destination = crate / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    return manifest, locked, copies
