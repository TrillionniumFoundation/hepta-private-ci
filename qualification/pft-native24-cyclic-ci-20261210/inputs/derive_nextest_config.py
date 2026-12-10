#!/usr/bin/env python3
"""Restrict one pinned nextest config to the actual three-crate test domain.

Only an override with an absent literal package as a top-level AND conjunct
is removed. Unknown expressions and every other setting remain untouched.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import tomllib


ORIGINAL_SHA256 = "21c130811b0127df646540429006b71dc802903e688e9a804efdd9f8e6d2ea85"
PRESENT = {"codex-hepta-neuron", "codex-hepta-infer-core", "codex-hepta-types"}


def absent_literal_conjunct(expression):
    depth = 0
    last = 0
    conjuncts = []
    outer = []
    for index, char in enumerate(expression):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0:
            outer.append(char)
            if char in "|+-":
                return None
            if char == "&":
                conjuncts.append(expression[last:index].strip())
                last = index + 1
    if depth != 0 or re.search(r"\b(?:or|not)\b", "".join(outer)):
        return None
    conjuncts.append(expression[last:].strip())
    if len(conjuncts) < 2 or not all(conjuncts):
        return None
    match = re.fullmatch(r"package\(([A-Za-z0-9_-]+)\)", conjuncts[0])
    if match is None or match[1] in PRESENT:
        return None
    return match[1], conjuncts


def normalized(document):
    value = copy.deepcopy(document)
    for profile in value["profile"].values():
        profile.setdefault("overrides", [])
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--proof", required=True)
    args = parser.parse_args()
    original_path = Path(args.original)
    raw = original_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ORIGINAL_SHA256, "unreviewed upstream config"
    workspace = Path(args.workspace)
    workspace_config = tomllib.loads((workspace / "Cargo.toml").read_text())
    names = {tomllib.loads((workspace / member / "Cargo.toml").read_text())["package"]["name"]
             for member in workspace_config["workspace"]["members"]}
    assert names == PRESENT, "unreviewed test-package domain"
    original = tomllib.loads(raw.decode())
    expected = copy.deepcopy(original)
    removed = []
    retained = []
    for profile, value in original["profile"].items():
        keep = []
        for index, rule in enumerate(value.get("overrides", [])):
            proof = absent_literal_conjunct(rule["filter"])
            if proof is None:
                keep.append(rule)
                retained.append({"profile": profile, "original_index": index, "rule": rule})
            else:
                package, conjuncts = proof
                removed.append({"profile": profile, "original_index": index,
                    "absent_literal_package": package, "top_level_conjuncts": conjuncts,
                    "matches_for_each_present_package": {name: False for name in sorted(PRESENT)},
                    "reason": "Literal package glob has no wildcard and matches no present package; it is a necessary top-level AND conjunct, so the entire rule is false for every test in the domain.",
                    "rule": rule})
        if "overrides" in value:
            expected["profile"][profile]["overrides"] = keep
    assert len(removed) == 8 and len(retained) == 4
    to_remove = {(r["profile"], r["original_index"]) for r in removed}
    lines = raw.decode().splitlines(keepends=True)
    headers = [i for i, line in enumerate(lines) if re.match(r"\s*\[", line)]
    headers.append(len(lines))
    positions = {}
    drop = set()
    for start, end in zip(headers, headers[1:]):
        match = re.fullmatch(r"\[\[profile\.([A-Za-z0-9_-]+)\.overrides\]\]", lines[start].strip())
        if match is None:
            continue
        profile = match[1]
        index = positions.get(profile, 0)
        positions[profile] = index + 1
        if (profile, index) in to_remove:
            drop.update(range(start, end))
    derived_raw = "".join(line for index, line in enumerate(lines) if index not in drop).encode()
    derived = tomllib.loads(derived_raw.decode())
    assert normalized(derived) == normalized(expected), "changed a retained/default/group setting"
    assert derived["test-groups"] == original["test-groups"]
    assert derived["profile"]["default"]["retries"] == original["profile"]["default"]["retries"]
    assert derived["profile"]["local"]["inherits"] == "default"
    Path(args.out).write_bytes(derived_raw)
    proof = {"schema": "hepta.native24-cyclic.nextest-domain-restriction.v1",
        "original_sha256": ORIGINAL_SHA256,
        "derived_sha256": hashlib.sha256(derived_raw).hexdigest(),
        "present_workspace_packages": sorted(PRESENT),
        "removed_override_count": len(removed), "retained_override_count": len(retained),
        "removed_overrides": removed, "retained_overrides": retained,
        "all_default_profile_settings_unchanged": True,
        "all_local_profile_settings_unchanged_except_empty_override_array": True,
        "all_seven_test_groups_unchanged": True,
        "all_retained_overrides_and_relative_order_unchanged": True,
        "structural_comparison_equals_original_minus_only_proven_false_rules": True,
        "test_selection_filter_added": False, "tests_skipped_by_derivation": 0,
        "new_packages_or_stubs_added": False, "original_config_modified": False,
        "original_just_and_nextest_wrapper_modified": False,
        "semantic_reference": "https://nexte.st/docs/filtersets/reference/",
        "proof_scope": "For every test whose package is one of the three actual workspace members, the ordered matching overrides and all inherited settings are unchanged. No claim about tests in excluded workspace packages.",
        "execution": "Use the original just test recipe with explicit --config-file; it selects the original wrapper's normal full-metadata path for this isolated workspace."}
    Path(args.proof).write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps({key: proof[key] for key in ["original_sha256", "derived_sha256",
        "removed_override_count", "retained_override_count", "tests_skipped_by_derivation"]}, indent=2))


if __name__ == "__main__":
    main()
