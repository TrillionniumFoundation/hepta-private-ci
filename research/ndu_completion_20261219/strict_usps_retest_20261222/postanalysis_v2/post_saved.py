"""Bind a completed new fixed USPS evaluation; never decode arrays or re-run its parent."""
import hashlib
import json
from pathlib import Path

SEEDS = (7103, 8207, 9301)
SELECTED = {"7103": 4, "8207": 5, "9301": 4}
ORIGINAL_JOB = "1a2a69c1e46-d253-18aff"
RETAINED_JOB = "1a2a6c99788-d253-190fa"
RAW_SHA = "a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e"
CHANGED = {
    "INPUT_BINDINGS.json": {"bytes": 8245, "sha256": "7f75fb273396061dc59f00e27a4c0106cf89b32877edfef4e8a338740866bd3a"},
    "execution/usps_upstream.py": {"bytes": 19739, "sha256": "0ccc477a7910bc7513d9bca37d48170cf246a47b2718f69e2f396ae540bedc53"},
    "source/usps_admission.py": {"bytes": 4289, "sha256": "e6c0c1a4b36be2b6c35b348d47977890b0bccb97529de6613e3cb56ebb0eaf5b"}}


def need(ok, name):
    if not ok:
        raise ValueError(name)


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def pin(path, identity):
    need(type(identity) is dict and set(identity) == {"bytes", "sha256"}
         and type(identity["bytes"]) is int and identity["bytes"] >= 0
         and type(identity["sha256"]) is str and len(identity["sha256"]) == 64
         and all(x in "0123456789abcdef" for x in identity["sha256"]), "plain_member_identity")
    return dict(path=str(path), **identity)


def stdout_control(h):
    for name in ("stdout", "stderr"):
        s = h[name]
        need(type(s["text"]) is str and s["eof"] is True and type(s["bytes"]) is int, "actual_H_stream")
        raw = s["text"].encode("utf-8")
        need(len(raw) == s["bytes"] <= 65536 and hashlib.sha256(raw).hexdigest() == s["sha256"],
             "actual_H_complete_stream_digest")
    need(h["stderr"]["bytes"] == 0, "successful_evaluator_no_stderr")
    result = json.loads(h["stdout"]["text"])
    need(result["passed"] is True and type(result["actual_child_exit"]) is int
         and result["actual_child_exit"] == 0 and result["timed_out"] is False
         and result["output_complete"] is True and result["first_error"] is None, "actual_outer_stdout")
    return result


def admit(b, read_json):
    need(b["schema"] == "hepta.usps.strict-root-postanalysis.inputs.v1"
         and b["pending_real_results"] is False and same(b["selected_k"], SELECTED), "actual_new_inputs_required")
    plan = read_json(b["source_plan"])
    f = read_json(b["source_freeze"])
    source_root = Path(b["source_freeze"]["path"]).parent
    need(f["schema"] == "hepta.usps.frozen-evaluation.freeze.v1" and len(f["files"]) == 49
         and f["locations"]["frozen_root"] == str(source_root)
         and Path(b["source_freeze"]["path"]).name == "SOURCE_FREEZE.json"
         and all(f["files"][n] == p for n, p in CHANGED.items())
         and plan["schema"] == "hepta.usps.frozen-evaluation.source-plan.v1"
         and len(plan["files"]) == 48 and same(plan["locations"], f["locations"])
         and same(plan["plan"], f["plan"]) and same(plan["limits"], f["limits"])
         and same(f["files"], plan["files"] | {"execution/RUNTIME_EXTRA.json": f["files"]["execution/RUNTIME_EXTRA.json"]})
         and f["files"]["execution/legacy_gate.py"] == {"bytes": 5773,
             "sha256": "490496cb4f1969118154dffad286f2904fd3006388d563d9a45013f96353e2b2"}
         and "execution/RUNTIME_RECOVERY.json" in plan["files"], "new_strict_usps_source")
    current_source = f["files"] | {"SOURCE_FREEZE.json": {k: b["source_freeze"][k] for k in ("bytes", "sha256")}}
    receipt = read_json(b["publication_receipt"])
    publication = b["publication"]
    need(type(publication) is str and len(publication) == 40
         and all(c in "0123456789abcdef" for c in publication)
         and receipt["schema"] == "hepta.usps.frozen-evaluation.publication.v1"
         and receipt["commit"] == publication and receipt["source_freeze_sha256"] == b["source_freeze"]["sha256"]
         and same(receipt["files"], current_source) and receipt["all_content_and_blob_equal"] is True
         and type(receipt["actual_ref"]["exit_code"]) is int and receipt["actual_ref"]["exit_code"] == 0
         and receipt["actual_ref"]["observed_commit"] == publication, "actual_normal_ref_source_publication")
    source_wrapper = dict(files=current_source, publication=publication,
                          receipt={k: b["publication_receipt"][k] for k in ("bytes", "sha256")})
    h = read_json(b["actual_H"])
    need(h["state"] == "succeeded" and type(h["exit_code"]) is int and h["exit_code"] == 0
         and h["host"] == "rog" and h["timed_out"] is False and h["cancelled"] is False
         and h["output_complete"] is True and h["output_durable"] is True
         and h["terminal_publication_confirmed"] is True
         and h["job_id"] not in (ORIGINAL_JOB, RETAINED_JOB), "actual_new_external_H")
    out, argv = stdout_control(h), h["request"]["args"]
    need(type(argv) is list and len(argv) == 20
         and argv[:6] == ["-I", "-S", "-B", "-X", "pycache_prefix=" + f["locations"]["outer_cache"],
                         str(source_root / "execution/collect_once.py")]
         and h["request"]["executable"] ==
         "/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/bin/python",
         "actual_normal_venv_outer_entry")
    for flag, value in (("--root", str(source_root)), ("--output", f["locations"]["outer_output"]),
                         ("--freeze-sha256", b["source_freeze"]["sha256"]), ("--publication", publication),
                         ("--receipt", b["publication_receipt"]["path"]),
                         ("--receipt-sha256", b["publication_receipt"]["sha256"]),
                         ("--cache", f["locations"]["outer_cache"])):
        need(argv.count(flag) == 1 and argv[argv.index(flag) + 1] == value, "actual_external_argv:" + flag)
    limits = f["limits"]
    need(limits == f["plan"]["limits"] and h["request"]["timeout_seconds"] == limits["supervisor_seconds"] == 1500
         and h["request"]["memory_max_bytes"] == limits["memory_limit_bytes"] == 1 << 31
         and h["request"]["cpu_quota_percent"] == limits["cpu_percent"] == 200, "actual_original_evaluation_budget")
    outer = Path(f["locations"]["outer_output"])
    need(b["outer_manifest"]["path"] == str(outer / "MANIFEST.json"), "actual_evaluation_manifest_location")
    mf = read_json(b["outer_manifest"])
    need(type(mf) is dict and len(mf) == 400 and "MANIFEST.json" not in mf, "401_original_outputs")
    for n, identity in mf.items():
        need(not Path(n).is_absolute() and ".." not in Path(n).parts, "safe_original_member")
        pin(outer / n, identity)
    closed = out["closed_artifacts"]
    need(closed["files"] == 401 and closed["bytes"] == sum(p["bytes"] for p in mf.values()) + b["outer_manifest"]["bytes"]
         and closed["bytes"] <= limits["output_limit_bytes"]
         and 0 <= closed["wall_ns"] < limits["final_seconds"] * 10**9, "actual_completed_outer_closing_gates")

    def member(name):
        return read_json(pin(outer / name, mf[name]))

    parent, science, driver = (member(n) for n in ("RESULT.json", "science/RESULT.json", "science/DRIVER_RESULT.json"))
    need(parent["passed"] is True and type(parent["actual_child_exit"]) is int and parent["actual_child_exit"] == 0
         and parent["timed_out"] is False and parent["output_complete"] is True and parent["first_error"] is None
         and parent["errors"] == parent["io_errors"] == []
         and same(parent["identity_before"], parent["identity_after"])
         and same(parent["identity_before"]["source"], source_wrapper)
         and parent["descendant_cleanup"]["complete"] is True
         and parent["descendant_cleanup"]["final_waitid"] == "ECHILD"
         and parent["descendant_cleanup"]["observed"] == [], "complete_saved_outer_owner")
    need(driver["passed"] is True and driver["science_called"] is True and driver["first_error"] is None
         and driver["errors"] == [] and same(driver["identity_before"], driver["identity_after"])
         and same(driver["identity_before"]["source"], source_wrapper)
         and driver["publication"] == publication, "complete_saved_child_driver")
    need(science["passed"] is True and science["failure"] is None and science["work_plan_validated"] is True
         and same(science["plan"], f["plan"]) and same(science["input_before"], science["input_after"])
         and same(science["array_before"], science["array_after"]) and science["final_identity_failure"] is None
         and science["new_fit_calls"] == science["explicit_sampler_draws"] == 0
         and science["all_three_including_training_rejections"] is True
         and science["evaluation_role"] == "fixed_external_distribution_retest"
         and science["official_test_domain_previously_exposed"] is True and science["real_holdout_qualified"] is False
         and science["io_before_final_result"]["errors"] == driver["io_after_result"]["errors"] == [],
         "complete_new_full_domain_evaluation")
    verified = parent["science"]
    expected = {"science/" + n: p for n, p in verified["files"].items()}
    expected |= {n: mf[n] for n in ("CHILD_REQUEST.json", "events.jsonl", "stdout.bin", "stderr.bin", "RESULT.json")}
    need(len(verified["files"]) == 395 and same(expected, mf)
         and same(verified["folded_work"], out["actual_registered_work"])
         and same(verified["folded_work"], f["plan"]["planned"]["total"])
         and same(science["actual_work"]["total"], verified["folded_work"])
         and science["actual_work"]["paired_rows"] == 6021 and science["actual_work"]["volumes_written"] == 189,
         "original_full_saved_refold_and_work")
    source_inputs = read_json(pin(source_root / "INPUT_BINDINGS.json", f["files"]["INPUT_BINDINGS.json"]))
    need(same(source_inputs["selected_k"], SELECTED) and source_inputs["raw"]["sha256"] == RAW_SHA,
         "same_frozen_three_and_exposed_raw")
    admission = member("science/CANDIDATE_ADMISSION.json")
    p = admission["parent"]
    need(same(admission, science["candidate_admission"]) and admission["first_example_decode_not_started"] is True
         and same(p["selected_k"], SELECTED) and p["job_id"] == ORIGINAL_JOB and p["original_H_exit_code"] == 1
         and p["retained_H_job_id"] == RETAINED_JOB and p["retained_H_exit_code"] == 0
         and p["upstream_reverse_API_calls"] == 4608
         and p["original_final_size_and_deadline_gate_executed"] is False, "original_failed_H_and_retained_H_preserved")
    summaries, streams, summary_pins = {}, {}, {}
    for seed in SEEDS:
        tag = str(seed)
        name = "science/" + tag + "/SUMMARY.json"
        summary = member(name)
        need(same(summary, science["summaries"][tag])
             and same(verified["negative_counts"][tag], summary["negative_counts"])
             and verified["acceptance"][tag] is summary["accepted_for_fixed_usps_domain"]
             and same(admission["admitted"][tag]["bias"], source_inputs["candidates"][tag]["bias"]),
             "same_candidate_summary_and_all_negative_rows")
        for key, rows in summary["negative_rows"].items():
            need(len(rows) == summary["negative_counts"][key]
                 and all(type(r["input_index"]) is int and 0 <= r["input_index"] < 2007
                         and r["identifier"] == 3000000 + r["input_index"] for r in rows)
                 and [r["input_index"] for r in rows] == sorted({r["input_index"] for r in rows}),
                 "complete_ordered_negative_indices")
        ce_name = tag + "/CE_INTERVALS.jsonl.gz"
        need(verified["root_aggregation_inputs"][tag] == str(outer / "science" / ce_name)
             and verified["traces"][ce_name]["records"] == 2007, "complete_saved_root_stream")
        streams[tag] = pin(outer / "science" / ce_name, mf["science/" + ce_name])
        summaries[tag], summary_pins[tag] = summary, pin(outer / name, mf[name])
    return dict(source_root=str(source_root), source_files=current_source, source_freeze=f,
                summaries=summaries, streams=streams, summary_pins=summary_pins,
                actual_external_H_job_id=h["job_id"], original_training_H_job_id=ORIGINAL_JOB,
                retained_H_job_id=RETAINED_JOB, original_outputs=401, original_output_bytes=closed["bytes"],
                original_physical_work=verified["folded_work"], original_closed_cost=closed,
                source_cwd=h["request"]["cwd"],
                scope="This pass reads saved summaries/CE/identity metadata; the actual successful parent owns full arrays and numerical refold.")
