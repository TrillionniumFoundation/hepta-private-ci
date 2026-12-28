"""Generate source inventory, never runtime qualification or inferred ownership.

The existing registry checker remains the required gate. This optional view
joins its canonical registries with the exact-revision CI graph and the existing
HIA manifest admission. Historical Python/build scripts are read as data only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import posixpath
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path, PurePosixPath

from hepta_ci_dependencies import ExactTree, WORKSPACE, git, graph, matches
from hepta_module_registry import DEFAULT_CARGO_BINDINGS, DEFAULT_MODULES
from hepta_module_registry import load_cargo_bindings, load_module_registry
from hepta_module_source_roots import resolve_source_roots
from hepta_workspace_coverage_ownership import (
    PATH_OWNERSHIP,
    WORK_PACKAGES,
    ownership_coverage,
)

SCHEMA = "hepta.workspace-migration-coverage.v1"
TOOL_ROOT = Path(__file__).resolve().parents[1]


class Snapshot:
    """Materialize only admitted data inputs, retaining exact blob identities."""

    def __init__(self, tree: ExactTree, destination: Path):
        self.tree, self.root, self.inputs = tree, destination, {}
        self.symlinks = set()
        self.directories = set()
        for record in git(tree.root, "ls-tree", "-r", "-z", tree.revision).split(b"\0"):
            if not record:
                continue
            header, raw_path = record.split(b"\t", 1)
            path = raw_path.decode("utf-8")
            if header.startswith(b"120000 "):
                self.symlinks.add(path)
            self.directories.update(str(p) for p in PurePosixPath(path).parents)

    def path(self, relative: str) -> Path:
        if (
            not isinstance(relative, str)
            or not relative
            or any(x in relative for x in ("\\", "\0", ":"))
            or any(p in ("", ".", "..") for p in relative.split("/"))
            or PurePosixPath(relative).is_absolute()
        ):
            raise ValueError(f"non-canonical inventory path: {relative!r}")
        if any(
            p in self.symlinks
            for p in [relative, *(str(p) for p in PurePosixPath(relative).parents)]
        ):
            raise ValueError(f"symlink inventory input: {relative}")
        return self.root / relative

    def copy(self, relative: str) -> bytes:
        path = self.path(relative)
        payload = self.tree.read(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        self.inputs[relative] = {
            "path": relative,
            "blob": self.tree.entries[relative][1],
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
        }
        return payload

    def directory(self, relative: str) -> None:
        path = self.path(relative)
        if relative in self.tree.entries:
            raise ValueError(f"source root is not a directory: {relative}")
        if relative in self.directories:
            path.mkdir(parents=True, exist_ok=True)

    def sources(self, modules: list[dict]) -> dict[str, list[str]]:
        for module in modules:
            for binding in module.get("rootBindings", []):
                relative = binding["path"]
                self.directory(relative)
                alias_path = relative + "/BINDING.json"
                if alias_path in self.tree.entries:
                    alias = json.loads(self.copy(alias_path))
                    self.directory(alias["implementation_root"])
                    nested = alias["implementation_root"] + "/BINDING.json"
                    if nested in self.tree.entries:
                        self.copy(nested)
                    for source in alias.get("source_evidence_paths", []):
                        self.copy(source)
        return {m["id"]: resolve_source_roots(self.root, m) for m in modules}


def native_selection(snapshot: Snapshot) -> tuple[dict | None, list[dict], object]:
    """Run the current admission code against immutable materialized inputs."""
    paths = ("hia/toolchain.json", "hia/joint_module_roles.json")
    present = [p in snapshot.tree.entries for p in paths]
    if not any(present):
        return None, [], None
    if not all(present):
        raise ValueError("incomplete HIA manifest inventory")
    snapshot.copy(paths[0])
    roles = json.loads(snapshot.copy(paths[1]))
    rows = roles["modules"] + roles.get("platform_components", [])
    inputs = {row["hia_source"] for row in rows}
    inputs.update(p for row in rows for p in row.get("additional_sources", {}))
    inputs.update(
        "hia/tests/" + row["raw_abi_gate"] for row in rows if "raw_abi_gate" in row
    )
    if "hia/cargo_build.rs" in snapshot.tree.entries:
        inputs.add("hia/cargo_build.rs")
    for path in sorted(inputs):
        snapshot.copy(path)
    # Load the installed generator's code, never Python supplied by COMMIT.
    sys.path.insert(0, str(TOOL_ROOT / "hia"))
    try:
        spec = importlib.util.spec_from_file_location(
            "_workspace_coverage_validate", TOOL_ROOT / "hia/validate.py"
        )
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        from consumer_manifest import feature_closure

        return validator.manifest(snapshot.root), rows, feature_closure
    finally:
        sys.path.pop(0)


def workspace_coverage(
    root: Path, revision: str, *, modules_path: Path = DEFAULT_MODULES
) -> dict:
    """Return all effective members, without changing registry or CI policy."""
    try:
        with (
            ExactTree(root, revision) as tree,
            tempfile.TemporaryDirectory(
                prefix="hepta-workspace-coverage-"
            ) as temporary,
        ):
            if git(root, "cat-file", "-t", revision).strip() != b"commit":
                raise ValueError("workspace coverage requires an exact commit")
            dependency_graph = graph(root, revision)
            snapshot = Snapshot(tree, Path(temporary))
            snapshot.copy(modules_path.as_posix())
            if DEFAULT_CARGO_BINDINGS.as_posix() in tree.entries:
                snapshot.copy(DEFAULT_CARGO_BINDINGS.as_posix())
            for path in sorted(tree.entries):
                if path.startswith(WORKSPACE + "/") and PurePosixPath(path).name in (
                    "Cargo.toml",
                    "build.rs",
                ):
                    snapshot.copy(path)
            # The CI graph may include explicitly declared path dependencies
            # outside codex-rs; they are graph owners, not workspace members.
            for folder in dependency_graph.owners:
                path = folder + "/Cargo.toml"
                if path not in snapshot.inputs:
                    snapshot.copy(path)
            modules = load_module_registry(snapshot.root / modules_path)
            by_id = {m["id"]: m for m in modules}
            bindings = load_cargo_bindings(snapshot.root)
            sources = snapshot.sources(modules)
            native, role_rows, feature_closure = native_selection(snapshot)
            consumers = {c["package"]: c for c in native["owners"]} if native else {}
            owners = {c["package"]: c for c in native["link_owners"]} if native else {}
            workspace = tomllib.loads(
                (snapshot.root / WORKSPACE / "Cargo.toml").read_text()
            )
            explicit = [
                posixpath.normpath(WORKSPACE + "/" + p)
                for p in workspace["workspace"].get("members", [])
            ]
            if "package" in workspace:
                explicit.append(WORKSPACE)
            rows = []
            for folder, package in sorted(dependency_graph.owners.items()):
                if package not in dependency_graph.targets:
                    continue
                declared = bindings.get(folder, [])
                status = (
                    "unbound"
                    if not declared
                    else "ambiguous"
                    if len(declared) != 1
                    else "unknown-module"
                    if declared[0] not in by_id
                    else "bound"
                )
                cargo = tomllib.loads(
                    (snapshot.root / folder / "Cargo.toml").read_text()
                )
                features = cargo.get("features", {})
                defaults = (
                    feature_closure(cargo, "default")
                    if feature_closure and "default" in features
                    else set()
                )
                rows.append(
                    {
                        "package": package,
                        "path": folder,
                        "membership": "explicit"
                        if any(matches(folder, p) for p in explicit)
                        else "automatic",
                        "canonicalBinding": {
                            "status": status,
                            "modules": sorted(declared),
                        },
                        "sourceEvidence": [
                            {"module": module, "path": source}
                            for module, roots in sorted(sources.items())
                            for source in roots
                            if source == folder or source.startswith(folder + "/")
                        ],
                        "hia": {
                            "declaresFeature": "hia-native" in features,
                            "localDefaultEnablesFeature": "hia-native" in defaults
                            if native
                            else None,
                            "consumerModules": consumers.get(package, {}).get(
                                "modules", []
                            ),
                            "linkOwnerModules": owners.get(package, {}).get(
                                "modules", []
                            ),
                            "apiLinkOnlyModules": sorted(
                                r["module"]
                                for r in role_rows
                                if any(
                                    p["package"] == package
                                    for p in r.get("api_link_only_packages", [])
                                )
                            ),
                        },
                        "qualification": {
                            "status": "unknown",
                            "installedRuntime": "unknown",
                            "oldLanguageRetirement": "unknown",
                        },
                    }
                )
            ownership = ownership_coverage(snapshot, modules, rows)
            paths = {r["path"] for r in rows}
            count = lambda predicate: sum(bool(predicate(r)) for r in rows)
            code = {
                Path(__file__),
                TOOL_ROOT / "scripts/hepta_module_registry.py",
                TOOL_ROOT / "scripts/hepta_ci_dependencies.py",
                TOOL_ROOT / "scripts/hepta_module_source_roots.py",
                TOOL_ROOT / "scripts/hepta_workspace_coverage_ownership.py",
                TOOL_ROOT / "scripts/hepta-docs.py",
                TOOL_ROOT / "scripts/hepta_metadata.py",
                TOOL_ROOT / "scripts/hepta_workflow_commands.py",
                TOOL_ROOT / "hia/validate.py",
                TOOL_ROOT / "hia/consumer_manifest.py",
                TOOL_ROOT / "hia/platform_manifest.py",
            }
            return {
                "schema": SCHEMA,
                "status": "inventory-only",
                "source": {
                    "commit": revision,
                    "tree": git(root, "rev-parse", revision + "^{tree}")
                    .decode()
                    .strip(),
                },
                "scope": {
                    "workspace": WORKSPACE,
                    "ownershipSource": DEFAULT_CARGO_BINDINGS.as_posix(),
                    "namespaceOwnershipSource": PATH_OWNERSHIP,
                    "deliveryOwnershipSource": WORK_PACKAGES,
                    "unknownPolicy": "Missing explicit ownership and qualification remain unknown/open.",
                    "sourceEvidenceIsOwnership": False,
                    "selectionIsQualification": False,
                    "localDefaultIsInstalledProduct": False,
                    "inputScope": "Materialized admission inputs are listed; CI source discovery uses the complete exact Git tree.",
                    "excludes": [
                        "other workspaces",
                        "non-Cargo applications and SDKs",
                        "scripts and packaging",
                        "third-party runtime qualification",
                    ],
                },
                "summary": {
                    "canonicalModules": len(modules),
                    "workspaceMembers": len(rows),
                    "explicitMembers": count(lambda r: r["membership"] == "explicit"),
                    "automaticMembers": count(lambda r: r["membership"] == "automatic"),
                    "explicitlyBoundMembers": count(
                        lambda r: r["canonicalBinding"]["status"] == "bound"
                    ),
                    "unboundMembers": count(
                        lambda r: r["canonicalBinding"]["status"] == "unbound"
                    ),
                    "explicitBoundMembers": count(
                        lambda r: (
                            r["membership"] == "explicit"
                            and r["canonicalBinding"]["status"] == "bound"
                        )
                    ),
                    "explicitUnboundMembers": count(
                        lambda r: (
                            r["membership"] == "explicit"
                            and r["canonicalBinding"]["status"] == "unbound"
                        )
                    ),
                    "unresolvedBindingMembers": count(
                        lambda r: (
                            r["canonicalBinding"]["status"]
                            in ("ambiguous", "unknown-module")
                        )
                    ),
                    "nativeConsumerMembers": count(lambda r: r["package"] in consumers),
                    "nativeLinkOwnerMembers": count(lambda r: r["package"] in owners),
                    "declaresNativeFeature": count(
                        lambda r: r["hia"]["declaresFeature"]
                    ),
                    "localDefaultEnablesNative": count(
                        lambda r: r["hia"]["localDefaultEnablesFeature"]
                    )
                    if native
                    else None,
                },
                "canonicalModules": [
                    {
                        k: m.get(k)
                        for k in ("id", "owner", "deputy", "bootstrapWorkPackage")
                    }
                    for m in sorted(modules, key=lambda m: m["id"])
                ],
                "bindingsOutsideWorkspace": [
                    {"path": p, "modules": sorted(ms)}
                    for p, ms in sorted(bindings.items())
                    if p not in paths
                ],
                "nativeSelection": {
                    "status": "manifest-admitted" if native else "unknown",
                    "target": native["lock"]["target"] if native else None,
                    "pureModules": native["module_count"] if native else None,
                    "platformComponents": native["platform_components"]
                    if native
                    else [],
                    "consumers": list(consumers.values()),
                    "linkOwners": list(owners.values()),
                    "runtimeCallerEvidence": [
                        {
                            "module": r["module"],
                            "role": r["role"],
                            "apiLinkOnlyPackages": r.get("api_link_only_packages", []),
                            "evidence": r.get(
                                "product_runtime_caller_evidence", {"status": "unknown"}
                            ),
                        }
                        for r in sorted(role_rows, key=lambda r: r["module"])
                    ],
                },
                "dependencyGraph": {
                    "conservative": dependency_graph.conservative,
                    "opaqueInputConsumers": sorted(
                        dependency_graph.opaque_input_consumers
                    ),
                    "edges": [
                        {"dependency": d, "consumer": c, "testOnly": dev}
                        for d, c, dev in sorted(dependency_graph.edges)
                    ],
                    "nonMemberOwners": [
                        {"path": p, "package": n}
                        for p, n in sorted(dependency_graph.owners.items())
                        if p not in paths
                    ],
                },
                "inputs": [snapshot.inputs[p] for p in sorted(snapshot.inputs)],
                "generatorInputs": [
                    {
                        "path": p.relative_to(TOOL_ROOT).as_posix(),
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    }
                    for p in sorted(code)
                ],
                "packages": rows,
                "ownership": ownership,
            }
    except (subprocess.CalledProcessError, KeyError, TypeError) as error:
        raise ValueError(
            f"cannot construct exact workspace coverage: {error}"
        ) from error
