"""Read only the original MUNI Euler artifact bytes; never execute its sources.
ZIP/source/resource checks are independent of the runner upload inventory.
Pure result predicates are reused from frozen supervisor 5bf14cd9, not a new
independent numerical implementation or a second execution of the Torch gate.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import traceback
import zipfile
from fractions import Fraction

RUN = 50100629981
ARTIFACT = 17140596911
HEAD = "ccb16d202710bc5c0472ba4ca3afd6782049a9f6"
ZIP_BYTES = 206543
ZIP_SHA = "cbfa2fd58df16ea93abff7a68022f37e1d76f580655ed97e6ea4b7f5be0faad8"
MANIFEST_SHA = "1f3bf6b1acbe217a9082c7cb1eb3a9488a925f2bf583f2f79f1e08f3550f5e5f"
MANIFEST_BLOB = "09ad84fc57792233e66e4b6d347ecc1d27608973"
TRIGGER = "RUN_MUNI_EULER_TORCH_20261217.json"
REFERENCE = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/finish_hazard_reference/"
FLOW = "experiments/multimodal_output_portfolio/control/real_backbone/muni_flow_cursor/upstream/flow.py"
STAGES = ["paid_field", "bank_and_online", "fixed_baselines", "retained_failures", "domain_rejections"]

def require(condition, message):
    if not condition:
        raise ValueError(message)

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())

def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite JSON: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def near(actual, expected, tolerance):
    require(type(actual) in (int, float) and math.isfinite(actual), "finite numeric evidence")
    require(abs(actual - expected) <= tolerance, "numeric evidence outside frozen tolerance")

def checked_precision(flags):
    require(flags["cpu_autocast"] is False and flags["cuda_autocast"] is False, "autocast")
    require(flags["matmul_precision"] == "highest" and flags["mkldnn_matmul_precision"] == "ieee", "CPU precision")
    require(flags["matmul_tf32"] is False, "matmul TF32")

def good_report(report, batch, queries, updates, outputs, policies, status="complete"):
    require(report["status"] == status and report["integrity_passed"] is True, "positive session status")
    require(report["integrity_errors"] == [] and report["training"] is False, "session integrity")
    require(report["model_provenance"]["mode"] == "engineering_probe", "probe provenance")
    require(report["natural_quality_established"] is False and report["initial_encoder_executed_here"] is False
            and report["scorer_called_here"] is False, "engineering-only report")
    require(report["batch"] == batch and report["torch_version"] == "2.14.1+cpu", "batch/runtime")
    checked_precision(report["precision_at_start"])
    require(report["precision_at_seal"] == report["precision_at_start"], "precision changed at seal")
    actual = {"field_started": queries, "field_completed": queries,
              "backbone_started": 2*queries, "backbone_returned": 2*queries,
              "backbone_sample_started": 2*batch*queries, "backbone_sample_returned": 2*batch*queries,
              "euler_updates": updates, "euler_sample_updates": batch*updates,
              "output_transforms": outputs, "output_sample_transforms": batch*outputs,
              "policy_callbacks": policies}
    require(report["actual"] == actual, "actual field/dispatch/update/output/policy counters")
    calls = report["backbone_calls"]
    require(len(calls) == 2*queries and len(report["updates"]) == updates, "detailed call/update evidence")
    for i, call in enumerate(calls):
        require(call["status"] == "validated" and call["field"] == i//2+1, "validated CFG dispatch")
        require(call["role"] == ("conditional" if i % 2 == 0 else "unconditional"), "CFG ordering")
        require(call["labels"] == [0]*batch, "class zero CFG")
        require((call["context_sha256"] is None) is (i % 2 == 1), "context-only unconditional")

def validate_result(result, manifest):
    require(result["schema"] == "hepta.muni-finish-adapter.engineering.v1" and result["status"] == "passed", "result status")
    require(result["training"] is False and result["natural_models_loaded"] is False
            and result["random_draws"] == 0 and result["cuda_executed"] is False, "scope")
    runtime = result["runtime"]
    require((runtime["python"], runtime["torch"], runtime["threads"], runtime["python_optimization"])
            == ("3.12.16", "2.14.1+cpu", 1, 0), "actual bounded runtime")
    checked_precision(runtime["explicit_fp32_setup"])
    source_paths = {"muni_euler_field.py": REFERENCE+"muni_euler_field.py",
        "muni_finish_execution.py": REFERENCE+"muni_finish_execution.py",
        "finish_budget.py": REFERENCE+"finish_budget.py", "upstream_flow.py": FLOW,
        "verifier": REFERENCE+"verify_muni_euler_adapter.py"}
    expected = {name: manifest["files"][path] for name, path in source_paths.items()}
    require(result["sources_before"] == expected == result["sources_after"], "result source identity")
    groups = result["groups"]
    require(list(groups) == STAGES, "all five stage records in order")
    paid = groups["paid_field"]
    profiles = [(4, 2, False, [0,1,2,3]), (4, 2, True, [0,1,2,3]),
                (64, 1, False, [63]), (1, 64, False, [0])]
    require(len(paid) == 4, "four paid-field profiles")
    for row, (steps, batch, layout, indices) in zip(paid, profiles):
        require((row["steps"], row["batch"], row["layout3"]) == (steps, batch, layout), "paid profile")
        require([r["index"] for r in row["cases"]] == indices, "ten exact paid field cases")
        good_report(row["report"], batch, len(indices), sum(1 if k == steps-1 else 2 for k in indices), 0, 0, "open")
        for case in row["cases"]:
            require(0 <= case["analytic_error"] <= 2e-6, "F64 affine reference bound")
            require(all(isinstance(case[n], str) and len(case[n]) == 64 for n in ("finish_sha256", "next_sha256")),
                    "endpoint identities")
    budgets = [("last_segment",20,4,2,1,2,1), ("budget",9,8,2,1,2,1),
               ("minimum",5,8,2,1,2,1), ("single_segment",20,1,2,1,2,1),
               ("both_guards",8,2,2,1,2,1), ("zero_fixed_cost",4,4,0,1,1,0),
               ("bank_exceeds_online_cap",14,4,2,1,2,3)]
    bank_rows = groups["bank_and_online"]
    require(len(bank_rows) == 7, "seven integer budget profiles")
    terminal_count, nondegenerate_count = 0, 0
    for row, (name, total, steps, init, policy, field, output) in zip(bank_rows, budgets):
        require(row["profile"] == name, "budget profile order")
        kmax = min(steps-1, (total-init-field-output)//(policy+field))
        bank = row["bank_report"]
        good_report(bank, 2, kmax+1, 2*kmax+1, kmax+1, 0)
        work = init+(kmax+1)*(field+output)
        require(bank["work_spent"] == work and bank["batch_sum_declared_work"] == 2*work, "offline true work")
        require(Fraction(bank["fee_spent"]) == Fraction(1,50)+(kmax+1)*Fraction(3,200), "offline true fee")
        require(bank["inference_budget_caps_bank"] is False, "bank cost distinct from deployment")
        if name == "bank_exceeds_online_cap":
            require(work > total, "counterexample to clamping bank costs")
        require(len(row["online"]) == kmax+1, "all legal terminals")
        for k, item in enumerate(row["online"]):
            report = item["report"]
            policies = k+int(k<kmax)
            good_report(report, 1, k+1, k+1, 1, policies)
            require(item["terminal"] == report["terminal_index"] == k, "terminal position")
            spent = init+output+(k+1)*field+policies*policy
            require(report["work_spent"] == spent and report["work_remaining"] == total-spent, "online work")
            require(Fraction(report["fee_spent"]) == Fraction(1,40)+Fraction(k+1+policies,100), "online fee")
            require(report["joint_policy_log_probability"] == 0 and report["forced_action_probability_added"] is False, "scripted policy law")
            require(report["terminal_reason"] == ("finish" if k<kmax else "forced_finish"), "forced law boundary")
            terminal_count += 1
        if kmax:
            report = row["nondegenerate_forced_path"]
            good_report(report, 1, kmax+1, kmax+1, 1, kmax)
            near(report["joint_policy_log_probability"], kmax*math.log(.75), 1e-14)
            require(report["terminal_reason"] == "forced_finish" and report["forced_action_probability_added"] is False,
                    "nondegenerate forced factor")
            nondegenerate_count += 1
    require((terminal_count, nondegenerate_count) == (15,5), "terminal coverage")
    fixed = groups["fixed_baselines"]
    require([r["steps"] for r in fixed] == [1,7,25], "three complete fixed grids")
    for row in fixed:
        steps, report = row["steps"], row["report"]
        good_report(report, 1, steps, steps, 1, 0)
        require(report["work_spent"] == 3+2*steps and report["work_remaining"] == 0, "fixed plan full cost")
        require(report["policy_bypassed"] is True and report["joint_policy_log_probability"] == 0, "free of fictitious policy")
    failures = groups["retained_failures"]
    expected_failures = [("raise_unconditional",2,1,0), ("mutate_raw",1,1,0), ("nonfinite",1,1,0),
                         ("mutate_model",2,2,1), ("mutate_observation",0,0,0), ("bad_probability",0,0,0)]
    require(len(failures) == 8, "eight retained failure/boundary records")
    for item, (name, started, returned, completed) in zip(failures, expected_failures):
        report, actual = item["report"], item["report"]["actual"]
        require(item["case"] == name and report["status"] == "failed", "expected execution failure")
        require((actual["backbone_started"],actual["backbone_returned"],actual["field_completed"])
                == (started,returned,completed), "failed CFG progress evidence")
        require(actual["policy_callbacks"] == 1 and len(item["partial"]["prefix_states"]) == 1, "failure partial retained")
    require(failures[6] == {"case":"fee_rejected_before_begin","report_unchanged":True}, "fee pre-rejection")
    changed = failures[7]
    require(changed["case"] == "precision_changed_after_construction" and changed["report"]["status"] == "failed", "changed precision rejected")
    require(changed["report"]["actual"]["backbone_started"] == 0 and changed["report"]["actual"]["policy_callbacks"] == 0
            and changed["report"]["work_by_kind"]["field"] == 0, "precision failure before paid field")
    rejected = ["F64_state","requires_grad","context_width","zero_std","model_training","state_pin",
                "input_pin","noninteger_grid","online_batch_two","offline_batch_65",
                "cpu_reduced_matmul_high","cpu_reduced_matmul_medium","cpu_mixed_precision_override",
                "cuda_matmul_guard_without_cuda_execution","cuda_cudnn_guard_without_cuda_execution"]
    require(groups["domain_rejections"] == rejected, "all fifteen exact domain/precision rejections")
    reports = [r["report"] for r in paid] + [r["report"] for r in fixed]
    for row in bank_rows:
        reports += [row["bank_report"]] + [x["report"] for x in row["online"]]
        if "nondegenerate_forced_path" in row:
            reports.append(row["nondegenerate_forced_path"])
    probe_dispatches = sum(r["actual"]["backbone_started"] for r in reports)
    probe_dispatches += sum(r["report"]["actual"]["backbone_started"] for r in failures[:6])
    require(probe_dispatches == 202, "aggregate engineering probe dispatch count")
    return dict(groups=5, paid_profiles=4, paid_field_cases=10, budget_profiles=7,
        online_terminals=15, nondegenerate_forced_paths=5, complete_fixed_baselines=3,
        retained_failure_records=8, domain_rejections=15, result_source_entries=5,
        engineering_probe_dispatches_reported=probe_dispatches, natural_model_dispatches=0,
        scope_verified=True, scientific_quality_verified=False)

def verify_archive(raw):
    require(len(raw) == ZIP_BYTES and hashlib.sha256(raw).hexdigest() == ZIP_SHA, "original artifact byte anchor")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(0 < len(infos) <= 128, "ZIP member count bound")
        names = [i.filename for i in infos]
        require(len(names) == len(set(names)), "duplicate ZIP member")
        require(sum(i.file_size for i in infos) <= 64*1024**2, "ZIP expansion cap")
        files = {}
        for item in infos:
            name = item.filename.rstrip("/") if item.is_dir() else item.filename
            path = PurePosixPath(name)
            require(name and path.parts and "\\" not in name and "\0" not in name
                    and not path.is_absolute() and ".." not in path.parts
                    and path.as_posix() == name, "unsafe ZIP path")
            kind = stat.S_IFMT(item.external_attr >> 16)
            require(kind in (0, stat.S_IFREG, stat.S_IFDIR), "nonregular ZIP member")
            require(not item.flag_bits & 1 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    "unsupported ZIP encoding")
            if not item.is_dir():
                require(item.file_size <= 8*1024**2, "member size cap")
                files[name] = archive.read(item)
        require(archive.testzip() is None, "ZIP CRC")
    return files


def review(files):
    manifest_bytes = files[TRIGGER]
    manifest_identity = identity(manifest_bytes)
    require(manifest_identity["sha256"] == MANIFEST_SHA and manifest_identity["git_blob"] == MANIFEST_BLOB,
            "external source manifest anchor")
    manifest = parse(manifest_bytes)
    inventory = parse(files["artifact_manifest.json"])
    require(sorted(files) == inventory["expected_zip_members"], "actual ZIP exact member set")
    require(set(files) == set(inventory["files"]) | {"artifact_manifest.json"}, "artifact inventory closure")
    for name, pin in inventory["files"].items():
        require({k: identity(files[name])[k] for k in ("bytes", "sha256")} == pin, "member hash " + name)
    require(inventory["source_inventory_status"] == "complete_on_runner"
            and inventory["missing_source_members"] == [] and inventory["source_hash_mismatches"] == []
            and inventory["source_manifest_error"] is None, "source inventory errors")
    require(inventory["actual_uploaded_zip_verified"] is False, "runner must not claim downloaded ZIP verification")
    require(inventory["expected_source_count"] == len(manifest["files"]) == 18, "source count")
    hidden = "source/.github/workflows/ndu-muni-euler-engineering.yml"
    require(hidden in files and inventory["required_hidden_workflow"] == hidden, "hidden workflow absent")
    for name, pin in manifest["files"].items():
        require(identity(files["source/" + name]) == pin, "pinned source " + name)
    execution = parse(files["execution_identity.json"])
    require((execution["commit"], str(execution["run_id"]), str(execution["attempt"]))
            == (HEAD, str(RUN), "1"), "original run identity")
    require(execution["manifest"] == manifest_identity, "execution manifest")
    preflight = parse(files["source_preflight.json"])
    require(preflight["status"] == "passed" and preflight["files"] == manifest["files"], "source preflight")
    phases = {}
    for phase, command_names in (("install", ["install_venv", "install_wheels", "install_check", "install_freeze"]),
                                  ("gate", ["euler_gate"])):
        receipt = parse(files[phase + "_phase_receipt.json"])
        require(receipt["status"] == "passed" and receipt["source_unchanged"] is True, "phase status")
        require(receipt["source_before"] == manifest["files"] == receipt["source_after"], "phase pin closure")
        require(receipt["manifest"] == manifest_identity and receipt["python"] == "3.12.16", "phase manifest/runtime")
        require(receipt["scientific_trial"] is False and receipt["training_updates"] == 0
                and receipt["rng_draw_calls"] == 0, "phase scope")
        require([c["name"] for c in receipt["commands"]] == command_names, "phase command coverage")
        for command in receipt["commands"]:
            require(command["passed"] is True and command["returncode"] == 0
                    and command["owned_group_absent"] is True and command["wall_timeout"] is False
                    and command["deadline_exceeded_at_final_observation"] is False
                    and command["unexpected_live_group_after_leader"] is False, "command execution/cleanup")
            require(command["wall_seconds"] <= command["deadline_budget_seconds"], "absolute command wall")
            require(parse(files[command["name"] + ".receipt.json"]) == command, "command receipt equality")
            for suffix, pin in command["log_files"].items():
                require(identity(files[command["name"] + suffix]) == pin, "command log hash")
        require(receipt["installed_wheels"] == manifest["expected_wheels"], "phase exact wheels")
        phases[phase] = receipt
    install = phases["install"]
    require(install["wall_limit_seconds"] == 240 and install["wall_limit_exceeded"] is False
            and install["wall_seconds"] <= 240, "shared installation deadline")
    packages = {}
    for row in parse(files["install_report.json"])["install"]:
        name = row["metadata"]["name"].lower().replace("-", "_")
        require(name not in packages, "duplicate wheel")
        packages[name] = {"version": row["metadata"]["version"],
                          "sha256": row["download_info"]["archive_info"]["hashes"]["sha256"]}
    require(packages == manifest["expected_wheels"], "wheel download identities")
    child = phases["gate"]["commands"][0]
    observed = child["child_limits_observed"]
    require(observed["pid"] == child["pid"] and observed["affinity"] == [child["requested_cpu"]]
            and observed["address_space"] == [4*1024**3]*2 and observed["cpu_seconds"] == [90,100]
            and observed["core"] == [0,0] and observed["nice"] == 15
            and observed["python_optimization"] == 0 and observed["bounded_gate"] is True, "child limits")
    require(child["requested_limits"] == manifest["gate_limits"], "frozen requested limits")
    require(parse(files["euler_gate.child_limits.json"]) == observed, "child limit file identity")
    require(child["wall_seconds"] <= 120 and child["thread_environment"] == manifest["thread_environment"]
            and child["cuda_visible_devices"] == "", "runtime budget/thread environment")
    formatting = parse(files["format_receipt.json"])
    require(formatting["status"] == "passed"
            and all(c["returncode"] == 0 for c in formatting["commands"]), "format status")
    require([c["argv"] for c in formatting["commands"]] ==
            [["just", "--version"], ["just", "fmt", "--base", manifest["format_base"]],
             ["git", "diff", "--exit-code"]], "actual format command argv")
    result = parse(files["result.json"])
    require(identity(files["result.json"]) == phases["gate"]["result"], "actual result byte anchor")
    counts = validate_result(result, manifest)
    require(counts == phases["gate"]["validated_actual_counts"], "recomputed saved result counts")
    maximum = max(c["analytic_error"] for r in result["groups"]["paid_field"] for c in r["cases"])
    return {"actual_uploaded_zip_verified": True, "file_count": len(files), "source_count": 18,
            "actual_counts": counts, "maximum_reported_affine_absolute_error": maximum,
            "result_assertions_rechecked_from_saved_json": True,
            "result_predicates_reused_from_frozen_supervisor": "5bf14cd9ad825f1d6eae4b46482d6cd8563b6047",
            "independent_numerical_probe_implementation": False,
            "executed_archived_source": False, "torch_imported": False,
            "reran_engineering_gate": False, "natural_quality_verified": False,
            "members": {name: identity(body) for name, body in files.items()},
            "phase_receipts": phases, "resource_receipt": child,
            "format_receipt": formatting, "format_stdout": files["format.stdout"].decode(),
            "format_stderr": files["format.stderr"].decode()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.muni-euler-original-artifact-byte-review.v1", "status": "running",
              "run_id": RUN, "artifact_id": ARTIFACT, "attempt": 1, "head": HEAD,
              "actual_uploaded_zip_verified": False}
    try:
        with Path(args.zip).open("rb") as stream:
            raw = stream.read(ZIP_BYTES + 1)
        report["zip"] = identity(raw)
        files = verify_archive(raw)
        report.update(review(files))
        report["status"] = "passed"
    except BaseException:
        report.update(status="failed", actual_uploaded_zip_verified=False, traceback=traceback.format_exc())
    (output / "independent_review.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in
                     ("status", "run_id", "artifact_id", "actual_uploaded_zip_verified")}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
