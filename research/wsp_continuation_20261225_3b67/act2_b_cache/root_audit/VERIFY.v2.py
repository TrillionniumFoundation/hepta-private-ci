"""Independent read-only audit of retained B-cache q1/q2 records."""
import collections
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import sqlite3
import stat
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction

PROFILES = ("original_actual", "stage_actual", "inverse_actual")
KEYS = ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native")
MAX_INPUT = 8 << 20

def need(ok, code):
    if not ok:
        raise ValueError(code)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_pinned(path, identity, maximum=MAX_INPUT):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size <= maximum, "REGULAR_BOUNDED_INPUT")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        b = os.fstat(fd)
        need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
             (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns), "INPUT_CHANGED_WHILE_READ")
    finally:
        os.close(fd)
    need(pin(raw) == identity, "INPUT_PIN:" + Path(path).name)
    return raw

def put(path, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 4 << 20, "OUTPUT_LIMIT")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)

def projection(value):
    return {key: value[key] for key in ("status", "values", "buffers")}

def observe(raw_input, output, status):
    return {"status": "returned", "values": [status], "buffers": [
        {"argument": 0, "kind": "readbuf", "byte_length": len(raw_input),
         "sha256": pin(raw_input)["sha256"]},
        {"argument": 1, "kind": "mutbuf", "byte_length": len(output),
         "sha256": pin(output)["sha256"]}]}

def unpack_adapter(raw):
    need(len(raw) == 9988, "ADAPTER_EXTENT")
    n = struct.unpack_from("<Q", raw)[0]
    need(n == 464, "ADAPTER_HEADER_EXTENT")
    head = json.loads(raw[8:8+n])
    intervals = sorted((x["data_offsets"][0], x["data_offsets"][1], key, x)
                       for key, x in head.items() if key != "__metadata__")
    need(len(intervals) == 6 and intervals[0][0] == 0 and intervals[-1][1] == 9516,
         "ADAPTER_TENSOR_LAYOUT")
    for i, (a, b, key, desc) in enumerate(intervals):
        need(desc["dtype"] == "F32" and b-a == 4 * math.prod(desc["shape"])
             and (i == 0 or intervals[i-1][1] == a), "ADAPTER_DENSE_F32_LAYOUT")
    return raw[:8+n], raw[8+n:], intervals

def validate_zip(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) == len({x.filename for x in infos}), "ZIP_DUPLICATE_MEMBER")
    need(sum(x.file_size for x in infos) <= 64 << 20, "ZIP_LOGICAL_LIMIT")
    need(all(x.file_size <= MAX_INPUT and not x.filename.startswith("/")
             and ".." not in Path(x.filename).parts for x in infos), "ZIP_MEMBER_BOUND")
    need(z.testzip() is None, "ZIP_CRC")
    return z

def expire(*args):
    raise TimeoutError("FROZEN_RECORD_AUDIT_LIMIT")

def main():
    need(len(sys.argv) == 4, "ARGUMENTS")
    protocol_path, protocol_sha, output_path = sys.argv[1:]
    start_wall, start_cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.alarm(35)
    output = Path(output_path)
    output.mkdir(mode=0o700, exist_ok=False)
    result = {"schema": "hepta.root-independent-b-cache-record-audit.v1",
              "passed": False, "phase": "pins", "new_model_calls": 0,
              "new_RN_reference_calls": 0, "new_Core_calls": 0,
              "new_native_calls": 0, "new_v2_calls": 0, "new_training_steps": 0,
              "new_holdout": False, "production_adoption": False,
              "scope": "retained bytes and recorded observations; no arithmetic re-execution"}
    status = 1
    tracked = {}
    try:
        pp = Path(protocol_path)
        with pp.open("rb") as stream:
            pr = stream.read(65537)
        need(len(pr) <= 65536 and hashlib.sha256(pr).hexdigest() == protocol_sha, "PROTOCOL_PIN")
        p = json.loads(pr)
        need(p["schema"] == "hepta.root-independent-b-cache-record-protocol.v1", "PROTOCOL_SCHEMA")
        self_raw = read_pinned(__file__, p["source"])
        tracked["source"] = (str(Path(__file__)), pin(self_raw))
        tracked["protocol"] = (str(pp), pin(pr))
        ixraw = read_pinned(p["index"]["path"], p["index"]["identity"], 65536)
        tracked["index"] = (p["index"]["path"], pin(ixraw))
        ix = json.loads(ixraw)
        need(len(ix["entries"]) == 79 and ix["new_scientific_calls"] == 0, "INDEX_SCOPE")
        archive_raw = read_pinned(ix["archive"]["path"], {k: ix["archive"][k] for k in ("bytes", "sha256")})
        tracked["archive"] = (ix["archive"]["path"], pin(archive_raw))
        outer = validate_zip(archive_raw)
        nested, records = {}, {}
        for key, entry in sorted(ix["entries"].items()):
            identity = {k: entry[k] for k in ("bytes", "sha256")}
            raw = read_pinned(entry["path"], identity)
            tracked[key] = (entry["path"], identity)
            chain = entry["archive_member_chain"]
            need(len(chain) in (1, 2), "ARCHIVE_CHAIN")
            if len(chain) == 1:
                archived = outer.read(chain[0])
            else:
                if chain[0] not in nested:
                    nested[chain[0]] = validate_zip(outer.read(chain[0]))
                archived = nested[chain[0]].read(chain[1])
            need(archived == raw, "ARCHIVE_CURRENT_BYTES:" + key)
            records[key] = raw
        result["input_files_bound"] = len(ix["entries"])
        result["archive_current_byte_matches"] = len(records)
        result["zip_members_CRC_checked"] = len(outer.infolist()) + sum(len(z.infolist()) for z in nested.values())
        def J(key):
            return json.loads(records[key])
        old, new = J("q1/native_q1/RESULT.json"), J("q2/RESULT.json")
        need(old["passed"] is False and old["phase"] == "artifact_context_admission"
             and old["Core_top_level_observed"] == old["native_top_level_observed"] == 0,
             "PRESERVED_FIRST_SCHEMA_FAILURE")
        need(all(v == 0 for v in old["compile_counts"].values()), "Q1_NO_COMPILE")
        need(new["passed"] is True and new["phase"] == "complete" and not new["failures"], "Q2_RESULT")
        for key in ("model_forwards", "backward", "optimizer", "v2_recomputed", "owned_slot_invocations",
                    "new_capture_head_calls", "additional_arithmetic_entrypoint_probes", "zero_workload_evaluations"):
            need(new[key] == 0, "Q2_ZERO_COUNTER:" + key)
        need(new["inputs_before"] == new["inputs_after"] and len(new["inputs_before"]) == 30
             and new["sources_before"] == new["sources_after"] and len(new["sources_before"]) == 9,
             "Q2_BEFORE_AFTER")
        need(all(value == 1 for value in new["compile_counts"].values()), "Q2_ONE_BUILD")
        need(records["q1/native_q1/ORACLE.private.json"] == records["q2/ORACLE.private.json"],
             "ORACLE_INHERITED_EXACT_BYTES")
        oracle = J("q2/ORACLE.private.json")
        cases = oracle["cases"]
        need(len(cases) == 222 and len({x["id"] for x in cases}) == 222, "ORACLE_CASE_AXIS")
        counter = collections.Counter(x["operation"] for c in cases for x in c["oracle"]["scalar_trace"])
        need(counter == {"mul": 436, "add": 435} and oracle["counts"] == old["oracle_counts"]
             == new["inherited_oracle_counts"], "ORIGINAL_871_TRACE_COUNTS")
        need(all(v == 0 for v in new["oracle_counts"].values()), "Q2_NO_NEW_ORACLE")
        q1w, q2w = J("q1/native_q1/WORKLOAD.json"), J("q2/WORKLOAD.json")
        fixed, removed = copy.deepcopy(q1w), 0
        for case in fixed["cases"]:
            for k, arg in enumerate(case["arguments"]):
                need(arg.pop("kind") == ("readbuf" if k == 0 else "mutbuf"), "OLD_INPUT_KIND")
                removed += 1
        need(removed == 444 and fixed == q2w, "WIRE_REPAIR_ONLY_444_KIND_FIELDS")
        need(q2w["repetitions"] == 1 and q2w["warmup_iterations"] == 0, "NO_HIDDEN_REPETITIONS")

        result["phase"] = "cache_adapter_oracle_binding"
        source_header, source_payload, tensors = unpack_adapter(records["input/source_adapter"])
        stage_header, stage_payload, _ = unpack_adapter(records["input/stage_adapter"])
        inverse_header, inverse_payload, _ = unpack_adapter(records["input/restored_adapter"])
        need(source_header == stage_header == inverse_header, "IDENTICAL_COMPLETE_HEADERS")
        need(records["input/source_adapter"] == records["input/restored_adapter"], "FULL_ADAPTER_ROUND_TRIP")
        changed = [i for i in range(len(source_payload)//4)
                   if source_payload[4*i:4*i+4] != stage_payload[4*i:4*i+4]]
        need(changed == [64, 65] == new["changed_payload_word_indices"], "ONLY_TWO_B_WORDS")
        need(stage_payload[256:264] == bytes(8) and source_payload[256:264] == records["input/B"],
             "B_ZERO_CONTROL_BYTES")
        need(source_payload[:256] == records["input/A"], "A_BYTES_BOUND")
        need(source_payload == records["input/inverse_actual_native_payload"]
             and stage_payload == records["input/stage_actual_native_payload"], "RETAINED_NATIVE_PAYLOADS")
        caproot = "q1/capture_q1/"
        base, t, products, logits = (records[caproot+x] for x in
             ("BASE.private.f32le", "T.private.f32le", "B_PRODUCT.private.f32le", "LOGITS.private.f32le"))
        need(base == records["input/base_logits"] == records["input/stage_actual_logits"]
             and logits == records["input/baseline_logits"] == records["input/restored_actual_logits"],
             "FULL_CACHE_LOGIT_BINDINGS")
        trace = J(caproot+"CAPTURE_TRACE.private.json")["rows"]
        need(len(trace) == 72 and len(base) == len(products) == len(logits) == 576 and len(t) == 288,
             "CACHE_AXIS_AND_EXTENTS")
        for i, row in enumerate(trace):
            need(row["index"] == i and row["order"] == ["base", "A", "B", "head"], "CAPTURE_ORDER")
            pieces = {"feature": records["input/features"][1024*i:1024*(i+1)],
                      "base": base[8*i:8*(i+1)], "A_output": t[4*i:4*(i+1)],
                      "B_input": t[4*i:4*(i+1)], "B_output": products[8*i:8*(i+1)],
                      "logits": logits[8*i:8*(i+1)]}
            need(all(row[k] == pin(v) for k, v in pieces.items()), "CAPTURE_ROW_HASH_LINKS")
        expected_projections, trace_links = [], 0
        for ordinal, case in enumerate(cases):
            need(case["function"] == "act2_b2_rne" and len(case["arguments"]) == 2, "FIXED_ENTRYPOINT")
            inp, sentinel = (bytes.fromhex(x["bytes_hex"]) for x in case["arguments"])
            answer = bytes.fromhex(case["oracle"]["output_hex"])
            code = case["oracle"]["status"]
            expected = observe(inp, answer, code)
            need(case["oracle"]["expected_observation"] == expected, "ORACLE_OBSERVATION_HASHES")
            need(q2w["cases"][ordinal]["expected"] == expected
                 and q2w["cases"][ordinal]["function"] == case["function"]
                 and q2w["cases"][ordinal]["arguments"] == [{"bytes_hex": inp.hex()}, {"bytes_hex": sentinel.hex()}],
                 "WORKLOAD_ORACLE_BINDING")
            if ordinal < 216:
                profile, i = PROFILES[ordinal//72], ordinal % 72
                need(case["profile"] == profile and case["row"] == i and code == 0, "PROFILE_ROW_ORDER")
                B = bytes(8) if profile == "stage_actual" else records["input/B"]
                need(inp == base[8*i:8*(i+1)] + t[4*i:4*(i+1)] + B
                     and sentinel == b"\xa5"*8, "DERIVED_INPUT_BYTES")
                actual = base[8*i:8*(i+1)] if profile == "stage_actual" else logits[8*i:8*(i+1)]
                need(answer == actual == bytes.fromhex(case["actual_Torch_logits_hex"]), "ACTUAL_LOGIT_WORDS")
                steps = case["oracle"]["scalar_trace"]
                need(len(steps) == 4, "FOUR_SCALAR_TRACE_WORDS")
                bw = struct.unpack("<II", B)
                bas = struct.unpack("<II", base[8*i:8*(i+1)])
                tw = struct.unpack("<I", t[4*i:4*(i+1)])[0]
                final = struct.unpack("<II", actual)
                for ch in (0, 1):
                    mul, add = steps[2*ch:2*ch+2]
                    need(mul["operation"] == "mul" and add["operation"] == "add"
                         and mul["channel"] == add["channel"] == ch
                         and (mul["left"], mul["right"]) == (bw[ch], tw)
                         and 0 <= mul["packed_result"] < (1 << 32)
                         and (add["left"], add["right"]) == (bas[ch], mul["packed_result"])
                         and add["packed_result"] == final[ch], "TRACE_WORD_DATAFLOW")
                    if profile != "stage_actual":
                        need(mul["packed_result"] == struct.unpack_from("<I", products, 8*i+4*ch)[0],
                             "ACTUAL_TORCH_PRODUCT_LINK")
                    trace_links += 2
            else:
                need(case["profile"] == "synthetic_contract" and code == (3,3,3,3,1,2)[ordinal-216]
                     and code == case["required_status"] and answer == sentinel,
                     "FAILURE_PRESERVES_OUTPUT_SENTINEL")
            expected_projections.append(expected)
        result["real_profile_rows_linked"] = 216
        result["retained_trace_dataflow_links"] = trace_links
        result["contract_failure_cases"] = 6
        result["full_adapter_round_trip"] = True
        result["phase"] = "four_recorded_execution_projections"
        m, build, ev = J("q2/MEASUREMENTS.json"), J("q2/BUILD_RECEIPT.json"), J("q2/EVALUATION.json")
        need(m["planned_cases"] == 222 and m["planned_workload_complete"] is True
             and len(m["observations"]) == 222, "MEASUREMENT_AXIS")
        checks = 0
        for i, (record, expected) in enumerate(zip(m["observations"], expected_projections)):
            need(record["index"] == i and record["function"] == cases[i]["function"]
                 and record["arguments"] == q2w["cases"][i]["arguments"], "MEASUREMENT_INPUT_ORDER")
            for key in KEYS:
                got = record[key]
                need(projection(got) == expected, "FOUR_PROJECTION:" + key)
                if key.endswith("native"):
                    need(got["mismatch"] is False and int(got["elapsed_ns"]) >= 0, "NATIVE_MISMATCH_OR_TIME")
                else:
                    need(got["ledger"]["function"] == "act2_b2_rne"
                         and got["ledger"]["status"] == "returned"
                         and got["ledger"]["values"] == expected["values"]
                         and got["ledger"]["source_used"] is False, "STANDALONE_CORE_LEDGER")
                checks += 1
        image = pin(records["q2/B2_PROGRAM.so"])
        need(image == new["native_image"], "NATIVE_IMAGE_IDENTITY")
        for side in ("baseline", "candidate"):
            run = m["native_runs"][side]
            need(run["traps"] == [], "NO_TRAP_RUNS")
            normal = run["normal"]
            need(normal["started"] is True and normal["status"] == "returned"
                 and normal["returncode"] == 0 and normal["termination_confirmed"] is True,
                 "NATIVE_TERMINAL")
            report = normal["report"]
            need(report["artifact_sha256"] == image["sha256"]
                 and report["complete"] is True
                 and report["completed_cases"] == report["planned_cases"] == report["measured_calls"] == 222
                 and report["warmup"] == 0 and report["repetitions"] == 1, "NATIVE_RUN_COUNTS")
            need(report["observations"] == [x[side+"_native"] for x in m["observations"]], "NATIVE_RECORD_LINK")
            snaps = normal["buffer_snapshots"]
            need(len(snaps) == 222 and all(s["case"] == i and s["buffers"] == expected_projections[i]["buffers"]
                                          for i, s in enumerate(snaps)), "RETAINED_NATIVE_BUFFER_SNAPSHOTS")
            ref = m["reference_runs"][side]
            need(ref["started"] is True and ref["status"] == "returned" and ref["returncode"] == 0
                 and ref["termination_confirmed"] is True, "CORE_TERMINAL")
            rr = ref["report"]
            need(rr["complete"] is True and rr["native_code_executed"] is False
                 and rr["completed_cases"] == rr["planned_cases"] == 222
                 and rr["warmup"] == 0 and rr["repetitions"] == 1
                 and rr["observations"] == [x[side+"_vm"] for x in m["observations"]], "CORE_RUN_LINK")
        need(checks == 888 and new["Core_top_level_observed"] == new["native_top_level_observed"] == 444,
             "FOUR_EXECUTION_COUNTS")
        nb = build["native_build"]
        need(nb["artifact_sha256"] == image["sha256"] and nb["artifact_bytes"] == image["bytes"]
             and build["native_artifact"]["sha256"] == image["sha256"]
             and nb["claims"]["direct_machine_code"] is True
             and all(nb["claims"][k] is False for k in ("assembler_used","c_codegen_used","llvm_codegen_used",
                 "llvm_ir_used","rust_codegen_used","fallback_used","self_hosted","whole_language_soundness_proved")),
             "BUILD_SCOPE")
        need(ev["adopted"] is False and ev["planned_workload_complete"] is True
             and ev["report_complete"] is True and ev["termination_confirmed"] is True
             and ev["measurements"]["sha256"] == pin(records["q2/MEASUREMENTS.json"])["sha256"]
             and m["improvement_ratio"] == 0 and m["baseline_value"] == m["candidate_value"] == str(image["bytes"]),
             "NO_PERFORMANCE_OR_ADOPTION_CLAIM")
        result["four_projection_records_equal"] = checks
        result["Core_calls_in_original_record"] = result["native_calls_in_original_record"] = 444

        result["phase"] = "quality_record_bindings"
        labels = J("input/labels")["rows"]
        need(len(labels) == 72 and [x["index"] for x in labels] == list(range(72))
             and [x["role"] for x in labels] == ["PRICE"]*32+["ACT"]*40, "FIXED_LABEL_AXIS")
        need(collections.Counter(x["parent_correct"] for x in labels[32:]) == {True:20,False:20},
             "BALANCED_EXPOSED_LABELS")
        profile_records = {"original_actual": J("input/baseline_result"),
                           "stage_actual": J("input/stage_actual_evaluation"),
                           "inverse_actual": J("input/restored_actual_evaluation")}
        key = new["decision_evidence_key"]
        need(key["new_v2_evaluation"] is False and key["temperature"] == 2688.9150390625,
             "HISTORICAL_V2_MODE")
        for name, ident in key["dependencies"].items():
            need(ident == pin(records["input/"+name]), "V2_COMPLETE_DEPENDENCY_PIN")
        quality = {}
        for pr_name in PROFILES:
            rec = profile_records[pr_name]
            saved = rec["v2_observations"]
            expected_vector = base if pr_name == "stage_actual" else logits
            need(key["logit_profiles"][pr_name] == pin(expected_vector)
                 and rec["status"] == "passed" and len(saved) == 72, "V2_WHOLE_VECTOR")
            need(rec["numeric_profile"] == profile_records["original_actual"]["numeric_profile"]
                 and rec["libm_identity"] == profile_records["original_actual"]["libm_identity"],
                 "V2_ORIGINAL_NUMERIC_ENVIRONMENT")
            count_correct = count_covered = 0
            cost = Fraction()
            for i, row in enumerate(saved):
                z0, z1 = struct.unpack_from("<ff", expected_vector, 8*i)
                action = int(z1 > z0)
                need(math.isfinite(z0) and math.isfinite(z1) and row["index"] == i
                     and row["raw_action"] == action, "SAVED_V2_RAW_ACTION_LINK")
                report = row["inference_report"]
                need(report["training_only_temperature"] == key["temperature"]
                     and report["frozen_profile_id"] == report["action_support_diagnostic"]["frozen_profile_id"]
                     == key["profile_id"] and report["model_or_trade_permission"] is False,
                     "V2_TEMPERATURE_PROFILE_SUPPORT")
                probability = row["v2_ACT_probability"]
                need(probability is None or type(probability) is float and math.isfinite(probability)
                     and 0 <= probability <= 1, "SAVED_PROBABILITY_RANGE")
                need(report["action_correct_probs"] == (None if probability is None else [probability])
                     and report["recommendations"] == [row["recommendation"]], "SAVED_V2_REPORT_LINK")
                rowpin = rec["rows"][i]["saved_logits" if pr_name=="original_actual" else "actual_logits"]
                need(rowpin == pin(expected_vector[8*i:8*i+8]), "V2_LOGIT_ROW_PIN")
                if i >= 32:
                    target = int(not labels[i]["parent_correct"])
                    # target_class remains the original PRICE multiclass label.
                    need(row["target"] == target and row["parent_correct"] == labels[i]["parent_correct"],
                         "ORIGINAL_ACT2_LABEL_MAPPING")
                    count_correct += int(action == target)
                    count_covered += int(probability is not None)
                    need(row["recommendation"] in ("RESEARCH_ONLY_ACT_CANDIDATE", "ESCALATE_RESEARCH_ONLY"),
                         "EXPLICIT_RECOMMENDATION_DOMAIN")
                    cost += (Fraction(1,2) if row["recommendation"]=="ESCALATE_RESEARCH_ONLY"
                             else Fraction(0 if labels[i]["parent_correct"] else 3))
            cost /= 40
            price = expected_vector[:256] == logits[:256]
            gates = {"PRICE32_ACT2_logits_byte_preserved":price, "ACT40_raw_correct_not_lower":count_correct>=20,
                     "ACT40_recommendation_cost_not_higher":cost<=Fraction(1,2),
                     "ACT40_coverage_not_lower":count_covered>=40}
            observed = new["quality_decisions"][pr_name]
            need(observed["gates"] == gates and observed["ACT40_raw_correct"] == count_correct
                 and observed["ACT40_v2_covered"] == count_covered
                 and observed["ACT40_recommendation_cost"] == [cost.numerator,cost.denominator]
                 and observed["decision"] == ("ACCEPT" if all(gates.values()) else "REJECT"), "QUALITY_DECISION")
            need(count_correct == 20 and count_covered == 40 and cost == Fraction(1,2), "KNOWN_CONTROL_COUNTS")
            quality[pr_name] = {"gates":gates,"decision":observed["decision"],"raw_correct":count_correct,
                                "covered":count_covered,"recommendation_cost":[cost.numerator,cost.denominator]}
        need(profile_records["original_actual"]["v2_observations"] ==
             profile_records["inverse_actual"]["v2_observations"], "COMPLETE_V2_INVERSE_ROUND_TRIP")
        result["quality_decisions_independently_recounted"] = quality
        result["v2_probabilities_recomputed"] = False
        result["phase"] = "journal_and_database"
        journal = [json.loads(x) for x in records["q2/JOURNAL.jsonl"].splitlines()]
        need(len(journal)==78, "JOURNAL_78_ROWS")
        responses=[]
        for i in range(39):
            before, after = journal[2*i:2*i+2]
            need(before["phase"]=="intent" and after["phase"]=="response"
                 and before["sequence"]==after["sequence"]==i+1
                 and before["tool"]==after["tool"] and before["arguments"]==after["arguments"]
                 and after["response"]["status"]=="completed", "JOURNAL_ORDERED_PAIR")
            responses.append(after)
        counts=collections.Counter(x["tool"] for x in responses)
        need(counts=={"hia_artifact":4,"hia_candidate":1,"hia_context":1,"hia_describe":1,
                      "hia_emit":1,"hia_evaluate":1,"hia_read":28,"hia_verify":2}, "39_OFFICIAL_TOOL_CALLS")
        db_path=Path(ix["entries"]["q2/service/state.sqlite3"]["path"])
        db=sqlite3.connect(db_path.as_uri()+"?mode=ro&immutable=1",uri=True)
        db.execute("PRAGMA query_only=ON")
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",), "SQLITE_INTEGRITY")
        expected_counts={"artifacts":64,"contexts":1,"costs":39,"cursors":23,"execution_budgets":1,
                         "leases":0,"profiles":9,"requests":10,"slots":0,"versions":0}
        actual_counts={t:db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in expected_counts}
        need(actual_counts==expected_counts,"FINAL_DB_COUNTS")
        costs=db.execute("SELECT tool,request_id,status FROM costs ORDER BY sequence").fetchall()
        need(collections.Counter(costs)==collections.Counter((x["tool"],x["response"]["request_id"],
             x["response"]["status"]) for x in responses), "COST_LEDGER_JOURNAL_RECONCILIATION")
        db.close()
        result["official_journal_tool_counts"]=dict(counts)
        result["database_counts"]=actual_counts
        result["observed_cost_prefix_is_not_full_ledger"]=True
        result["inputs_before"]={k:v[1] for k,v in tracked.items()}
        for input_key,(path,identity) in tracked.items():
            read_pinned(path,identity)
        result["all_inputs_before_after_equal"]=True
        need(not any(k in sys.modules for k in ("torch","numpy","hepta","scipy")), "NO_SCIENCE_IMPORTS")
        result["passed"]=True
        result["phase"]="complete"
        status=0
    except BaseException as e:
        result["error_type"]=type(e).__name__
        result["error"]=str(e)
        result["traceback"]=traceback.format_exc()
    finally:
        signal.alarm(0)
        result["exit_code"]=status
        result["wall_seconds"]=time.monotonic()-start_wall
        result["CPU_seconds"]=time.process_time()-start_cpu
        result["max_RSS_KiB"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["forbidden_imports_present"]=[k for k in ("torch","numpy","hepta","scipy") if k in sys.modules]
        receipt=put(output/"RESULT.json",result)
    print(json.dumps({"passed":result["passed"],"phase":result["phase"],"result":receipt,
                      "CPU_seconds":result["CPU_seconds"],"wall_seconds":result["wall_seconds"],
                      "error":result.get("error")},sort_keys=True))
    return status

if __name__=="__main__":
    sys.exit(main())
