#!/usr/bin/env python3
"""Seal an already committed Synapse input tree; never rewrite its dependency graph."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import time
import tomllib


SCHEMA = "hepta.synapse.source16d-source-candidate.v1"
RECIPE = (
    "codex-rs/hepta-matrixd/tests/fixtures/source16d_v1/linux_synapse/CURRENT_SOURCE_POLICY.json"
)
POLICIES = (
    "codex-rs/deny.toml",
    ".github/workflows/cargo-deny.yml",
    "scripts/cargo_deny_diagnostics.py",
)
LOCKS = ("codex-rs/Cargo.lock", "MODULE.bazel.lock")
ARTIFACTS = (
    "candidate.patch",
    "source.patch",
    "recipe.json",
    "integration.json",
    "source-files.json",
    "metadata.json",
)
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX256 = re.compile(r"[0-9a-f]{64}\Z")


def require(value, message):
    if not value:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON field")
        result[key] = value
    return result


def read_json(path, expected_sha=None):
    raw = path.read_bytes()
    if expected_sha is not None:
        require(
            hashlib.sha256(raw).hexdigest() == expected_sha,
            "JSON bytes differ from their bound digest",
        )
    return json.loads(raw, object_pairs_hook=unique_object)


def relative(name):
    require(isinstance(name, str) and bool(name), "Empty source path")
    path = PurePosixPath(name)
    require(
        not path.is_absolute()
        and path.as_posix() == name
        and ".." not in path.parts
        and "\\" not in name
        and ":" not in name
        and not any(ord(c) < 32 or ord(c) == 127 for c in name),
        "Noncanonical source path",
    )
    return name


def physical(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "Expected absolute path")
    require(str(path) == path.as_posix(), "Noncanonical absolute path")
    for item in (path, *path.parents):
        require(not item.is_symlink(), "Symlink in artifact authority")
    return path


def regular(root, name):
    path = physical(root / relative(name))
    require(stat.S_ISREG(path.lstat().st_mode), "Expected regular artifact")
    return path


def checksum(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def describe(root, names):
    result = {}
    for name in sorted(names):
        path = regular(root, name)
        result[name] = {"bytes": path.stat().st_size, "sha256": checksum(path)}
    return result


def write_bytes(path, data):
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def check_checkout(runner, source):
    require(
        isinstance(source, str) and HEX40.fullmatch(source), "Exact source SHA required"
    )
    require(
        runner.text("source-head", ["git", "rev-parse", "HEAD"]) == source,
        "Checkout HEAD differs from producer source",
    )
    require(
        not runner.text(
            "source-clean",
            [
                "git",
                "status",
                "--porcelain=v1",
                "--untracked-files=all",
                "--ignored=matching",
            ],
        ),
        "Source has changed, untracked or ignored inputs",
    )
    return runner.text("source-tree", ["git", "rev-parse", "HEAD^{tree}"])


def source_files(runner, source):
    """Match every tracked byte and Git mode to HEAD, including all live vendor files."""
    rows = runner.text(
        "full-source-tree", ["git", "ls-tree", "-r", "--full-tree", "-z", source]
    ).split("\0")
    result = {}
    for row in rows:
        if not row:
            continue
        header, name = row.split("\t", 1)
        mode, kind, oid = header.split()
        relative(name)
        require(
            name not in result and kind == "blob" and HEX40.fullmatch(oid),
            "Duplicate, submodule or invalid source entry",
        )
        require(mode in {"100644", "100755", "120000"}, "Unsupported Git source mode")
        path = runner.root / name
        # A tracked final symlink is data; none of its parent directories may redirect IO.
        physical(path.parent)
        before = path.lstat()
        if mode == "120000":
            require(stat.S_ISLNK(before.st_mode), "Tracked link became a regular file")
            raw = os.fsencode(os.readlink(path))
            resolved = path.resolve(strict=True)
            require(
                resolved.is_relative_to(runner.root) and resolved.is_file(),
                "Tracked source link escapes the committed checkout",
            )
        else:
            require(
                stat.S_ISREG(before.st_mode) and not path.is_symlink(),
                "Tracked file changed type",
            )
            require(
                stat.S_IMODE(before.st_mode) == int(mode[-3:], 8),
                "Tracked executable mode differs",
            )
            raw = path.read_bytes()
        after = path.lstat()
        require(
            (
                before.st_dev,
                before.st_ino,
                before.st_size,
                before.st_mtime_ns,
                before.st_ctime_ns,
                before.st_mode,
            )
            == (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
                after.st_ctime_ns,
                after.st_mode,
            ),
            "Source changed while reading",
        )
        actual_oid = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        require(actual_oid == oid, "Source bytes differ from committed Git blob")
        result[name] = {
            "mode": mode,
            "git_blob": oid,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    require(bool(result), "Empty committed source inventory")
    return result


def load_recipe(root):
    recipe = read_json(regular(root, RECIPE))
    require(
        set(recipe)
        == {
            "schema",
            "expected_packages",
            "forbidden_packages",
            "workspace_features",
            "qualification",
        },
        "Unexpected current-source policy fields",
    )
    require(
        recipe["schema"] == "hepta.synapse.current-source-policy.v1",
        "Unknown current-source policy",
    )
    require(
        recipe["qualification"] == "source_and_locked_graph_only",
        "Source policy cannot grant native qualification",
    )
    require(
        isinstance(recipe["expected_packages"], list) and recipe["expected_packages"],
        "Missing dependency source decisions",
    )
    names = set()
    for package in recipe["expected_packages"]:
        require(
            set(package)
            == {"name", "version", "source", "manifest_path", "required_features"},
            "Unexpected package policy",
        )
        require(package["name"] not in names, "Duplicate expected package")
        names.add(package["name"])
        require(package["source"] in {"registry", "path"}, "Invalid source kind")
        require(
            isinstance(package["version"], str) and package["version"],
            "Missing package version",
        )
        features = package["required_features"]
        require(
            isinstance(features, list)
            and len(set(features)) == len(features)
            and all(isinstance(x, str) and x for x in features),
            "Features must be an explicit nonduplicate string list",
        )
        if package["source"] == "path":
            relative(package["manifest_path"])
            require(
                package["manifest_path"].endswith("/Cargo.toml"),
                "Path package needs its exact manifest",
            )
        else:
            require(
                package["manifest_path"] is None,
                "Registry package cannot redirect path",
            )
    forbidden = recipe["forbidden_packages"]
    require(
        isinstance(forbidden, list)
        and len(set(forbidden)) == len(forbidden)
        and all(isinstance(x, str) and x for x in forbidden),
        "Invalid forbidden set",
    )
    require(not names.intersection(forbidden), "Conflicting source policy")
    require(
        recipe["workspace_features"]
        == {
            "codex-hepta-matrixd": ["real-synapse-e2e", "source16d-v1"],
            "codex-hepta-matrix-sdk": ["qualification-failpoints", "source16d-v1"],
        },
        "Native test feature contract differs",
    )
    return recipe


def validate_graph(root, recipe, metadata):
    """Check the actual locked graph, all local manifests, and selected feature contracts."""
    require(
        metadata.get("version") == 1 and isinstance(metadata.get("resolve"), dict),
        "Complete Cargo metadata graph required",
    )
    locked = tomllib.loads(regular(root, LOCKS[0]).read_text())["package"]
    lock_by_key = {}
    for item in locked:
        key = (item["name"], item["version"], item.get("source"))
        require(key not in lock_by_key, "Duplicate locked package identity")
        lock_by_key[key] = item
    packages = metadata["packages"]
    by_id = {}
    producer_workspace = Path(metadata["workspace_root"])
    require(
        producer_workspace.is_absolute() and producer_workspace.name == "codex-rs",
        "Unexpected producer Cargo workspace",
    )
    producer_root = producer_workspace.parent
    manifest_paths = set()
    for item in packages:
        key = (item["name"], item["version"], item.get("source"))
        require(
            key in lock_by_key and item["id"] not in by_id,
            "Metadata package does not match unique lock identity",
        )
        by_id[item["id"]] = item
        if item.get("source") is None:
            manifest = Path(item["manifest_path"])
            require(
                manifest.is_relative_to(producer_root),
                "Path package escapes the producer checkout",
            )
            name = relative(manifest.relative_to(producer_root).as_posix())
            manifest_paths.add(name)
            regular(root, name)
    require(
        len(by_id) == len(packages) and bool(packages),
        "Empty or duplicate package graph",
    )
    nodes = {}
    for node in metadata["resolve"]["nodes"]:
        require(
            node["id"] in by_id and node["id"] not in nodes,
            "Unresolved or duplicate graph node",
        )
        require(
            isinstance(node["features"], list)
            and all(isinstance(x, str) for x in node["features"]),
            "Malformed effective features",
        )
        require(
            all(dep in by_id for dep in node["dependencies"]),
            "Graph dependency names an absent package",
        )
        nodes[node["id"]] = node
    require(
        set(metadata["workspace_members"]) <= by_id.keys()
        and set(metadata["workspace_members"]) <= nodes.keys(),
        "Workspace member missing from actual graph",
    )
    forbidden = set(recipe["forbidden_packages"])
    require(
        not forbidden.intersection(x["name"] for x in locked)
        and not forbidden.intersection(x["name"] for x in packages),
        "Retired forbidden package reappeared",
    )
    for expected in recipe["expected_packages"]:
        found = [p for p in packages if p["name"] == expected["name"]]
        matches = [p for p in locked if p["name"] == expected["name"]]
        require(
            len(found) == len(matches) == 1
            and found[0]["version"] == matches[0]["version"] == expected["version"],
            "Expected exactly one reviewed dependency version",
        )
        package = found[0]
        sources = [package.get("source"), matches[0].get("source")]
        if expected["source"] == "path":
            require(
                sources == [None, None] and matches[0].get("checksum") is None,
                "Reviewed local implementation was not selected",
            )
            selected = (
                Path(package["manifest_path"]).relative_to(producer_root).as_posix()
            )
            require(
                selected == expected["manifest_path"],
                "Path dependency selected another implementation",
            )
        else:
            require(
                all(isinstance(x, str) and x.startswith("registry+") for x in sources)
                and isinstance(matches[0].get("checksum"), str)
                and HEX256.fullmatch(matches[0]["checksum"]),
                "Reviewed registry package/checksum is absent",
            )
        require(
            package["id"] in nodes
            and set(expected["required_features"])
            <= set(nodes[package["id"]]["features"]),
            "Required effective dependency feature is missing",
        )
    for name, features in recipe["workspace_features"].items():
        found = [p for p in packages if p["name"] == name]
        require(
            len(found) == 1
            and found[0]["id"] in metadata["workspace_members"]
            and set(features) <= set(nodes[found[0]["id"]]["features"]),
            "Required real Synapse workspace feature is missing",
        )
    return sorted(manifest_paths)


def verify_tree(runner, record, recipe):
    runner.record["original_dependency_policy_unchanged"] = False
    runner.save()
    tree = check_checkout(runner, record["source_commit"])
    require(tree == record["source_tree"], "Committed candidate tree changed")
    require(
        describe(runner.root, POLICIES) == record["policy_inputs"],
        "Dependency policy or scan scope changed",
    )
    require(
        describe(runner.root, LOCKS) == record["lock_inputs"],
        "Committed Cargo/Bazel lock changed",
    )
    require(
        checksum(regular(runner.root, RECIPE)) == record["recipe_sha256"],
        "Current source policy changed",
    )
    require(
        source_files(runner, record["source_commit"]) == record["files"],
        "Complete source or vendor inventory changed",
    )
    runner.record["original_dependency_policy_unchanged"] = True
    runner.save()


def load_candidate(runner, artifact, expected_result, expected_source):
    artifact = physical(artifact)
    require(
        isinstance(expected_result, str) and HEX256.fullmatch(expected_result),
        "Candidate RESULT differs from the independent producer hash",
    )
    record = read_json(regular(artifact, "RESULT.json"), expected_result)
    require(
        record.get("schema") == SCHEMA
        and record.get("status") == "candidate_generated",
        "Artifact is not a current-source candidate",
    )
    require(
        record.get("source_commit") == expected_source
        and record.get("source_mode") == "integrated"
        and record.get("changed_paths") == []
        and record.get("original_dependency_policy_unchanged") is True
        and record.get("promotion_allowed") is False,
        "Candidate source, empty-delta or policy contract differs",
    )
    for name in ("github_run_id", "github_run_attempt"):
        if os.environ.get(name.upper()):
            require(
                record.get(name) == os.environ[name.upper()],
                "Candidate came from another workflow run/attempt",
            )
    recipe = load_recipe(runner.root)
    require(
        checksum(regular(runner.root, RECIPE)) == record["recipe_sha256"],
        "Producer and consumer source policy differ",
    )
    require(
        set(record["artifacts"]) == set(ARTIFACTS)
        and describe(artifact, ARTIFACTS) == record["artifacts"],
        "Complete candidate artifact set or bytes differ",
    )
    require(
        (artifact / "recipe.json").read_bytes()
        == regular(runner.root, RECIPE).read_bytes(),
        "Copied source policy differs",
    )
    require(
        (artifact / "candidate.patch").read_bytes() == b""
        and (artifact / "source.patch").read_bytes() == b"",
        "Current-source producer cannot carry an implicit patch",
    )
    require(
        read_json(artifact / "source-files.json") == record["files"],
        "Complete source inventory artifact differs",
    )
    integration = {
        "schema": "hepta.synapse.committed-source.v1",
        "source_commit": record["source_commit"],
        "source_tree": record["source_tree"],
        "recipe_sha256": record["recipe_sha256"],
        "policy_inputs": record["policy_inputs"],
        "lock_inputs": record["lock_inputs"],
        "promotion_allowed": False,
    }
    require(
        read_json(artifact / "integration.json") == integration
        and record["integration"]
        == {
            "manifest_sha256": record["artifacts"]["integration.json"]["sha256"],
            "source_policy_path": RECIPE,
        },
        "Committed source provenance differs",
    )
    metadata = read_json(
        artifact / "metadata.json", record["artifacts"]["metadata.json"]["sha256"]
    )
    actual = [x for x in record["commands"] if x["label"] == "locked-metadata"]
    require(
        len(actual) == 1
        and actual[0]["exit_code"] == 0
        and actual[0]["arguments"]
        == metadata_arguments(Path(metadata["workspace_root"]).parent)
        and actual[0]["tool"] == record["tools"]["cargo"]
        and {key: actual[0]["stdout"][key] for key in ("bytes", "sha256")}
        == record["artifacts"]["metadata.json"]
        and actual[0]["tools_unchanged"] is True,
        "Metadata is not bound to the one successful producer invocation",
    )
    validate_graph(runner.root, recipe, metadata)
    return record, recipe


def restore_candidate(runner, artifact, expected_result, expected_source):
    check_checkout(runner, expected_source)
    record, recipe = load_candidate(runner, artifact, expected_result, expected_source)
    verify_tree(runner, record, recipe)
    runner.record.update(
        candidate_result_sha256=expected_result,
        recipe_sha256=record["recipe_sha256"],
        candidate_patch_sha256=record["artifacts"]["candidate.patch"]["sha256"],
        source_mode="integrated",
        source_tree=record["source_tree"],
        integration=record["integration"],
    )
    runner.save()
    return record, recipe


def metadata_arguments(root):
    return [
        "metadata",
        "--manifest-path",
        str(root / "codex-rs/Cargo.toml"),
        "--locked",
        "--format-version",
        "1",
        "--features",
        "codex-hepta-matrixd/real-synapse-e2e,codex-hepta-matrixd/source16d-v1",
    ]


def compiler_config_inputs(root):
    """Retain the old explicit compiler-override refusal; do not read credentials."""
    cargo_home = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
    names = [
        root / ".cargo/config",
        root / ".cargo/config.toml",
        root / "codex-rs/.cargo/config",
        root / "codex-rs/.cargo/config.toml",
        cargo_home / "config",
        cargo_home / "config.toml",
    ]
    inputs = {}
    forbidden = {
        "RUSTC",
        "RUSTC_WRAPPER",
        "RUSTC_WORKSPACE_WRAPPER",
        "CARGO_BUILD_RUSTC",
        "CARGO_BUILD_RUSTC_WRAPPER",
        "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
    }
    for path in names:
        if not path.exists():
            require(not path.is_symlink(), "Dangling Cargo configuration")
            continue
        path = physical(path)
        value = tomllib.loads(path.read_text())
        require(
            not any(
                key in value.get("build", {})
                for key in ("rustc", "rustc-wrapper", "rustc-workspace-wrapper")
            )
            and not forbidden.intersection(value.get("env", {})),
            "Cargo configuration overrides the bound compiler",
        )
        inputs[str(path)] = describe(path.parent, (path.name,))[path.name]
    return inputs


class Recorder:
    def __init__(self, root, output, tools):
        self.root, self.output = physical(root), physical(output)
        require(
            self.root.is_dir() and not self.output.is_relative_to(self.root),
            "Evidence must be outside the source checkout",
        )
        self.output.mkdir(mode=0o700, exist_ok=False)
        self.tools = tools
        self.tool_inputs = {
            name: {"path": str(path), **describe(path.parent, (path.name,))[path.name]}
            for name, path in tools.items()
        }
        for name in (
            "RUSTC",
            "RUSTDOC",
            "RUSTC_WRAPPER",
            "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_BUILD_RUSTC",
            "CARGO_BUILD_RUSTC_WRAPPER",
            "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
            "RUSTFLAGS",
            "CARGO_ENCODED_RUSTFLAGS",
            "LD_PRELOAD",
            "LD_LIBRARY_PATH",
        ):
            require(name not in os.environ, "Inherited compiler/loader override")
        require(
            not any(
                name.startswith("CARGO_PROFILE_")
                or (
                    name.startswith("CARGO_TARGET_")
                    and name.endswith(("_RUSTFLAGS", "_LINKER"))
                )
                for name in os.environ
            ),
            "Inherited compiler/loader override",
        )
        self.env = {
            **os.environ,
            "RUSTUP_TOOLCHAIN": "1.96.0",
            "RUSTC": str(tools["rustc"]),
            "CARGO_TARGET_DIR": str(self.output / "target"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_OPTIONAL_LOCKS": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        self.record = {
            "schema": SCHEMA,
            "status": "running",
            "commands": [],
            "promotion_allowed": False,
            "source_mode": "integrated",
            "changed_paths": [],
            "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "tools": self.tool_inputs,
            "original_dependency_policy_unchanged": False,
            "qualification": "Source and locked graph only; no Cargo build, Bazel or native test.",
            "compiler_config_inputs": compiler_config_inputs(self.root),
        }
        self.save()

    def save(self):
        path = self.output / "RESULT.tmp"
        with path.open("wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(
                (json.dumps(self.record, indent=2, sort_keys=True) + "\n").encode()
            )
            stream.flush()
            os.fsync(stream.fileno())
        path.replace(self.output / "RESULT.json")
        fd = os.open(self.output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def run(self, label, command):
        require(re.fullmatch(r"[a-z0-9-]+", label), "Invalid producer command label")
        tool, *arguments = command
        require(tool in self.tools, "Unbound producer tool")
        require(
            compiler_config_inputs(self.root) == self.record["compiler_config_inputs"],
            "Compiler configuration changed since binding",
        )
        paths = [self.tools[tool], self.tools["rustc"]]
        before = {str(p): describe(p.parent, (p.name,))[p.name] for p in paths}
        for name in (tool, "rustc"):
            original = self.tool_inputs[name]
            require(
                before[str(self.tools[name])]
                == {key: original[key] for key in ("bytes", "sha256")},
                "Producer tool changed since binding",
            )
        number = len(self.record["commands"])
        stdout = self.output / f"{number:03d}-{label}.stdout"
        stderr = self.output / f"{number:03d}-{label}.stderr"
        row = {
            "label": label,
            "tool": self.tool_inputs[tool],
            "arguments": arguments,
            "cwd": str(self.root),
            "exit_code": None,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "timeout_seconds": 600,
        }
        self.record["commands"].append(row)
        self.save()
        started = time.monotonic()
        try:
            with stdout.open("xb") as out, stderr.open("xb") as err:
                result = subprocess.run(
                    [str(self.tools[tool]), *arguments],
                    cwd=self.root,
                    env=self.env,
                    stdout=out,
                    stderr=err,
                    timeout=600,
                )
                row["exit_code"] = result.returncode
        finally:
            row["wall_seconds"] = time.monotonic() - started
            for key, path in (("stdout", stdout), ("stderr", stderr)):
                if path.exists():
                    row[key] = {
                        "path": path.name,
                        **describe(path.parent, (path.name,))[path.name],
                    }
            row["tools_unchanged"] = all(
                describe(p.parent, (p.name,))[p.name] == before[str(p)] for p in paths
            )
            self.save()
        require(
            row["exit_code"] == 0 and row["tools_unchanged"], "Producer command failed"
        )
        return row, stdout

    def text(self, label, command):
        _, path = self.run(label, command)
        return path.read_text().strip()


def generate(runner, expected_source):
    tree = check_checkout(runner, expected_source)
    recipe = load_recipe(runner.root)
    runner.record.update(
        source_commit=expected_source,
        source_tree=tree,
        recipe_sha256=checksum(regular(runner.root, RECIPE)),
        policy_inputs=describe(runner.root, POLICIES),
        lock_inputs=describe(runner.root, LOCKS),
        files=source_files(runner, expected_source),
    )
    runner.save()
    cargo_version = runner.text("cargo-version", ["cargo", "--version"])
    rustc_version = runner.text("rustc-version", ["rustc", "--version", "--verbose"])
    require(
        cargo_version.startswith("cargo 1.96.0 ")
        and "release: 1.96.0" in rustc_version.splitlines(),
        "Bound toolchain differs",
    )
    row, metadata = runner.run(
        "locked-metadata", ["cargo", *metadata_arguments(runner.root)]
    )
    validate_graph(runner.root, recipe, read_json(metadata))
    verify_tree(runner, runner.record, recipe)
    write_bytes(runner.output / "metadata.json", metadata.read_bytes())
    write_bytes(
        runner.output / "recipe.json", regular(runner.root, RECIPE).read_bytes()
    )
    write_bytes(runner.output / "candidate.patch", b"")
    write_bytes(runner.output / "source.patch", b"")
    write_json(runner.output / "source-files.json", runner.record["files"])
    write_json(
        runner.output / "integration.json",
        {
            "schema": "hepta.synapse.committed-source.v1",
            "source_commit": expected_source,
            "source_tree": tree,
            "recipe_sha256": runner.record["recipe_sha256"],
            "policy_inputs": runner.record["policy_inputs"],
            "lock_inputs": runner.record["lock_inputs"],
            "promotion_allowed": False,
        },
    )
    runner.record["artifacts"] = describe(runner.output, ARTIFACTS)
    runner.record["integration"] = {
        "manifest_sha256": runner.record["artifacts"]["integration.json"]["sha256"],
        "source_policy_path": RECIPE,
    }
    verify_tree(runner, runner.record, recipe)
    runner.record["status"] = "candidate_generated"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-source", required=True)
    for tool in ("git", "cargo", "rustc"):
        parser.add_argument("--" + tool, type=Path, required=True)
    args = parser.parse_args()
    tools = {name: physical(getattr(args, name)) for name in ("git", "cargo", "rustc")}
    for path in tools.values():
        require(path.is_file() and os.access(path, os.X_OK), "Tool is not executable")
    runner = Recorder(args.repository, args.output, tools)
    try:
        generate(runner, args.expected_source)
    except BaseException as error:
        runner.record.update(
            status="failed", error_type=type(error).__name__, error=str(error)
        )
        raise
    finally:
        runner.save()
    print(
        json.dumps(
            {
                "source_commit": runner.record["source_commit"],
                "result_sha256": checksum(runner.output / "RESULT.json"),
                "status": runner.record["status"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
