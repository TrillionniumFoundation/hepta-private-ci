"""Read saved public bytes and summaries only; import no scientific modules."""
import ast
from fractions import Fraction
from hashlib import sha256, sha1
import json
from pathlib import Path
import struct
import sys

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "source"
SCOPE = SOURCE / "research/wsp_continuation_20261225_3b67"
sys.set_int_max_str_digits(50000)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def read(name):
    return json.loads((SCOPE / name).read_bytes())


def expected_file(path, expected):
    assert pin(path.read_bytes()) == {k: expected[k] for k in ("bytes", "sha256")}


def main():
    checks = {}
    compare = json.loads((BASE / "COMPARE.json").read_bytes())
    materialized = json.loads((BASE / "MATERIALIZED_SOURCE_MANIFEST.json").read_bytes())
    fetches = [json.loads(p.read_bytes()) for p in (BASE / "fetch_buffers").glob("*.json")]
    by_path = {r["path"]: r for r in fetches}
    paths = {r["filename"] for r in compare["files"]}
    assert paths == set(by_path) == {r["path"] for r in materialized["files"]}
    assert compare["ahead_by"] == compare["total_commits"] == 3
    assert compare["behind_by"] == 0 and compare["status"] == "ahead"
    assert len(paths) == 51 and sum(r["bytes"] > 0 for r in fetches) == 49
    py = js = 0
    for rel in sorted(paths):
        raw = (SOURCE / rel).read_bytes()
        expected_file(SOURCE / rel, by_path[rel])
        assert sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == by_path[rel]["git_blob"]
        if rel.endswith(".py"):
            ast.parse(raw, filename=rel)
            py += 1
        if rel.endswith(".json"):
            json.loads(raw)
            js += 1
    checks["fetched_bytes"] = {"paths": len(paths), "nonempty": 49, "python_ast": py,
                               "json_parse": js, "bytes": sum(r["bytes"] for r in fetches)}

    jp = read("joint_source_bundle/PROTOCOL.public.json")
    jr = read("joint_source_bundle/PUBLIC_RESULT.json")
    ja = read("joint_source_bundle/INDEPENDENT_READONLY_AUDIT.json")
    jf = read("joint_source_bundle/FAILURE_HISTORY.public.json")
    present, absent = [], []
    for rel, expected in jp["local_files"].items():
        path = SCOPE / "joint_source_bundle" / rel
        if path.exists():
            expected_file(path, expected)
            present.append(rel)
        else:
            absent.append(rel)
    for label, name in (("core", "joint_bundle.py"), ("driver", "qualify.py")):
        expected_file(SCOPE / "joint_source_bundle" / name, jr[label])
    expected_file(SCOPE / "joint_source_bundle/READONLY_INDEPENDENT_AUDIT.py", ja["audit_source"])
    assert ja["source_result"] == jr["original_result"]
    assert jp["public_derivation"]["original_protocol"] == jr["frozen_protocol"]
    assert jr["main"]["owned"] == {"complete": 44}
    assert jr["unknown"]["owned"] == {"complete": 8, "pending": 1}
    assert (jr["main"]["active_leases"], jr["unknown"]["active_leases"]) == (0, 1)
    assert jr["owned_completion_records"] == 52 and jr["owned_pending_records"] == 1
    assert jr["actual_owned_dispatches"] == 53
    assert (len(jr["checks"]), len(jr["crashes"]), len(jr["publication_history"])) == (39, 8, 9)
    assert sum(r["dispatches_matched"] for r in ja["journals"]) == 53
    assert sum(r["independent_affine_rows"] for r in ja["journals"]) == 42
    assert sum(r["independent_Q192_scores"] for r in ja["journals"]) == 252
    assert sum(r["buffer_files_verified"] for r in ja["journals"]) == 84
    assert len(jf["failed_actual_attempts"]) == 2
    assert all(not r["admission_failure"]["user_kernel_execution_started"] for r in jf["failed_actual_attempts"])
    assert all(not jr["limits"][k] for k in ("production_adoption", "Runtime_dispatch_registered",
        "two_law_quality_non_degradation_passed", "RNG_uniformity_or_independence_verified"))
    checks["joint"] = {"present_local_inputs_hash_checked": present,
                       "private_or_unpublished_local_inputs_not_opened": absent,
                       "summary_count_consistency": True, "private_sqlite_or_artifacts_reread": False}

    lp = read("law_mixture_robustness/PROTOCOL.json")
    lr = read("law_mixture_robustness/RESULT.json")
    lf = read("law_mixture_robustness/FREEZE.json")
    for field, name in (("source", "SOURCE.py"), ("derivation", "DERIVATION.zh.md")):
        expected_file(SCOPE / "law_mixture_robustness" / name, lp[field])
        assert lf[field] == lp[field]
    expected_file(SCOPE / "law_mixture_robustness/PROTOCOL.json", lr["protocol"])
    assert lr["source"] == lp["source"] and lr["inputs"] == lp["inputs"] == lf["inputs"]
    count = 0

    def rational(record):
        nonlocal count
        f = Fraction(record["fraction"])
        assert str(f) == record["fraction"]
        n, d = abs(f.numerator), f.denominator
        nb = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
        db = d.to_bytes(max(1, (d.bit_length() + 7) // 8), "big")
        assert sha256(struct.pack(">BII", int(f < 0), len(nb), len(db)) + nb + db).hexdigest() == record["sha256"]
        scaled = f * (1 << 64)
        assert record["Q64"] == [scaled.numerator // scaled.denominator,
                                  -((-scaled.numerator) // scaled.denominator)]
        assert float(f) == record["display_only"]
        count += 1
        return f

    def visit(value):
        if isinstance(value, dict):
            if set(value) == {"fraction", "Q64", "sha256", "display_only"}:
                rational(value)
            else:
                for item in value.values():
                    visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
    visit(lr)
    a = Fraction(lr["laws"]["primary"]["J_slope"]["fraction"])
    b = Fraction(lr["laws"]["secondary"]["J_slope"]["fraction"])
    theta = Fraction(lr["theta_star"]["fraction"])
    q = Fraction(lr["retained_q"]["fraction"])
    assert a > 0 > b and theta == a / (a - b)
    assert q == Fraction(lr["retained_K"], 1 << 32)
    for r in lr["rectangles"]:
        hi = Fraction(r["theta_interval"][1]["fraction"])
        dhi = Fraction(r["delta_interval"][1]["fraction"])
        coefficient = a - hi * (a - b) - 6 * dhi
        assert coefficient == Fraction(r["coefficient"]["fraction"])
        assert q * coefficient == Fraction(r["worst_gain_at_retained_K"]["fraction"])
        assert r["boundary_rule"] == ("Kmax" if coefficient > 0 else "zero" if coefficient < 0 else "all")
        assert r["policy_adopted"] is False
    checks["law_mixture"] = {"saved_rational_records_verified": count,
        "theta_and_ten_saved_rectangle_summaries_consistent": True,
        "original_PMF_or_private_fraction_inputs_opened": False,
        "source_program_executed": False}

    ap = read("act_head_real_noop/NOOP_PROTOCOL.public.json")
    ar = read("act_head_real_noop/PUBLIC_RESULT.json")
    aa = read("act_head_real_noop/ROOT_READONLY_AUDIT.json")
    for rel, expected in ap["source_files"].items():
        expected_file(SCOPE / "act_head_real_noop" / rel, expected)
    expected_file(SCOPE / "act_head_real_noop/ROOT_READONLY_AUDIT.py", aa["audit_source"])
    assert ap["_publication"]["original_protocol"] == ar["science_protocol"]
    assert ar["result_original_bytes"] == aa["result"]
    assert ar["array_artifact_identities"] == aa["arrays_verified"]
    assert ar["counts"]["head_returned"] == ar["counts"]["base_hook_returns"] == ar["counts"]["versioned_inference_calls"] == 72
    assert ar["diagnostic_ACT40"]["raw_correct"] == 20
    assert ar["raw_action_counts_ACT40"] == {"0": 40}
    assert ar["recommendation_counts_ACT40"] == {"ESCALATE_RESEARCH_ONLY": 40}
    assert not ar["new_holdout_claim"] and not ar["new_model_quality_improvement_claim"]
    checks["act"] = {"source_pins_and_summary_consistency": True,
        "private_arrays_or_labels_opened": False, "torch_imports_or_head_calls": 0}

    wp = read("wsp4vla_record_replay/PROTOCOL.json")
    wr = read("wsp4vla_record_replay/RESULT.json")
    wt = read("wsp4vla_record_replay/UPSTREAM_TERMINAL.json")
    expected_file(SCOPE / "wsp4vla_record_replay/SOURCE.py", wp["source"])
    expected_file(SCOPE / "wsp4vla_record_replay/PROTOCOL.json", wr["protocol"])
    for stream in ("stdout", "stderr"):
        expected_file(SCOPE / "wsp4vla_record_replay" / ("upstream_" + stream + ".txt"), wt[stream])
    assert wt == wr["original_reproduce_check"]
    assert wp["inputs"] == wr["upstream_inputs"]
    panels = wr["paired_audit"]["settings"]
    assert len(panels) == 8 and sum(p["paired_starts"] for p in panels) == 296
    improved = net = lost = 0
    for panel in panels:
        orig = panel["methods"]["original"]
        for method in panel["methods"].values():
            assert method["clean_success"] - orig["clean_success"] == method["clean_gained"] - method["clean_lost"]
            assert method["perturbed_success"] - orig["perturbed_success"] == method["perturbed_gained"] - method["perturbed_lost"]
            assert method["clean_kept"] + method["clean_lost"] == orig["clean_success"]
        protected = panel["methods"]["protected"]
        if protected["perturbed_success"] > orig["perturbed_success"]:
            improved += 1
            net += protected["clean_success"] < orig["clean_success"]
            lost += protected["clean_lost"] > 0
    assert (improved, net, lost) == (7, 3, 4)
    checks["wsp4vla"] = {"all_32_saved_method_rows_consistent": True,
        "upstream_inputs_or_CSV_opened": False, "upstream_reproduce_runs": 0}

    for group, filename in (("wsp4vla_record_replay", "PUBLICATION_SCOPE.json"),
                            ("f32_mcp_independent_audit", "ROOT_F32_PUBLICATION_SCOPE.json")):
        scope = read(group + "/" + filename)
        for item in scope["files"]:
            expected_file(SCOPE / group / item["file"], item)
    fr = read("f32_mcp_independent_audit/ROOT_F32_READONLY_AUDIT.json")
    assert (fr["manifest_original_files_verified"], fr["recorded_owned_native_calls"],
            fr["artifact_rows_verified"], fr["binary_pages_verified"]) == (261, 2, 5, 8)
    assert fr["whole_9988_byte_checkpoint_restored"] and fr["recorded_active_leases"] == 0
    assert fr["operations"][1]["whole_checkpoint"]["sha256"] == ap["input_files"]["child_adapter.safetensors"]["sha256"]
    checks["f32"] = {"public_source_scope_and_summary_identity": True,
        "private_SQLite_buffers_or_archive_opened": False, "native_calls": 0}

    result = {"schema": "hepta.main-delta-retained-public-readback.v1", "passed": True,
              "head": "d6fe5ded0b7c7e4f018f4d1b359e344b790a3783", "checks": checks,
              "new_scientific_program_runs": 0, "model_calls": 0, "native_calls": 0,
              "private_input_reads": 0, "remote_mutations": 0,
              "scope": "Hash/AST/JSON and independent arithmetic on already published summaries only. This is not a repeat of source science or an independent revalidation of private underlying artifacts."}
    with (BASE / "PUBLIC_RETAINED_READBACK.json").open("x") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
