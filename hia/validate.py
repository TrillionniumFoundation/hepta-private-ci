#!/usr/bin/env python3
"""Validate the current HIA migration on Linux x86-64 with Python 3.11+.

Example:
  python3 hia/validate.py --output /path/outside/checkout/new-run

HIA_SOURCE or --hepta-root may select an existing, exact, clean Hepta checkout.
Otherwise the locked revision is fetched into the new output directory. All
native/Cargo output, temporary files, reports and command logs stay outside the
source checkout. A failed stage does not suppress independent owner tests.
This gate covers the admitted owners and the ABI cases named in summary.json;
it does not transfer historical qualification or qualify the whole product.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires Python assertions; run without -O or PYTHONOPTIMIZE")

from agent_run_context_report import admit_report as admit_agent_run_context_report

import agentd_fixture_policy
import agentd_test_support
import app_server_fixture_policy
import app_server_test_support
import core_test_support
import core_runtime_workspace as core_workspace
import artifact_fixture_policy
import exec_server_version_support
from consumer_manifest import select_consumers
from local_numeric_manifest import local_numeric_entries
from python_consumer_manifest import python_consumer
from crash_fixture_policy import admit_result, has_fixture, native_feature_arguments, prepare_selection
import memory_fixture_policy
import native_source_preparation as source_preparation
import supervisor_fixture_policy
import supervisor_test_support
from platform_manifest import native_links, platform_entries
from runtime_test_support import (admit_codex_cli, owner_dependencies, owner_environment,
                                  prepare_codex_cli, prepare_runtime_support)
from validation_paths import create_validation_temporary_directory
import validation_matrix
import target_provenance
import original_sha2_custody
import joint_action_table_inputs
import qualification_custody as custody
import qualification_transport as transport
import consumer_qualification as qualification
import sqlite_durable_session_v6_ci as sqlite_v6
import sqlite_durable_session_v6_runtime as sqlite_v6_runtime
import sqlite_owned_resource_v7_ci as sqlite_v7
import patch_application_ci as application
import patch_application_public_ci as application_public


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def source_state(repo):
    state = {"revision": git(repo, "rev-parse", "HEAD"),
             "tree": git(repo, "rev-parse", "HEAD^{tree}"),
             "status": git(repo, "status", "--porcelain", "--untracked-files=normal")}
    require(not state["status"], "source checkout must be clean; commit changes before validation")
    return state


def manifest(repo):
    """Derive test selection from the manifest and cross-check actual link sites."""
    lock = json.loads((repo / "hia/toolchain.json").read_text())
    roles = json.loads((repo / "hia/joint_module_roles.json").read_text())
    require(lock["schema"] == "codex.hia.toolchain.v1", "unknown toolchain schema")
    require(roles["schema"] == "codex.hia.joint-module-roles.v1", "unknown roles schema")
    require(re.fullmatch(r"[0-9a-f]{40}", lock["revision"]), "toolchain requires an exact commit")
    require(lock["target"] == "x86_64-unknown-linux-gnu", "unsupported native target")
    modules = lock["modules"]
    rows = roles["modules"]
    require(modules and len(modules) == len(set(modules)), "empty or duplicate module inventory")
    require(len(rows) == len(modules) and {r["module"] for r in rows} == set(modules),
            "joint roles and locked modules differ")
    local_numeric = local_numeric_entries(repo, lock, roles)
    local_names = {item["module"] for item in local_numeric}
    platform_rows, platform_sources = platform_entries(repo, lock, roles)
    platform_names = [row["module"] for row in platform_rows]
    rows = [*rows, *platform_rows]
    owners, expected, sources, domain_abi = {}, {}, dict(platform_sources), []
    for row in roles.get("local_numeric_modules", []):
        sources[row["hia_source"]] = sha(repo / row["hia_source"])
    for relative in lock.get("local_numeric_toolchains", {}).values():
        sources["hia/" + relative] = sha(repo / "hia" / relative)
    cargo_rows, python_owners = [], []
    for row in rows:
        name = row["module"]
        require(re.fullmatch(r"[a-z0-9_]+", name), "invalid module name")
        require(row["hia_source"] == f"hia/{name}.hepta", f"source path differs: {name}")
        path = repo / row["hia_source"]
        sources[row["hia_source"]] = sha(path)
        require(sources[row["hia_source"]] == row["source_sha256"], f"source hash differs: {name}")
        profile = (lock[name + "_profile"] if name in platform_names else
                   lock.get("entry_profiles", {}).get(name, "borrowed-buffers-u32-v1"))
        require(row["entry_profile"] == profile, f"entry profile differs: {name}")
        if "raw_abi_gate" in row:
            require(row["raw_abi_gate"] == f"test_{name}_abi.py" and
                    (repo / "hia/tests" / row["raw_abi_gate"]).is_file(),
                    f"missing domain ABI gate: {name}")
            domain_abi.append(name)
        sites = row["production_link_sites"]
        require(len(sites) == len(set(sites)), f"duplicate link sites: {name}")
        require((row["role"] == "current_opt_in_production" and bool(sites))
                or (row["role"] == "retained_oracle_only" and not sites)
                or (name in local_names and not sites),
                f"unknown or inconsistent role: {name}")
        oracle_sites = row.get("oracle_link_sites", [])
        require(isinstance(oracle_sites, list) and
                len(oracle_sites) == len(set(oracle_sites)) and not set(sites) & set(oracle_sites),
                f"invalid oracle link sites: {name}")
        if oracle_sites:
            require(row["role"] == "retained_oracle_only" and
                    row.get("replacement") in modules and row["replacement"] != name,
                    f"oracle module lacks a current replacement: {name}")
            replacement = next(candidate for candidate in rows
                               if candidate["module"] == row["replacement"])
            require(replacement["role"] == "current_opt_in_production",
                    f"oracle replacement is not a production module: {name}")
        if row.get("consumer_runtime") == "python3":
            consumer, python_sources = python_consumer(repo, row)
            python_owners.append(consumer)
            sources.update(python_sources)
            continue
        require("consumer_runtime" not in row, f"unknown consumer runtime: {name}")
        if name in local_names:
            continue
        cargo_rows.append(row)
        for site in [*sites, *oracle_sites]:
            build = (repo / site).resolve(strict=True)
            require(build.is_relative_to(repo / "codex-rs") and build.name == "build.rs",
                    f"invalid production link site: {site}")
            expected.setdefault(site, set()).add(name)
    actual = {}
    for path in sorted((repo / "codex-rs").rglob("build.rs")):
        linked = native_links(path.read_text(), platform_names)
        if linked:
            require(len(linked) == len(set(linked)), f"duplicate native link: {path}")
            site = path.relative_to(repo).as_posix()
            actual[site] = set(linked)
            cargo = tomllib.loads(path.with_name("Cargo.toml").read_text())
            require("hia-native" in cargo.get("features", {}), f"missing feature: {site}")
            package = cargo["package"]["name"]
            require(package not in owners, f"duplicate owner package: {package}")
            owners[package] = {"package": package, "path": str(path.parent.relative_to(repo)),
                               "modules": sorted(linked)}
    require(actual == expected and owners, "manifest and actual native link sites differ")
    return {"lock": lock, "owners": select_consumers(repo, cargo_rows, owners),
            "local_numeric_qualifications": local_numeric,
            "python_owners": python_owners,
            "link_owners": [owners[p] for p in sorted(owners)],
            "domain_abi_modules": domain_abi,
            "source_hashes": sources, "module_count": len(modules),
            "platform_components": platform_names, "platform_count": len(platform_rows),
            "roles_sha256": sha(repo / "hia/joint_module_roles.json"),
            "sqlite_durable_session_v6": sqlite_v6.required(repo),
            "sqlite_owned_resource_v7": sqlite_v7.required(repo)}


def git_oracles(repo):
    """Expose immutable historical inputs for explicit setup; never fetch."""
    tree = ast.parse((repo / "hia/tests/test_responses_dispatch_abi.py").read_text())
    values = {n.targets[0].id: n.value.value for n in tree.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
    revision, path, digest = (values[key] for key in ("ORIGINAL", "OWNER", "OWNER_SHA"))
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "oracle revision must be an exact commit")
    require(re.fullmatch(r"[0-9a-f]{64}", digest), "oracle requires an exact SHA256")
    require(path.startswith("codex-rs/") and ".." not in Path(path).parts, "invalid oracle path")
    rows = [{"revision": revision, "path": path, "sha256": digest}]
    claim = repo / "hia/tests/operations_claim_transition_oracle.py"
    if claim.is_file():
        tree = ast.parse(claim.read_text())
        values = {n.targets[0].id: n.value.value for n in tree.body
                  if isinstance(n, ast.Assign) and len(n.targets) == 1
                  and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
        revision, tree, path, digest = (values[key] for key in ("REVISION", "TREE", "LOCK_PATH", "LOCK_SHA"))
        require(re.fullmatch(r"[0-9a-f]{40}", revision) and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original claim workspace requires exact commit and tree identities")
        require(path == "codex-rs/Cargo.lock" and re.fullmatch(r"[0-9a-f]{64}", digest),
                "original claim workspace requires an exact historical lock")
        rows.append({"revision": revision, "tree": tree, "path": path, "sha256": digest,
                     "workspace": "operations-claim"})
    ndu = repo / "hia/tests/ndu_fixed_oracle.py"
    if ndu.is_file():
        tree = ast.parse(ndu.read_text())
        values = {n.targets[0].id: n.value.value for n in tree.body
                  if isinstance(n, ast.Assign) and len(n.targets) == 1
                  and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
        revision, tree, path, digest = (values[key] for key in ("REVISION", "TREE", "LOCK_PATH", "LOCK_SHA"))
        require(re.fullmatch(r"[0-9a-f]{40}", revision) and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original NDU workspace requires exact commit and tree identities")
        require(path == "codex-rs/Cargo.lock" and re.fullmatch(r"[0-9a-f]{64}", digest),
                "original NDU workspace requires an exact historical lock")
        rows.append({"revision": revision, "tree": tree, "path": path, "sha256": digest,
                     "workspace": "ndu-fixed"})
    confidence = repo / "hia/tests/fixtures/memory_engram_confidence/source.json"
    if confidence.is_file():
        manifest = json.loads(confidence.read_text())
        require(manifest.get("schema") == "codex.hia.memory-engram-confidence-original-rust.v1",
                "original confidence source manifest schema differs")
        source = manifest["source_authority"]
        revision = source["revision"]
        require(re.fullmatch(r"[0-9a-f]{40}", revision),
                "original confidence source requires an exact commit")
        for authority, expected_path in (
                (source, "codex-rs/hepta-memory-retrieval/src/engram.rs"),
                (manifest["fixed_type_authority"], "codex-rs/hepta-types/src/fixed.rs")):
            require(authority["path"] == expected_path
                    and type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original confidence source requires exact file identities")
            rows.append({"revision": revision, "path": authority["path"],
                         "sha256": authority["sha256"], "bytes": authority["bytes"],
                         "git_blob": authority["git_blob"], "ancestor": True})
    expansion = repo / "hia/tests/fixtures/memory_engram_expansion/manifest.json"
    if expansion.is_file():
        manifest = json.loads(expansion.read_text())
        require(manifest.get("schema") == "codex.hia.memory-engram-expansion-original.v1",
                "original expansion source manifest schema differs")
        revision, tree = manifest["revision"], manifest["tree"]
        require(re.fullmatch(r"[0-9a-f]{40}", revision)
                and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original expansion source requires exact commit and tree identities")
        expected_paths = {
            "codex-rs/hepta-memory-retrieval/src/engram.rs",
            "codex-rs/hepta-memory-retrieval/src/engram_tests.rs",
        }
        retained = manifest["retained_files"]
        require(len(retained) == 2 and {row["original_path"] for row in retained} == expected_paths,
                "original expansion requires both complete source and test identities")
        for authority in retained:
            require(type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original expansion source requires exact file identities")
            rows.append({"revision": revision, "tree": tree, "path": authority["original_path"],
                         "sha256": authority["sha256"], "bytes": authority["bytes"],
                         "git_blob": authority["git_blob"], "ancestor": True})
    shadow = repo / "hia/tests/fixtures/prompt_local_shadow/manifest.json"
    if shadow.is_file():
        manifest = json.loads(shadow.read_text())
        require(manifest.get("schema") == "codex.hia.prompt-local-shadow-original.v1"
                and manifest.get("revision") == "bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4"
                and manifest.get("tree") == "17bea794b8fe9e3c3551036877563f9312558910",
                "original LocalShadow source authority differs")
        expected_paths = {
            "codex-rs/hepta-prompt-optimizer/src/local_shadow.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_validation.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_digest.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_tests.rs",
            "codex-rs/hepta-prompt-optimizer/src/lib.rs",
            "codex-rs/hepta-types/src/bounded.rs",
            "codex-rs/hepta-types/src/fixed.rs",
            "codex-rs/hepta-types/src/identity.rs",
            "codex-rs/hepta-types/src/digest.rs",
            "codex-rs/Cargo.lock",
            "codex-rs/hepta-intelligence/tests/lane_f_shadow_vertical.rs",
        }
        retained = list(manifest["files"].values())
        require(len(retained) == len(expected_paths)
                and {row["source_path"] for row in retained} == expected_paths,
                "original LocalShadow requires complete source, type, lock and test identities")
        for authority in retained:
            require(type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["source_git_blob"])
                    and authority["git_blob"] == authority["source_git_blob"],
                    "original LocalShadow requires exact complete-file identities")
            rows.append({"revision": manifest["revision"], "tree": manifest["tree"],
                         "path": authority["source_path"], "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["source_git_blob"],
                         "ancestor": True})
    encoding = repo / "hia/oracles/prompt_local_shadow_encoding/manifest.json"
    raw_encoding = encoding.with_name("raw_source_manifest.json")
    component_paths = (encoding.parent, repo / "hia/prompt_local_shadow_encoding.hepta")
    encoding_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not encoding_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            encoding_required = "prompt_local_shadow_encoding" in selected["modules"]
    if encoding_required:
        require(sha(encoding) == "315c0cd00d5d1c2d282a15266980f09d23b08f95a567a748d84ec461a214ce04"
                and sha(raw_encoding) == "5b40bf2e5c09fcfe0b47a61c22093704ec95f20ed01fe08d69ad86c7732bba44",
                "original LocalShadow encoding manifests differ")
        full, raw = json.loads(encoding.read_text()), json.loads(raw_encoding.read_text())
        require(full["schema"] == "hia.prompt-local-shadow-encoding.original-oracle.v1"
                and raw["schema"] == "codex.hia.prompt-local-shadow-encoding.raw-original.v1",
                "original LocalShadow encoding manifest schemas differ")
        revision, tree = full["original_commit"], full["original_tree"]
        require(revision == raw["original_commit"] == "bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4"
                and tree == raw["original_tree"] == "17bea794b8fe9e3c3551036877563f9312558910"
                and raw["original_manifest"] == "hia/oracles/prompt_local_shadow_encoding/manifest.json"
                and raw["original_manifest_sha256"] == sha(encoding),
                "original LocalShadow encoding commit, tree or manifest binding differs")
        expected_paths = {
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_digest.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_validation.rs",
            "codex-rs/hepta-prompt-optimizer/src/local_shadow_tests.rs",
            "codex-rs/hepta-prompt-optimizer/src/lib.rs",
            "codex-rs/hepta-types/src/identity.rs",
            "codex-rs/hepta-types/src/digest.rs",
            "codex-rs/hepta-types/src/bounded.rs",
            "codex-rs/hepta-types/src/fixed.rs",
            "codex-rs/Cargo.lock",
        }
        retained = [*full["files"], *raw["files"]]
        require(len(retained) == 10 and {row["original_path"] for row in retained} == expected_paths,
                "original LocalShadow encoding source inventory differs")
        for authority in retained:
            require(type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original LocalShadow encoding requires exact file identities")
            relative = Path(authority["retained_path"])
            require(not relative.is_absolute() and ".." not in relative.parts
                    and relative.parent == Path("hia/oracles/prompt_local_shadow_encoding"),
                    "original LocalShadow encoding retained path differs")
            path = repo / relative
            require(path.stat().st_size == authority["bytes"] and sha(path) == authority["sha256"],
                    "original LocalShadow encoding retained bytes differ")
            rows.append({"revision": revision, "tree": tree, "path": authority["original_path"],
                         "sha256": authority["sha256"], "bytes": authority["bytes"],
                         "git_blob": authority["git_blob"], "ancestor": True})
    federation = repo / "hia/tests/fixtures/federation_terminal_plan/manifest.json"
    if federation.is_file():
        manifest = json.loads(federation.read_text())
        require(manifest.get("schema") == "codex.hia.federation-terminal-plan-original.v1",
                "original federation source manifest schema differs")
        revision, tree = manifest["revision"], manifest["tree"]
        require(re.fullmatch(r"[0-9a-f]{40}", revision)
                and re.fullmatch(r"[0-9a-f]{40}", tree),
                "original federation requires exact commit and tree identities")
        require(manifest["source_path"] == "codex-rs/hepta-memory-federation/src/v2.rs"
                and manifest["original_tests"]["path"] == "codex-rs/hepta-memory-federation/src/v2_tests.rs",
                "original federation requires both complete source and tests")
        for path, authority in (
                (manifest["source_path"], manifest["source"]),
                (manifest["original_tests"]["path"], manifest["original_tests"])):
            require(path in ("codex-rs/hepta-memory-federation/src/v2.rs",
                             "codex-rs/hepta-memory-federation/src/v2_tests.rs")
                    and type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original federation requires exact source and test identities")
            rows.append({"revision": revision, "tree": tree, "path": path,
                         "sha256": authority["sha256"], "bytes": authority["bytes"],
                         "git_blob": authority["git_blob"], "ancestor": True})
    objective_plan = repo / "hia/tests/fixtures/objective_compile_plan/manifest.json"
    if objective_plan.is_file():
        require(sha(objective_plan) == "10460ba0da556ae9903945453047eee287af4c5cdb6baa57f27e4210febc703e",
                "original Objective compile-plan manifest differs")
        manifest = json.loads(objective_plan.read_text())
        require(manifest["schema"] == "codex.hia.objective-compile-plan-original.v1"
                and manifest["revision"] == "63c4a1cfb1d61daec1148fe003751e87c4a91ca7"
                and manifest["tree"] == "da60658f59295809615bf4cb63e7f2f3aa141353",
                "original Objective compile-plan commit/tree differs")
        for authority in manifest["sources"]:
            rows.append({"revision": manifest["revision"], "tree": manifest["tree"],
                         "path": authority["source_path"], "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    fleet = repo / "hia/tests/fixtures/fleet_lease/manifest.json"
    if fleet.is_file():
        require(sha(fleet) == "6ee29a35ad35b73564c4fc5e893381a33bb25e9c2549dc62475d359b3b3c9350",
                "original Fleet lease manifest differs")
        manifest = json.loads(fleet.read_text())
        require(manifest["schema"] == "codex.hia.fleet-lease-original.v1"
                and manifest["revision"] == "af251193763b37ded8d1fd8bf1383cc4ce09afd9"
                and manifest["tree"] == "36436ffb2137a6cf7c4c33c40471c412a56de615",
                "original Fleet lease commit/tree differs")
        for authority in manifest["files"].values():
            rows.append({"revision": manifest["revision"], "tree": manifest["tree"],
                         "path": authority["source_path"], "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    model_cache = repo / "hia/tests/fixtures/model_cache_freshness/originals.json"
    component_paths = (model_cache.parent, repo / "hia/model_cache_freshness.hepta")
    model_cache_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not model_cache_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            model_cache_required = "model_cache_freshness" in selected["modules"]
    if model_cache_required:
        require(sha(model_cache) == "eb35e507005883c45329b9bf335f76b6d14d3654ee1b96b966fdce8d174cb97f",
                "original model-cache source manifest differs")
        manifest = json.loads(model_cache.read_text())
        require(manifest.get("schema") == "codex.hia.model-cache-freshness-originals.v1"
                and manifest.get("source_revision") == "518f21957f4c511126dfc9954b6175aaa822a3ce"
                and manifest.get("source_tree") == "a5ed420cb8d9ba05016f1d85ad9eaa6715113ce1",
                "original model-cache commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 96
                and len({row["source_path"] for row in manifest["files"]}) == 96,
                "original model-cache complete source inventory differs")
        raw_commit = model_cache.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original model-cache complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith("codex-rs/") and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/model_cache_freshness/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original model-cache requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original model-cache retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    validation = repo / "hia/tests/fixtures/example_validation/originals.json"
    component_paths = (validation.parent, repo / "hia/example_validation.hepta")
    validation_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not validation_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            validation_required = "example_validation" in selected["modules"]
    if validation_required:
        require(sha(validation) == "29a977e2b40c40e1c3cf4535b80709de8693b89126561a68e1a902f8ae6c7c06",
                "original example-validation source manifest differs")
        manifest = json.loads(validation.read_text())
        require(manifest.get("schema") == "codex.hia.execpolicy-example-validation-originals.v1"
                and manifest.get("source_revision") == "420e98c3489953b872611d8cf148cf1f9fa24676"
                and manifest.get("source_tree") == "89453a2832f25f75beb2ab4226c0b22d6c186411",
                "original example-validation commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 31
                and len({row["source_path"] for row in manifest["files"]}) == 31,
                "original example-validation complete source inventory differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(source_path.startswith("codex-rs/") and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/example_validation/originals/" + source_path + ".txt"
                    and authority["source_mode"] in ("100644", "100755")
                    and type(authority["bytes"]) is int and authority["bytes"] > 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original example-validation requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest() == authority["git_blob"],
                    "original example-validation retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_deadline = repo / "hia/tests/fixtures/timestamp_deadline/originals.json"
    component_paths = (timestamp_deadline.parent, repo / "hia/timestamp_deadline.hepta")
    timestamp_deadline_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_deadline_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_deadline_required = "timestamp_deadline" in selected["modules"]
    if timestamp_deadline_required:
        require(sha(timestamp_deadline) == "e8d087a0272add4b5d18b7cb22438b1baaa5b82746abe91869e72f93dac8c6c5",
                "original timestamp-deadline source manifest differs")
        manifest = json.loads(timestamp_deadline.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-deadline-originals.v1"
                and manifest.get("source_revision") == "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
                and manifest.get("source_tree") == "11c16e89b1f18b8a8c43a8c685265f31fe2ec2a0",
                "original timestamp-deadline commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 28
                and len({row["source_path"] for row in manifest["files"]}) == 28,
                "original timestamp-deadline complete source inventory differs")
        raw_commit = timestamp_deadline.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-deadline complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_deadline/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-deadline requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-deadline retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    model_lookup = repo / "hia/tests/fixtures/model_metadata_lookup/originals.json"
    component_paths = (model_lookup.parent, repo / "hia/model_metadata_lookup.hepta")
    model_lookup_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not model_lookup_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            model_lookup_required = "model_metadata_lookup" in selected["modules"]
    if model_lookup_required:
        require(sha(model_lookup) == "0eb8887e0e9b2e205439d56b4ecde1f85b902c18b15df9b8d27bdfb05eb76884",
                "original model-metadata-lookup source manifest differs")
        manifest = json.loads(model_lookup.read_text())
        require(manifest.get("schema") == "codex.hia.model-metadata-lookup-originals.v1"
                and manifest.get("source_revision") == "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
                and manifest.get("source_tree") == "11c16e89b1f18b8a8c43a8c685265f31fe2ec2a0",
                "original model-metadata-lookup commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 122
                and len({row["source_path"] for row in manifest["files"]}) == 122,
                "original model-metadata-lookup complete source inventory differs")
        raw_commit = model_lookup.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original model-metadata-lookup complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/model_metadata_lookup/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original model-metadata-lookup requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original model-metadata-lookup retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_validation = repo / "hia/tests/fixtures/timestamp_validation/originals.json"
    component_paths = (timestamp_validation.parent, repo / "hia/timestamp_validation.hepta")
    timestamp_validation_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_validation_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_validation_required = "timestamp_validation" in selected["modules"]
    if timestamp_validation_required:
        require(sha(timestamp_validation) == "ae7fe3a5551421a24c3da36ae5a7949a8a6ca2138a2ad408c9fa0130d5e07ab7",
                "original timestamp-validation source manifest differs")
        manifest = json.loads(timestamp_validation.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-validation-originals.v1"
                and manifest.get("source_revision") == "2a2bdb714d2f6b261f022053ebd83367c81f0760"
                and manifest.get("source_tree") == "9192becc480b54be35175a3f01215ae63a5ec1b7",
                "original timestamp-validation commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 31
                and len({row["source_path"] for row in manifest["files"]}) == 31,
                "original timestamp-validation complete source inventory differs")
        raw_commit = timestamp_validation.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-validation complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_validation/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-validation requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-validation retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_arithmetic = repo / "hia/tests/fixtures/timestamp_arithmetic/originals.json"
    component_paths = (timestamp_arithmetic.parent, repo / "hia/timestamp_arithmetic.hepta")
    timestamp_arithmetic_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_arithmetic_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_arithmetic_required = "timestamp_arithmetic" in selected["modules"]
    if timestamp_arithmetic_required:
        require(sha(timestamp_arithmetic) == "44925e89c7e143b8b6a4c6f2fda2abdcbfde2981aa4c4f525ed4e47bb18ffe26",
                "original timestamp-arithmetic source manifest differs")
        manifest = json.loads(timestamp_arithmetic.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-arithmetic-originals.v1"
                and manifest.get("source_revision") == "faeaaa0a547b3cbaa9962f65a6d2649db497f6ae"
                and manifest.get("source_tree") == "064aa956e6d18f1e0ba6021ede8daf084396daaa",
                "original timestamp-arithmetic commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 35
                and len({row["source_path"] for row in manifest["files"]}) == 35,
                "original timestamp-arithmetic complete source inventory differs")
        raw_commit = timestamp_arithmetic.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-arithmetic complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_arithmetic/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-arithmetic requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-arithmetic retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_epoch = repo / "hia/tests/fixtures/timestamp_epoch/originals.json"
    component_paths = (timestamp_epoch.parent, repo / "hia/timestamp_epoch.hepta")
    timestamp_epoch_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_epoch_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_epoch_required = "timestamp_epoch" in selected["modules"]
    if timestamp_epoch_required:
        require(sha(timestamp_epoch) == "8d90a1b43134f1e2384d3ec78234aabb2cd3a4ba776dd73118c8c2c4e14d6b0e",
                "original timestamp-epoch source manifest differs")
        manifest = json.loads(timestamp_epoch.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-epoch-originals.v1"
                and manifest.get("source_revision") == "faeaaa0a547b3cbaa9962f65a6d2649db497f6ae"
                and manifest.get("source_tree") == "064aa956e6d18f1e0ba6021ede8daf084396daaa",
                "original timestamp-epoch commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 35
                and len({row["source_path"] for row in manifest["files"]}) == 35,
                "original timestamp-epoch complete source inventory differs")
        raw_commit = timestamp_epoch.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-epoch complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_epoch/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-epoch requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-epoch retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_format = repo / "hia/tests/fixtures/timestamp_format/originals.json"
    component_paths = (timestamp_format.parent, repo / "hia/timestamp_format.hepta")
    timestamp_format_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_format_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_format_required = "timestamp_format" in selected["modules"]
    if timestamp_format_required:
        require(sha(timestamp_format) == "70a7fc6c24dabafab08c815dc849d6203ff1facd69a3c0d63b406e38182c0764",
                "original timestamp-format source manifest differs")
        manifest = json.loads(timestamp_format.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-format-originals.v1"
                and manifest.get("source_revision") == "faeaaa0a547b3cbaa9962f65a6d2649db497f6ae"
                and manifest.get("source_tree") == "064aa956e6d18f1e0ba6021ede8daf084396daaa",
                "original timestamp-format commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 35
                and len({row["source_path"] for row in manifest["files"]}) == 35,
                "original timestamp-format complete source inventory differs")
        raw_commit = timestamp_format.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-format complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_format/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-format requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-format retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    timestamp_calendar = repo / "hia/tests/fixtures/timestamp_calendar/originals.json"
    component_paths = (timestamp_calendar.parent, repo / "hia/timestamp_calendar.hepta")
    timestamp_calendar_required = any(path.exists() or path.is_symlink() for path in component_paths)
    if not timestamp_calendar_required:
        selection = repo / "hia/toolchain.json"
        if selection.exists() or selection.is_symlink():
            selected = json.loads(selection.read_text())
            require(isinstance(selected, dict)
                    and selected.get("schema") == "codex.hia.toolchain.v1"
                    and isinstance(selected.get("modules"), list) and selected["modules"]
                    and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9_]+", name)
                            for name in selected["modules"])
                    and len(selected["modules"]) == len(set(selected["modules"])),
                    "oracle discovery requires an exact selected module inventory")
            timestamp_calendar_required = "timestamp_calendar" in selected["modules"]
    if timestamp_calendar_required:
        require(sha(timestamp_calendar) == "14aff5bf4766f55c7157e8260cbf4b98b0bf9bbbc4038c556e968e0282ba80c4",
                "original timestamp-calendar source manifest differs")
        manifest = json.loads(timestamp_calendar.read_text())
        require(manifest.get("schema") == "codex.hia.timestamp-calendar-originals.v1"
                and manifest.get("source_revision") == "faeaaa0a547b3cbaa9962f65a6d2649db497f6ae"
                and manifest.get("source_tree") == "064aa956e6d18f1e0ba6021ede8daf084396daaa",
                "original timestamp-calendar commit/tree differs")
        require(manifest["file_count"] == len(manifest["files"]) == 35
                and len({row["source_path"] for row in manifest["files"]}) == 35,
                "original timestamp-calendar complete source inventory differs")
        raw_commit = timestamp_calendar.with_name("original-commit.raw").read_bytes()
        require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest()
                == manifest["source_revision"]
                and raw_commit.startswith(("tree " + manifest["source_tree"] + "\n").encode()),
                "original timestamp-calendar complete commit object differs")
        for authority in manifest["files"]:
            source_path = authority["source_path"]
            relative = Path(authority["fixture_path"])
            require(set(authority) == {"source_path", "fixture_path", "bytes", "sha256", "git_blob"}
                    and source_path.startswith(("codex-rs/", "hia/")) and ".." not in Path(source_path).parts
                    and not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() == "hia/tests/fixtures/timestamp_calendar/originals/" + source_path + ".txt"
                    and type(authority["bytes"]) is int and authority["bytes"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", authority["sha256"])
                    and re.fullmatch(r"[0-9a-f]{40}", authority["git_blob"]),
                    "original timestamp-calendar requires exact complete-file identities")
            retained = (repo / relative).read_bytes()
            require(len(retained) == authority["bytes"]
                    and hashlib.sha256(retained).hexdigest() == authority["sha256"]
                    and hashlib.sha1(b"blob " + str(len(retained)).encode() + b"\0" + retained).hexdigest()
                    == authority["git_blob"],
                    "original timestamp-calendar retained source differs")
            rows.append({"revision": manifest["source_revision"], "tree": manifest["source_tree"],
                         "path": source_path, "sha256": authority["sha256"],
                         "bytes": authority["bytes"], "git_blob": authority["git_blob"],
                         "ancestor": True})
    rows.extend(application.historical_inputs(repo))
    rows.extend(joint_action_table_inputs.historical_inputs(repo))
    return rows


def admit_git_oracles(repo):
    rows = git_oracles(repo)
    for row in rows:
        object_id = row["revision"] + ":" + row["path"]
        result = subprocess.run(["git", "cat-file", "blob", object_id], cwd=repo,
                                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
                                capture_output=True)
        require(result.returncode == 0,
                f"missing historical oracle {object_id}; explicitly fetch --list-oracles inputs first")
        require(hashlib.sha256(result.stdout).hexdigest() == row["sha256"],
                f"historical oracle hash differs: {object_id}")
        if "git_blob" in row:
            require(len(result.stdout) == row["bytes"]
                    and git(repo, "rev-parse", object_id) == row["git_blob"],
                    "historical oracle file identity differs")
        if row.get("ancestor"):
            ancestry = subprocess.run(
                ["git", "--no-replace-objects", "-c", "core.fsmonitor=false",
                 "merge-base", "--is-ancestor", row["revision"], "HEAD"], cwd=repo,
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, capture_output=True)
            require(ancestry.returncode == 0, "historical oracle ancestor is unavailable")
        if "tree" in row:
            require(git(repo, "rev-parse", row["revision"] + "^{tree}") == row["tree"],
                    "historical oracle workspace tree differs")
    return rows


def ndu_report(path, count, *, live, library_dir=None):
    # The general driver and matrix remain importable without POSIX resource.
    require(sys.platform == "linux" and platform.machine() == "x86_64",
            "NDU original/native evidence requires Linux x86-64")
    import ndu_reference_report
    schema = json.loads(path.read_text()).get("schema")
    if schema == ndu_reference_report.DEPENDENCY_SCHEMA:
        require(count == "checks", "NDU dependency report counter differs")
        info, value = ndu_reference_report.admit_dependencies(
            path, actual_output=None if live else path.parent.parent / "ndu-original-dependencies", live=live)
        return {"report": str(path), "sha256": info["sha256"], "checks": value["checks"]}
    if schema == ndu_reference_report.REFERENCE_SCHEMA:
        require(count == "checks", "NDU original report counter differs")
        value = ndu_reference_report.admit_reference(
            path, artifact_root=None if live else path.parent.parent, live=live)
        return {"report": str(path), "sha256": value["report"]["sha256"],
                "checks": value["report_value"]["checks"]}
    require(count == "native_calls" and schema in (
        "codex.hia.ndu-aggregation-abi.v2", "codex.hia.ndu-preference-abi.v2"),
        "NDU ABI report requires the current complete original-Rust schema")
    import ndu_abi_report
    return ndu_abi_report.admit_report(path, library_dir=library_dir, live=live)


def grouped_original_native_calls(value, path):
    """Admit the complete counters emitted by the seven original-object probes."""
    common = {"concurrent", "full-capacity", "malformed", "short-output",
              "source-extent", "workspace-extent"}
    specifications = {
        "codex.hia.control-prepare-plan-abi.v1":
            ("raw_frame_cases", "raw_cases", "plan_cases", {"original-frame"}),
        "codex.hia.control-ndu-binding-abi.v1":
            ("raw_frame_cases", "raw_cases", "binding_cases", {"original-frame", "output-extent"}),
        "codex.hia.control-collect-snapshot-abi.v1":
            ("raw_frame_cases", "raw_cases", "snapshot_cases", {"original-frame", "output-extent"}),
        "codex.hia.control-finalize-abi.v1":
            ("whole_object_cases", "whole_object_cases", "whole_object_cases",
             {"original-whole-object", "output-extent"}),
        "codex.hia.control-grant-requests-abi.v1":
            ("whole_object_cases", "whole_object_cases", "whole_object_cases",
             {"original-whole-object", "output-extent", "maximum-shape-rejections"}),
        "codex.hia.compact-loss-accounting-abi.v1":
            ("whole_object_cases", "whole_object_cases", "whole_object_cases",
             {"original-whole-object", "output-extent", "malformed-durable"}),
        "codex.hia.control-state-apply-abi.v1":
            ("whole_object_cases", "whole_object_cases", "whole_object_cases",
             {"original-whole-object", "output-extent", "capacity-before-domain", "widest-id-grammar"}),
    }
    schema = value.get("schema")
    if not isinstance(schema, str) or schema not in specifications:
        return None
    source_key, corpus_key, typed_key, extra = specifications[schema]
    observed = value.get("native_calls")
    require(type(observed) is dict and set(observed) == common | extra,
            f"original native call groups differ: {path}")
    require(all(type(number) is int and number > 0 for number in observed.values()),
            f"original native call counts must be positive integers: {path}")
    total, verified = value.get("native_call_total"), value.get("verified_native_calls")
    require(type(total) is int and type(verified) is int
            and total == verified == sum(observed.values()),
            f"original total, verified calls and grouped counts differ: {path}")
    source_cases, typed_cases, corpus = value.get(source_key), value.get("typed_cases"), value.get("corpus")
    require(type(source_cases) is int and source_cases > 0
            and type(typed_cases) is int and typed_cases > 0 and type(corpus) is dict
            and type(corpus.get(corpus_key)) is int and corpus[corpus_key] == source_cases
            and type(corpus.get(typed_key)) is int and corpus[typed_key] == typed_cases,
            f"original complete case counts differ from the producer corpus: {path}")
    original_group = "original-frame" if "original-frame" in extra else "original-whole-object"
    require(observed[original_group] == 2 * source_cases,
            f"original cases must cover both native exports: {path}")
    require(all(value.get(flag) is True for flag in
                ("passed", "raw_abi_passed", "machine_code_execution", "original_profiles_equal"))
            and all(type(value.get(field)) is int and value[field] == 0
                    for field in ("skipped", "retries")),
            f"original native execution evidence did not pass: {path}")
    return total


def positive_report(path, count):
    value = json.loads(path.read_text())
    if (path.name in ("ndu-original-dependencies.json", "ndu-original-reference.json",
                      "ndu_aggregation-abi.json", "ndu_preference-abi.json")
            or value.get("module") in ("ndu_aggregation", "ndu_preference")
            or str(value.get("schema", "")).startswith(("codex.hia.ndu-original-",
                "codex.hia.ndu-aggregation-abi.", "codex.hia.ndu-preference-abi."))):
        return ndu_report(path, count, live=False)
    passed = value.get("passed") is True or value.get("status") == "passed"
    require(passed and value.get("passed", True) is True
            and value.get("status", "passed") == "passed", f"report did not pass: {path}")
    require(value.get("skipped", 0) == 0, f"report contains skipped checks: {path}")
    observed = value.get(count)
    if count == "native_calls":
        # Keep the grouped evidence for the additional schema-specific checks below.
        grouped_original_native_calls(value, path)
    if (count == "native_calls"
            and value.get("schema") == "codex.hia.prompt-portfolio-selection-abi.v1"):
        # This producer preserves per-domain evidence and a separate total.
        # Admit that existing schema without rewriting its report or allowing
        # an arbitrary nonempty mapping to stand in for executed native calls.
        groups = {"case", "continuation", "cross-page", "irrelevant-order",
                  "large-capacity", "malformed", "negative-setup", "short"}
        require(type(observed) is dict and set(observed) == groups,
                f"invalid portfolio native call groups: {path}")
        require(all(type(number) is int and number > 0 for number in observed.values()),
                f"zero or invalid portfolio native call count: {path}")
        total = value.get("native_call_total")
        require(type(total) is int and total == sum(observed.values()),
                f"missing or inconsistent portfolio native call total: {path}")
        observed = total
    if (count == "native_calls"
            and value.get("schema") == "codex.hia.prompt-local-shadow-abi.v1"):
        # Preserve this producer's complete grouped evidence and verified total.
        groups = {"concurrent", "constraint-framing", "full-capacity", "malformed",
                  "original-case", "prefix-framing", "raw-scalar-supplement",
                  "short-output", "source-extent", "workspace-extent"}
        require(type(observed) is dict and set(observed) == groups,
                  "LocalShadow native call groups differ")
        require(all(type(number) is int and number > 0 for number in observed.values()),
                  "LocalShadow native call counts must be positive integers")
        total, verified = value.get("native_call_total"), value.get("verified_native_calls")
        typed = value.get("typed_cases")
        require(type(total) is int and type(verified) is int
                  and total == verified == sum(observed.values()),
                  "LocalShadow total, verified calls and complete grouped counts differ")
        require(type(typed) is int and typed > 0 and observed["original-case"] == 2 * typed,
                  "LocalShadow whole-object count does not cover both native exports")
        require(value.get("raw_abi_passed") is True and value.get("machine_code_execution") is True
                  and value.get("retries") == 0, "LocalShadow execution evidence did not pass")
        observed = total
    control_schemas = {
        "codex.hia.control-prepare-plan-abi.v1": ("raw_frame_cases", "original-frame", False),
        "codex.hia.control-ndu-binding-abi.v1": ("raw_frame_cases", "original-frame", True),
        "codex.hia.control-collect-snapshot-abi.v1": ("raw_frame_cases", "original-frame", True),
        "codex.hia.control-finalize-abi.v1": ("whole_object_cases", "original-whole-object", True),
        "codex.hia.control-grant-requests-abi.v1": ("whole_object_cases", "original-whole-object", True),
    }
    if (count == "native_calls" and type(value.get("schema")) is str
            and value["schema"] in control_schemas):
        # These existing producers retain every domain count and a separately
        # verified total. Preserve the report and admit only their exact schema.
        cases_field, original_group, output_extent = control_schemas[value["schema"]]
        groups = {"concurrent", "full-capacity", "malformed", "short-output",
                  "source-extent", "workspace-extent", original_group}
        if output_extent:
            groups.add("output-extent")
        if value["schema"] == "codex.hia.control-grant-requests-abi.v1":
            groups.add("maximum-shape-rejections")
        require(type(observed) is dict and set(observed) == groups,
                f"control native call groups differ: {path}")
        require(all(type(number) is int and number > 0 for number in observed.values()),
                f"control native call counts must be positive integers: {path}")
        total, verified = value.get("native_call_total"), value.get("verified_native_calls")
        require(type(total) is int and type(verified) is int
                and total == verified == sum(observed.values()),
                f"control total, verified calls and complete grouped counts differ: {path}")
        cases, typed = value.get(cases_field), value.get("typed_cases")
        require(type(cases) is int and cases > 0 and type(typed) is int and typed > 0
                and observed[original_group] == 2 * cases,
                f"control original cases do not cover both native exports: {path}")
        if cases_field == "whole_object_cases":
            require(typed == cases, f"control whole-object and typed case counts differ: {path}")
        require(all(value.get(name) is True for name in (
                    "raw_abi_passed", "machine_code_execution", "original_profiles_equal"))
                and all(type(value.get(name)) is int and value[name] == 0
                        for name in ("retries", "skipped")),
                f"control execution evidence did not pass without skips or retries: {path}")
        observed = total
    numeric_groups = {"concurrent", "full-capacity", "malformed", "output-extent",
                      "short-output", "source-extent", "workspace-extent"}
    digest_groups = {"boundary-setup", "capacity", "concurrent-original",
                     "count-prefix", "over-capacity", "rejection"}
    counted_schemas = {
        "codex.hia.compact-loss-accounting-abi.v1":
            ("whole_object_cases", "original-whole-object",
             numeric_groups | {"malformed-durable"}, ()),
        "codex.hia.control-state-apply-abi.v1":
            ("whole_object_cases", "original-whole-object",
             numeric_groups | {"capacity-before-domain", "widest-id-grammar"},
             ("raw_frame_cases",)),
        "codex.hia.control-owner-set-digest-abi.v1":
            ("raw_frame_cases", "original-whole-owner-set",
             digest_groups | {"original-usize-prefix"}, ("original_case_count",)),
        "codex.hia.control-grant-request-digest-abi.v1":
            ("raw_frame_cases", "original-grant-requests",
             digest_groups | {"original-count-projection"}, ("original_case_count",)),
        "codex.hia.control-prepared-plan-digest-abi.v1":
            ("raw_frame_cases", "original-prepared-plan",
             digest_groups | {"original-count-projection"}, ("original_case_count",)),
        "codex.hia.control-ndu-evaluation-digest-abi.v1":
            ("raw_frame_cases", "original-ndu-evaluation",
             digest_groups | {"original-count-projection"}, ("original_case_count",)),
        "codex.hia.control-snapshot-digest-abi.v1":
            ("raw_frame_cases", "original-snapshot",
             digest_groups | {"original-count-projection"}, ("original_case_count",)),
        "codex.hia.control-plan-receipt-digest-abi.v1":
            ("raw_frame_cases", "original-receipt",
             digest_groups | {"original-count-projection"}, ("original_case_count",)),
        "codex.hia.control-candidate-digest-abi.v1":
            ("whole_object_cases", "complete-original-candidate",
             {"candidate", "concurrent", "declared-extent-rejection", "exact-capacity",
              "identifier-byte", "rejection"}, ("raw_frame_cases", "original_case_count")),
    }
    if (count == "native_calls" and type(value.get("schema")) is str
            and value["schema"] in counted_schemas):
        # These producers retain per-domain attempts and a verified total.
        # Frame populations can exceed whole-object populations; keep both
        # identities and require the original frames on both native exports.
        cases_field, original_group, groups, equal_cases = counted_schemas[value["schema"]]
        require(type(observed) is dict and set(observed) == groups | {original_group},
                f"counted native call groups differ: {path}")
        require(all(type(number) is int and number > 0 for number in observed.values()),
                f"counted native call counts must be positive integers: {path}")
        total, verified = value.get("native_call_total"), value.get("verified_native_calls")
        require(type(total) is int and type(verified) is int
                and total == verified == sum(observed.values()),
                f"counted total, verified calls and complete grouped counts differ: {path}")
        cases = value.get(cases_field)
        require(type(cases) is int and cases > 0 and observed[original_group] == 2 * cases,
                f"counted original frames do not cover both native exports: {path}")
        object_counts = [value.get(key) for key in
                         ("whole_object_cases", "typed_cases", *equal_cases)]
        require(all(type(number) is int and number > 0 for number in object_counts)
                and len(set(object_counts)) == 1,
                f"counted whole-object, typed and original case counts differ: {path}")
        require(all(value.get(key) is True for key in
                    ("raw_abi_passed", "machine_code_execution", "original_profiles_equal",
                     "original_rust_oracle_executed"))
                and all(type(value.get(key)) is int and value[key] == 0
                        for key in ("retries", "skipped")),
                f"counted execution evidence did not pass without skips or retries: {path}")
        observed = total
    if count == "checks" and isinstance(observed, list):
        # Current build admission records both accepted inputs and successful
        # rejection cases. accepted=False is an expected outcome, not a failure.
        require(all(isinstance(row, dict) and row for row in observed),
                f"invalid check records: {path}")
        observed = len(observed)
    require(type(observed) is int and observed > 0, f"zero or missing {count}: {path}")
    return {"report": str(path), "sha256": sha(path), count: observed}


def junit_result(path, log, selection=None):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    require(cases, "nextest produced no executed test cases")
    bad = [case for case in cases if any(case.find(tag) is not None
                                       for tag in ("failure", "error", "skipped"))]
    require(not bad, "nextest JUnit contains failed, errored or skipped cases")
    for suite in root.iter("testsuite"):
        require(int(suite.get("tests", "-1")) == len(list(suite.iter("testcase"))),
                "nextest JUnit test count differs from actual case records")
        require(all(int(suite.get(k, "0")) == 0 for k in ("failures", "errors", "skipped")),
                "nextest JUnit contains unsuccessful suite counts")
    # Ordinary owners run every test. Reviewed fixture/profile selections must
    # match their actual compiled identities, JUnit cases and precise skip counts.
    # Cargo/nextest retain SGR color codes when CI requests colored output.
    # Normalize only presentation in memory; keep the original evidence bytes.
    output = re.sub(r"\x1b\[[0-9;:]*m", "", log.read_text(errors="replace"))
    skipped = re.findall(r"(\d+)\s+(?:tests?\s+)?skipped\b", output)
    result = {"tests": len(cases), "junit": str(path), "sha256": sha(path)}
    if selection is None:
        require(not any(int(n) for n in skipped), "nextest reported skipped tests")
    elif selection.get("schema") == app_server_fixture_policy.SCHEMA:
        result.update(app_server_fixture_policy.admit_result(
            selection, cases, skipped, output))
    elif selection.get("schema") == agentd_fixture_policy.SELECTION_SCHEMA:
        result.update(agentd_fixture_policy.admit_result(selection, cases, skipped,
                                                        output))
    else:
        result.update(admit_result(selection, cases, skipped))
    return result


def sqlite_v6_container_controls(run, repo, environment, dependency):
    """Execute and retain the four real lifecycle controls on this run's image."""
    report = run.output / "reports/sqlite-v6-container-lifecycle-controls.json"

    def check(_):
        result = positive_report(report, "checks")
        value = json.loads(report.read_text())
        modes = ("normal", "guarded-signal", "deadline", "pending-start")
        require(value.get("schema") == "codex.hia.sqlite-v6-container-controls.v1"
                and result["checks"] == 4 and value.get("automatic_retries") == 0
                and value.get("fixture_only") is True
                and value.get("product_tests_executed") is False
                and value.get("source_producer_executed") is False
                and value.get("original_producer_budgets_changed") is False
                and [case["mode"] for case in value["cases"]] == list(modes)
                and all(case["status"] == "passed" for case in value["cases"]),
                "V6 container lifecycle control scope or complete case set differs")
        artifacts = report.parent / (report.stem + ".artifacts")
        retained = sqlite_v7.seal(artifacts, run.output / "sqlite-v6-container-controls-evidence.tar.gz")
        run.summary["sqlite_v6_container_lifecycle"] = {
            "report": sqlite_v7.producer().regular(report), **retained,
            "case_modes": list(modes), "product_tests_executed": False,
        }
        run.save()
        return result

    return run.stage(
        "sqlite-v6-container-lifecycle-controls",
        [sys.executable, repo / "hia/tests/test_sqlite_durable_session_v6_containers.py",
         "--toolchain", run.output / sqlite_v6.ROOT / "toolchain/toolchain.json",
         "--report", report], cwd=repo, env=environment, depends=(dependency,), check=check)


class Run:
    """Persist each attempt before starting it, and retain failures independently."""

    def __init__(self, output):
        self.output = output
        for name in ("logs", "reports", "tmp"):
            (output / name).mkdir()
        self.summary = {"schema": "codex.hia.validation.v1", "status": "running", "stages": [],
                        "whole_product_qualified": False,
                        "cargo_targets": {mode: str(output / "cargo" / mode)
                                          for mode in ("default", "native")},
                        "external_configuration_hashes": {},
                        "external_artifact_hashes": {},
                        "driver": {"path": str(Path(__file__).resolve()),
                                   "sha256": sha(Path(__file__))},
                        "raw_abi_modules": ["seek_sequence", "token_budget", "responses_dispatch",
                                            "responses_stream_state", "responses_websocket_state",
                                            "request_retry"]}
        self.save()

    def save(self):
        temporary = self.output / "summary.json.new"
        temporary.write_text(json.dumps(self.summary, indent=2) + "\n")
        temporary.replace(self.output / "summary.json")

    def stage(self, name, command=None, *, cwd=None, env=None, check=None, depends=(), wall_seconds=None):
        item = {"name": name, "status": "running"}
        self.summary["stages"].append(item)
        missing = [d["name"] for d in depends if d["status"] != "passed"]
        if missing:
            item.update(status="blocked", dependencies=missing)
            self.save()
            print(f"BLOCKED {name}: {', '.join(missing)}", flush=True)
            return item
        started = time.monotonic()
        if command:
            item["command"] = [str(arg) for arg in command]
            item["cwd"] = str(cwd)
            item["stdout"] = str(self.output / "logs" / f"{name}.stdout")
            item["stderr"] = str(self.output / "logs" / f"{name}.stderr")
        self.save()
        print(f"RUN {name}", flush=True)
        try:
            if command:
                with Path(item["stdout"]).open("xb") as out, Path(item["stderr"]).open("xb") as err:
                    if wall_seconds is None:
                        process = subprocess.run(item["command"], cwd=cwd, env=env, stdout=out, stderr=err)
                        item["returncode"] = process.returncode
                    else:
                        require(sys.platform == "linux" and platform.machine() == "x86_64"
                                and type(wall_seconds) is int and wall_seconds in (60, 130, 610),
                                "NDU outer deadline/platform differs")
                        item.update(wall_seconds=wall_seconds, timeout=False,
                                    outer_group_kill_attempts=0, outer_reap_attempts=0,
                                    primary_error=None, cleanup_error=None, reap_error=None,
                                    mask_restore_error=None)
                        process = None
                        primary = None
                        cleanup = False
                        controller = wall_seconds in (130, 610)
                        original_mask = None
                        mask_restore_required = False
                        cancellation_signals = {number for number in (signal.SIGINT, signal.SIGTERM)
                                                if callable(signal.getsignal(number))}

                        def restore_child_mask():
                            signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)

                        try:
                            # Establish cleanup ownership before changing a mask
                            # or spawning. Only already-catchable cancellation
                            # signals are deferred; no handler is replaced.
                            original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
                            mask_restore_required = True
                            signal.pthread_sigmask(signal.SIG_BLOCK, cancellation_signals)
                            process = subprocess.Popen(item["command"], cwd=cwd, env=env,
                                                       stdout=out, stderr=err, start_new_session=True,
                                                       preexec_fn=restore_child_mask)
                            item["outer_owned_pid"] = process.pid
                            # A pending KeyboardInterrupt can now be delivered:
                            # the handle and the enclosing finally both exist.
                            signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
                            mask_restore_required = False
                            # Original controllers own separate command groups.
                            # Reserve their final five seconds for cancellation
                            # and reaping inside the 130/610 outer deadline.
                            item["returncode"] = process.wait(timeout=wall_seconds - 5 if controller else wall_seconds)
                            try:
                                os.killpg(process.pid, 0)
                            except ProcessLookupError:
                                item["outer_group_absent"] = True
                            else:
                                cleanup = True
                                raise ValueError("NDU stage retained a live outer process group")
                        except BaseException as error:
                            primary, cleanup = error, process is not None
                            item["timeout"] = isinstance(error, subprocess.TimeoutExpired)
                            item["primary_error"] = f"{type(error).__name__}: {error}"
                        finally:
                            try:
                                if cleanup:
                                    if controller:
                                        item["outer_cancel_attempts"] = 1
                                        try:
                                            os.killpg(process.pid, signal.SIGTERM)
                                        except ProcessLookupError:
                                            pass
                                        except BaseException as error:
                                            item["cleanup_error"] = f"{type(error).__name__}: {error}"
                                        item["outer_reap_attempts"] = 1
                                        try:
                                            item["returncode"] = process.wait(timeout=5)
                                        except BaseException as error:
                                            item["reap_error"] = f"{type(error).__name__}: {error}"
                                        # No second blocking wait or extra execution
                                        # window after the one cancellation interval.
                                        kill_group = process.poll() is None
                                        if not kill_group:
                                            try:
                                                os.killpg(process.pid, 0)
                                            except ProcessLookupError:
                                                pass
                                            else:
                                                kill_group = True
                                        if kill_group:
                                            item["outer_group_kill_attempts"] = 1
                                            try:
                                                os.killpg(process.pid, signal.SIGKILL)
                                            except ProcessLookupError:
                                                pass
                                            except BaseException as error:
                                                item["cleanup_error"] = f"{type(error).__name__}: {error}"
                                        cleanup = False
                                if cleanup:
                                    item["outer_group_kill_attempts"] = 1
                                    try:
                                        os.killpg(process.pid, signal.SIGKILL)
                                    except ProcessLookupError:
                                        pass
                                    except BaseException as error:
                                        item["cleanup_error"] = f"{type(error).__name__}: {error}"
                                    item["outer_reap_attempts"] = 1
                                    try:
                                        item["returncode"] = process.wait(timeout=5)
                                    except BaseException as error:
                                        item["reap_error"] = f"{type(error).__name__}: {error}"
                            except BaseException as error:
                                # Preserve the primary cancellation even if a
                                # nonblocking poll or cleanup bookkeeping fails.
                                item["cleanup_secondary_error"] = f"{type(error).__name__}: {error}"
                            finally:
                                if mask_restore_required:
                                    try:
                                        signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
                                        mask_restore_required = False
                                    except BaseException as error:
                                        item["mask_restore_error"] = f"{type(error).__name__}: {error}"
                                        if primary is None:
                                            primary = error
                                            item["primary_error"] = f"{type(error).__name__}: {error}"
                        if primary is not None:
                            item.update(status="failed", error=item["primary_error"])
                            raise primary
            if check:
                item["result"] = check(item)
            if command:
                require(item["returncode"] == 0, f"command exited with {item['returncode']}")
            item["status"] = "passed"
        except Exception as error:
            item.update(status="failed", error=f"{type(error).__name__}: {error}")
        finally:
            item["seconds"] = round(time.monotonic() - started, 3)
            self.save()
        print(f"{item['status'].upper()} {name}", flush=True)
        return item

    def finish(self):
        passed = bool(self.summary["stages"]) and all(
            item["status"] == "passed" for item in self.summary["stages"])
        self.summary["status"] = "passed" if passed else "failed"
        self.save()
        return 0 if passed else 1


def ndu_shared_original_environment(base):
    """Separate only the current workflow's two debug overrides from frozen Cargo."""
    environment = dict(base)
    current_keys = ("CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG")
    removed = {key: environment.pop(key) for key in current_keys if key in environment}
    observation = {
        "removed_current_overrides": removed,
        "removed_current_override_keys": sorted(removed),
        "absent_current_override_keys": [key for key in current_keys if key not in removed],
        "remaining_profile_override_keys": sorted(
            key for key in environment if key.startswith("CARGO_PROFILE_")),
        "historical_profiles_overridden": False,
    }
    # Leave every other override for the original admission rule to reject.
    return environment, observation


def ndu_original_stages(run, repo, output, base, bound, rust):
    """Write one current-candidate reference; neither ABI gate writes it."""
    original_environment, observation = ndu_shared_original_environment(base)
    run.summary["ndu_shared_original_profile_environment"] = observation
    identity_path = output / "reports/ndu-original-candidate.json"

    def save_candidate(_):
        require(sys.platform == "linux" and platform.machine() == "x86_64",
                "NDU original/native execution requires Linux x86-64")
        import ndu_reference_report
        return ndu_reference_report.runtime.write_json(identity_path, bound["result"])

    candidate = run.stage("ndu-original-candidate", depends=(bound, rust), check=save_candidate)
    candidate_sha = candidate.get("result", {}).get("sha256", "unavailable")
    common = ["--candidate-identity", identity_path, "--candidate-identity-sha256", candidate_sha]
    actual_rust = rust.get("result", {})
    cargo_home = Path(base.get("CARGO_HOME", str(Path.home() / ".cargo")))
    archive_cache = cargo_home / "registry/cache/index.crates.io-1949cf8c6b5b557f"
    dependency_path = output / "reports/ndu-original-dependencies.json"
    dependency = run.stage("ndu-original-dependencies",
        [sys.executable, "-B", repo / "hia/tests/ndu_original_dependencies.py",
         "--rustc", actual_rust.get("path", "unavailable"),
         "--rustc-observation", json.dumps(actual_rust, sort_keys=True),
         "--archive-cache", archive_cache, *common,
         "--output", output / "ndu-original-dependencies", "--report", dependency_path],
        cwd=repo, env=original_environment, depends=(bound, rust, candidate), wall_seconds=130,
        check=lambda _: ndu_report(dependency_path, "checks", live=True))
    reference_path = output / "reports/ndu-original-reference.json"
    reference = run.stage("ndu-original-reference",
        [sys.executable, "-B", repo / "hia/tests/ndu_original_reference.py",
         "--rustc", actual_rust.get("path", "unavailable"),
         "--dependency-report", dependency_path,
         "--dependency-report-sha256", dependency.get("result", {}).get("sha256", "unavailable"),
         *common, "--output", output / "ndu-original-reference", "--report", reference_path],
        cwd=repo, env=original_environment, depends=(bound, rust, candidate, dependency), wall_seconds=610,
        check=lambda _: ndu_report(reference_path, "checks", live=True))
    arguments = ["--original-report", reference_path,
                 "--original-report-sha256", reference.get("result", {}).get("sha256", "unavailable"), *common]
    return reference, arguments


def owner_command(package, native, config, agentd_selection=None):
    args = ["just", "test", "-p", package, "--locked", "--config-file", str(config),
            "--profile", "local", "--ignore-default-filter", "--no-tests", "fail", "--retries", "0"]
    if package == memory_fixture_policy.PACKAGE:
        args.extend(memory_fixture_policy.command_arguments())
    elif package == agentd_fixture_policy.PACKAGE:
        require(agentd_selection is not None, "Agentd requires its compiled profile selection")
        args.extend(agentd_fixture_policy.command_arguments(agentd_selection))
    elif package == supervisor_fixture_policy.PACKAGE:
        args.extend(supervisor_fixture_policy.command_arguments())
    elif package == app_server_fixture_policy.PACKAGE:
        args.extend(app_server_fixture_policy.command_arguments())
    elif not has_fixture(package):
        args.extend(["--run-ignored", "all"])
    if native:
        args.extend(native_feature_arguments(package))
    return args


def agentd_owner_tests(run, repo, native, config, environment, dependencies, junit):
    """Keep incompatible Agentd writer profiles separate and require their full union."""
    policy = agentd_fixture_policy
    prefix = ("native-" if native else "default-") + policy.PACKAGE
    original = config
    config = run.output / (("native" if native else "default") + "-agentd-nextest.toml")
    configured = run.stage(prefix + "-configuration", depends=dependencies,
        check=lambda _: policy.write_configuration(original, config))
    dependencies = (*dependencies, configured)
    config_sha = configured.get("result", {}).get("sha256")
    if configured["status"] == "passed":
        run.summary["external_configuration_hashes"][str(config)] = config_sha
    environment, cli = prepare_codex_cli(run, repo, native, environment, dependencies)
    dependencies = (*dependencies, cli)

    def configuration_admission(_):
        require(sha(config) == config_sha, "Agentd nextest configuration changed")
        return admit_codex_cli(cli["result"], native)

    inventories = {}
    for profile in policy.PROFILES:
        name = prefix + "-" + profile + "-selection"
        def inventory_result(item, current=profile):
            require(sha(config) == config_sha, "Agentd nextest configuration changed")
            return policy.admit_inventory(repo, Path(item["stdout"]), current)
        inventories[profile] = run.stage(name, policy.inventory_command(profile, native, config),
            cwd=repo / "codex-rs", env=environment, depends=dependencies, check=inventory_result)
    planned = run.stage(prefix + "-offline-plan", depends=tuple(inventories.values()),
        check=lambda _: policy.plan_selections({profile: item["result"]
                                                for profile, item in inventories.items()}))
    complete = run.summary.get("complete_consumer_gate_enabled", False)
    required = (run.stage(prefix + "-original-and-required-identities", depends=(planned,),
        check=lambda _: qualification.admit_agentd_plan(repo, planned["result"], native))
        if complete else planned)
    results = {}
    for profile in policy.PROFILES:
        name = prefix + "-" + profile
        if planned["status"] != "passed":
            results[profile] = run.stage(name, depends=(planned,))
            continue
        selection = planned["result"]["profiles"][profile]
        admitted = run.stage(name + "-configuration-admission", depends=(planned,),
            check=configuration_admission)
        profile_environment, profile_dependencies, support_state = agentd_test_support.prepare_profile(
            run, repo, native, profile, environment, (planned, admitted, required), cli, selection)
        def current_selection(item, current=profile, expected=selection):
            configuration_admission(item)
            actual = policy.admit_inventory(repo, Path(item["stdout"]), current)
            require(all(actual[key] == expected[key] for key in
                        ("compiled_test_ids", "compiled_binary_ids", "source_hashes")),
                    "Agentd profile changed after planning")
            return actual
        retained = (qualification.capture_stage(run, repo, policy.PACKAGE, native, config,
            profile_environment, profile_dependencies, name,
            command=policy.inventory_command(profile, native, config),
            selection_check=current_selection) if complete else planned)
        profile_dependencies = (*profile_dependencies, required, retained)
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / f"{name}-previous.xml")
            junit.unlink()
        def result(item, current=selection, stage_name=name):
            saved = run.output / "reports" / f"{stage_name}.xml"
            shutil.copyfile(junit, saved)
            configuration_admission(item)
            exact = (qualification.verify_execution(retained, saved, current["selected_test_ids"])
                     if complete else None)
            actual = junit_result(saved, Path(item["stderr"]), current)
            if complete:
                actual["exact_execution"] = exact
            return actual
        command = owner_command(policy.PACKAGE, native, config, selection)
        if complete:
            command += ["--test-threads", "2"]
        results[profile] = run.stage(name, command,
            cwd=repo / "codex-rs", env=profile_environment, check=result, depends=profile_dependencies)
        agentd_test_support.finish_profile(
            run, name, profile_environment, support_state, results[profile])
    run.stage(prefix + "-offline-coverage", depends=tuple(results.values()),
        check=lambda _: policy.admit_coverage(repo, planned["result"],
                            {profile: item["result"] for profile, item in results.items()}))


def owner_tests(run, repo, owners, native, config, environment, dependencies, runtime_support=None):
    mode = "native" if native else "default"
    complete = run.summary.get("complete_consumer_gate_enabled", False)
    environment = {**environment, "CARGO_TARGET_DIR": run.summary["cargo_targets"][mode]}
    if not native:
        environment.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
    store = Path(tomllib.loads(config.read_text())["store"]["dir"])
    require(store.is_absolute(), "nextest store must use an explicit external path")
    junit = store / "local/junit.xml"
    for owner in owners:
        env = owner_environment(environment, owner["package"], runtime_support)
        if owner["package"] == artifact_fixture_policy.PACKAGE:
            env = artifact_fixture_policy.owner_environment(
                env, run.output / "reports" / (mode + "-artifact"))
        deps = owner_dependencies(dependencies, owner["package"], runtime_support)
        if owner["package"] == agentd_fixture_policy.PACKAGE:
            agentd_owner_tests(run, repo, native, config, env, deps, junit)
            continue
        if owner["package"] == exec_server_version_support.PACKAGE:
            exec_server_version_support.run_owner(
                run, repo, native, config, env, deps, owner_command,
                qualification=qualification if complete else None)
            continue
        name = f"{mode}-{owner['package']}"
        cli = None
        if owner["package"] == "codex-hepta-infer-worker-host":
            env, cli = prepare_codex_cli(run, repo, native, env, deps, consumer="worker")
            deps += (cli,)
            admitted = run.stage(name + "-cli-admission", depends=deps,
                check=lambda _: admit_codex_cli(cli["result"], native))
            deps += (admitted,)
        owner_config = config
        owner_config_sha256 = None
        if owner["package"] == memory_fixture_policy.PACKAGE:
            owner_config = run.output / f"{mode}-memory-nextest.toml"
            configured = run.stage(name + "-configuration", depends=deps,
                check=lambda _, path=owner_config: memory_fixture_policy.write_configuration(config, path))
            deps += (configured,)
            if configured["status"] == "passed":
                owner_config_sha256 = configured["result"]["sha256"]
                run.summary["external_configuration_hashes"][str(owner_config)] = owner_config_sha256
            environment_holder = dict(env)
            evidence_root = run.output / "reports" / "memory-crash" / mode
            def prepare_memory_environment(_):
                prepared = memory_fixture_policy.owner_environment(env, evidence_root)
                environment_holder.clear()
                environment_holder.update(prepared)
                return {"evidence_root": str(evidence_root),
                        "inherited_fixture_keys_cleared": sorted(set(env) - set(prepared))}
            prepared = run.stage(name + "-fixture-environment", depends=deps,
                                 check=prepare_memory_environment)
            deps += (prepared,)
            env = environment_holder
        support_module = None
        support_state = None
        runtime_state, runtime_dependencies = None, ()
        support_dependencies = ()
        if owner["package"] == supervisor_fixture_policy.PACKAGE:
            support_module = supervisor_test_support
        elif owner["package"] == app_server_fixture_policy.PACKAGE:
            support_module = app_server_test_support
        elif owner["package"] == core_test_support.PACKAGE:
            support_module = core_test_support
        if support_module is not None:
            env, deps, support_state = support_module.prepare_support(
                run, repo, native, owner_config, env, deps)
            support_dependencies = deps
        selection = prepare_selection(run, repo, owner["package"], native, owner_config, env, deps)
        if selection is not None:
            deps += (selection,)
        if owner["package"] == memory_fixture_policy.PACKAGE:
            admitted = run.stage(name + "-configuration-admission", depends=deps,
                check=lambda _: memory_fixture_policy.admit_configuration(owner_config, owner_config_sha256))
            deps += (admitted,)
        if support_state is not None and support_module is not core_test_support:
            def support_admission(_):
                if support_module is app_server_test_support:
                    require(selection is not None and selection["status"] == "passed",
                            "App support requires its actual compiled test selection")
                    return support_module.admit_runtime(repo, owner_config, env, support_state,
                                                        selection["result"], run.output)
                return support_module.recheck(repo, owner_config, env, support_state)
            admitted = run.stage(name + "-support-admission", depends=deps, check=support_admission)
            deps += (admitted,)
        retained = None
        current_custody = complete or support_module is core_test_support
        if current_custody:
            retained = qualification.capture_stage(run, repo, owner["package"], native, owner_config,
                env, deps, name)
            deps += (retained,)
            if selection is not None:
                checked_selection = run.stage(name + "-current-selection-custody", depends=deps,
                    check=lambda _: qualification.check_selection(retained, selection["result"]))
                deps += (checked_selection,)
            if owner["package"] == artifact_fixture_policy.PACKAGE:
                original_protocols = run.stage(name + "-original-parent-protocols", depends=deps,
                    check=lambda _: qualification.artifact_original_admission(repo, retained, selection["result"]))
                deps += (original_protocols,)
        original_retained = retained
        if support_module is core_test_support:
            # Keep original custody, then bind the equally complete remapped
            # inventory before Nextest installs per-test helper variables.
            if retained is not None:
                runtime_state, runtime_dependencies, retained = core_workspace.prepare_runtime(
                    run, repo, native, owner_config, env, support_dependencies, retained, name)
                deps = runtime_dependencies
            bound = run.stage(name + "-support-admission", depends=deps,
                check=lambda _: core_test_support.admit_runtime(
                    repo, owner_config, env, support_state, retained, run.output, name, run=run))
            deps += (bound,)
        # Preserve an earlier manual/cached run before requiring a fresh receipt.
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / f"{name}-previous.xml")
            junit.unlink()
        def result(item):
            saved = run.output / "reports" / f"{name}.xml"
            shutil.copyfile(junit, saved)
            if owner_config_sha256 is not None:
                memory_fixture_policy.admit_configuration(owner_config, owner_config_sha256)
            if cli is not None:
                admit_codex_cli(cli["result"], native)
            exact = (qualification.verify_execution(retained, saved,
                selection["result"]["selected_test_ids"] if selection is not None else None,
                original_stage=original_retained if runtime_state is not None else None)
                if current_custody else None)
            actual = junit_result(saved, Path(item["stderr"]),
                                  selection["result"] if selection is not None else None)
            if current_custody:
                actual["exact_execution"] = exact
                if owner["package"] == artifact_fixture_policy.PACKAGE:
                    actual["original_parent_protocols"] = qualification.artifact_original_execution(
                        repo, retained, selection["result"], saved, item["stderr"])
            return actual
        command = owner_command(owner["package"], native, owner_config)
        if runtime_state is not None and runtime_state.get("ready") is True:
            command = core_workspace.execution_command(command, runtime_state)
        if complete and owner["package"] == "codex-hepta-infer-worker-host":
            command.extend(["--test-threads", "2"])
        run.stage(name, command, cwd=repo / "codex-rs",
                  env=env, check=result, depends=deps)
        if support_state is not None:
            # Retain input failures independently, including after a failing test.
            run.stage(name + "-support-posthash", depends=support_dependencies,
                check=lambda _: support_module.recheck(
                    repo, owner_config, env, support_state,
                    **({"completed": True, "run": run} if support_module is core_test_support else
                       {"completed": True} if support_module is app_server_test_support else {})))
        if runtime_state is not None:
            run.stage(name + "-runtime-posthash", depends=runtime_dependencies,
                check=lambda _: core_workspace.recheck(
                    runtime_state, run=run, label=name, completed=True))



def write_nextest_configuration(repo, config, store):
    text = (repo / "codex-rs/.config/nextest.toml").read_text()
    parsed = tomllib.loads(text)
    require(not parsed.get("store") and
            parsed["profile"]["local"]["junit"]["path"] == "junit.xml",
            "expected the existing local JUnit profile without a custom store")
    require(store.is_absolute() and not store.is_relative_to(repo),
            "nextest store must be outside the source checkout")
    config.write_text("[store]\ndir = " + json.dumps(str(store)) + "\n\n" + text)
    return {"path": str(config), "sha256": sha(config), "profile": "local",
            "store": str(store)}


def validate(repo, output, hepta_root, rustc, targets=None, original_workspace=None,
             feature_mode=None, complete_consumers=False, *,
             ndu_original_workspace=None, native_source_producer=None, native_archive=None, consumer_mode=None,
             native_elf_naming=None, native_source_preparation=None, native_elf_shared=None,
             native_source_layout=None, native_link_receipt=None, native_fd_link_receipt=None,
             original_sha2_custody_archive=None):
    if feature_mode is not None:
        require(feature_mode in ("both", "default", "native"), "invalid consumer mode")
        require(consumer_mode is None, "select only one consumer mode option")
        consumer_mode = "all" if feature_mode == "both" else feature_mode
    elif consumer_mode is None:
        consumer_mode = "all"
    require(native_source_preparation is None or native_source_producer is not None,
            "prepared source evidence requires an explicit native source producer")
    require(native_source_layout is None or (native_source_producer is not None and native_elf_naming is not None),
            "native source layout requires explicit source producer and ELF naming selections")
    modes = validation_matrix.consumer_modes(consumer_mode)
    run = Run(output)
    leases, claims = {}, {}
    source_retained = native_before = final_custody = transported = None
    run.summary["complete_consumer_gate_enabled"] = complete_consumers
    run.summary["output_root"] = str(output)
    run.summary["consumer_mode"] = consumer_mode
    run.summary["feature_mode"] = "both" if consumer_mode == "all" else consumer_mode
    if targets:
        run.summary["cargo_targets"] = {key: str(value) for key, value in targets.items()}
    temporary = run.stage("temporary-directory",
                          check=lambda _: create_validation_temporary_directory(output))
    if temporary["status"] != "passed":
        return run.finish()
    run.summary["temporary_directory"] = temporary["result"]
    base = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "CARGO_TERM_COLOR": "never",
            "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0", "NEXTEST_TEST_THREADS": "2",
            **{name: temporary["result"]["path"] for name in
               ("TMPDIR", "TEMP", "TMP", "HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")}}
    # Avoid inheriting an unrecorded compiler wrapper, native artifact selection
    # or flags. Callers must make these choices in checked repository config.
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                 "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CODEX_HIA_SIMILAR_POLICY_CONFIG",
                 "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD", "CARGO_TARGET_DIR", "RUSTC", "CARGO_BUILD_RUSTC",
                 sqlite_v6.ENVIRONMENT, "HIA_SQLITE_DURABLE_SESSION_BRIDGE_SHA256",
                 sqlite_v7.ENVIRONMENT, sqlite_v7.FIXTURE_ENVIRONMENT):
        base.pop(name, None)
    try:
        source = run.stage("source", check=lambda _: source_state(repo))
        source_retained, obligations = source, source
        if complete_consumers:
            source_retained = run.stage("current-source-retention", depends=(source,),
                check=lambda _: custody.archive_source(run, repo))
            obligations = run.stage("original-full-crate-obligations", depends=(source_retained,),
                check=lambda _: qualification.admit_algorithm_inputs(repo))
        inventory = run.stage("manifest", check=lambda _: manifest(repo))
        if inventory["status"] != "passed":
            return run.finish()
        data = inventory["result"]
        lock, owners = data["lock"], data["owners"]
        if complete_consumers:
            run.summary["same_domain_owner_admission"] = qualification.admit_same_domain_owner_manifest(repo, owners)
        run.summary["plan"] = validation_matrix.plan(data, consumer_mode, hepta_root is not None,
                                                        native_archive=native_archive is not None,
                                                        native_elf_naming=native_elf_naming is not None,
                                                        native_source_preparation=native_source_preparation is not None,
                                                        native_elf_shared=native_elf_shared is not None,
                                                        complete_consumers=complete_consumers,
                                                        native_source_layout=native_source_layout is not None,
                                                        native_link_receipt=native_link_receipt is not None,
                                                        native_fd_link_receipt=native_fd_link_receipt is not None)
        bound = run.stage("input-identity", depends=(source, inventory),
                          check=lambda _: validation_matrix.identity(repo, data, source["result"]))
        run.summary["input_identity"] = bound.get("result")
        oracle = run.stage("dispatch-original", check=lambda _: admit_git_oracles(repo))
        run.summary["raw_abi_modules"].extend(data["domain_abi_modules"])
        run.summary.update(source_root=str(repo), platform_count=data["platform_count"],
                           platform_components=data["platform_components"], owner_count=len(owners),
                           link_owner_count=len(data["link_owners"]),
                           python_owner_count=len(data["python_owners"]),
                           python_owners=data["python_owners"], toolchain=lock)
        run.save()
        hepta = hepta_root or output / "hepta"
        if hepta_root is None:
            init = run.stage("hepta-init", ["git", "init", str(hepta)], cwd=output, env=base)
            fetch = run.stage("hepta-fetch", ["git", "-C", str(hepta), "fetch", "--no-tags",
                              "--depth=1", lock["repository"], lock["revision"]],
                              cwd=output, env=base, depends=(init,))
            run.stage("hepta-checkout", ["git", "-C", str(hepta), "checkout", "--detach",
                      lock["revision"]], cwd=output, env=base, depends=(fetch,))
        def compiler_source(_):
            state = source_state(hepta)
            require(state["revision"] == lock["revision"], "Hepta HEAD differs from toolchain.json")
            require(not output.is_relative_to(hepta), "output must be outside an existing Hepta checkout")
            return state
        compiler = run.stage("hepta-source", check=compiler_source)
        base.update(HIA_SOURCE=str(hepta), HEPTA_SOURCE=str(hepta))
        def rust_tool(_):
            actual = rustc
            if actual is None:
                actual = Path(subprocess.check_output(["rustup", "which", "rustc"],
                              cwd=repo / "codex-rs", env=base, text=True).strip())
            actual = actual.resolve(strict=True)
            version = subprocess.check_output([str(actual), "-Vv"], env=base, text=True)
            return {"path": str(actual), "sha256": sha(actual), "version": version}
        rust = run.stage("rustc", check=rust_tool)
        if rust["status"] == "passed":
            base["RUSTC"] = rust["result"]["path"]
            base["HIA_ORACLE_RUSTC"] = rust["result"]["path"]
        sha2_stage, sha2_environment = original_sha2_custody.prepare(
            run, repo, base, data["domain_abi_modules"], dependencies=(source,),
            archive=original_sha2_custody_archive)
        native = output / "native"
        build_command = [sys.executable, repo / "hia/build.py", "--hepta-root", hepta, "--output", native]
        if native_source_producer is not None:
            build_command.extend(["--native-source-producer", native_source_producer])
            run.summary["native_source_selection"] = {
                "path": str(native_source_producer), "sha256": sha(native_source_producer)}
        if native_archive is not None:
            build_command.extend(["--native-archive", native_archive])
            run.summary["native_archive_selection"] = {
                "path": str(native_archive), "sha256": sha(native_archive)}
        if native_elf_naming is not None:
            build_command.extend(["--native-elf-naming", native_elf_naming])
            selection_hash = sha(native_elf_naming)
            run.summary["native_elf_naming_selection"] = {
                "path": str(native_elf_naming), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_elf_naming)] = selection_hash
        if native_elf_shared is not None:
            build_command.extend(["--native-elf-shared", native_elf_shared])
            selection_hash = sha(native_elf_shared)
            run.summary["native_elf_shared_selection"] = {
                "path": str(native_elf_shared), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_elf_shared)] = selection_hash
        if native_source_layout is not None:
            build_command.extend(["--native-source-layout", native_source_layout])
            selection_hash = sha(native_source_layout)
            run.summary["native_source_layout_selection"] = {
                "path": str(native_source_layout), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_source_layout)] = selection_hash
        if native_link_receipt is not None:
            build_command.extend(["--native-link-receipt", native_link_receipt])
            selection_hash = sha(native_link_receipt)
            run.summary["native_link_receipt_selection"] = {
                "path": str(native_link_receipt), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_link_receipt)] = selection_hash
        if native_fd_link_receipt is not None:
            build_command.extend(["--native-fd-link-receipt", native_fd_link_receipt])
            selection_hash = sha(native_fd_link_receipt)
            run.summary["native_fd_link_receipt_selection"] = {
                "path": str(native_fd_link_receipt), "sha256": selection_hash}
            run.summary["external_configuration_hashes"][str(native_fd_link_receipt)] = selection_hash
        build = run.stage("native-build", build_command, cwd=repo, env=base, depends=(source, compiler))
        preparation_dependency = ()
        if native_source_preparation is not None:
            def prepared_source(_):
                path = output / "reports/native-source-preparation.json"
                evidence = output / "reports/native-source-preparation"
                record, captured = source_preparation.capture(
                    native_source_preparation, native_source_producer, hepta, native, evidence)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
                run.summary["external_artifact_hashes"].update({str(p): digest for p, digest in captured.items()})
                return positive_report(path, "checks")
            # The selected build remains unusable until its fresh source evidence is admitted.
            build = run.stage("native-source-preparation", depends=(source, compiler, build), check=prepared_source)
            preparation_dependency = (build,)
        v6_stage, v6_environment = None, {}
        if data.get("sqlite_durable_session_v6", False):
            v6_stage, v6_environment = sqlite_v6.prepare(
                run, repo, hepta, base, (source, compiler, build, rust),
                build if build["name"] == "native-source-preparation" else None, sys.executable)
            v6_stage = sqlite_v6_container_controls(run, repo, base, v6_stage)
        v7_stage, v7_environment = None, {}
        if data.get("sqlite_owned_resource_v7", False):
            v7_stage, v7_environment = sqlite_v7.prepare(
                run, repo, hepta, base, (source, compiler, build, rust),
                build if build["name"] == "native-source-preparation" else None, sys.executable)
        native_env = {**base, "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
        run.summary["environment"] = {key: native_env.get(key) for key in
            ("HIA_SOURCE", "HEPTA_SOURCE", "CODEX_HIA_NATIVE_LIB_DIR", "RUSTC", "TMPDIR",
             "HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")}
        run.save()
        config = output / "nextest.toml"
        def nextest_configuration(_):
            return write_nextest_configuration(repo, config, output / "nextest")
        configured = run.stage("nextest-configuration", check=nextest_configuration)
        if configured["status"] == "passed":
            run.summary["external_configuration_hashes"][str(config)] = configured["result"]["sha256"]
        runtime_support = prepare_runtime_support(run, repo, owners, base)
        checks = [
            ("bridge-feature-routes", "test_hia_bridge_feature_routes.py", [], "checks"),
            ("build-receipt", "test_build_receipt.py", ["--artifacts", native], "checks"),
            ("current-admission", "test_current_build_admission.py", ["--artifacts", native], "checks"),
            ("token-admission", "test_scalar_build_admission.py",
             ["--artifacts", native, "--module", "token_budget"], "checks"),
            ("prefix-admission", "test_scalar_build_admission.py",
             ["--artifacts", native, "--module", "prefix_admission"], "checks"),
            ("seek-abi", "test_seek_sequence.py", ["--library", native / "libcodex_hia_seek_sequence.so",
             "--symbol", "codex_hia_seek_sequence"], "boundary_calls"),
            ("token-abi", "test_token_budget_abi.py", ["--library-dir", native], "native_calls"),
        ]
        if native_archive is not None:
            checks.append(("native-archive-budget", "test_native_archive_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
        if native_elf_naming is not None:
            checks.append(("native-elf-naming-budget", "test_native_elf_naming_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
            checks.append(("native-elf-remainders-budget", "test_native_elf_remainders_budget.py",
                           ["--artifacts", native, "--hepta-root", hepta], "checks"))
        if native_elf_shared is not None:
            checks.append(("native-elf-shared-budget", "test_native_elf_shared_budget.py",
                           ["--artifacts", native], "native_calls"))
        if native_source_layout is not None:
            checks.append(("native-source-layout-abi", "test_native_source_layout_abi.py",
                           ["--artifacts", native, "--hepta-root", hepta], "native_calls"))
        if native_link_receipt is not None:
            checks.append(("native-link-receipt-abi", "test_native_link_receipt_abi.py",
                           ["--artifacts", native, "--hepta-root", hepta], "native_calls"))
        if native_fd_link_receipt is not None:
            checks.append(("native-fd-link-receipt-abi", "test_native_fd_link_receipt_abi.py",
                           ["--artifacts", native, "--hepta-root", hepta], "native_calls"))
        if "fd_transfer" in data["platform_components"]:
            checks.append(("fd-build-receipt", "test_fd_transfer_build.py",
                           ["--artifacts", native], "checks"))
        if "fd_sync" in data["platform_components"]:
            checks.append(("fd-sync-build-receipt", "test_fd_sync_build.py",
                           ["--artifacts", native], "checks"))
        domain_modules = list(run.summary["raw_abi_modules"][2:])
        if "learning_ledger_envelope" in domain_modules:
            require("learning_ledger_event" in domain_modules,
                    "Ledger envelope verification requires its joint event gate")
            # The event gate executes the original Rust oracle and both native
            # codecs. The envelope gate verifies that exact report and its files.
            domain_modules.remove("learning_ledger_envelope")
            domain_modules.append("learning_ledger_envelope")
        for module in domain_modules:
            arguments = ["--library-dir", native, "--build-profile", "current-locked"]
            if module == "patch_application":
                arguments = ["--producer", repo, "--library-dir", native]
            if module == "operations_claim_transition" and original_workspace is not None:
                arguments.extend(["--original-workspace", original_workspace])
            if module == "ndu_fixed" and ndu_original_workspace is not None:
                arguments.extend(["--original-workspace", ndu_original_workspace])
            if module == "learning_ledger_envelope":
                arguments.extend(["--event-report",
                                  output / "reports/learning_ledger_event-abi.json"])
            checks.append((f"{module}-abi", f"test_{module}_abi.py", arguments,
                           "checks" if module == "learning_ledger_envelope" else "native_calls"))
        if "agent_run_start_cancel" in domain_modules:
            checks.append(("agent-run-drain-abi", "test_agent_run_drain_abi.py",
                           ["--library-dir", native, "--build-profile", "current-locked"],
                           "native_calls"))
            checks.append(("agent-run-indeterminate-abi", "test_agent_run_indeterminate_abi.py",
                           ["--library-dir", native, "--build-profile", "current-locked"],
                           "native_calls"))
        if "agent_run_transition" in domain_modules:
            checks.append(("agent-run-remove-closed-abi", "test_agent_run_remove_closed_abi.py",
                           ["--library-dir", native, "--build-profile", "current-locked"],
                           "native_calls"))
        if "objective_timestamp" in data["domain_abi_modules"]:
            checks.append(("objective-timestamp-receipt", "test_build_receipt.py",
                           ["--artifacts", native, "--mutation-module", "objective_timestamp"],
                           "checks"))
        shared_ndu = None
        shared_ndu_arguments = []
        if set(domain_modules) & {"ndu_aggregation", "ndu_preference"}:
            shared_ndu, shared_ndu_arguments = ndu_original_stages(run, repo, output, base, bound, rust)
        checked_gates = {}
        for name, script, arguments, count in checks:
            report = output / "reports" / f"{name}.json"
            command = [sys.executable, repo / "hia/tests" / script, *arguments, "--report", report]
            if script in ("test_hia_bridge_feature_routes.py",
                          "test_build_receipt.py", "test_seek_sequence.py",
                          "test_fd_transfer_build.py", "test_fd_sync_build.py", "test_supervisor_restart_abi.py",
                          "test_supervisor_lifecycle_abi.py",
                          "test_agent_run_deadline_abi.py",
                          "test_event_buffer_batch_abi.py",
                          "test_agentd_intuition_parity_abi.py",
                          "test_world_model_probabilities_abi.py",
                          "test_neuron_plasticity_abi.py",
                          "test_neuron_temporal_credit_abi.py",
                          "test_neuron_temporal_trace_abi.py",
                          "test_model_cache_freshness_abi.py",
                          "test_model_metadata_lookup_abi.py",
                          "test_timestamp_deadline_abi.py",
                          "test_timestamp_validation_abi.py", "test_timestamp_arithmetic_abi.py", "test_timestamp_epoch_abi.py", "test_timestamp_format_abi.py", "test_timestamp_calendar_abi.py",
                          "test_neuron_interval_plan_abi.py",
                          "test_neuron_calibration_abi.py",
                          "test_intuition_calibrated_abi.py",
                          "test_intuition_admission_abi.py",
                          "test_neuron_runtime_config_abi.py",
                          "test_neuron_output_plan_abi.py",
                          "test_neuron_calibration_profile_abi.py",
                          "test_neuron_tick_input_abi.py",
                          "test_neuron_f32_q24_abi.py",
                          "test_neuron_f32le_q24_abi.py",
                          "test_neuron_multimodal_affine_abi.py",
                          "test_binary64_affine_abi.py",
                          "test_inference_admission_abi.py",
                          "test_inference_journal_budget_abi.py",
                          "test_compact_capacity_abi.py",
                          "test_fleet_lease_abi.py",
                          "test_example_validation_abi.py",
                          "test_compact_retention_abi.py",
                          "test_compact_loss_accounting_abi.py",
                          "test_federation_terminal_plan_abi.py",
                          "test_objective_compile_plan_abi.py",
                          "test_memory_engram_expansion_abi.py",
                          "test_memory_engram_sparse_select_abi.py",
                          "test_memory_engram_confidence_abi.py",
                          "test_native_reserve_admission_abi.py", "test_native_dispatch_admission_abi.py",
                          "test_native_event_admission_abi.py",
                          "test_native_observation_admission_abi.py",
                          "test_knowledge_query_rules_abi.py",
                          "test_prompt_request_admission_abi.py",
                          "test_prompt_portfolio_selection_abi.py",
                          "test_prompt_local_shadow_abi.py",
                          "test_prompt_local_shadow_encoding_abi.py",
                          "test_intuition_selection_abi.py",
                          "test_intuition_assignment_abi.py",
                          "test_intuition_distribution_abi.py",
                          "test_intuition_request_admission_abi.py",
                          "test_intuition_encoding_abi.py",
                          "test_intuition_profile_encoding_abi.py",
                          "test_ndu_coefficient_profile_abi.py",
                          "test_agent_run_transition_abi.py",
                          "test_agent_run_remove_closed_abi.py",
                          "test_agent_run_context_abi.py",
                          "test_agent_run_start_cancel_abi.py",
                          "test_agent_run_drain_abi.py",
                          "test_agent_run_indeterminate_abi.py",
                          "test_cognitive_context_lease_abi.py",
                          "test_ndu_fixed_abi.py", "test_automation_interval_math_abi.py",
                          "test_ndu_recursive_abi.py",
                          "test_learning_ledger_event_abi.py",
                          "test_control_finalize_abi.py",
                          "test_control_prepare_plan_abi.py",
                          "test_control_collect_snapshot_abi.py",
                          "test_control_grant_requests_abi.py",
                          "test_control_state_apply_abi.py",
                          "test_control_owner_set_digest_abi.py",
                          "test_control_grant_request_digest_abi.py",
                          "test_control_prepared_plan_digest_abi.py",
                          "test_control_ndu_evaluation_digest_abi.py",
                          "test_control_snapshot_digest_abi.py",
                          "test_control_plan_receipt_digest_abi.py",
                          "test_control_candidate_digest_abi.py",
                          "test_control_planner_journal_abi.py",
                          "test_control_journal_anchor_abi.py",
                          "test_control_ndu_binding_abi.py",
                          "test_prompt_lifecycle_revision_abi.py",
                          "test_prompt_portfolio_step_abi.py",
                          "test_artifact_registry_decision_abi.py",
                          "test_learning_ledger_append_abi.py",
                          "test_learning_ledger_retrieval_abi.py") and "RUSTC" in base:
                command.extend(["--rustc", base["RUSTC"]])
            if script in ("test_neuron_temporal_trace_abi.py", "test_neuron_multimodal_affine_abi.py"):
                require("RUSTC" in base, "temporal original requires the actual pinned Rust compiler")
                command.extend(["--cargo", Path(base["RUSTC"]).resolve().with_name("cargo")])
            if script == "test_agentd_intuition_parity_abi.py":
                require("RUSTC" in base, "Agentd original types require the actual pinned Rust compiler")
                command.extend(["--cargo", Path(base["RUSTC"]).resolve().with_name("cargo")])
            if script in ("test_model_cache_freshness_abi.py", "test_timestamp_deadline_abi.py",
                          "test_model_metadata_lookup_abi.py", "test_timestamp_validation_abi.py", "test_timestamp_arithmetic_abi.py", "test_timestamp_epoch_abi.py", "test_timestamp_format_abi.py", "test_timestamp_calendar_abi.py"):
                require("RUSTC" in base, "complete original crate requires the actual pinned Rust compiler")
                command.extend(["--cargo", Path(base["RUSTC"]).resolve().with_name("cargo")])
            if script == "test_example_validation_abi.py":
                command.extend(["--cargo", shutil.which("cargo") or "cargo"])
            deps = ((build, rust, oracle) if script in
                    ("test_responses_dispatch_abi.py", "test_operations_claim_transition_abi.py",
                     "test_ndu_fixed_abi.py", "test_model_cache_freshness_abi.py",
                     "test_example_validation_abi.py", "test_timestamp_deadline_abi.py",
                     "test_model_metadata_lookup_abi.py", "test_timestamp_validation_abi.py", "test_timestamp_arithmetic_abi.py", "test_timestamp_epoch_abi.py", "test_timestamp_format_abi.py", "test_timestamp_calendar_abi.py")
                    else (build, rust))
            if script == "test_learning_ledger_envelope_abi.py":
                deps += (checked_gates["learning_ledger_event-abi"],)
            ndu_gate = script in ("test_ndu_aggregation_abi.py", "test_ndu_preference_abi.py")
            if ndu_gate:
                require(shared_ndu is not None, "missing shared NDU original stage")
                command.extend(shared_ndu_arguments)
                deps += (shared_ndu,)
            gate_environment = native_env
            if name.removesuffix("-abi") in original_sha2_custody.REQUIRED_MODULES:
                require(sha2_stage is not None, "missing original SHA2 custody input stage")
                deps += (sha2_stage,)
                gate_environment = {**gate_environment, **sha2_environment}
            if name == "bridge-feature-routes" and v6_stage is not None:
                deps += (v6_stage,)
                gate_environment = {**gate_environment, **v6_environment}
            if name == "bridge-feature-routes" and v7_stage is not None:
                deps += (v7_stage,)
                gate_environment = {**gate_environment, **{
                    key: value for key, value in v7_environment.items() if key == sqlite_v7.ENVIRONMENT}}
            if script in ("test_tabular_statistics_abi.py",
                          "test_tabular_cell_bounds_abi.py",
                          "test_cognitive_learned_order_abi.py",
                          "test_tabular_grid_lookup_abi.py",
                          "test_memory_engram_active_confidence_abi.py",
                          "test_memory_engram_path_compare_abi.py",
                          "test_memory_engram_resource_budget_abi.py") and "RUSTC" in base:
                gate_environment = {**native_env, "HIA_ORACLE_RUSTC": base["RUSTC"]}
            if script == "test_ndu_fixed_abi.py":
                # The frozen Rust oracle must use its historical Cargo profiles.
                # Current consumer build settings belong only to the current lane.
                removed_profiles = sorted(key for key in native_env
                                          if key.startswith("CARGO_PROFILE_"))
                gate_environment = {key: value for key, value in native_env.items()
                                    if key not in removed_profiles}
                run.summary["ndu_original_profile_environment"] = {
                    "removed_current_override_keys": removed_profiles,
                    "historical_profiles_overridden": False,
                }
            if script == "test_build_receipt.py":
                # This gate mutates independent fixture copies of toolchain/build inputs.
                # Keep their own selection instead of redirecting to the parent pin.
                gate_environment = dict(gate_environment)
                gate_environment.pop("CODEX_HIA_TOOLCHAIN_JSON", None)
            report_check = (
                (lambda _, p=report, c=base.get("RUSTC"), d=native:
                    admit_agent_run_context_report(p, rustc=c, library_dir=d))
                if script == "test_agent_run_context_abi.py"
                else (lambda _, p=report, key=count: positive_report(p, key))
            )
            if ndu_gate:
                report_check = lambda _, p=report, d=native: ndu_report(p, "native_calls", live=True, library_dir=d)
            if name == application.ABI_STAGE:
                report_check = lambda _, p=report: application.admit_abi(repo, native, p)
            if complete_consumers:
                raw_report_check = report_check

                def report_check(stdout, raw=raw_report_check, p=report, n=name, key=count):
                    domain_admission = raw(stdout)
                    admitted = qualification.matrix_formal_report(
                        run, repo, p, n, key, Path(base["RUSTC"]), lock, positive_report)
                    return {**admitted, "domain_admission": domain_admission}

            checked = run.stage(name, command, cwd=repo, env=gate_environment, depends=deps,
                                check=report_check, wall_seconds=60 if ndu_gate else None)
            checked_gates[name] = checked
            if name == "ndu_fixed-abi":
                # Retain the complete original 32-byte ABI gate. Its actual Rust
                # answer stream is the sole arithmetic oracle for both wire formats.
                convergence_report = output / "reports/ndu-fixed-convergence-abi.json"
                legacy_sha = sha(report) if checked["status"] == "passed" else "unavailable"
                run.stage("ndu-fixed-convergence-abi",
                          [sys.executable, repo / "hia/tests/test_ndu_fixed_convergence_abi.py",
                           "--library-dir", native, "--legacy-report", report,
                           "--legacy-report-sha256", legacy_sha, "--report", convergence_report],
                          cwd=repo, env=native_env, depends=(checked,),
                          check=lambda _, p=convergence_report: positive_report(p, "native_calls"))
        if complete_consumers:
            native_snapshot = run.stage("native-artifacts-before-consumers", depends=(build,),
                check=lambda _: custody.native_inventory(native))
            if native_snapshot["status"] == "passed":
                native_before = native_snapshot["result"]
        def claim(mode, environment):
            lease = target_provenance.Lease(
                repo, Path(run.summary["cargo_targets"][mode]), mode, base.get("RUSTC"), environment,
                output / "reports" / (mode + "-target-provenance.json"),
                native if mode == "native" else None)
            leases[mode] = lease
            return lease.acquire()
        if "default" in modes:
            claims["default"] = run.stage("default-target-origin", depends=(source, rust, bound, configured),
                                          check=lambda _: claim("default", base))
            complete_dependencies = (source, source_retained, obligations, rust, configured, claims["default"], *preparation_dependency)
            if complete_consumers:
                qualification.additional_default_packages(run, repo, config, base, complete_dependencies,
                    owner_command, junit_result, packages=qualification.supporting_packages(owners))
            owner_tests(run, repo, owners, False, config, base,
                        complete_dependencies, runtime_support)
        if "native" in modes:
            policy_report = output / "reports/policy-prepare.json"
            def policy_configuration(_):
                value = json.loads(policy_report.read_text())
                require(value.get("passed") is True, "policy preparation did not pass")
                require(set(value["environment"]) == {"RUSTC_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"},
                        "unexpected policy environment")
                native_env.update(value["environment"])
                return {"report": str(policy_report), "actual_compiler_artifacts_qualified": False}
            application_inputs = ([item for name in application_public.SCRIPTS
                                   for item in ("--bind-input", repo / "hia/tests" / name)]
                                  if "patch_application" in lock.get("modules", []) else [])
            prepare = run.stage("policy-prepare", [sys.executable, repo / "hia/prepare_unified_diff_policy.py",
                                "--repo", repo, "--rustc", base.get("RUSTC", "missing-rustc"),
                                "--config", output / "policy/config.json",
                                "--receipt-root", output / "policy/receipts", "--bind-input",
                                config, *application_inputs, "--report", policy_report], cwd=repo, env=base,
                                depends=(source, rust, configured, *preparation_dependency), check=policy_configuration)
            native_gates = (checked_gates["current-admission"],)
            if "fd_transfer" in data["platform_components"]:
                native_gates += (checked_gates["fd-build-receipt"],)
            if "fd_sync" in data["platform_components"]:
                native_gates += (checked_gates["fd-sync-build-receipt"],)
            claims["native"] = run.stage("native-target-origin",
                depends=(source, rust, bound, build, *native_gates),
                check=lambda _: claim("native", native_env))
            # A real Cargo artifact event is necessary to admit both fresh and cached
            # similar arithmetic policy receipts; configuration alone is not evidence.
            policy_env = {**native_env, "CARGO_TARGET_DIR": run.summary["cargo_targets"]["native"]}
            # A new qualification has a new receipt root. Cargo may otherwise reuse
            # similar without invoking its wrapper, leaving no defining-crate receipt
            # for this run. Refresh only this crate in the owned native cache.
            refreshed = run.stage("policy-defining-crate-refresh",
                                  ["cargo", "clean", "--locked", "-p", "similar", "--target-dir",
                                   run.summary["cargo_targets"]["native"]],
                                  cwd=repo / "codex-rs", env=policy_env, depends=(build, prepare, claims["native"]))
            policy_build = run.stage("policy-consumer-build", ["cargo", "build", "--locked",
                                     "-p", "codex-apply-patch", "--lib", "--features",
                                     "codex-apply-patch/hia-native", "--message-format=json"],
                                     cwd=repo / "codex-rs", env=policy_env, depends=(refreshed,))
            def policy_admission(item):
                value = json.loads(Path(item["stdout"]).read_text())
                require(value.get("passed") is True and value.get("consumer_artifacts"),
                        "no admitted compiler artifact")
                return {"consumer_artifacts": len(value["consumer_artifacts"])}
            admitted = run.stage("policy-admission", [sys.executable, repo / "hia/similar_policy.py",
                                 "--verify-cargo-log", output / "logs/policy-consumer-build.stdout"],
                                 cwd=repo, env=policy_env, depends=(policy_build,), check=policy_admission)
            if "patch_application" in lock.get("modules", []):
                caller = application.CALLER_STAGE
                caller_target = output / "cargo" / caller
                def fresh_caller_target(_):
                    caller_target.mkdir(parents=True, exist_ok=False)
                    require(not any(caller_target.iterdir()), "application caller target must start empty")
                    return {"target": str(caller_target), "observed_empty": True}
                prerequisites = (source, source_retained, obligations, rust, oracle, build, admitted,
                                 checked_gates[application.ABI_STAGE], checked_gates["current-admission"])
                target_ready = run.stage(caller + "-target", depends=prerequisites, check=fresh_caller_target)
                report = output / "reports" / (caller + ".json")
                run.stage(caller, [sys.executable, repo / "hia/tests/test_native_patch_application_v2_caller.py",
                          "--producer", repo, "--reference-repo", repo, "--library-dir", native,
                          "--rustc", base.get("RUSTC", "missing-rustc"),
                          "--work-dir", output / (caller + "-work"), "--report", report],
                          cwd=repo, env={**native_env, "CARGO_TARGET_DIR": str(caller_target)},
                          depends=(*prerequisites, target_ready),
                          check=lambda _: qualification.matrix_formal_report(
                              run, repo, report, caller, "complete_public_pairs", Path(base["RUSTC"]), lock, positive_report))
            if v6_stage is not None:
                sqlite_v6_runtime.owner_tests(
                    run, repo, config, {**native_env, **v6_environment},
                    (source, source_retained, obligations, rust, build, configured, claims["native"], v6_stage),
                    owner_command, junit_result)
            if v7_stage is not None:
                sqlite_v7.owner_tests(
                    run, repo, config, {**native_env, **v7_environment},
                    (source, source_retained, obligations, rust, build, configured, claims["native"], v7_stage),
                    owner_command, junit_result)
            # Owners are separate invocations so a broken crate cannot hide the other
            # results or turn a zero-test crate into a successful aggregate count.
            for owner in owners:
                deps = (source, source_retained, obligations, rust, build, configured, claims["native"])
                env = native_env if prepare["status"] == "passed" else {**base,
                      "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
                if "unified_diff" in owner["modules"]:
                    deps += (admitted,)
                owner_tests(run, repo, [owner], True, config, env, deps, runtime_support)
            if complete_consumers:
                deps = (source, source_retained, obligations, rust, build, configured,
                        claims["native"], admitted)
                env = native_env if prepare["status"] == "passed" else {**base,
                      "CODEX_HIA_NATIVE_LIB_DIR": str(native)}
                qualification.additional_native_packages(run, repo, config, env, deps,
                    owner_command, junit_result,
                    packages=qualification.supporting_native_packages(owners))
        def unchanged(_):
            require(sha(Path(__file__)) == run.summary["driver"]["sha256"],
                    "validation driver changed during execution")
            require(source_state(repo) == source.get("result"), "source identity changed during validation")
            require(manifest(repo) == data, "HIA source/owner manifest changed during validation")
            require(validation_matrix.identity(repo, data, source["result"]) == bound.get("result"),
                    "frozen source bytes changed during validation")
            require(source_state(hepta) == compiler.get("result"), "compiler source changed during validation")
            for path, expected in run.summary["external_configuration_hashes"].items():
                require(sha(Path(path)) == expected, "external nextest configuration changed: " + path)
            for path, expected in run.summary["external_artifact_hashes"].items():
                require(sha(Path(path)) == expected, "external runtime fixture changed: " + path)
            if v6_stage is not None and v6_stage["status"] == "passed":
                sqlite_v6.recheck(output, run.summary)
            if v7_stage is not None and v7_stage["status"] == "passed":
                sqlite_v7.recheck(output, run.summary)
            return {"unchanged": True}
        postcheck = run.stage("inputs-unchanged", check=unchanged)
        if complete_consumers:
            final_custody = run.stage("current-source-native-and-retained-ELFs-final",
                check=lambda _: custody.finish(run, repo, source_retained, native_before))
        for mode in modes:
            run.stage(mode + "-target-provenance", depends=(claims[mode], postcheck),
                      check=lambda item, selected=mode: leases[selected].finish(all(
                          row["status"] == "passed" for row in run.summary["stages"] if row is not item)))
        if complete_consumers:
            transported = run.stage(transport.STAGE, check=lambda _: transport.freeze(run))
        run.stage("plan-coverage", check=lambda _: validation_matrix.coverage(
            run.summary, run.summary["plan"], finishing=True))
    except Exception as error:
        run.summary["stages"].append({"name": "orchestration", "status": "failed",
                                      "error": f"{type(error).__name__}: {error}"})
    finally:
        if complete_consumers and final_custody is None:
            run.stage("current-source-native-and-retained-ELFs-final",
                check=lambda _: custody.finish(run, repo, source_retained, native_before))
        if complete_consumers and transported is None:
            run.stage(transport.STAGE, check=lambda _: transport.freeze(run))
        for lease in leases.values():
            lease.abort("validation did not complete its target provenance stage")
        run.save()
    return run.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path, help="new directory outside both checkouts")
    action.add_argument("--list-oracles", action="store_true",
                        help="print immutable Git oracle inputs for explicit setup; never fetch")
    parser.add_argument("--hepta-root", type=Path, default=os.environ.get("HIA_SOURCE"))
    parser.add_argument("--rustc", type=Path, help="actual rustc binary; default: rustup which rustc")
    parser.add_argument("--native-source-producer", type=Path,
                        help="explicit pinned native producer selection; forwarded without fallback")
    parser.add_argument("--native-source-layout", type=Path,
                        help="explicit HIA source-package layout; requires producer and ELF naming")
    parser.add_argument("--native-source-preparation", type=Path,
                        help="fresh official cold/bootstrap preparation directory; capture for matrix replay")
    parser.add_argument("--native-archive", type=Path,
                        help="explicit HIA archive selection; independent of source producer")
    parser.add_argument("--native-elf-naming", type=Path,
                        help="explicit HIA ELF naming selection; independent of source producer and archive")
    parser.add_argument("--native-elf-shared", type=Path,
                        help="explicit HIA shared linker; independent of producer, archive and naming")
    parser.add_argument("--native-link-receipt", type=Path,
                        help="explicit HIA canonical static-link receipt selection; never falls back")
    parser.add_argument("--native-fd-link-receipt", type=Path,
                        help="explicit independent FD receipt selection; pending native pins are refused")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--consumer-mode", choices=("all", "default", "native"), default=None,
                       help="complete consumer mode; common source/build/ABI gates always run")
    modes.add_argument("--feature-mode", choices=("both", "default", "native"),
                       help="compatible owner mode selection; both runs complete default/native consumers")
    parser.add_argument("--default-target-dir", type=Path, help="external reusable default Cargo cache")
    parser.add_argument("--native-target-dir", type=Path, help="separate external native Cargo cache")
    parser.add_argument("--operations-original-workspace", type=Path,
                        help="prepared historical operations oracle checkout; no current lock substitution")
    parser.add_argument("--ndu-original-workspace", type=Path,
                        help="prepared historical NDU oracle checkout; no current lock substitution")
    parser.add_argument("--original-sha2-custody-archive", type=Path,
                        help="explicit original SHA2 dependency archive; never substitutes current dependencies")
    args = parser.parse_args()
    if args.feature_mode is not None:
        args.consumer_mode = "all" if args.feature_mode == "both" else args.feature_mode
    elif args.consumer_mode is None:
        args.consumer_mode = "all"
    repo = args.repo.resolve(strict=True)
    if args.list_oracles:
        print(json.dumps(git_oracles(repo), indent=2))
        return 0
    output = args.output.resolve()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        parser.error("this native gate currently requires Linux x86-64")
    if output.is_relative_to(repo):
        parser.error("--output must be outside the source checkout")
    hepta = args.hepta_root.resolve(strict=True) if args.hepta_root else None
    original = args.operations_original_workspace.resolve(strict=True) if args.operations_original_workspace else None
    ndu_original = args.ndu_original_workspace.resolve(strict=True) if args.ndu_original_workspace else None
    originals = [path for path in (original, ndu_original) if path is not None]
    for path in originals:
        if path.is_relative_to(repo) or repo.is_relative_to(path) or output.is_relative_to(path):
            parser.error("the original oracle workspace must be separate from the current checkout and output")
    if hepta and output.is_relative_to(hepta):
        parser.error("--output must be outside the Hepta checkout")
    preparation = args.native_source_preparation.resolve(strict=True) if args.native_source_preparation else None
    if args.native_source_layout and (not args.native_source_producer or not args.native_elf_naming):
        parser.error("native source layout requires explicit source producer and ELF naming selections")
    if preparation and (not args.native_source_producer or output.is_relative_to(preparation)):
        parser.error("source preparation requires an explicit producer and a separate output")
    targets = {mode: (getattr(args, mode + "_target_dir") or output / "cargo" / mode).resolve()
               for mode in ("default", "native")}
    for target in targets.values():
        if target.is_relative_to(repo) or (hepta and target.is_relative_to(hepta)):
            parser.error("Cargo target directories must be outside both source checkouts")
        if any(target.is_relative_to(path) for path in originals):
            parser.error("Cargo target directories must be outside the original oracle workspace")
        if preparation and target.is_relative_to(preparation):
            parser.error("Cargo targets must be outside prepared source evidence")
    if any(targets[a].is_relative_to(targets[b])
           for a, b in (("default", "native"), ("native", "default"))):
        parser.error("default and native Cargo target directories must be separate")
    try:
        output.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error("--output already exists; preserve prior attempts and choose a new directory")
    producer = args.native_source_producer.resolve(strict=True) if args.native_source_producer else None
    archive = args.native_archive.resolve(strict=True) if args.native_archive else None
    naming = args.native_elf_naming.resolve(strict=True) if args.native_elf_naming else None
    shared = args.native_elf_shared.resolve(strict=True) if args.native_elf_shared else None
    layout = args.native_source_layout.resolve(strict=True) if args.native_source_layout else None
    receipt = args.native_link_receipt.resolve(strict=True) if args.native_link_receipt else None
    fd_receipt = args.native_fd_link_receipt.resolve(strict=True) if args.native_fd_link_receipt else None
    return validate(repo, output, hepta, args.rustc, targets=targets,
                    original_workspace=original, ndu_original_workspace=ndu_original,
                    native_source_producer=producer, native_archive=archive, consumer_mode=args.consumer_mode,
                    native_elf_naming=naming, native_source_preparation=preparation, native_elf_shared=shared,
                    complete_consumers=True, native_source_layout=layout, native_link_receipt=receipt,
                    native_fd_link_receipt=fd_receipt,
                    original_sha2_custody_archive=(args.original_sha2_custody_archive.resolve()
                                                   if args.original_sha2_custody_archive else None))


if __name__ == "__main__":
    raise SystemExit(main())
