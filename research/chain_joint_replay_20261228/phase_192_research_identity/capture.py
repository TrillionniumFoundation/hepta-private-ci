"""Read-only projection of fixed local archive copies. Never import repository code."""
import base64
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

AUD = "research/ndu_portfolio_audit_20261228/"
EXP = "experiments/multimodal_output_portfolio/"
UP = "tools/hcsn/direct_stem_20261227/upstream/"
MAN = "ARTIFACTS_SHA256.json"
ROOT = AUD + MAN
D, G, I, S, J, B, T = DIRS = tuple(
    EXP + name + "_20261228/"
    for name in ("dirichlet_joint", "general_ndu_sensitivity", "initial_state_hcsn",
                 "initial_state_hcsn_sampling", "joint_clock_hcsn",
                 "robust_joint", "sampled_root_training")
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "duplicate JSON field")
    return obj


def read(data):
    return json.loads(data, object_pairs_hook=unique)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, ensure_ascii=False,
                       indent=1) + "\n").encode()


def take(d, keys):
    return {k: d[k] for k in keys.split()}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def identity(b):
    return {"bytes": len(b), "sha256": digest(b), "git_blob_sha1": hashlib.sha1(
        b"blob " + str(len(b)).encode("ascii") + b"\0" + b).hexdigest()}


def fetch(root, folder):
    f = root / folder
    rows = {}
    for p in sorted(f.rglob("*")):
        require(not p.is_symlink(), "requires regular source")
        if p.is_file():
            name = p.relative_to(f).as_posix()
            require(re.fullmatch(r"[A-Za-z0-9._/-]+", name), "unexpected file name")
            rows[name] = p.read_bytes()
    return rows


def workflows(records):
    return {row["name"]: [row["status"], row["conclusion"]] for row in records}


def actions(head):
    out = take(head, "repo_full_name commit_sha tree at")
    out["workflows"] = workflows(head["push"])
    out["push_count"] = len(head["push"])
    out["pr_count"] = len(head["pull_request"])
    out["statuses_count"] = len(head["statuses"])
    require(all(c["head_sha"] == head["commit_sha"] for c in head["checks"]),
            "checks must belong to the reported commit")
    out["checks"] = dict(Counter(c["status"] + "/" + (c["conclusion"] or "-")
                                 for c in head["checks"]))
    return out


def c1(get):
    gate = get(AUD + "C1_GATE_RECEIPT.json")
    pub = get(AUD + "C1_PUBLICATION_RECEIPT.json")
    ca = get(AUD + "C1_ACTIONS_OBSERVATION.json")
    sa = get(AUD + "SOURCE_HEAD_ACTIONS_OBSERVATION.json")
    phases = {}
    for name, x in gate["gates"].items():
        lines = [re.sub(r"\s+", " ", line.strip()) for line in x["summary_lines"]
                 if re.match(r"^\s*Summary\s+\[", line)]
        phases[name] = {"rc": x["result"]["exit_code"], "summary": lines,
                        "commands": x["invocation"]["command"], "log_pins": x["logs"]}
    count = gate["test_accounting"]
    changes = gate["files"]
    return {
        "baseline": gate["base_commit"], "gates": phases,
        "accounting": {k: v for k, v in count.items() if k != "reason_no_post_fix_test"},
        "tracked_outside": len(gate["tracked_changes_outside_c1_whitelist"]),
        "other_lint_restored": gate["excluded_unrelated_clippy_fix"]["restored_base_after_fix_fmt"],
        "files": {v["path"]: take(v, "tested_candidate_sha256 final_sha256 final_bytes "
                                         "final_git_blob changed_by_fix_or_fmt") for v in changes},
        "source_file_count": gate["source_file_count"],
        "publication": take(pub, "source_gate_receipt_sha256 publication_checkout_clean "
                                "tested_checkout_untouched ancestry"),
        "groups": [take(g, "group parent commit files source_sha256 push_exit_code force "
                           "verified_remote_main") for g in pub["groups"]],
        "c1_actions": [ca["commit_sha"], workflows(ca["workflow_runs"])],
        "published_observation": [sa["commit"], workflows(sa["observation"]["workflow_runs"])],
    }


def ref_list(manifests):
    refs = []
    for directory, z in manifests.items():
        for key in ("dependencies", "related_files"):
            for path, pin in z.get(key, {}).items():
                refs.append([directory, key, path, pin])
        for key in ("baseline", "independent_review", "related_method",
                    "shared_public_execution_receipt", "related_execution_receipt"):
            if key in z:
                pin = z[key]
                refs.append([directory, key, pin.get("path", pin.get("repository_path")),
                             {k: v for k, v in pin.items() if k in ("bytes", "sha256")}])
    return refs


def evidence(get, manifests):
    old = get(AUD + "CANONICAL_MANIFEST_VERIFICATION.json")
    prior = {"summary": old["summary"], "status": old["status"],
             "files": {r["directory"] + "/": take(r, "manifest_identity listed_file_assertions "
                         "repository_reference_assertions all_checks_match")
                       for r in old["experiments"]}}
    refs = {}
    for item in old["known_hash_only_reference_checks"]:
        require(item["status"] == "match", "old report did not pass")
        refs[item["reference"].split(":", 1)[1]] = item["expected"]["sha256"]
    m, n = manifests[D]["actual_colab"], manifests[T]
    now = {"actual_colab." + k: v for k, v in m.items()}
    now.update({k: n[k] for k in ("local_bundle_sha256", "colab_bundle_sha256")})
    now["frozen_runner"] = n["frozen_runner"]["sha256"]
    for field in ("sha256", "runner_sha256"):
        now["superseded_local_bundle." + field] = n["superseded_local_bundle"][field]
    bindings = []
    for row in manifests[I]["execution_provenance_bindings"]:
        q = take(row, "provenance_file result_file execution_receipt_repository_path "
                      "artifact_manifest_key bundle_identity receipt_state_observed "
                      "receipt_release_phase_observed")
        source = get(I + q["provenance_file"])
        receipt = get(q["execution_receipt_repository_path"])
        q["same_request"] = bool(row["request_id"]) and row["request_id"] == receipt["request_id"]
        q["exit_code"] = source["exit_code"]
        q["source_pins"] = {(name if "/" in name else I + name): value
                            for name, value in source["source_sha256"].items()}
        bindings.append(q)
        now["execution_provenance_bindings." + q["artifact_manifest_key"]] = q["bundle_identity"]["sha256"]
    receipts = {}
    distinct = set()
    for filename in ("PUBLIC", "E2_PROTOCOL_PUBLIC", "R3_HCSN_PUBLIC", "JOINT_CLOCK_PUBLIC",
                     "GENERAL_NDU_PUBLIC", "C2C_PUBLIC"):
        path = AUD + filename + "_EXECUTION_RECEIPT.json"
        raw = get(path)
        distinct.add(raw["request_id"])
        rc = take(raw, "provider state science_submit_attempts release_phase release_submit_attempts")
        rc.update(take(raw["outcome"], "compute_succeeded provider_terminal_state"))
        rc["missing"] = len(raw["missing_expected_artifacts"])
        rc["bundles"] = {name: {"bytes": box["size"], "sha256": box["sha256"]}
                         for name, box in raw["artifact_manifest"].items()
                         if name.endswith(".zip") or name == "bundle_receipt.json"}
        if "previous_failed_attempt" in raw:
            rc["previous"] = take(raw["previous_failed_attempt"],
                                  "scientific_state collected owned_runtime_released")
        receipts[path] = rc
    links = {}
    for folder, file in ((G, "qualification_colab.json"), (J, "QUALIFICATION.json"),
                         (S, "QUALIFICATION.json")):
        v = get(folder + "CLOUD_VERIFICATION.json")
        pins = v.get("sources", v.get("source_checks", {}))
        if folder == S:
            pins = {entry["path"]: entry for entry in v["source_identity"]}
        result = v["qualified_artifacts"][file] if folder == S else v["qualification"]
        links[folder] = {
            "receipt": v.get("public_execution_receipt", v.get("execution_receipt")),
            "bundles": {key: take(entry, "bytes sha256") for key, entry in
                        v.get("archives", v.get("archive_checks")).items()},
            "local_sources": {(name if "/" in name else folder + name): take(pin, "bytes sha256")
                              for name, pin in pins.items()},
            "local_result": {folder + file: take(result, "bytes sha256")},
        }
    return {"prior": prior, "prior_pins": refs, "present_pins": now, "e2": bindings,
            "distinct_requests": len(distinct), "receipts": receipts, "links": links}

def difference(a, b, path=""):
    """Compare archived numeric traces only. No forward pass."""
    if isinstance(a, dict):
        require(isinstance(b, dict) and a.keys() == b.keys(), "mismatched result keys")
        for name in a:
            if path or name not in ("runtime", "elapsed_seconds"):
                yield from difference(a[name], b[name], path + "." + name)
    elif isinstance(a, list):
        require(isinstance(b, list) and len(a) == len(b), "mismatched result lengths")
        for i, (x, y) in enumerate(zip(a, b)):
            yield from difference(x, y, f"{path}[{i}]")
    elif a != b:
        yield path, a, b


def experiments(get):
    results = {}
    compare = get(B + "cloud_comparison_v2.json")["comparisons"]
    for label, p, q, base in (("C2", "results_rog.json", "results_colab.json", B),
                              ("C2b", "mixture_results_rog.json", "mixture_results_colab.json", B),
                              ("C2c", "results_local.json", "results_colab.json", D),
                              ("R3", "results_local.json", "results_colab.json", T)):
        comp = compare[label.lower()] if base == B else get(base + "cloud_comparison.json")
        left, right = get(base + p), get(base + q)
        diffs = {field: (x, y) for field, x, y in difference(left, right)}
        reported = {d["path"]: (d["local"], d["colab"]) for d in comp["scientific_field_differences"]}
        require(diffs == reported and len(diffs) == len(comp["scientific_field_differences"]),
                "archived field list " + label)
        hashes = ({p: comp["rog_result_sha256"], q: comp["colab_result_sha256"]}
                  if base == B else comp["source_results_sha256"])
        results[label] = {
            "pair_pins": {base + name: pin for name, pin in hashes.items()},
            "source_equal": comp["source_sha256_equal"],
            "science_equal": comp["scientific_fields_exact_equal"],
            "different_fields": len(diffs)}
        if base == T:
            by_stage = Counter()
            for d in comp["scientific_field_differences"]:
                loc, x, y = d["path"], d["local"], d["colab"]
                close = math.isclose(x, y, rel_tol=2e-12, abs_tol=2e-12)
                require(close == d["within_2e_12"], "paired tolerance")
                phase = "adaptive" if loc.startswith(".training.runs[") else "fixed"
                by_stage[phase] += 1
                by_stage[phase + "_outside"] += int(not close)
            results[label].update({"difference_groups": dict(by_stage),
                                  "runs": len(right["training"]["runs"]),
                                  "all_within": comp["all_numeric_differences_within_2e_12"]})
    outcomes = {}
    for base, files in ((B, ["c2_results_qualification", "c2b_results_qualification"]),
                        (D, ["qualification_local", "qualification_colab"]),
                        (T, ["qualification_local", "qualification_colab"])):
        for key in files:
            path = base + key + ".json"
            outcomes[path] = [row.get("exit_code", row.get("returncode"))
                              for row in get(path)["commands"]]
    results["qualifier_returncodes"] = outcomes
    results["C2"]["coverage"] = take(get(B+"results_colab.json")["adaptive_coverage"],
                                    "trials visits_per_trial anytime_family_failures")
    results["C2b"]["coverage"] = take(get(B+"mixture_results_colab.json")["coverage"],
                                     "trials visits_per_trial anytime_failures")
    results["C2"]["rare_comparisons"] = len(get(B+"results_colab.json")["rare_failure_comparison"])
    results["C2b"]["comparisons"] = len(get(B+"mixture_results_colab.json")["comparisons"])
    results["C2c"].update(take(get(D+"results_colab.json")["adaptive_coverage"],
                               "trials visits_per_trial anytime_family_failures failed_trial_indices"))
    results["C2c"]["comparisons"] = len(get(D+"results_colab.json")["comparisons"])
    results["C2c"]["review_exit"] = get(AUD+"c2c_independent_review/RECEIPT.json")["returncode"]
    results["C2c"]["prior_diagnostic_rows"] = [len(get(D+"oracle_first_failure.json")["records"]),
                                               len(get(D+"oracle_followup_failure.json"))]
    toy = get(T+"results_colab.json")
    results["R3"]["ratio_horizons"] = [r["horizon"] for r in toy["ratio_conditions"]]
    results["R3"]["ratio_batches"] = [len(r["sample_size_conditions"]) for r in toy["ratio_conditions"]]
    results["R3"]["reciprocal_conditions"] = len(toy["roulette"]["conditions"])
    results["R3"]["toy_updates"] = [r["updates"] for r in toy["training"]["runs"]]
    q = get(I+"QUALIFICATION.json")
    p = get(I+"PROTOCOL_QUALIFICATION.json")
    require(p["scope"] == "synthetic ingress and one-epoch four-arm execution, no efficacy claim",
            "synthetic protocol scope")
    results["E2"] = take(q, "passed flow_cases path_count sampled_causal_trajectories "
                            "hidden_target_invariance sampled_hidden_target_invariance")
    results["E2"]["gradient_checks"] = len(q["total_gradient_checks"])
    results["E2"]["synthetic_protocol_epochs"] = 1
    results["E2"]["protocol"] = take(p, "passed fit_validation_test_contexts normalization_uses_fit_only "
                                       "heldout_change_preserves_training overlapping_contexts_rejected "
                                       "four_arms_executed duplicate_features_across_splits_rejected "
                                       "greedy_and_sampled_rollouts_executed")
    q = get(S+"QUALIFICATION.json")
    cv = get(S+"CLOUD_VERIFICATION.json")
    upd = q["actual_four_step_training_update"]
    require(upd == cv["actual_four_step_update"], "sampling update linkage")
    results["sampling"] = {
        "horizons": cv["actual_horizons"], "passed": cv["all_passed"],
        "review_status": get(S+"INDEPENDENT_REVIEW.json")["status"],
        "paths_per_context": q["exhaustive_horizon2_equivalence"]["paths_per_context"],
        "gradient_checks": len(q["full_parameter_gradient_checks"]),
        "long_horizon": take(q["long_horizon"], "horizon hidden_label_invariance_requests "
                            "hidden_label_log_law_invariant unselected_states_preserved"),
        "update": take(upd, "sample_count parameter_tensors gradient_tensors parameter_displacement_norm"),
        "missing_gradients": len(upd["gradient_missing_names"])}
    g = get(G+"qualification_colab.json")
    g2 = get(G+"qualification_local.json")
    results["ndu"] = {**take(g, "passed parameter_configurations input_parameter_cases"),
                      "cases": len(g["cases"]), "parameters": len(g["parameter_names"]),
                      "local_passed": g2["passed"],
                      "coordinates": get(G+"CLOUD_VERIFICATION.json")["qualification"]["coordinate_checks"],
                      "review_exit": get(G+"INDEPENDENT_REVIEW.json")["exit_code"],
                      **take(get(G+"LOCAL_COLAB_COMPARISON.json"),
                             "source_identity_equal all_scientific_differences_within_tolerance "
                             "scientific_numeric_difference_count max_scientific_absolute_difference")}
    j = get(J+"QUALIFICATION.json")
    jc = get(J+"CLOUD_VERIFICATION.json")
    runs = []
    for run in j["finite_input_training"]["runs"]:
        hist = run["history"]
        costs = [r["root_cost"] for r in hist]
        require([r["step"] for r in hist] == list(range(run["update_count"] + 1)), "step sequence")
        require(len(run["gradient_tensor_counts"]) == run["update_count"], "gradient count")
        require(sum(x < y for x, y in zip(costs, costs[1:])) == run["root_cost_increases"],
                "observed increases")
        runs.append({**take(run, "uniform_input_count update_count parameter_tensor_count "
                            "root_cost_increases final_cost_improved"), "observations": len(hist),
                     "start": costs[0], "end": costs[-1],
                     "gradient_tensor_counts": sorted(set(run["gradient_tensor_counts"]))})
    results["clock"] = {
        "passed": j["passed"], "runs": runs,
        "profiles": [take(row, "horizon masks") for row in j["structural"]["profiles"]],
        "directions": [row["directions_checked"] for row in j["gradient"]["finite_difference"]],
        "warning": jc["preserved_stderr"]["contains_scalar_conversion_user_warning"],
        "review": take(get(J+"INDEPENDENT_REVIEW.json"),
                       "torch_execution_performed cloud_execution_verified_by_this_review")}
    return results


def project(root):
    metadata = {str(path): (root / path).read_bytes()
                for path in (["mains192.json", "delta192.json"] +
                             [f"ciheads192/{n}.json" for n in (189, 190, 192)])}
    delta = read(metadata["delta192.json"])
    raw = fetch(root, "new192")
    more = fetch(root, "new192more")
    local = fetch(root, "current192")
    transport = {}
    for key in sorted(local.copy()):
        if key.endswith(".png.b64"):
            decoded = base64.b64decode(b"".join(local.pop(key).split()), validate=True)
            require(decoded == local[key[:-4]], "transport PNG")
            transport[key[:-4]] = identity(decoded)
    deps = {}
    for k, file in enumerate((I+"model.py", UP+"model.py", UP+"config.py")):
        deps[file] = identity((root / "new178" / "deps" / f"{k}.py").read_bytes())
    top = read(raw[ROOT])
    actual = {**more, **local}
    require(len(actual) == len(more) + len(local), "overlapping levels")

    def get(path):
        return read(actual[path])

    manifests = {p: get(p + MAN) for p in DIRS}
    decl = {k: {"base": v["source_base_sha"], "files": v["files"]}
            for k, v in manifests.items()}
    pins = {k: identity(b) for k, b in actual.items()}
    recovery = get(AUD + "E64_RUNTIME_RECOVERY_OBSERVATION.json")
    adapter = "codex-rs/hepta-agentd/src/research_joint_portfolio"
    markers = {}
    for key, suffix, needle in (
        ("decide", "", "pub fn decide("), ("deny", "", "authority: AuthorityPosture::DENY_ALL"),
        ("confirm_refinement", "", "pub fn confirm_refinement("),
        ("confirm_emission", "", "pub fn confirm_emission("),
        ("fixture", "_tests", "fn native_joint_values_drive_two_real_fixture_steps_then_reserved_four_output_delivery()"),
        ("deny_check", "_tests", "assert_eq!(decision.authority, AuthorityPosture::DENY_ALL)"),
        ("sealed_check", "_tests", "assert_eq!(ack.after.phase, Mp1PhaseV1::Sealed)"),
    ):
        lines = actual[adapter + suffix + ".rs"].decode().splitlines()
        hits = [i for i, line in enumerate(lines, 1) if needle in line]
        require(len(hits) == 1, key)
        markers[key] = hits[0]
    return {
        "version": 1, "input_sha256": {k: digest(v) for k, v in metadata.items()},
        "heads": read(metadata["mains192.json"]),
        "ci": {str(n): actions(read(metadata[f"ciheads192/{n}.json"])) for n in (189, 190, 192)},
        "delta": delta, "local_delta": {k: identity(v) for k, v in raw.items()},
        "top": take(top, "schema repository audit_baseline scientific_publication_head "
                         "audit_artifacts canonical_experiment_manifests c1_rust_sources"),
        "measurements": pins, "copies178": deps, "transport": transport, "experiments": decl,
        "references": ref_list(manifests), "execution": evidence(get, manifests),
        "qualification": experiments(get), "c1": c1(get), "c1_lines": markers,
        "e64": {**take(recovery["target"], "archive_bytes archive_sha256 historical_commit"),
                 **take(recovery["result"], "original_private_bank_recovered global_absence_established")}}


if __name__ == "__main__":
    import sys
    sys.stdout.buffer.write(encode(project(Path(sys.argv[1]) if len(sys.argv) > 1
                                          else Path(__file__).resolve().parents[1])))
