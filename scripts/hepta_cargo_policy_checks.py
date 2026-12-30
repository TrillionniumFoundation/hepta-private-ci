#!/usr/bin/env python3
"""Verify current Cargo vendor tests while preserving the original case inventory."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tomllib
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
INVENTORY = json.loads(
    Path(__file__).with_name("hepta_cargo_policy_inventory.json").read_text()
)
VENDORS = INVENTORY["vendors"]
FEATURES = "secret-service/crypto-rust,zbus-secret-service-keyring-store/crypto-rust"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def source_hashes(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Source symlink is not permitted: {path}")
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return result


def prepare_harness(evidence):
    harness = evidence / "vendor-harness"
    harness.mkdir()
    copied = {}
    for name, vendor in VENDORS.items():
        source = ROOT / "codex-rs/third_party" / vendor["directory"]
        destination = harness / vendor["directory"]
        before = source_hashes(source)
        shutil.copytree(source, destination)
        after = source_hashes(destination)
        if before != after:
            raise ValueError(f"Harness copy differs from input: {name}")
        copied[name] = before
    manifest = '[workspace]\nresolver = "2"\nmembers = ' + json.dumps(
        [item["directory"] for item in VENDORS.values()]
    )
    manifest += "\n\n[patch.crates-io]\n"
    for name, vendor in VENDORS.items():
        manifest += f'{name} = {{ path = "{vendor["directory"]}" }}\n'
    (harness / "Cargo.toml").write_text(manifest)
    shutil.copyfile(ROOT / "codex-rs/Cargo.lock", harness / "Cargo.lock")
    shutil.copyfile(harness / "Cargo.lock", evidence / "harness-seed.Cargo.lock")
    shutil.copyfile(
        ROOT / "codex-rs/rust-toolchain.toml", harness / "rust-toolchain.toml"
    )
    config = harness / ".config"
    config.mkdir()
    (config / "nextest.toml").write_text(
        '[profile.default]\nslow-timeout = { period = "30s", terminate-after = 2 }\n'
        'retries = 1\n[profile.default.junit]\npath = "junit.xml"\n'
        '[profile.local]\nretries = 1\n[profile.local.junit]\npath = "junit.xml"\n'
    )
    (harness / "justfile").write_text(
        'test-doc:\n    cargo test --workspace --doc --locked --features "'
        + FEATURES
        + '" -- --test-threads=1\n\n'
        'clippy:\n    cargo clippy --workspace --tests --locked --features "'
        + FEATURES
        + '" -- -D warnings\n'
    )
    write_json(evidence / "harness-source-hashes.json", copied)
    print(
        f"Copied all vendor files byte-for-byte into {harness}; production lock used as resolver seed"
    )


def package_identity(package):
    return package["name"], package["version"], package.get("source")


def normal_closure(metadata):
    packages = {item["id"]: item for item in metadata["packages"]}
    nodes = {item["id"]: item for item in metadata["resolve"]["nodes"]}
    pending = [
        item["id"]
        for item in packages.values()
        if item["name"] in VENDORS and item.get("source") is None
    ]
    visited = set()
    while pending:
        identity = pending.pop()
        if identity in visited:
            continue
        visited.add(identity)
        for edge in nodes[identity]["deps"]:
            if any(kind["kind"] in (None, "build") for kind in edge["dep_kinds"]):
                pending.append(edge["pkg"])
    return {
        package_identity(packages[identity]): nodes[identity]["features"]
        for identity in visited
    }


def verify_graph(evidence):
    production = json.loads((evidence / "metadata.json").read_text())
    harness = json.loads((evidence / "harness-metadata.json").read_text())
    copied = json.loads((evidence / "harness-source-hashes.json").read_text())
    manifest = tomllib.loads((ROOT / "codex-rs/Cargo.toml").read_text())
    patches = manifest["patch"]["crates-io"]
    members = set(production["workspace_members"])
    if len(members) != len(production["workspace_members"]):
        raise ValueError("Duplicate production workspace membership")
    if Path(production["workspace_root"]) != ROOT / "codex-rs":
        raise ValueError("Production metadata has the wrong workspace root")
    if Path(harness["workspace_root"]) != evidence / "vendor-harness":
        raise ValueError("Harness metadata has the wrong workspace root")
    production_nodes = {node["id"]: node for node in production["resolve"]["nodes"]}
    harness_nodes = {node["id"]: node for node in harness["resolve"]["nodes"]}
    selected_harness = set()
    selected = {}
    for name, vendor in VENDORS.items():
        directory = ROOT / "codex-rs/third_party" / vendor["directory"]
        expected = directory / "Cargo.toml"
        version = tomllib.loads(expected.read_text())["package"]["version"]
        if (ROOT / "codex-rs" / patches[name]["path"]).resolve() != directory:
            raise ValueError(
                f"Production patch does not select the maintained source: {name}"
            )
        packages = [p for p in production["packages"] if p["name"] == name]
        candidates = [p for p in harness["packages"] if p["name"] == name]
        expected_harness = evidence / "vendor-harness" / vendor["directory"]
        if (
            len(packages) != 1
            or packages[0].get("source") is not None
            or Path(packages[0]["manifest_path"]) != expected
            or packages[0]["version"] != version
        ):
            raise ValueError(
                f"Production graph did not select the exact local source: {name}"
            )
        if (
            len(candidates) != 1
            or candidates[0].get("source") is not None
            or Path(candidates[0]["manifest_path"]) != expected_harness / "Cargo.toml"
            or candidates[0]["version"] != version
        ):
            raise ValueError(
                f"Harness graph did not select the exact copied source: {name}"
            )
        selected_harness.add(candidates[0]["id"])
        if (
            source_hashes(directory) != copied[name]
            or source_hashes(expected_harness) != copied[name]
        ):
            raise ValueError(f"Vendor source changed after the complete copy: {name}")
        production_features = production_nodes[packages[0]["id"]]["features"]
        harness_features = harness_nodes[candidates[0]["id"]]["features"]
        if name != "i18n-config" and (
            "crypto-rust" not in production_features
            or "crypto-rust" not in harness_features
        ):
            raise ValueError(
                f"The maintained encrypted Rust backend is missing: {name}"
            )
        selected[name] = {
            "version": version,
            "production_manifest": str(expected),
            "production_workspace_member": packages[0]["id"] in members,
            "production_features": production_features,
            "harness_manifest": str(expected_harness / "Cargo.toml"),
            "harness_features": harness_features,
        }
    if set(harness["workspace_members"]) != selected_harness:
        raise ValueError("Harness membership differs from the three copied packages")
    production_graph = normal_closure(production)
    harness_graph = normal_closure(harness)
    unexpected = sorted(set(harness_graph) - set(production_graph), key=str)
    checksum_maps = []
    for path in (ROOT / "codex-rs/Cargo.lock", evidence / "vendor-harness/Cargo.lock"):
        lock = tomllib.loads(path.read_text())
        checksum_maps.append(
            {
                (p["name"], p["version"], p.get("source")): p.get("checksum")
                for p in lock["package"]
            }
        )
    differences = [
        identity
        for identity in harness_graph
        if identity not in checksum_maps[0]
        or identity not in checksum_maps[1]
        or checksum_maps[0][identity] != checksum_maps[1][identity]
    ]
    comparison = {
        "production_workspace_members": sorted(members),
        "production_workspace_member_count": len(members),
        "selected_local_sources": selected,
        "production_normal_graph": [
            {"identity": k, "features": v}
            for k, v in sorted(production_graph.items(), key=str)
        ],
        "harness_normal_graph": [
            {"identity": k, "features": v}
            for k, v in sorted(harness_graph.items(), key=str)
        ],
        "harness_packages_absent_from_production_normal_graph": unexpected,
        "checksum_differences": differences,
        "feature_sets_are_recorded_not_claimed_identical": True,
        "metadata_sha256": hashlib.sha256(
            (evidence / "metadata.json").read_bytes()
        ).hexdigest(),
        "harness_metadata_sha256": hashlib.sha256(
            (evidence / "harness-metadata.json").read_bytes()
        ).hexdigest(),
    }
    write_json(evidence / "normal-graph-comparison.json", comparison)
    if unexpected or differences:
        raise ValueError(
            "Harness normal/build identities or checksums differ from production"
        )
    print(
        "The complete copied sources and normal/build dependency identities match production"
    )


def current_test_inventory(listed):
    """Retain all original and maintained cases, plus every compiled current case."""
    suites = listed["rust-suites"]
    original = {
        (name, case["runtime_name"]): dict(case)
        for name, vendor in VENDORS.items()
        for case in vendor["tests"]
    }
    maintained = {
        (name, case["runtime_name"]): dict(case)
        for name, cases in INVENTORY["maintained_tests"].items()
        for case in cases
    }
    if len(original) != 100 or len(maintained) != 13 or set(original) & set(maintained):
        raise ValueError("The reviewed original100 or maintained13 inventory changed")
    if any(name not in VENDORS for name, _ in maintained):
        raise ValueError("Maintained case belongs to an unknown package")
    if any(
        case["ignored"] or case["no_github_actions"] for case in maintained.values()
    ):
        raise ValueError("A maintained regression acquired an exclusion")
    expected = {**original, **maintained}
    observed = {}
    for binary, suite in suites.items():
        name = suite["package-name"]
        if name not in VENDORS:
            raise ValueError(f"Unexpected vendor test package: {name}")
        for test_name, case in suite["testcases"].items():
            identity = (name, test_name)
            if identity in observed or type(case.get("ignored")) is not bool:
                raise ValueError(f"Duplicate or invalid compiled case: {identity}")
            observed[identity] = {"binary": binary, **case}
    effective = dict(expected)
    for identity, case in observed.items():
        if identity not in expected:
            if case["ignored"]:
                raise ValueError(f"Additional current test is ignored: {identity}")
            effective[identity] = {
                "runtime_name": identity[1],
                "ignored": False,
                "no_github_actions": False,
                "additional_current_case": True,
            }
    report = []
    failures = []
    for identity, case in effective.items():
        actual = observed.get(identity)
        if case["no_github_actions"]:
            state = "not_executed_original_GITHUB_ACTIONS_guard"
            valid = actual is None or actual["ignored"]
        elif case["ignored"]:
            state = "not_executed_original_ignore"
            valid = actual is not None and actual["ignored"]
        else:
            state = "required_execution"
            valid = (
                actual is not None
                and not actual["ignored"]
                and actual.get("filter-match", {}).get("status") == "matches"
            )
        report.append(
            {
                "package": identity[0],
                "test": identity[1],
                "original_case": identity in original,
                "maintained_case": identity in maintained,
                "source_status": state,
                "listed": actual,
                "valid": bool(valid),
            }
        )
        if not valid:
            failures.append(identity)
    if failures:
        raise ValueError(f"Missing, newly ignored or filtered tests: {failures}")
    return effective, report


def verify_list(evidence):
    list_path = evidence / "vendor-test-list.json"
    listed = json.loads(list_path.read_text())
    effective, report = current_test_inventory(listed)
    required = sum(
        not case["ignored"] and not case["no_github_actions"]
        for case in effective.values()
    )
    write_json(
        evidence / "vendor-test-inventory-check.json",
        {
            "list_sha256": hashlib.sha256(list_path.read_bytes()).hexdigest(),
            "original_source_cases": 100,
            "original_required_cases": 89,
            "maintained_required_cases": 13,
            "original_unexecuted": 11,
            "current_compiled_and_original_cases": len(effective),
            "required_execution": required,
            "tests": report,
            "additional_cases_are_required": True,
            "original_exclusions_are_not_passes": True,
        },
    )
    print(
        f"Original100 and maintained13 cases retained; {required} current cases require execution"
    )


def verify_lock(evidence):
    packages = tomllib.loads((ROOT / "codex-rs/Cargo.lock").read_text())["package"]
    required = {
        name: tomllib.loads(
            (
                ROOT / "codex-rs/third_party" / vendor["directory"] / "Cargo.toml"
            ).read_text()
        )["package"]["version"]
        for name, vendor in VENDORS.items()
    }
    missing = []
    for name, version in required.items():
        selected = [p for p in packages if p["name"] == name]
        if (
            len(selected) != 1
            or selected[0]["version"] != version
            or selected[0].get("source") is not None
        ):
            missing.append((name, version))
    if len([p for p in packages if p["name"] == "keyring-core"]) != 1:
        missing.append(("keyring-core", "one current resolution"))
    forbidden = {
        ("basic-toml", "0.1.10"),
        ("zbus_names", "4.3.4"),
        ("zvariant", "5.15.0"),
        ("zvariant_derive", "5.15.0"),
        ("rustls-webpki", "0.103.15"),
        ("webpki-roots", "1.0.9"),
        ("webpki-root-certs", "1.0.9"),
    }
    found = {(p["name"], p["version"]) for p in packages}
    old = sorted(found & forbidden)
    if any(p["name"] == "keyring" for p in packages):
        old.extend(
            (p["name"], p["version"]) for p in packages if p["name"] == "keyring"
        )
    write_json(
        evidence / "lock-package-check.json",
        {
            "required_local_versions": required,
            "missing_or_wrong_source": missing,
            "retired_resolutions_present": old,
            "current_lock_sha256": hashlib.sha256(
                (ROOT / "codex-rs/Cargo.lock").read_bytes()
            ).hexdigest(),
            "original_cargo_deny_remains_required": True,
        },
    )
    if missing or old:
        raise ValueError(
            "The current lock lost maintained sources or restored retired resolutions"
        )
    print(
        "Current local package versions and keyring-core retained; retired resolutions absent"
    )


def verify_results(evidence):
    list_path = evidence / "vendor-test-list.json"
    junit_path = evidence / "vendor-tests.junit.xml"
    listed = json.loads(list_path.read_text())["rust-suites"]
    expected, _ = current_test_inventory({"rust-suites": listed})
    inventory_check = json.loads(
        (evidence / "vendor-test-inventory-check.json").read_text()
    )
    if (
        inventory_check["list_sha256"]
        != hashlib.sha256(list_path.read_bytes()).hexdigest()
    ):
        raise ValueError("The compiled test list changed after inventory validation")
    eligible = {
        identity
        for identity, case in expected.items()
        if not case["ignored"] and not case["no_github_actions"]
    }
    excluded = set(expected) - eligible
    document = ET.parse(junit_path)
    cases = []
    problems = []
    seen = set()
    seen_binaries = set()
    passed = set()
    retry_tags = {"flakyFailure", "flakyError", "rerunFailure", "rerunError"}
    if document.getroot().tag != "testsuites" or len(eligible) < 102:
        problems.append("Unexpected JUnit root or lost original required cases")
    for suite in document.getroot().findall("testsuite"):
        binary = suite.get("name")
        if binary in seen_binaries or binary not in listed:
            problems.append(f"Duplicate or unknown JUnit binary: {binary}")
        seen_binaries.add(binary)
        package = listed.get(binary, {}).get("package-name")
        for case in suite.findall("testcase"):
            identity = (package, case.get("name"))
            valid_identity = (
                binary in listed
                and case.get("classname") == binary
                and case.get("name") in listed[binary]["testcases"]
                and identity in expected
            )
            if not valid_identity or identity in seen:
                problems.append(
                    f"Unknown, mismatched or duplicate JUnit identity: {binary}, {identity}"
                )
            seen.add(identity)
            terminal = [
                child for child in case if child.tag in {"skipped", "failure", "error"}
            ]
            retries = [child for child in case if child.tag in retry_tags]
            flaky = [child for child in retries if child.tag.startswith("flaky")]
            reruns = [child for child in retries if child.tag.startswith("rerun")]
            if case.find("skipped") is not None:
                status = "skipped"
                if identity not in excluded or retries or len(terminal) != 1:
                    problems.append(
                        f"Unexpected skip or execution diagnostics for {identity}"
                    )
            elif case.find("failure") is not None or case.find("error") is not None:
                status = "failed"
                problems.append(f"Failed required execution: {identity}")
                if flaky or len(terminal) != 1:
                    problems.append(
                        f"Inconsistent failure/retry representation: {identity}"
                    )
            else:
                status = "passed_after_retry" if flaky else "passed_first_attempt"
                if reruns or identity not in eligible:
                    problems.append(
                        f"Excluded or inconsistent successful execution: {identity}"
                    )
                elif valid_identity:
                    passed.add(identity)
            if len(retries) > 1:
                problems.append(
                    f"More retries than the original retries=1 policy: {identity}"
                )
            cases.append(
                {
                    "package": package,
                    "binary_id": binary,
                    "name": case.get("name"),
                    "classname": case.get("classname"),
                    "identity_valid": valid_identity,
                    "status": status,
                    "attempts": 0 if status == "skipped" else 1 + len(retries),
                    "attributes": dict(case.attrib),
                    "retry_diagnostics": [
                        {
                            "tag": child.tag,
                            "attributes": dict(child.attrib),
                            "text": "".join(child.itertext()),
                            "xml": ET.tostring(child, encoding="unicode"),
                        }
                        for child in retries
                    ],
                    "xml": ET.tostring(case, encoding="unicode"),
                }
            )
    if sum(1 for _ in document.iter("testcase")) != len(cases):
        problems.append(
            "JUnit includes testcases outside the expected testsuite structure"
        )
    missing = sorted(eligible - passed)
    unexpected_success = sorted(passed - eligible)
    if missing or unexpected_success:
        problems.append(
            f"Successful JUnit identities differ from required source identities: missing={missing}, unexpected={unexpected_success}"
        )
    retried_successes = [
        case for case in cases if case["status"] == "passed_after_retry"
    ]
    report = {
        "list_sha256": hashlib.sha256(list_path.read_bytes()).hexdigest(),
        "junit_sha256": hashlib.sha256(junit_path.read_bytes()).hexdigest(),
        "eligible_identities": sorted(eligible),
        "successful_identities": sorted(passed),
        "original_excluded_identities": sorted(excluded),
        "passed_first_attempt": sum(
            case["status"] == "passed_first_attempt" for case in cases
        ),
        "passed_after_retry": len(retried_successes),
        "original_exclusions_are_not_passes": True,
        "missing": missing,
        "unexpected_success": unexpected_success,
        "problems": problems,
        "cases": cases,
    }
    write_json(evidence / "vendor-test-results.json", report)
    if problems:
        raise ValueError(
            f"Vendor JUnit did not prove all {len(eligible)} required identities: {problems}"
        )
    print(
        f"JUnit binds all {len(eligible)} required current package/test identities uniquely: {len(eligible) - len(retried_successes)} first-attempt passes, {len(retried_successes)} passes after retry; original 11 exclusions are not passes"
    )


def verify_bazel_generated(evidence):
    """Bind versioned aliases to the actual local or generated library roles."""
    query_path = evidence / "bazel-vendor-libraries.xml"
    document = ET.parse(query_path)
    metadata = json.loads((evidence / "metadata.json").read_text())
    packages = {package["id"]: package for package in metadata["packages"]}
    nodes = {node["id"]: node for node in metadata["resolve"]["nodes"]}
    members = set(metadata["workspace_members"])
    problems = []
    observed = {}
    rules = {}
    visited = set()
    if document.getroot().tag != "query":
        raise ValueError("Unexpected Bazel XML root")

    def label(value):
        for prefix in ("@@_main//", "@@//", "@//"):
            if value.startswith(prefix):
                return "//" + value[len(prefix) :]
        return value

    for rule in document.getroot():
        name = label(rule.get("name", ""))
        if rule.tag != "rule" or not name or name in rules:
            raise ValueError("Unknown or duplicate Bazel query rule")
        rules[name] = rule
    for name, vendor in VENDORS.items():
        roots = [
            key
            for key in rules
            if key.startswith("@")
            and key.partition("//")[2] == ":" + vendor["directory"]
        ]
        if len(roots) != 1:
            problems.append(f"Missing or ambiguous versioned dependency alias: {name}")
            continue
        chain = []
        target = roots[0]
        while target in rules and target not in chain:
            chain.append(target)
            rule = rules[target]
            if rule.get("class") != "alias":
                break
            actual = rule.find("label[@name='actual']")
            target = label(actual.get("value", "")) if actual is not None else ""
        visited.update(chain)
        if target not in rules or target != chain[-1]:
            problems.append(f"Incomplete or cyclic dependency alias chain: {name}")
            continue
        rule = rules[target]
        if rule.get("class") != "rust_library":
            problems.append(f"Alias does not resolve to a Rust library: {target}")
            continue
        directory = ROOT / "codex-rs/third_party" / vendor["directory"]
        manifest = directory / "Cargo.toml"
        package_manifest = tomllib.loads(manifest.read_text())["package"]
        selected = [package for package in packages.values() if package["name"] == name]
        if (
            len(selected) != 1
            or selected[0].get("source") is not None
            or Path(selected[0]["manifest_path"]) != manifest
            or selected[0]["version"] != package_manifest["version"]
        ):
            problems.append(f"Production metadata lost the exact local source: {name}")
            continue
        package = selected[0]
        version_field = rule.find("string[@name='version']")
        version = version_field.get("value") if version_field is not None else None
        crate_field = rule.find("string[@name='crate_name']")
        crate_name = crate_field.get("value") if crate_field is not None else None
        features = {
            value.get("value")
            for value in rule.findall("list[@name='crate_features']/string")
        }
        dependencies = [
            label(value.get("value", ""))
            for kind in ("deps", "proc_macro_deps")
            for value in rule.findall(f"list[@name='{kind}']/label")
        ]
        dependency_targets = {value.rsplit(":", 1)[-1] for value in dependencies}
        expected_dependencies = set()
        for edge in nodes[package["id"]]["deps"]:
            if any(kind["kind"] is None for kind in edge["dep_kinds"]):
                dependency = packages[edge["pkg"]]
                expected_dependencies.add(
                    dependency["name"] + "-" + dependency["version"]
                )
        if (
            not dependencies
            or dependency_targets != expected_dependencies
            or any("//:" not in value for value in dependencies)
        ):
            problems.append(
                f"Bazel dependencies differ from production normal edges: {name}, "
                f"actual={sorted(dependency_targets)}, expected={sorted(expected_dependencies)}"
            )
        if crate_name != name.replace("-", "_"):
            problems.append(f"Unexpected Rust crate identity: {name}, {crate_name}")
        local = name == "i18n-config"
        source_labels = []
        if local:
            prefix = "//codex-rs/third_party/" + vendor["directory"] + ":"
            if target != prefix + name or package["id"] not in members:
                problems.append(
                    "i18n-config is not the maintained local workspace library"
                )
            if prefix + vendor["directory"] not in chain:
                problems.append(
                    "The versioned local i18n alias is not in the dependency chain"
                )
            source_labels = [
                label(value.get("value", ""))
                for value in rule.findall("list[@name='srcs']/label")
            ]
            expected_sources = {
                prefix + path.relative_to(directory).as_posix()
                for path in (directory / "src").rglob("*.rs")
                if path.is_file() and not path.is_symlink()
            }
            if set(source_labels) != expected_sources or not expected_sources:
                problems.append(
                    "The local i18n library source set differs from the maintained package"
                )
            edition = rule.find("string[@name='edition']")
            if edition is None or edition.get("value") != package_manifest.get(
                "edition", "2015"
            ):
                problems.append("The local i18n library has the wrong Rust edition")
            # codex_rust_crate does not pass a package version to rust_library.
            # Identity is proven by the manifest, versioned alias and source set.
            if version not in (None, "", "0.0.0", package_manifest["version"]):
                problems.append("Unexpected local i18n Bazel version attribute")
        elif (
            package["id"] in members
            or not target.startswith("@")
            or target.partition("//")[2] != ":" + name
            or version != package_manifest["version"]
        ):
            problems.append(
                f"Generated path-patch library has the wrong role or version: {name}"
            )
        if not local and "crypto-rust" not in features:
            problems.append(
                f"Generated library lost the encrypted Rust backend: {name}"
            )
        observed[name] = {
            "role": "local_workspace_library"
            if local
            else "generated_path_patch_library",
            "alias_chain": chain,
            "label": target,
            "class": rule.get("class"),
            "manifest_version": package_manifest["version"],
            "bazel_version_attribute": version,
            "crate_name": crate_name,
            "features": sorted(features),
            "source_labels": sorted(source_labels),
            "dependency_labels": dependencies,
            "production_normal_dependencies": sorted(expected_dependencies),
            "xml": ET.tostring(rule, encoding="unicode"),
        }
    if set(observed) != set(VENDORS) or visited != set(rules):
        problems.append(
            "Bazel query does not contain exactly the three complete library alias chains"
        )
    write_json(
        evidence / "bazel-generated-library-check.json",
        {
            "query_sha256": hashlib.sha256(query_path.read_bytes()).hexdigest(),
            "metadata_sha256": hashlib.sha256(
                (evidence / "metadata.json").read_bytes()
            ).hexdigest(),
            "libraries": observed,
            "problems": problems,
        },
    )
    if problems:
        raise ValueError(
            f"Native Bazel library identity/dependency/feature validation failed: {problems}"
        )
    print(
        "The current local i18n library and two generated path-patch libraries retain their exact roles, sources, dependencies and encrypted backends"
    )


def main():
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_REPOSITORY")
        != "TrillionniumFoundation/hepta-private-ci"
    ):
        raise SystemExit(
            "This qualification runs only in the project's GitHub Actions environment"
        )
    evidence = Path(os.environ["CARGO_POLICY_EVIDENCE_DIR"]).resolve()
    operations = {
        "prepare-harness": prepare_harness,
        "normal-graph": verify_graph,
        "test-list": verify_list,
        "test-results": verify_results,
        "lock-packages": verify_lock,
        "bazel-generated": verify_bazel_generated,
    }
    operations[sys.argv[1]](evidence)


if __name__ == "__main__":
    main()
