"""Read retained oracle-r2 bytes and saved predicates; never import scientific code."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sys
import time
import traceback
import zipfile

COMMIT = "1cb218e38134c3e32728a027b29847b91acc117c"
SCIENCE_SHA = "6bb9f0e627358048045537a0b70e9c9c707124fdd0f9e68bc4e16ec356d13714"
EXECUTOR_SHA = "7eb1d706cde7bc55c8ef7fffdc5090e4327d08e93814c28d677fa05aef72c0cb"
CHILD_MANIFEST_SHA = "4b5f08e064d10b8cf58b61fbfe4f4d79e00970d59d37b658326cf9f67c649feb"
ARCHIVE_SHA = "b3284a4c748bd959eafa098e1f83fda3d1a816d069ec9f1aa549420a2a715389"
PUBLICATION_BLOB = "1002814fa40fc69620fbc6aaba9ac3ad2bd183f2"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
SCIENCE_JOB = "1a2b0151c31-d253-2b30c"
PREFIX = "experiments/multimodal_output_portfolio/head_action_space_enclosure_20261225/"
DEST = PREFIX + "results/qualification_r2/"
FORBIDDEN_IMPORTS = {
    "exact_arithmetic", "independent_reference", "terminal_problem", "terminal_oracle",
    "qualification_cases", "enclosure_analysis", "run_oracle", "numpy", "torch", "scipy",
}
STARTED = time.monotonic()


def rec(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def js(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        offset = 0
        while offset < len(data):
            n = stream.write(data[offset:])
            if not n:
                raise OSError("Short metadata write")
            offset += n
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise OSError("Metadata readback differs")


def unpack(raw):
    if raw.get("isError") is True:
        raise ValueError("Original tool returned an error")
    if raw.get("structuredContent") is not None:
        return raw["structuredContent"]
    return json.loads("\n".join(x["text"] for x in raw["content"] if x["type"] == "text"))


def fraction(value):
    if not isinstance(value, dict) or set(value) != {"numerator", "denominator"}:
        raise ValueError("Saved rational schema")
    a, b = value["numerator"], value["denominator"]
    if (not isinstance(a, str) or not isinstance(b, str) or
            not re.fullmatch(r"-?(0|[1-9][0-9]*)", a) or not re.fullmatch(r"[1-9][0-9]*", b)):
        raise ValueError("Saved rational encoding")
    result = Fraction(int(a), int(b))
    if str(result.numerator) != a or str(result.denominator) != b:
        raise ValueError("Saved rational must be canonical")
    return result


def interval(value):
    if set(value) != {"type", "lower", "upper"} or value["type"] != "Interval":
        raise ValueError("Saved interval schema")
    a, b = fraction(value["lower"]), fraction(value["upper"])
    if a > b:
        raise ValueError("Reversed saved interval")
    return a, b


def recurse_saved_types(value):
    if isinstance(value, dict):
        if set(value) == {"numerator", "denominator"}:
            fraction(value)
        elif value.get("type") == "Interval":
            interval(value)
        else:
            for x in value.values():
                recurse_saved_types(x)
    elif isinstance(value, list):
        for x in value:
            recurse_saved_types(x)


def contained(value, reference):
    lo, hi = interval(value)
    a, b = map(fraction, reference)
    return lo <= a <= b <= hi


def safe_name(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and ".." not in p.parts and "\\" not in name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--evidence-sha256", required=True)
    parser.add_argument("--reader-sha256", required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "first_qualification_r2_readback_v1"
    if out.exists():
        print(json.dumps({"success": False, "reason": "create-only readback directory already exists"}))
        return 2
    out.mkdir()
    log = (out / "READBACK_CHECKS.jsonl").open("xb", buffering=0)
    checks = []
    published = {}
    failure = None
    success = False
    summary = None

    def check(ok, name, details=None):
        row = {"index": len(checks), "check": name, "passed": bool(ok), "details": details}
        checks.append(row)
        raw = (json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode()
        offset = 0
        while offset < len(raw):
            n = log.write(raw[offset:])
            if not n:
                raise OSError("Short check journal write")
            offset += n
        os.fsync(log.fileno())
        if not ok:
            raise ValueError("Retained readback mismatch: " + name)

    def public(name, raw):
        if name in published:
            raise ValueError("Duplicate publication output")
        write(out / "public" / name, raw)
        published[name] = raw

    try:
        self_raw = Path(__file__).read_bytes()
        evidence_raw = args.evidence.read_bytes()
        write(out / "READ_RETAINED_RESULTS.py", self_raw)
        write(out / "INPUT_EVIDENCE.private.json", evidence_raw)
        check(rec(self_raw)["sha256"] == args.reader_sha256, "reader_source")
        check(rec(evidence_raw)["sha256"] == args.evidence_sha256, "evidence_identity")
        evidence = json.loads(evidence_raw)
        publication_raw = evidence["publication_text"].encode()
        publication = json.loads(publication_raw)
        check(git_blob(publication_raw) == PUBLICATION_BLOB, "actual_publication_git_blob")
        check(publication["source_commit"] == COMMIT and publication["source_manifest"] == SCIENCE_SHA
              and publication["executor_manifest"] == EXECUTOR_SHA and publication["publication_verified"] is True
              and publication["all_files_full_readback"] is True, "actual_publication_contract")

        status = unpack(evidence["process_status_raw"])
        logs = unpack(evidence["process_read_raw"])
        check(status["job_id"] == SCIENCE_JOB and logs["job_id"] == SCIENCE_JOB, "original_job_identity")
        check(status["state"] == "succeeded" and status["exit_code"] == 0
              and status["timed_out"] is False and status["cancelled"] is False
              and status["automatic_retry"] is False and status["output_complete"] is True
              and status["output_durable"] is True and status["terminal_publication_confirmed"] is True,
              "authoritative_original_terminal")
        original_logs = {}
        for stream, size in (("stdout", 423), ("stderr", 0)):
            row = logs[stream]
            raw = bytes.fromhex(row["bytes_hex"])
            check(row["offset"] == 0 and row["next_offset"] == size and row["size"] == size
                  and row["eof"] is True and len(raw) == size and raw.decode() == row["text"],
                  "full_original_" + stream)
            check(status["log_bytes"][stream] == {"seen": size, "stored": size}
                  and status["log_truncated"][stream] is False and status["log_synced"][stream] is True
                  and status["log_errors"][stream] is None, "original_log_durability_" + stream)
            write(out / "original_tool_logs" / (stream + ".bin"), raw)
            original_logs[stream] = raw

        archive_path = root / "first_qualification_r2.original.zip"
        archive_raw = archive_path.read_bytes()
        check(rec(archive_raw) == {"bytes": 135896, "sha256": ARCHIVE_SHA}, "full_original_zip_identity")
        write(out / "retained_original.zip", archive_raw)
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            names = archive.namelist()
            check(len(names) == 80 and len(set(names)) == 80 and all(safe_name(n) for n in names),
                  "exact_safe_unique_zip_members")
            check(archive.testzip() is None, "all_zip_members_crc")
            raw_members = {name: archive.read(name) for name in names}
        manifest_raw = raw_members["FILE_MANIFEST.json"]
        manifest = json.loads(manifest_raw)
        check(manifest.get("inventory_errors") == [] and len(manifest["files"]) == 79
              and set(names) == set(manifest["files"]) | {"FILE_MANIFEST.json"}, "outer_manifest_members")
        original_root = root / "first_qualification_r2"
        checked_members = {}
        for name, wanted in manifest["files"].items():
            raw = raw_members[name]
            path = original_root / name
            check(rec(raw) == wanted and not path.is_symlink() and path.read_bytes() == raw,
                  "original_member:" + name)
            checked_members[name] = wanted
        check((original_root / "FILE_MANIFEST.json").read_bytes() == manifest_raw, "outer_manifest_original_bytes")
        check(set(str(p.relative_to(original_root)) for p in original_root.rglob("*") if p.is_file()) == set(names),
              "original_directory_exact_members")

        source_bindings = []
        publication_files = {x["path"]: x["git_blob"] for x in publication["files"]}
        for directory, filename, expected, repo_prefix, expected_count in (
            ("source_snapshot", "SOURCE_MANIFEST.json", SCIENCE_SHA, PREFIX, 18),
            ("executor_snapshot", "EXECUTOR_MANIFEST.json", EXECUTOR_SHA, PREFIX + "execution/", 4),
        ):
            mraw = raw_members[directory + "/" + filename]
            m = json.loads(mraw)
            check(rec(mraw)["sha256"] == expected and len(m["files"]) == expected_count,
                  directory + "_manifest")
            wanted_names = {directory + "/" + x for x in m["files"]} | {directory + "/" + filename}
            check({x for x in names if x.startswith(directory + "/")} == wanted_names, directory + "_exact_members")
            for name in [*m["files"], filename]:
                raw = raw_members[directory + "/" + name]
                if name != filename:
                    check(rec(raw) == m["files"][name], directory + "_member:" + name)
                git_name = repo_prefix + name
                check(git_blob(raw) == publication_files[git_name], directory + "_published_blob:" + name)
                source_bindings.append({"path": git_name, "git_blob": publication_files[git_name], **rec(raw)})
        protocol = json.loads(raw_members["source_snapshot/PROTOCOL.json"])
        outer = json.loads(raw_members["OUTER_ADMISSION.json"])
        execution = json.loads(raw_members["EXECUTION.json"])
        receipt_raw = (root / "first_qualification_r2.RECEIPT.json").read_bytes()
        receipt = json.loads(receipt_raw)
        check(rec(receipt_raw)["sha256"] == "c3659f2b1710379b531bc67fe2dc55395ee0dc27c5547c009fd7eec4b0f5c77f",
              "original_outer_receipt_identity")
        write(out / "OUTER_RECEIPT.original.private.json", receipt_raw)
        check(receipt["execution"] == execution and receipt["failure"] is None
              and receipt["finalization_errors"] == [] and receipt["candidate_success_before_receipt"] is True,
              "outer_receipt_execution")
        check(execution["child_returncode"] == 0 and execution["timed_out"] is False
              and execution["science_passed"] is True and execution["errors"] == []
              and execution["original_failure_not_retried"] is True, "actual_child_exit")
        for record_name, value in (("outer", outer), ("execution", execution)):
            check(value["source_manifest"] == SCIENCE_SHA and value["executor_manifest"] == EXECUTOR_SHA
                  and value["published_commit"] == COMMIT and value["role"] == "qualify",
                  record_name + "_source_binding")
        check(outer["automatic_retry"] is False and outer["source_checked_before_child_import"] is True
              and outer["new_model_calls"] == 0 and outer["requested_child_wait_seconds"] == 120,
              "outer_admission")
        check("--original-archive" not in outer["command"] and "--qualification-root" not in outer["command"],
              "qualification_no_retained_inputs")
        original_outer_stdout = json.loads(original_logs["stdout"])
        check(original_outer_stdout["success"] is True and original_outer_stdout["errors"] == []
              and original_outer_stdout["archive"] == receipt["archive"], "complete_original_tool_stdout")
        check(receipt["archive"]["archive_record"] == rec(archive_raw)
              and receipt["archive"]["payload_files"] == 79 and receipt["archive"]["manifest_members"] == 80
              and receipt["archive"]["preservation_passed"] is True and receipt["archive"]["within_fixed_cap"] is True
              and receipt["archive"]["errors"] == [], "original_archive_receipt")

        science_manifest_raw = raw_members["science/FILE_MANIFEST.json"]
        science_manifest = json.loads(science_manifest_raw)
        check(rec(science_manifest_raw) == {"bytes": 7319, "sha256": CHILD_MANIFEST_SHA}
              and execution["child_manifest"] == rec(science_manifest_raw), "science_manifest_exact_identity")
        check(science_manifest["finalization_errors"] == [] and len(science_manifest["files"]) == 50,
              "science_manifest_50_payload")
        check({x for x in names if x.startswith("science/")} ==
              {"science/" + x for x in science_manifest["files"]} | {"science/FILE_MANIFEST.json"},
              "science_exact_members")
        for name, wanted in science_manifest["files"].items():
            check(rec(raw_members["science/" + name]) == wanted, "science_payload:" + name)
        admission = json.loads(raw_members["science/ADMISSION.json"])
        child_process = json.loads(raw_members["science/PROCESS.json"])
        limits = {"cpu": [100, 105], "address_space": [805306368, 805306368],
                  "file_size": [33554432, 33554432], "open_files": [64, 64], "core": [0, 0]}
        check(admission["role"] == "qualify" and admission["source_manifest"] == SCIENCE_SHA
              and admission["published_commit"] == COMMIT and admission["requested_limits"] == limits
              and admission["actual_limits"] == limits and admission["python"] == "3.14.4"
              and admission["implementation"] == "CPython" and admission["python_sha256"] == PYTHON_SHA
              and admission["affinity"] == [0] and set(admission["thread_variables"]) ==
              {"OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"}
              and set(admission["thread_variables"].values()) == {"1"}
              and admission["new_model_calls"] == 0 and admission["new_reverse_calls"] == 0, "actual_science_admission")
        check(child_process["status"] == "PASSED" and child_process["role"] == "qualify"
              and child_process["error"] is None and child_process["finalization_errors"] == [], "child_process_complete")
        check(not any("FAILURE" in x for x in names), "no_failure_artifact_in_successful_original")

        result = json.loads(raw_members["science/data/RESULT.json"])
        pre_final = json.loads(raw_members["science/data/QUALIFICATION_BEFORE_FINAL_CHECK.json"])
        check({k: v for k, v in result.items() if k not in
               {"role", "source_manifest", "published_commit", "elapsed_seconds"}} == pre_final,
              "before_final_record_preserved")
        check(result["passed"] is True and result["fixed_cases"] == 45 and result["arithmetic_cases"] == 23
              and result["known_optimizer_cases"] == 4 and result["joint_semantic_cases"] == 2
              and result["role"] == "qualify" and result["source_manifest"] == SCIENCE_SHA
              and result["published_commit"] == COMMIT, "result_cardinality_and_identity")
        check(all(result[k] == 0 for k in ("new_model_calls", "new_original_data_reads",
                                           "new_neural_optimizer_updates")), "zero_reported_new_model_data_updates")
        exp_names = ["exp_" + str(i) for i in range(13)]
        log_names = ["log_" + str(i) for i in range(10)]
        known_names = ["single", "mirror", "max_covariance", "visible_constant"]
        semantic_names = ["tilted_token", "correlation"]
        success_names = exp_names + log_names + known_names + semantic_names
        refusal_names = ["identity", "negative_beta", "unnormalized", "too_many", "label", "dimension",
                         "pixel", "visible", "unsupported_token", "pixel_action", "exp_domain", "log_zero",
                         "integer_bits", "reversed_interval", "work_limit", "deadline"]
        all_names = success_names + ["reject_" + x for x in refusal_names]
        check(len(result["rows"]) == 29 and len(result["refusals"]) == 16, "29_success_and_16_refusal_rows")
        check({x for x in names if x.startswith("science/data/case_")} ==
              {"science/data/case_" + x + ".json" for x in all_names}, "45_exact_case_file_names")
        records = {name: json.loads(raw_members["science/data/case_" + name + ".json"]) for name in all_names}
        for i, name in enumerate(success_names):
            check(records[name] == result["rows"][i], "result_case_equal:" + name)
        for i, name in enumerate(refusal_names):
            check(records["reject_" + name] == result["refusals"][i], "result_refusal_equal:" + name)

        case_rows = []
        for name in all_names:
            row = records[name]
            recurse_saved_types(row)
            if name in exp_names + log_names:
                ok = contained(row["returned"], row["independent_exact_reference"])
                kind = "stored_interval_contains_stored_independent_reference"
            elif name in known_names:
                ok = (contained(row["result"]["optimal_terminal_moment"], row["reference"]) and
                      fraction(row["result"]["utility_gap_upper"]) < Fraction(1, 10**18) and
                      row["result"]["iterations"] == 32 and row["result"]["new_model_calls"] == 0 and
                      len(row["known_exact_optimizer"]) == 32 and len(row["result"]["u"]) == 32)
                kind = "stored_optimizer_bound_and_saved_gap"
            elif name == "tilted_token":
                values = list(map(interval, row["moments"]))
                ok = (len(values) == 3 and values[1][1] < min(values[0][0], values[2][0])
                      and row["largest_prior_label"] == 0 and row["strict_best_fixed_pixel_token"] == 1)
                kind = "stored_tilted_token_strict_inequality"
            elif name == "correlation":
                ok = interval(row["joint_moment"])[0] > fraction(row["incorrect_independent_marginal_moment"][1])
                kind = "stored_correlation_strict_inequality"
            else:
                expected = "ResourceLimit" if name in {"reject_integer_bits", "reject_work_limit", "reject_deadline"} else "Invalid"
                ok = row["exception"]["type"] == expected and isinstance(row["exception"]["message"], str)
                kind = "stored_exception_type"
            check(ok, "saved_predicate:" + name)
            case_rows.append({"name": name, "kind": kind, "passed": True,
                              "original": rec(raw_members["science/data/case_" + name + ".json"])})
            public("cases/case_" + name + ".original.json", raw_members["science/data/case_" + name + ".json"])

        journal_raw = raw_members["science/data/journal.jsonl"]
        check(journal_raw.endswith(b"\n"), "complete_journal_final_newline")
        journal = [json.loads(line) for line in journal_raw.splitlines()]
        check([x["sequence"] for x in journal] == list(range(len(journal))), "journal_contiguous_sequence")
        for entry in journal:
            recurse_saved_types(entry)
        check(True, "all_saved_journal_rational_schemas")
        event_counts = Counter(x["event"] for x in journal)
        actual_cases = [x["fields"] for x in journal if x["event"] == "case_before_assert"]
        check([x["name"] for x in actual_cases] == all_names and
              all(x["record"] == records[x["name"]] for x in actual_cases), "45_journal_before_assert_originals")
        check(event_counts["iteration_before"] == 128 and event_counts["iteration_return"] == 128
              and event_counts["residual_before"] == 4 and event_counts["token_result"] == 4,
              "retained_iteration_cardinality")
        for name in known_names:
            starts = [x for x in journal if x["event"] == "iteration_before" and x["fields"]["problem"] == name]
            returns = [x for x in journal if x["event"] == "iteration_return" and x["fields"]["problem"] == name]
            residuals = [x for x in journal if x["event"] == "residual_before" and x["fields"]["problem"] == name]
            finals = [x for x in journal if x["event"] == "token_result" and x["fields"]["problem"] == name]
            check([x["fields"]["iteration"] for x in starts] == list(range(32)) and
                  [x["fields"]["iteration"] for x in returns] == list(range(32)) and
                  all(a["sequence"] < b["sequence"] and a["fields"]["u"] == b["fields"]["u"]
                      for a, b in zip(starts, returns)) and
                  all(returns[i]["sequence"] < starts[i+1]["sequence"] for i in range(31)) and
                  len(residuals) == 1 and len(finals) == 1 and returns[-1]["sequence"] < residuals[0]["sequence"]
                  < finals[0]["sequence"] and finals[0]["fields"] == records[name]["result"],
                  "original_iteration_order_and_return:" + name)
        check(result["primary_work_counts"]["problem_calls"] == 4 and
              result["primary_work_counts"]["contraction_updates"] == 128 and
              result["primary_work_counts"]["exp_requests"] == event_counts["exp_return"] + 1 and
              result["primary_work_counts"]["log_requests"] == event_counts["log_return"] + 1,
              "saved_primary_attempts_vs_successful_return_prefix")
        check(set(result["primary_work_counts"]) == set(protocol["work_limits"]) and
              all(type(v) is int and 0 <= v <= protocol["work_limits"][k]
                  for k, v in result["primary_work_counts"].items()), "reported_primary_named_caps")
        child_stdout = json.loads(raw_members["stdout.bin"])
        check(raw_members["stderr.bin"] == b"" and child_stdout ==
              {"role": "qualify", "passed": True, "counts": result["primary_work_counts"]},
              "original_child_stdout_stderr")
        check(FORBIDDEN_IMPORTS.isdisjoint(sys.modules), "no_scientific_module_imported_by_reader")

        raw_member_report = {"schema": "hepta.oracle-r2.archive-readback.v1", "passed": True,
                             "original_zip": rec(archive_raw), "original_zip_git_blob": git_blob(archive_raw),
                             "payload_files": 79, "zip_members": 80, "all_crc_passed": True,
                             "all_payload_sha256_passed": True, "all_original_directory_bytes_equal": True,
                             "outer_manifest": rec(manifest_raw), "science_manifest": rec(science_manifest_raw),
                             "files": {n: rec(raw_members[n]) for n in sorted(names)}}
        actual_resources = {k: v for k, v in admission.items() if k != "executable"}
        actual_resources.update(executable_path_record_omitted_from_public_copy=True,
                                original_admission=rec(raw_members["science/ADMISSION.json"]),
                                h_requested_limits_source="Published authorization; h launch request not independently recovered by this reader",
                                observed_h_terminal={"state": status["state"], "exit_code": status["exit_code"],
                                    "timed_out": status["timed_out"], "cancelled": status["cancelled"],
                                    "output_complete": status["output_complete"], "output_durable": status["output_durable"],
                                    "stdout_bytes": 423, "stderr_bytes": 0})
        summary = {"schema": "hepta.oracle-r2.readonly-result.v1", "passed": True,
                   "science_commit": COMMIT, "science_source_manifest": SCIENCE_SHA,
                   "executor_manifest": EXECUTOR_SHA, "actual_publication_git_blob": PUBLICATION_BLOB,
                   "science_file_manifest": rec(science_manifest_raw), "original_zip": rec(archive_raw),
                   "matrix": {"fixed_cases": 45, "arithmetic": 23, "known_optimizer": 4,
                              "joint_semantics": 2, "expected_refusals": 16, "qualified_returned_iterations": 128},
                   "actual_counts_from_original_result": result["primary_work_counts"],
                   "actual_reference_counters_from_original_result": result["reference_work_counts"],
                   "journal": {"record": rec(journal_raw), "lines": len(journal), "events": dict(event_counts)},
                   "timing_seconds": {"original_result_elapsed": result["elapsed_seconds"],
                                      "original_child_process_wall": child_process["wall_seconds"],
                                      "original_popen_wait": execution["popen_wait_elapsed_seconds"],
                                      "original_outer_before_archive": execution["outer_elapsed_seconds"]},
                   "scope": {"scientific_modules_imported_by_reader": False,
                             "solver_exp_log_model_reexecution": 0,
                             "retained_training_archive_opened": False,
                             "saved_rational_comparison_only": True,
                             "independent_transcendental_recalculation": False,
                             "new_science_admission_or_diagnose_authorized_by_reader": False,
                             "diagnose_requires_separate_root_review": True},
                   "checks_before_derived_archive": len(checks)}
        public("RESULT_SUMMARY.json", js(summary))
        public("ARCHIVE_READBACK.json", js(raw_member_report))
        public("SOURCE_SNAPSHOT_READBACK.json", js({"passed": True, "commit": COMMIT,
                "science_manifest": SCIENCE_SHA, "executor_manifest": EXECUTOR_SHA,
                "actual_publication": rec(publication_raw), "files": source_bindings}))
        public("ACTUAL_RESOURCE_READBACK.json", js(actual_resources))
        public("CASE_READBACK.json", js({"passed": True, "cases": case_rows,
                                        "scope": "Compare saved exact fractions and recorded exceptions; no oracle recomputation"}))
        public("SCIENCE_FILE_MANIFEST.original.json", science_manifest_raw)
        public("SCIENCE_PROCESS.original.json", raw_members["science/PROCESS.json"])
        public("SCIENCE_STDOUT.original.txt", raw_members["stdout.bin"])
        public("READ_RETAINED_RESULTS.py", self_raw)
        public("READBACK_SCOPE_ZH.md", (
            "# Oracle r2 首次资格原件只读核验\n\n"
            "本读回只读取已经完成的 45 例结果、完整日志、源码快照与 ZIP。"
            "它核验全部成员 CRC/SHA、原文件逐字节相等，并对保存的 Fraction 区间与拒绝记录再次做比较。"
            "没有导入原数值模块，没有重算 exp/log、求解器、模型、优化或新资格。\n\n"
            "完整科学原文保存在 SCIENTIFIC_ORIGINALS.zip；原完整外层 ZIP 原样保留。"
            "公开资源回执仅省略原 executable 路径及私有作业标识，原字仍在完整原件内。"
            "h 的 CPU/内存启动限额本 reader 未独立取得原 start 请求；子进程实际 rlimit、线程与 affinity 已核。"
            "本结果不自动授权 diagnose，仍需 root 检查首次记录。\n").encode())

        scientific_members = {name: raw_members[name] for name in names
                              if name.startswith(("science/", "source_snapshot/", "executor_snapshot/"))}
        scientific_members["ROOT_ACTUAL_PUBLICATION.original.json"] = publication_raw
        scientific_members["READ_RETAINED_RESULTS.py"] = self_raw
        scientific_archive_path = out / "SCIENTIFIC_ORIGINALS.zip"
        science_archive_manifest = {"files": {name: rec(raw) for name, raw in sorted(scientific_members.items())}}
        with zipfile.ZipFile(scientific_archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, raw in sorted(scientific_members.items()):
                z.writestr(name, raw)
            z.writestr("ARCHIVE_MANIFEST.json", js(science_archive_manifest))
        with scientific_archive_path.open("rb") as stream:
            os.fsync(stream.fileno())
        new_zip_raw = scientific_archive_path.read_bytes()
        with zipfile.ZipFile(io.BytesIO(new_zip_raw)) as z:
            check(z.testzip() is None and set(z.namelist()) == set(scientific_members) | {"ARCHIVE_MANIFEST.json"},
                  "derived_scientific_archive_crc_members")
            check(all(z.read(name) == raw for name, raw in scientific_members.items()),
                  "derived_scientific_archive_original_bytes")
        public("GIT_ARCHIVE.json", js({"filename": "SCIENTIFIC_ORIGINALS.zip", **rec(new_zip_raw),
                    "git_blob": git_blob(new_zip_raw), "payload_files": len(scientific_members),
                    "members_including_manifest": len(scientific_members)+1,
                    "original_science_bytes_unchanged": True,
                    "omitted": ["operator transport originals and outer host identifiers"],
                    "source_snapshots_are_already_published_source_originals": True}))

        groups = []
        current = []
        for name, raw in sorted(published.items()):
            entry = {"path": DEST + name, "content": raw.decode("utf-8")}
            trial = current + [entry]
            encoded = js({"schema": "hepta.publication-group.v1", "files": trial})
            if len(encoded) > 55000 and current:
                groups.append(current)
                current = [entry]
            else:
                current = trial
            if len(js({"schema": "hepta.publication-group.v1", "files": current})) > 55000:
                raise ValueError("Single public text exceeds the predeclared grouping limit")
        if current:
            groups.append(current)
        group_records = []
        for i, files in enumerate(groups, 1):
            name = "PUBLICATION_GROUP_" + str(i).zfill(2) + ".json"
            raw = js({"schema": "hepta.publication-group.v1", "files": files})
            write(out / name, raw)
            group_records.append({"filename": name, **rec(raw), "files": len(files)})
        handoff = {"schema": "hepta.oracle-r2.readback-handoff.v1", "passed": True,
                   "source_commit": COMMIT, "science_manifest_exact_sha256": CHILD_MANIFEST_SHA,
                   "original_zip": rec(archive_raw), "scientific_git_archive": json.loads(published["GIT_ARCHIVE.json"]),
                   "publication_prefix": DEST, "publication_groups": group_records,
                   "publication_files": {n: rec(raw) for n, raw in sorted(published.items())},
                   "reader": rec(self_raw), "input_evidence": rec(evidence_raw),
                   "readback_wall_seconds": time.monotonic() - STARTED,
                   "science_reexecution_count": 0, "solver_exp_log_reexecution_count": 0,
                   "diagnose_started": False, "checks": len(checks)}
        write(out / "HANDOFF.json", js(handoff))
        success = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
                   "science_reexecution_count": 0, "checks_finished": len(checks)}
        write(out / "READBACK_FAILURE.json", js(failure))
        print(failure["traceback"], file=sys.stderr)
    finally:
        log.flush()
        os.fsync(log.fileno())
        log.close()
        final = {"passed": success, "failure": failure, "wall_seconds": time.monotonic() - STARTED,
                 "science_reexecution_count": 0, "check_count": len(checks),
                 "newly_imported_scientific_modules": sorted(FORBIDDEN_IMPORTS.intersection(sys.modules))}
        write(out / "READBACK_PROCESS.json", js(final))
        files = {str(p.relative_to(out)): rec(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
        write(out / "READBACK_FILE_MANIFEST.json", js({"files": files}))
    print(json.dumps({"success": success, "checks": len(checks),
                      "science_manifest": CHILD_MANIFEST_SHA, "science_reexecution_count": 0}))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
