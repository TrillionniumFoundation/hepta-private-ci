"""Portable, positive integrity and scope checks for the 192 snapshot."""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from capture import (AUD, EXP, UP, MAN, ROOT, DIRS, D, G, I, S, J, B, T,
                     digest, encode, project, read, require, take)

PIN = "48a2489c9ac054445b050adbf6c527ba934400e4fbc09a586a4e8b77cc9cf8b0"
BASE = "dcf21de7635ae7f295f87748bee040bc49f62bd5"
REPO = "TrillionniumFoundation/hepta-private-ci"
SNAPS = {
    "189": ("b46b15eb8009597e4dda0f06fd6603537869bed5", "ffe9a3ccd20aa854107941954ede7a2dab4b53f8",
            {"completed/cancelled": 22, "completed/skipped": 8}),
    "190": ("73562d37272a05cbeede9d46495269496bc7f145", "728903b65369ac2d721046897229b5580341efa7",
            {"completed/cancelled": 23, "completed/skipped": 7}),
    "192": ("26b5b860643ba82f8ce475b364257d4a92e355b2", "a474b0d5f624ec256488648ec7c3bd5122c76e6d",
            {"queued/-": 29, "in_progress/-": 1})}
QUEUE = dict.fromkeys(("blocking-ci", "postmerge-ci"), ["queued", None])
CANCEL = dict.fromkeys(("blocking-ci", "postmerge-ci"), ["completed", "cancelled"])


def match(actual, expected, note):
    require(encode(actual) == encode(expected), note)


def has(table, path, expected):
    require(path in table and "sha256" in expected, "unresolved file " + path)
    require(expected.keys() <= {"bytes", "sha256", "git_blob_sha1"}, "unknown pin")
    match({k: table[path][k] for k in expected}, expected, "pin mismatch " + path)


def latest(v):
    new = SNAPS["192"][0]
    match(v["version"], 1, "version")
    match(v["heads"]["heads"], [[0, "660e56ddb933c9a30740599d86ea932d07dc6f5e"], [1, new]],
          "repository heads")
    match(set(v["ci"]) == set(SNAPS), True, "CI snapshots")
    for n, (sha, tree, check) in SNAPS.items():
        row = v["ci"][n]
        match([row["repo_full_name"], row["commit_sha"], row["tree"], row["checks"]],
              [REPO, sha, tree, check], "CI snapshot " + n)
        match([row[k] for k in ("push_count", "pr_count", "statuses_count", "workflows")],
              [2, 0, 0, QUEUE if n == "192" else CANCEL], "workflow " + n)
    delta = v["delta"]
    match([delta[k] for k in ("oldh", "newh", "total", "changes")],
          [SNAPS["190"][0], new, 1, [new]], "consecutive heads")
    first = v["local_delta"]
    require(len(first) == len(delta["files"]) == 38 and
            {f["filename"] for f in delta["files"]} == set(first), "38 changed objects")
    for row in delta["files"]:
        path = row["filename"]
        match([row["status"], row["sha"]], ["added", first[path]["git_blob_sha1"]],
              "delta blob " + path)
    match(first[ROOT], {"bytes": 17296, "git_blob_sha1": "dab3271845ed23d785666ae5270fa9bddc9ac709",
                        "sha256":"acc84ae9b36388ffa542fff2ded63edcfd0afba3647f8995e277bd88e4f59243"},
          "top manifest")
    return {n: take(i, "at commit_sha tree workflows checks") for n, i in v["ci"].items()}


def inventory(v):
    top, measured, delta = v["top"], v["measurements"], v["local_delta"]
    match([top[k] for k in ("schema", "repository", "audit_baseline", "scientific_publication_head")],
          ["hepta.ndu-portfolio.final-audit-artifacts.v1", REPO, BASE, SNAPS["189"][0]], "manifest base")
    names = ("audit_artifacts", "canonical_experiment_manifests", "c1_rust_sources")
    require(set(top[names[1]]) == {d + MAN for d in DIRS} and
            set(v["experiments"]) == set(DIRS), "seven directories")
    section_counts = [len(top[k]) for k in names]
    match(section_counts, [49, 7, 9], "top sections")
    sections = {p: pin for k in names for p, pin in top[k].items()}
    require(len(sections) == 65 and ROOT not in sections, "top excludes itself")
    require(set(delta) - set(sections) == {ROOT}, "independent overlap")
    for key, pin in sections.items():
        match(measured[key], pin, "top entry " + key)
        if key in delta:
            match(delta[key], pin, "repeat fetch " + key)
    for pin in list(measured.values()) + list(v["copies178"].values()):
        require(type(pin["bytes"]) is int and pin["bytes"] >= 0 and
                re.fullmatch("[0-9a-f]{40}", pin["git_blob_sha1"]) and
                re.fullmatch("[0-9a-f]{64}", pin["sha256"]), "file identity")
    seen = set()
    rows = {}
    for folder, count in zip(DIRS, (18, 13, 10, 9, 14, 24, 19)):
        doc = v["experiments"][folder]
        files = doc["files"]
        match([doc["base"], len(files)], [BASE, count], "child inputs " + folder)
        for name, pin in files.items():
            require(re.fullmatch("[A-Za-z0-9_.-]+", name) and not name.endswith(".b64") and
                    name != MAN and set(pin) == {"bytes", "sha256"}, "file name or fields")
            has(measured, folder + name, pin)
            seen.add(folder + name)
        rows[folder.split("/")[-2]] = {"files": len(files), "bytes": sum(m["bytes"] for m in files.values())}
    require(len(seen) == 107 and seen | set(sections) == set(measured) and len(measured) == 172,
            "no omissions or extra payloads")
    match(sum(measured[k]["bytes"] for k in seen), 2095462, "listed bytes")
    require({k for k in seen if k.endswith(".png")} ==
            {B+"rare_event_root_ce.png", T+"sampling_qualification.png", J+"analytic_service_portfolio.png"},
            "three PNGs")
    require(set(v["transport"]) == {B+"rare_event_root_ce.png", T+"sampling_qualification.png"},
            "two download encodings")
    for k, m in v["transport"].items():
        match(m, measured[k], "decoded " + k)
    empty = {k for k in seen if not measured[k]["bytes"]}
    require(empty == {G+"qualification_stderr.log", S+"qualification_stderr.log"} and
            all(measured[k]["sha256"] == digest(b"") for k in empty), "two empty stderr files")
    deps = v["copies178"]
    require(set(deps) == {I+"model.py", UP+"model.py", UP+"config.py"}, "historical dependency scope")
    match(measured[I+"model.py"], deps[I+"model.py"], "same E2 model at two captures")
    refs = v["references"]
    require(len(refs) == len({(d,k,p) for d,k,p,_ in refs}) == 20, "twenty cross-file references")
    outside = {p for _,_,p,_ in refs if p not in measured}
    require(outside == {UP+"model.py", UP+"config.py"} and len({r[2] for r in refs}) == 14,
            "reference origins")
    for d, _, path, pin in refs:
        require(d in DIRS, "reference source")
        has(measured if path in measured else deps, path, pin)
    match(sum(r[2] in outside for r in refs), 6, "six references supported by two earlier copies")
    prior = v["execution"]["prior"]
    require(set(prior["files"]) == set(DIRS)-{J}, "prior coverage")
    old = prior["summary"]
    for name, info in prior["files"].items():
        has(measured, name+MAN, info["manifest_identity"])
        match([info["listed_file_assertions"], info["repository_reference_assertions"], info["all_checks_match"]],
              [len(v["experiments"][name]["files"]), sum(r[0]==name for r in refs), True], "prior directory")
    match([old[k] for k in ("manifests_present", "listed_file_assertions", "repository_reference_assertions",
                            "known_hash_only_reference_assertions", "e2_embedded_source_identity_assertions",
                            "e2_archive_member_byte_comparisons", "total_identity_assertions",
                            "mismatches_or_missing_scoped_files", "end_of_pass_changes")],
          [6, 93, 16, 10, 10, 14, 93+16+10+10+14, 0, 0], "prior report")
    match(old["manifest_bytes_recorded"], sum(measured[n+MAN]["bytes"] for n in prior["files"]), "prior bytes")
    return {"changed": len(delta), "independent_top_entries": sum(section_counts),
            "overlap_with_changed": len(set(delta) & set(measured)),
            "unique_paths_including_root": len(set(delta) | set(measured)),
            "unique_payload_bytes_by_path": sum(m["bytes"] for m in measured.values()) + delta[ROOT]["bytes"],
            "listed_experiment_files": len(seen), "listed_bytes": sum(r["bytes"] for r in rows.values()),
            "png_files": 3, "transport_sidecars_not_counted": 2, "empty_files": len(empty),
            "by_experiment": rows, "direct_reference_occurrences": len(refs),
            "reference_occurrences_relying_on_earlier_copy": 6, "earlier_paths": sorted(outside),
            "prior_report_scope": old}


def c1(v):
    x, m = v["c1"], v["measurements"]
    files, pub, stages = x["files"], x["publication"], x["gates"]
    match([x["baseline"], x["tracked_outside"], x["other_lint_restored"], x["source_file_count"]],
          [BASE, 0, True, 9], "C1 scope")
    require(set(files) == set(v["top"]["c1_rust_sources"]), "C1 whitelist")
    has(m, AUD+"C1_GATE_RECEIPT.json", {"sha256": pub["source_gate_receipt_sha256"]})
    match([pub["publication_checkout_clean"], pub["tested_checkout_untouched"],
           pub["ancestry"]["merge_base_is_ancestor_exit"]], [True, True, 0], "publication receipt")
    parent = pub["ancestry"]["first_parent"]
    anchors = ("c4526438808226c2aa8cc44764adcaa3054f4e8a", "9a3a840ad20dd0a01a04486b4610028d36660c72")
    mapped = {}
    require(len(x["groups"]) == 2, "publication group count")
    for g, tag, anchor, count in zip(x["groups"], ("A","B"), anchors, (6,3)):
        match([g[k] for k in ("group","parent","commit","verified_remote_main","force","push_exit_code")],
              [tag, parent, anchor, anchor, False, 0], "published chain " + tag)
        require(set(g["files"]) == set(g["source_sha256"]) and len(g["files"]) == count, "group file count")
        mapped.update(g["source_sha256"])
        parent = anchor
    require(set(mapped) == set(files), "all C1 files accounted")
    changed = []
    for path, f in files.items():
        match([mapped[path], f["final_bytes"], f["final_sha256"], f["final_git_blob"]],
              [m[path]["sha256"], m[path]["bytes"], m[path]["sha256"], m[path]["git_blob_sha1"]],
              "published C1 bytes " + path)
        before = f["tested_candidate_sha256"]
        require(re.fullmatch("[0-9a-f]{64}", before), "pre-format source digest")
        match(f["changed_by_fix_or_fmt"], before != mapped[path], "before/after " + path)
        if before != mapped[path]:
            changed.append(path)
    match(len(changed), 6, "post-test changes")
    rc = {k: z["rc"] for k,z in stages.items()}
    match(rc, {"tests":101,"tests2":100,"fixture-build":0,"tests3":0,"fix":0,"fmt":0}, "gate exits")
    cmd = ["--locked", "-p", "codex-hepta-ndu", "-p", "codex-hepta-bellman-operator", "-p", "codex-hepta-agentd"]
    for key in ("tests", "tests2", "fix"):
        match(stages[key]["commands"], ["just", "fix" if key=="fix" else "test"] + cmd, "scope " + key)
    match(stages["fixture-build"]["commands"], "cargo build --locked -p codex-cli --bin codex".split(), "fixture")
    match(stages["tests3"]["commands"],
          ("just test --locked -p codex-hepta-agentd --test native_terminal_capture_driver "
           "--test native_terminal_capture_durable_driver --test native_terminal_capture_durable_history").split(),
          "targeted fixture rerun")
    match(stages["fmt"]["commands"], ["just", "fmt"], "fmt")
    match(stages["tests2"]["summary"], ["Summary [ 90.941s] 553 tests run: 550 passed, 3 failed, 6 skipped"], "initial summary")
    match(stages["tests3"]["summary"], ["Summary [ 1.195s] 3 tests run: 3 passed, 0 skipped"], "retry")
    match(x["accounting"], {"full_scoped_run":{"run":553, "passed":550,"failed_missing_codex_fixture":3, "skipped":6},
          "single_all_green_invocation":False,"targeted_rerun_after_fixture_build":{"run":3,"passed":3,"failed":0,"skipped":0},
          "tests_rerun_after_fix_and_fmt":False, "unique_unskipped_tests_with_passing_result_after_prerequisite":550+3},
          "gate accounting")
    match(x["c1_actions"], [parent, CANCEL], "C1 CI")
    match(x["published_observation"], [SNAPS["189"][0], QUEUE], "earlier observation")
    match(v["c1_lines"], {"decide":190, "deny":288, "confirm_refinement":294, "confirm_emission":313,
                         "fixture":111, "deny_check":131, "sealed_check":172}, "research entry points")
    return {"commits": list(anchors), "gate_rc":rc, "accounting": x["accounting"],
            "published_files_different_from_tested": sorted(changed), "ordinary_activation_proved":False}

def execution(v):
    part = v["execution"]
    m = {**v["copies178"], **v["measurements"]}
    receipts, pins = part["receipts"], part["present_pins"]
    shared = AUD + "R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json"
    c2c = AUD + "C2C_PUBLIC_EXECUTION_RECEIPT.json"
    common = AUD + "PUBLIC_EXECUTION_RECEIPT.json"
    match([len(receipts), part["distinct_requests"]], [6,6], "distinct collected receipts")
    for path, row in receipts.items():
        require(path in v["top"]["audit_artifacts"], "receipt missing from audit list")
        match([row[k] for k in ("provider", "state", "release_phase", "provider_terminal_state",
              "compute_succeeded","missing","science_submit_attempts","release_submit_attempts")],
              ["colab","COLLECTED","released","succeeded",True,0,1,1], "receipt " + path)
    match(receipts[common]["previous"], {"scientific_state":"failed","collected":True,
                                       "owned_runtime_released":True}, "previous failed attempt")
    require(len(pins) == 10, "prior hash-only reference count")
    match(pins, part["prior_pins"], "manifest/report identity consistency")
    has(m, c2c, {"sha256": pins["actual_colab.execution_receipt_sha256"]})
    match(pins["actual_colab.bundle_sha256"],receipts[c2c]["bundles"]["c2c_results.zip"]["sha256"], "C2c archive pin")
    match(pins["colab_bundle_sha256"],receipts[shared]["bundles"]["sampled_root_results.zip"]["sha256"], "R3 archive pin")
    match(sorted(d for d,_,p,_ in v["references"] if p==shared), sorted([T,S]), "shared execution")
    bindings = part["e2"]
    require(len(bindings)==2, "two E2 receipts")
    for b, expected in zip(bindings, [(common,"e2_qualification.zip","QUALIFICATION.json"),
                                      (AUD+"E2_PROTOCOL_PUBLIC_EXECUTION_RECEIPT.json",
                                       "e2_protocol_results.zip","PROTOCOL_QUALIFICATION.json")]):
        receipt, key, file = expected
        match([b["execution_receipt_repository_path"],b["artifact_manifest_key"],b["result_file"]],
              list(expected), "E2 result path")
        require(I+file in m and I+b["provenance_file"] in m, "E2 files")
        match([b["exit_code"], b["same_request"], b["receipt_state_observed"], b["receipt_release_phase_observed"]],
              [0,True,receipts[receipt]["state"],receipts[receipt]["release_phase"]], "E2 provenance")
        match(b["bundle_identity"], receipts[receipt]["bundles"][key], "E2 archive identity")
        match(pins["execution_provenance_bindings."+key], b["bundle_identity"]["sha256"], "earlier E2 archive pin")
        for path, sha in b["source_pins"].items():
            has(m, path, {"sha256":sha})
    match([len(r["source_pins"]) for r in bindings], [4,6], "E2 embedded source references")
    require(set(part["links"])=={G,J,S}, "cloud result links")
    checks = 0
    for d, z in part["links"].items():
        p = z["receipt"]["path"]
        has(m, p, {k:h for k,h in z["receipt"].items() if k!="path"})
        match(z["bundles"], receipts[p]["bundles"], "receipt cross-check " + d)
        for kind in ("local_sources","local_result"):
            for path, pin in z[kind].items():
                has(m, path, pin)
                checks += 1
    return {"distinct_success_receipts":len(receipts), "prior_failure_recorded":True,
            "shared_sampling_receipt":True, "receipt_source_or_result_links":checks,
            "e2_source_links":10, "archive_members_independently_read":0}


def experimental(v):
    q = v["qualification"]
    for name in ("C2", "C2b", "C2c", "R3"):
        x = q[name]
        match([x["source_equal"],x["science_equal"],x["different_fields"],len(x["pair_pins"])],
              [True,name!="R3",712 if name=="R3" else 0,2], name+" archived comparison")
        for path, pin in x["pair_pins"].items():
            has(v["measurements"], path, {"sha256":pin})
    match([q["C2"]["rare_comparisons"], q["C2b"]["comparisons"]], [15,30], "C2 conditions")
    match(q["C2"]["coverage"], {"trials":256,"visits_per_trial":2048,
          "anytime_family_failures":0}, "C2 diagnostic")
    match(q["C2b"]["coverage"], {"trials":256,"visits_per_trial":4096,
          "anytime_failures":1}, "C2b diagnostic")
    trials = q["C2c"]
    match(trials["prior_diagnostic_rows"], [25,27], "oracle diagnostic records")
    match([trials[k] for k in ("trials","visits_per_trial","anytime_family_failures",
                               "failed_trial_indices","comparisons","review_exit")],
          [256,4096,3,[39,106,235],36,0], "C2c coverage")
    cmds = q["qualifier_returncodes"]
    require(len(cmds)==6 and all(c==[0,0] for c in cmds.values()), "qualification commands")
    e = q["E2"]
    match(e["synthetic_protocol_epochs"], 1, "protocol duration")
    match([e[k] for k in ("passed","gradient_checks","flow_cases","path_count","sampled_causal_trajectories",
          "hidden_target_invariance","sampled_hidden_target_invariance")], [True,5,80,21,256,True,True], "E2 flow")
    p = e["protocol"]
    match(p["fit_validation_test_contexts"], [6,2,4], "synthetic protocol")
    require(sum(x is True for x in p.values())==7, "E2 protocol flags")
    r = q["R3"]
    match([r["ratio_horizons"],r["ratio_batches"],r["reciprocal_conditions"],r["toy_updates"]],
          [[4,64,256],[5,5,5],3,[60]*8], "toy qualification")
    match([r["all_within"], r["runs"], r["difference_groups"]],
          [False, 8, {"fixed":224,"fixed_outside":0,"adaptive":488,"adaptive_outside":355}],
          "R3 numeric differences")
    s = q["sampling"]
    match([s["horizons"], s["passed"], s["missing_gradients"],s["paths_per_context"],s["gradient_checks"],
           s["review_status"]], [[2,4,32],True,0,21,4,"static_review_passed"], "sample horizon")
    match(s["long_horizon"], {"horizon":32, "hidden_label_invariance_requests":128,
          "hidden_label_log_law_invariant":True,"unselected_states_preserved":True}, "requests are not steps")
    match(s["update"], {"sample_count":128,"parameter_tensors":29,"gradient_tensors":29,
          "parameter_displacement_norm":0.0005248637896143343}, "one four-step update")
    g = q["ndu"]
    match([g[k] for k in ("cases","parameter_configurations","input_parameter_cases","parameters",
          "coordinates","passed","local_passed","review_exit","source_identity_equal",
          "all_scientific_differences_within_tolerance","scientific_numeric_difference_count")],
          [54,54,108,7,108*7,True,True,0,True,True,25], "scalar qualification")
    clock = q["clock"]
    match([clock["passed"],clock["warning"],clock["profiles"],clock["directions"],len(clock["runs"])],
          [True,True,[{"horizon":n,"masks":15} for n in (1,5,64)], [29]*3,2], "joint clock domains")
    match(clock["review"], {"torch_execution_performed":False, "cloud_execution_verified_by_this_review":False},
          "static review")
    for x in clock["runs"]:
        match([x[k] for k in ("uniform_input_count","update_count","observations","parameter_tensor_count",
              "gradient_tensor_counts","root_cost_increases","final_cost_improved")],
              [15,25,26,29,[29],0,True], "finite training")
        require(x["start"]>x["end"], "recorded objective decrease")
    e64 = v["e64"]
    match([e64["original_private_bank_recovered"],e64["global_absence_established"],
           e64["archive_bytes"],e64["archive_sha256"]],
          [False,False,1747280,"bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd"],
          "historical reference only")
    require(not any(z["sha256"] == e64["archive_sha256"] for z in v["measurements"].values()),
            "E64 not supplied as a measured payload")
    return {k:{j:w for j,w in t.items() if j!="pair_pins"}
            for k,t in q.items() if k!="qualifier_returncodes"}


def verify(v):
    return {"schema":"portfolio-192-local-receipt-v1","projection_sha256":PIN,
            "ci_snapshots":latest(v),"inventory":inventory(v),"c1":c1(v),
            "cloud_records":execution(v),"observations":experimental(v),
            "claim_limits":{"ci_green_established":False,"e64_recovered":False,
                            "external_quality_established":False,"service_curve_is_upgrade":False,
                            "new_model_computation":False,"activation_authorized":False}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, help="local parent of the controlled input directories")
    ap.add_argument("--check", action="store_true", help="compare with the archived result")
    opt = ap.parse_args()
    raw = (HERE / "projection.json").read_bytes()
    require(digest(raw)==PIN, "projection identity")
    v = read(raw)
    if opt.source is not None:
        require(encode(project(opt.source))==raw, "byte-derived projection mismatch")
    result = encode(verify(v))
    if opt.check:
        require(result == (HERE / "verified.json").read_bytes(), "verified.json changed")
        print("OK", "source+projection" if opt.source else "projection", digest(result))
    else:
        sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()
