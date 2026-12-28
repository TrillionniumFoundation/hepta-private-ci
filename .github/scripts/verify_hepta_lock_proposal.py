"""Validate an official Cargo lock proposal against the reviewed dependency changes.

This helper reads generated artifacts. It does not edit source, lockfiles, or refs.
The existing full repository checks remain authoritative for the candidate.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tomllib
import traceback


def pin(body):
    return {
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "gitBlob": hashlib.sha1(
            b"blob " + str(len(body)).encode() + b"\0" + body
        ).hexdigest(),
    }


def pairs(items):
    result = {}
    for key, value in items:
        assert key not in result, ("duplicate JSON key", key)
        result[key] = value
    return result


def read_regular(path, limit):
    path = Path(path)
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_size <= limit, str(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        with os.fdopen(fd, "rb", closefd=False) as stream:
            body = stream.read(limit + 1)
        after = os.fstat(fd)
        fields = (
            "st_dev",
            "st_ino",
            "st_size",
            "st_mtime_ns",
            "st_ctime_ns",
            "st_mode",
        )
        assert len(body) == before.st_size
        assert tuple(getattr(before, key) for key in fields) == tuple(
            getattr(after, key) for key in fields
        )
        return body
    finally:
        os.close(fd)


def lock_package_map(body):
    document = tomllib.loads(body.decode("utf-8"))
    assert document["version"] == 4
    packages = {}
    for package in document["package"]:
        identity = (package["name"], package["version"], package.get("source"))
        assert identity not in packages
        packages[identity] = package
    return document, packages


def lock_dependency(value, packages):
    parts = value.split(" ", 2)
    name = parts[0]
    version = parts[1] if len(parts) > 1 else None
    source = (
        parts[2][1:-1]
        if len(parts) == 3 and parts[2].startswith("(") and parts[2].endswith(")")
        else None
    )
    matches = [
        k
        for k in packages
        if k[0] == name
        and (version is None or k[1] == version)
        and (source is None or k[2] == source)
    ]
    assert len(matches) == 1, ("dependency identity", value, matches)
    return matches[0]


def inspect_cargo_delta(before, after, policy):
    old_doc, old = lock_package_map(before)
    new_doc, new = lock_package_map(after)
    assert {k: v for k, v in old_doc.items() if k != "package"} == {
        k: v for k, v in new_doc.items() if k != "package"
    }
    local_rules = policy["reviewedLocalPackages"]
    local_map = {tuple(row["identity"]): row for row in local_rules["packages"]}
    assert set(local_map) == {
        ("codex-hepta-agent-loop", "0.0.0", None),
        ("codex-hepta-agent-qualification", "0.0.0", None),
        ("codex-hepta-authbus", "0.0.0", None),
        ("codex-hepta-evidence", "0.0.0", None),
        ("codex-hepta-contracts", "0.0.0", None),
        ("codex-hepta-infer-worker-host", "0.0.0", None),
        ("codex-hepta-matrix-sdk", "0.0.0", None),
        ("codex-hepta-plasticity", "0.0.0", None),
        ("codex-hepta-shadow-qualification", "0.0.0", None),
        ("codex-hepta-supervisor", "0.0.0", None),
        ("codex-utils-windows-private-state", "0.0.0", None),
        ("core_test_support", "0.0.0", None),
    }
    new_local = {key for key, row in local_map.items() if row["beforePackage"] is None}
    assert new_local == {
        ("codex-hepta-agent-qualification", "0.0.0", None),
        ("codex-utils-windows-private-state", "0.0.0", None),
    }
    for key, row in local_map.items():
        assert (
            (key not in old)
            if row["beforePackage"] is None
            else old.get(key) == row["beforePackage"]
        )
        assert key in new
        assert {k: v for k, v in new[key].items() if k != "dependencies"} == {
            "name": key[0],
            "version": key[1],
        }
        expected = {tuple(x) for x in row["afterTargets"]}
        assert len(expected) == len(row["afterTargets"]) and expected <= (
            set(old) | new_local
        )
    registry = "registry+https://github.com/rust-lang/crates.io-index"
    old_pastey = ("pastey", "0.2.1", registry)
    new_pastey = ("pastey", "0.2.3", registry)
    old_syntect = ("syntect", "5.3.0", registry)
    new_syntect = ("syntect", "5.3.0", None)
    assert (
        old_pastey in old
        and old_syntect in old
        and new_pastey in new
        and new_syntect in new
    )
    assert old_pastey not in new and old_syntect not in new
    assert (
        new[new_pastey]["checksum"]
        == "2ee67f1008b1ba2321834326597b8e186293b049a023cdef258527550b9935b4"
    )
    assert {
        k: v for k, v in old[old_pastey].items() if k not in ("version", "checksum")
    } == {k: v for k, v in new[new_pastey].items() if k not in ("version", "checksum")}
    assert {
        k: v
        for k, v in old[old_syntect].items()
        if k not in ("source", "checksum", "dependencies")
    } == {
        k: v
        for k, v in new[new_syntect].items()
        if k not in ("source", "checksum", "dependencies")
    }
    graph = {
        k: {lock_dependency(d, new) for d in p.get("dependencies", [])}
        for k, p in new.items()
    }
    old_graph = {
        k: {lock_dependency(d, old) for d in p.get("dependencies", [])}
        for k, p in old.items()
    }
    closure = set()
    todo = [new_syntect]
    while todo:
        key = todo.pop()
        if key in closure:
            continue
        closure.add(key)
        todo.extend(graph[key] - closure)
    added = set(new) - set(old)
    removed = set(old) - set(new)
    for key, row in local_map.items():
        expected = {tuple(x) for x in row["afterTargets"]}
        assert graph[key] == expected, (
            "reviewed local dependency graph",
            key,
            graph[key],
            expected,
        )
    obsolete = {
        ("bincode", "1.3.3", registry),
        ("yaml-rust", "0.4.5", registry),
        ("linked-hash-map", "0.5.6", registry),
    }
    assert removed <= {old_pastey, old_syntect} | obsolete, (
        "unreviewed removal",
        removed,
    )
    assert new_local <= added
    assert added <= closure | new_local and all(
        k[2] == registry or k == new_syntect or k in new_local for k in added
    ), ("new package outside reviewed closure", added - closure - new_local)
    assert ("bincode-next", "3.2.0", registry) in new and (
        "yaml-rust2",
        "0.11.1",
        registry,
    ) in new
    assert any(k[0] == "rapidhash" and k[2] == registry for k in new)
    assert any(k[0] == "unty-next" and k[2] == registry for k in new)
    replacements = {old_pastey: new_pastey, old_syntect: new_syntect}
    equivalent = []
    new_edges = []
    for key, package in old.items():
        if key in obsolete and key not in new:
            continue
        target = replacements.get(key, key)
        assert target in new
        actual = new[target]
        if key not in replacements:
            assert {k: v for k, v in package.items() if k != "dependencies"} == {
                k: v for k, v in actual.items() if k != "dependencies"
            }, ("unreviewed package metadata", key)
        if key == old_syntect:
            continue
        before_targets = {replacements.get(k, k) for k in old_graph[key]}
        after_targets = graph[target]
        assert before_targets <= after_targets, (
            "unreviewed dependency removal",
            key,
            before_targets - after_targets,
        )
        extra = after_targets - before_targets
        if key in local_map:
            expected_added = set(local_map[key]["addedNames"])
            assert {x[0] for x in extra} == expected_added and len(extra) == len(
                expected_added
            ), ("reviewed local additions", key, extra)
        else:
            assert not extra or target in closure and extra <= closure, (
                "unreviewed dependency edges",
                key,
                extra,
            )
        if extra:
            new_edges.append(
                {
                    "package": list(key),
                    "added": [list(x) for x in sorted(extra, key=str)],
                }
            )
        if not extra and package.get("dependencies", []) != actual.get(
            "dependencies", []
        ):
            equivalent.append(
                {
                    "package": list(key),
                    "before": package.get("dependencies", []),
                    "after": actual.get("dependencies", []),
                }
            )
    for name, version in policy["compatibleExisting"].items():
        matches = [k for k in old if k[0] == name and k[1] == version]
        assert matches and all(
            k in new and old[k].get("checksum") == new[k].get("checksum")
            for k in matches
        ), (name, version)
    details = {
        "beforePackages": len(old),
        "afterPackages": len(new),
        "added": [
            {"identity": list(k), "package": new[k]} for k in sorted(added, key=str)
        ],
        "removed": [
            {"identity": list(k), "package": old[k]} for k in sorted(removed, key=str)
        ],
        "equivalentDependencyQualifiers": equivalent,
        "allowedExistingFeatureEdges": new_edges,
        "preservedOtherVersionsAndChecksums": True,
        "pathSyntectSelected": True,
        "pasteyPrecise023": True,
        "actualCargoGraphIsAuthority": True,
    }
    details["reviewedLocalPackages"] = [
        {
            "identity": list(key),
            "targets": [list(x) for x in sorted(graph[key], key=str)],
        }
        for key in sorted(local_map, key=str)
    ]
    return details


def inspect_reviewed_successor_delta(before, after, policy):
    old_doc, old = lock_package_map(before)
    new_doc, new = lock_package_map(after)
    rules = policy["reviewedSuccessor"]
    assert rules["schema"] == "hepta-reviewed-lock-successor-v1"
    assert {k: v for k, v in old_doc.items() if k != "package"} == rules[
        "beforeDocument"
    ]
    assert {k: v for k, v in new_doc.items() if k != "package"} == rules[
        "afterDocument"
    ]
    reviewed = {}
    for row in rules["packages"]:
        identity = row["identity"]
        assert isinstance(identity, list) and len(identity) == 3
        assert isinstance(identity[0], str) and isinstance(identity[1], str)
        assert identity[2] is None or isinstance(identity[2], str)
        key = tuple(identity)
        assert key not in reviewed, ("duplicate reviewed successor", key)
        before_package = row["beforePackage"]
        after_package = row["afterPackage"]
        assert before_package != after_package, ("unchanged reviewed successor", key)
        for package in (before_package, after_package):
            if package is not None:
                assert isinstance(package, dict)
                assert (
                    package["name"],
                    package["version"],
                    package.get("source"),
                ) == key
        assert old.get(key) == before_package, ("reviewed before package", key)
        assert new.get(key) == after_package, ("reviewed after package", key)
        reviewed[key] = row
    actual_changes = {
        key for key in set(old) | set(new) if old.get(key) != new.get(key)
    }
    assert actual_changes == set(reviewed), (
        "unreviewed Cargo package changes",
        actual_changes - set(reviewed),
        set(reviewed) - actual_changes,
    )
    old_graph = {
        key: {lock_dependency(dep, old) for dep in package.get("dependencies", [])}
        for key, package in old.items()
    }
    graph = {
        key: {lock_dependency(dep, new) for dep in package.get("dependencies", [])}
        for key, package in new.items()
    }
    local_map = {}
    for row in policy["reviewedLocalPackages"]["packages"]:
        key = tuple(row["identity"])
        assert len(key) == 3 and key[2] is None
        assert key not in local_map, ("duplicate reviewed local package", key)
        assert old.get(key) == row["beforePackage"]
        assert key in new
        assert {k: v for k, v in new[key].items() if k != "dependencies"} == {
            "name": key[0],
            "version": key[1],
        }
        expected = {tuple(value) for value in row["afterTargets"]}
        assert len(expected) == len(row["afterTargets"])
        assert graph[key] == expected, ("reviewed local dependency graph", key)
        old_names = {value[0] for value in old_graph.get(key, set())}
        new_names = {value[0] for value in graph[key]}
        assert len(set(row["addedNames"])) == len(row["addedNames"])
        assert len(set(row["removedNames"])) == len(row["removedNames"])
        assert new_names - old_names == set(row["addedNames"])
        assert old_names - new_names == set(row["removedNames"])
        local_map[key] = row
    assert set(local_map) == {
        (name, "0.0.0", None)
        for name in (
            "codex-cloud-tasks-client",
            "codex-code-mode-host",
            "codex-hepta-agent-loop",
            "codex-hepta-agent-qualification",
            "codex-hepta-authbus",
            "codex-hepta-cognitive-store",
            "codex-hepta-evidence",
            "codex-hepta-contracts",
            "codex-hepta-infer-worker-host",
            "codex-hepta-matrix-sdk",
            "codex-hepta-plasticity",
            "codex-hepta-shadow-qualification",
            "codex-hepta-supervisor",
            "codex-test-binary-support",
            "codex-utils-windows-private-state",
            "core_test_support",
        )
    }
    assert {key for key, row in local_map.items() if row["beforePackage"] is None} == {
        ("codex-hepta-agent-qualification", "0.0.0", None),
        ("codex-utils-windows-private-state", "0.0.0", None),
    }
    for name, version in policy["compatibleExisting"].items():
        matches = [key for key in old if key[0] == name and key[1] == version]
        assert matches and all(
            key in new and old[key].get("checksum") == new[key].get("checksum")
            for key in matches
        ), (name, version)
    return {
        "beforePackages": len(old),
        "afterPackages": len(new),
        "added": [
            {"identity": list(key), "package": new[key]}
            for key in sorted(set(new) - set(old), key=str)
        ],
        "removed": [
            {"identity": list(key), "package": old[key]}
            for key in sorted(set(old) - set(new), key=str)
        ],
        "reviewedSuccessors": [reviewed[key] for key in sorted(reviewed, key=str)],
        "reviewedLocalPackages": [
            {
                "identity": list(key),
                "targets": [list(value) for value in sorted(graph[key], key=str)],
            }
            for key in sorted(local_map, key=str)
        ],
        "preservedUnreviewedPackagesAndEdges": True,
        "exactReviewedNonPackageDocument": True,
        "actualCargoGraphIsAuthority": True,
    }


def inspect_locked_metadata(raw, source, policy):
    data = json.loads(raw, object_pairs_hook=pairs)
    assert data["resolve"] is not None and data["resolve"]["nodes"]
    packages = {p["id"]: p for p in data["packages"]}
    assert len(packages) == len(data["packages"])
    members = set(data["workspace_members"])
    assert members <= set(packages)
    syntect = [
        p
        for p in packages.values()
        if p["name"] == "syntect" and p["version"] == "5.3.0"
    ]
    assert len(syntect) == 1
    assert (
        syntect[0]["source"] is None
        and Path(syntect[0]["manifest_path"])
        == source / "codex-rs/third_party/syntect-5.3.0-maintained-codec/Cargo.toml"
    )
    neuron = [
        p
        for p in packages.values()
        if p["name"] == "codex-hepta-neuron" and p["id"] in members
    ]
    assert len(neuron) == 1
    targets = [
        t
        for t in neuron[0]["targets"]
        if t["name"] == "hepta-cell-population" and t["kind"] == ["bin"]
    ]
    assert (
        len(targets) == 1
        and Path(targets[0]["src_path"])
        == source / "codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs"
    )
    bincode = [
        p
        for p in packages.values()
        if p["name"] == "bincode-next" and p["version"] == "3.2.0"
    ]
    assert len(bincode) == 1
    nodes = {n["id"]: n for n in data["resolve"]["nodes"]}
    assert set(nodes) <= set(packages)
    features = set(nodes[bincode[0]["id"]]["features"])
    assert {"std", "serde"} <= features and not features & {
        "derive",
        "simd",
        "tokio",
        "async-fiber",
    }
    result = {
        "raw": pin(raw),
        "fullResolvedGraph": True,
        "packages": len(packages),
        "workspaceMembers": len(members),
        "resolveNodes": len(nodes),
        "pathSyntect": {
            "id": syntect[0]["id"],
            "manifest": syntect[0]["manifest_path"],
        },
        "neuronActualBinary": targets[0],
        "bincodeNextFeatures": sorted(features),
        "compiledBinary": False,
    }
    local_rules = policy["reviewedLocalPackages"]
    assert len(members) == local_rules["expectedWorkspaceMembers"]
    expected_member_manifests = {
        source / relative for relative in local_rules["workspaceMemberManifests"]
    }
    assert len(expected_member_manifests) == local_rules["expectedWorkspaceMembers"]
    assert {
        Path(packages[member]["manifest_path"]) for member in members
    } == expected_member_manifests
    bindings = []
    for row in local_rules["packages"]:
        name, version, kind = row["identity"]
        assert kind is None
        found = [
            p
            for p in packages.values()
            if p["name"] == name
            and p["version"] == version
            and p["source"] is None
            and p["id"] in members
        ]
        assert len(found) == 1
        package = found[0]
        relative = (
            "codex-rs/utils/windows-private-state/Cargo.toml"
            if name == "codex-utils-windows-private-state"
            else "codex-rs/" + name.removeprefix("codex-") + "/Cargo.toml"
        )
        if name == "core_test_support":
            relative = "codex-rs/core/tests/common/Cargo.toml"
        assert Path(package["manifest_path"]) == source / relative
        assert {d["name"] for d in package["dependencies"]} == {
            x[0] for x in row["afterTargets"]
        }
        if name == "codex-hepta-agent-qualification":
            targets = {t["name"]: t for t in package["targets"]}
            assert set(targets) == {
                "hepta-native-provider-qualification",
                "hepta-native-provider-cap-witness",
            }
            for target in targets.values():
                assert target["kind"] == ["bin"]
        bindings.append(
            {
                "id": package["id"],
                "manifest": package["manifest_path"],
                "declaredDependencyNames": sorted(
                    {d["name"] for d in package["dependencies"]}
                ),
                "actualResolvedFeatures": nodes[package["id"]]["features"],
            }
        )
    result["reviewedLocalBindings"] = bindings
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = {"schema": "hepta-official-lock-proposal-validation-v1", "success": False}
    try:
        source = args.repo.resolve(strict=True)
        policy_raw = read_regular(args.policy, 1024 * 1024)
        policy = json.loads(policy_raw, object_pairs_hook=pairs)
        assert policy["schema"] in {
            "hepta-reviewed-lock-policy-v1",
            "hepta-reviewed-lock-policy-v2",
        }
        report["policy"] = pin(policy_raw)
        report["sourceManifests"] = []
        for spec in policy["reviewedLocalPackages"]["manifestPins"]:
            relative = Path(spec["path"])
            assert not relative.is_absolute() and ".." not in relative.parts
            raw = read_regular(source / relative, 1024 * 1024)
            expected = {key: spec[key] for key in ("bytes", "sha256", "gitBlob")}
            assert pin(raw) == expected, spec["path"]
            report["sourceManifests"].append({"path": spec["path"], **pin(raw)})
        before = read_regular(args.before, 4 * 1024 * 1024)
        after = read_regular(args.after, 4 * 1024 * 1024)
        assert pin(before) == policy["reviewedLocalPackages"]["beforeLock"]
        report["beforeLock"] = pin(before)
        report["afterLock"] = pin(after)
        if policy["schema"] == "hepta-reviewed-lock-policy-v1":
            report["cargoDelta"] = inspect_cargo_delta(before, after, policy)
        else:
            report["cargoDelta"] = inspect_reviewed_successor_delta(
                before, after, policy
            )
        metadata = read_regular(args.metadata, 256 * 1024 * 1024)
        report["metadata"] = inspect_locked_metadata(metadata, source, policy)
        report["success"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"success": report["success"], "report": str(args.output)}))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
