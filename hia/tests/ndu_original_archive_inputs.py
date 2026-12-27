"""Unexecuted registry/upstream data admission after a preserved byte mismatch.

This module has no command-line entry point and launches no process. It only
reads an explicitly bound set of the ten original-lock archives. It does not
extract to disk, invoke Cargo, resolve versions, or establish oracle equality.
The caller must first bind this helper, the expectation file and the upstream
source manifest. No upstream manifest is used as registry source code.
The original v1 helper/result remain unchanged. This revision separately binds
registry build-script bytes and upstream bytes; it never normalizes input data.
"""

from pathlib import Path, PurePosixPath
import hashlib
import io
import stat
import tarfile
import tomllib


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_bound_file(path, expected):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "bound input must be an ordinary file")
    require(before.st_size == expected["bytes"], "bound input length differs")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
    after = path.lstat()
    require(
        (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
        "bound input changed during the read",
    )
    require(identity(raw) == expected, "bound input identity differs")
    return raw


def dependency_entry(alias, raw):
    value = {"version": raw} if isinstance(raw, str) else dict(raw)
    allowed = {
        "version", "features", "optional", "default-features", "default_features",
        "package", "path",
    }
    require(set(value) <= allowed, "unreviewed dependency selection field")
    require(isinstance(value.get("version"), str), "registry version is required")
    require(not ("default-features" in value and "default_features" in value),
            "ambiguous default feature field")
    features = value.get("features", [])
    require(isinstance(features, list) and all(isinstance(x, str) for x in features)
            and len(features) == len(set(features)), "invalid dependency features")
    optional = value.get("optional", False)
    defaults = value.get("default-features", value.get("default_features", True))
    require(type(optional) is bool and type(defaults) is bool,
            "dependency feature switches must be booleans")
    # Published Cargo manifests remove an upstream sibling `path` while keeping
    # its version requirement. Only that known packaging normalization is ignored.
    if "path" in value:
        require(isinstance(value["path"], str), "upstream dependency path differs")
    return {
        "alias": alias, "package": value.get("package", alias),
        "version_requirement": value["version"], "optional": optional,
        "default_features": defaults, "features": sorted(features),
    }


def dependency_table(document, name):
    alternate = name.replace("-", "_")
    require(not (name != alternate and name in document and alternate in document),
            "ambiguous dependency table spelling")
    table = document.get(name, document.get(alternate, {}))
    require(isinstance(table, dict), "dependency table must be a map")
    return [dependency_entry(alias, value) for alias, value in sorted(table.items())]


def runtime_projection(document):
    package = document["package"]
    features = document.get("features", {})
    require(isinstance(features, dict), "feature table must be a map")
    normalized_features = {}
    for name, terms in sorted(features.items()):
        require(isinstance(terms, list) and all(isinstance(x, str) for x in terms)
                and len(terms) == len(set(terms)), "invalid feature expression")
        normalized_features[name] = sorted(terms)
    targets = {}
    for target, tables in sorted(document.get("target", {}).items()):
        dependencies = dependency_table(tables, "dependencies")
        build_dependencies = dependency_table(tables, "build-dependencies")
        if dependencies or build_dependencies:
            targets[target] = {
                "dependencies": dependencies,
                "build_dependencies": build_dependencies,
            }
    return {
        "name": package["name"], "version": package["version"],
        "edition": package.get("edition", "2015"),
        "dependencies": dependency_table(document, "dependencies"),
        "build_dependencies": dependency_table(document, "build-dependencies"),
        "target_dependencies": targets,
        "features": normalized_features,
    }


def build_script_provenance(package, registry_raw, upstream_root):
    name, version = package["name"], package["version"]
    expected = package["registry_build_script_identity"]
    require(isinstance(expected, dict) and set(expected) == {"bytes", "sha256"},
            "exact registry build-script identity is required")
    require(identity(registry_raw) == expected,
            "registry build script differs from its original-archive identity")
    upstream_path = Path(upstream_root) / "upstream" / (name + "-" + version) / "build.rs"
    upstream_raw = read_bound_file(upstream_path, package["upstream_build_script_identity"])
    relation = package["registry_upstream_build_script_relationship"]
    if (name, version) == ("generic-array", "0.14.7"):
        require(relation == "generic-array-0.14.7_exact_five_lf_to_crlf",
                "unreviewed generic-array packaging relationship")
        require(identity(upstream_raw) == {
            "bytes": 141,
            "sha256": "197931a15e16187078f72101f22a7127c3c84ad90536199c22ec1c001f2a749c",
        } and expected == {
            "bytes": 146,
            "sha256": "08fa30c4a2c1ad24fe5f987e721dfb20131f45ea5b5dc3e836dcf88a8e33248c",
        }, "fixed generic-array source pair differs")
        require(b"\r" not in upstream_raw and upstream_raw.count(b"\n") == 5
                and registry_raw == upstream_raw.replace(b"\n", b"\r\n"),
                "the exact five declared CRLF additions differ")
    elif (name, version) == ("libc", "0.2.186"):
        require(relation == "exact_bytes_equal" and registry_raw == upstream_raw,
                "libc registry and upstream build-script bytes differ")
    else:
        raise ValueError("unreviewed build-script package")
    require(read_bound_file(upstream_path, package["upstream_build_script_identity"]) == upstream_raw,
            "upstream build-script source changed")
    return {"registry": expected, "upstream": identity(upstream_raw),
            "upstream_path": str(upstream_path), "relationship": relation,
            "exact_relationship_verified": True, "registry_bytes_rewritten": False,
            "original_archive_checksum": package["original_lock_checksum"]}


def admit_archive_manifests(expectations, archive_paths, upstream_root):
    """Read exact archive bytes and their normalized manifests without executing.

    The returned record admits only dependency *input data*. A future actual
    Cargo metadata/build receipt is still necessary to validate the chosen
    target, features, generated lock, build scripts and dependency artifacts.
    """
    require(expectations["schema"] == "hepta.stage1.ndu-archive-expectations-registry.v2",
            "unexpected archive expectation schema")
    packages = expectations["packages"]
    require(len(packages) == 10 and len({x["name"] for x in packages}) == 10,
            "the ten unique original-lock packages are required")
    require(set(archive_paths) == {x["name"] for x in packages},
            "bound archive path set differs")
    require(sum(x["archive"]["bytes"] for x in packages) == 1050728,
            "fixed aggregate archive length differs")
    require(sum(x["source_files"] for x in packages) == 516
            and sum(x["source_bytes"] for x in packages) == 6067412,
            "fixed source archive inventory differs")
    documents = {}
    results = []
    for package in packages:
        name, version = package["name"], package["version"]
        require(package["registry"] == REGISTRY
                and package["archive"]["sha256"] == package["original_lock_checksum"],
                "archive identity is not the original registry checksum")
        raw = read_bound_file(archive_paths[name], package["archive"])
        prefix = name + "-" + version
        seen = set()
        count = 0
        extent = 0
        manifests = {}
        build_script = None
        build_script_raw = None
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            for member in archive:
                spelling = member.name.rstrip("/") if member.isdir() else member.name
                path = PurePosixPath(spelling)
                require(not path.is_absolute() and path.parts and path.parts[0] == prefix
                        and str(path) == spelling and ".." not in path.parts
                        and "." not in path.parts and "\0" not in spelling,
                        "noncanonical original archive member")
                require(spelling not in seen, "duplicate original archive member")
                seen.add(spelling)
                require(member.isdir() or member.isfile(),
                        "original source archive must contain ordinary files/directories")
                if member.isdir():
                    continue
                require(len(path.parts) >= 2 and member.size >= 0,
                        "invalid source archive file")
                count += 1
                extent += member.size
                require(count <= package["source_files"] and extent <= package["source_bytes"],
                        "original archive source inventory exceeds its exact bound")
                relative = PurePosixPath(*path.parts[1:]).as_posix()
                if relative in {"Cargo.toml", "Cargo.toml.orig", "build.rs"}:
                    stream = archive.extractfile(member)
                    require(stream is not None, "missing manifest or build-script data")
                    with stream:
                        data = stream.read(member.size + 1)
                    require(len(data) == member.size, "archive member byte count differs")
                    if relative == "build.rs":
                        build_script = identity(data)
                        build_script_raw = data
                    else:
                        manifests[relative] = data
        require(count == package["source_files"] and extent == package["source_bytes"],
                "original archive complete source inventory differs")
        require("Cargo.toml" in manifests, "missing normalized registry Cargo manifest")
        actual = tomllib.loads(manifests["Cargo.toml"].decode("utf-8"))
        require((actual["package"]["name"], actual["package"]["version"]) == (name, version),
                "normalized registry package name/version differs")
        upstream_spec = package["upstream_manifest"]
        upstream = read_bound_file(Path(upstream_root) / upstream_spec["path"],
                                   {k: upstream_spec[k] for k in ("bytes", "sha256")})
        projection = runtime_projection(actual)
        require(projection == runtime_projection(tomllib.loads(upstream.decode("utf-8"))),
                "normalized registry dependency/feature semantics differ from reviewed upstream")
        declared_build = actual["package"].get("build", "build.rs" if build_script else False)
        require(declared_build in (False, "build.rs"), "unreviewed build script entry point")
        require((declared_build == "build.rs") == package["build_script_expected"],
                "actual build script presence differs from the reviewed closure")
        require((build_script is not None) == package["build_script_expected"],
                "build script archive data differs")
        if build_script:
            provenance = build_script_provenance(package, build_script_raw, upstream_root)
        else:
            require(package["registry_build_script_identity"] is None
                    and package["registry_upstream_build_script_relationship"] is None,
                    "unexpected registry build-script metadata")
            provenance = None
        documents[name] = projection
        results.append({
            "name": name, "version": version,
            "archive": {"path": str(archive_paths[name]), **identity(raw)},
            "source_files": count, "source_bytes": extent,
            "normalized_manifest": identity(manifests["Cargo.toml"]),
            "original_manifest": identity(manifests["Cargo.toml.orig"])
            if "Cargo.toml.orig" in manifests else None,
            "build_script": build_script,
            "registry_upstream_build_script_provenance": provenance,
            "runtime_dependency_projection": projection,
            "archive_unchanged": read_bound_file(archive_paths[name], package["archive"]) == raw,
        })
    return {
        "schema": "hepta.stage1.ndu-dependency-archive-data-admission-registry.v2",
        "status": "ARCHIVE_DATA_ADMITTED_ONLY", "packages": results,
        "runtime_projections": documents,
        "actual_cargo_commands": 0, "original_rust_executions": 0,
        "native_calls": 0, "original_rust_equivalence_qualified": False,
        "whole_product_qualified": False,
    }
