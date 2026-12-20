"""Pure byte/JSON assembly for v5. No project import, AST, compile, H or science."""
from pathlib import Path
import base64
import copy
import difflib
import hashlib
import json
import zlib

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
OLD = BASE / "continuous_policy_two_stage_torch_observable_transport_v4"
OUT = BASE / "continuous_policy_two_stage_torch_observable_transport_v5"
OLD_TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5"
OLD_UNIT = "hepta-two-stage-index3-torch-observable-v4.service"
UNIT = "hepta-two-stage-index3-torch-observable-v5.service"
STAGE_KEY = "ndu-two-stage-index3-torch-observable-stage-v5"
SCIENCE_KEY = "ndu-two-stage-index3-torch-observable-science-v5"
UPLOAD_ID = "ndu-two-stage-index3-torch-observable-wire-v5"
WIRE_PATH = TASK + ".STAGE_INPUT.json"
BODIES, CHECKS = {}, []
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def pretty(v):
    return (json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
def need(ok, label):
    if not ok:
        raise ValueError(label)
    CHECKS.append(label)
def add(name, raw):
    need(name not in BODIES and isinstance(raw, bytes), "unique payload: " + name)
    BODIES[name] = raw
    return pin(raw)
def checked(path, expected):
    raw = path.read_bytes()
    need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256", "git_blob")}, "exact original: " + str(path))
    return raw
def one(raw, before, after):
    b, a = before.encode(), after.encode()
    need(raw.count(b) == 1 and a not in raw, "single literal delta: " + before[:80])
    out = raw.replace(b, a, 1)
    need(out.replace(a, b, 1) == raw, "literal inverse: " + before[:80])
    return out
def changes(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        need(set(a) == set(b), "same JSON key set: " + path)
        return [r for k in a for r in changes(a[k], b[k], path + "/" + k)]
    if isinstance(a, list) and isinstance(b, list):
        need(len(a) == len(b), "same JSON list length: " + path)
        return [r for i, (x, y) in enumerate(zip(a, b)) for r in changes(x, y, path + "/" + str(i))]
    return [] if a == b else [{"path": path, "before": a, "after": b}]
def decode_payload(row):
    need(row["encoding"] in ("utf-8", "base64"), "declared encoding: " + row["name"])
    raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
    need(pin(raw) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "whole payload: " + row["name"])
    return raw
prep_raw = (OUT / "PREPARATION_INPUTS.json").read_bytes()
prep = json.loads(prep_raw)
old_delivery_raw = checked(OLD / "DELIVERY.json", prep["previous_delivery"])
old_delivery = json.loads(old_delivery_raw)
prior = {row["name"]: checked(OLD / row["name"], row) for row in old_delivery["files"]}
need(len(prior) == 76, "all76 frozen v4 originals")
roots = {r["name"]: checked(OLD / r["name"], r) for r in prep["root_history"]}
actuals = {r["name"]: checked(Path(r["path"]), r) for r in prep["actual_failure_files"]}
failure = json.loads(roots["ROOT_FAILURE_RECEPTION.json"])
status = json.loads(failure["normal_status"]["content"][0]["text"])
receipt = json.loads(actuals["RECEIPT.json"])
need(failure["scientific_job"] == "1a2939d5127-774e-c66d" and failure["request_digest"] == "3b58f34074508ddbda3ff39843fd7e522fb12da01ab641415ede3516c8223c83", "exact prior scientific carrier identity")
need(status["state"] == "failed" and status["exit_code"] == 1 and status["output_complete"] is True and status["terminal_publication_confirmed"] is True and status["timed_out"] is False, "normal failed outer carrier terminal")
need(receipt["unit_stopped_observed"] is True and receipt["unknown_lifecycle"] is False and receipt["scientific_start_attempts"] == 1 and receipt["scientific_retries"] == 0, "prior v4 stopped and not retried")
need(failure["scientific_artifact_count"] == 0 and failure["policy_entered"] == failure["policy_returned"] == 0 and failure["service_reported_result"] == "timeout", "prior science failure is preserved")
need(json.loads(actuals["COLLECTION.json"])["files"] == {}, "no prior scientific products")
source = checked(Path(prep["proposal_source"]["path"]), prep["proposal_source"])
source_pin = add("validate_index3.py", source)
old_source = prior["validate_index3.py"]
marker = b'        print(json.dumps(failure,sort_keys=True,allow_nan=False),flush=True)\n'
need(old_source.count(marker) == 1, "unique original failure print")
at = old_source.index(marker)
suffix = old_source[at:]
need(source[:at] == old_source[:at] and source.endswith(suffix), "entire scientific success prefix and original failure suffix unchanged")
insertion = source[at:len(source)-len(suffix)]
need(len(insertion) == 2155 and len(insertion.splitlines()) == 39, "exact accepted39 lines")
need(old_source[:at] + suffix == old_source and source.replace(insertion, b"", 1) == old_source, "remove only accepted insertion restores all original bytes")
scope_boundary = b'\nif __name__ == "__main__":\n    try:\n        main()\n    except BaseException as error:\n'
need(scope_boundary in old_source and old_source.index(scope_boundary) < at, "insertion belongs to module-level exception suite, not main")
need(b"min(8192, max(0, 16384 - TRACE_BYTES))" in insertion and b"failure_seen < 128" in insertion and b"len(failure_frames) > 12" in insertion, "failure-only bounded shared trace allowance")
source_diff = checked(Path(prep["proposal_diff"]["path"]), prep["proposal_diff"])
expected_diff = "".join(difflib.unified_diff(old_source.decode().splitlines(keepends=True), source.decode().splitlines(keepends=True), fromfile="a/validate_index3.py", tofile="b/validate_index3.failure_trace.py")).encode()
need(source_diff == expected_diff, "exact accepted diff")
add("SOURCE.diff", source_diff)
old_spec, old_run = json.loads(prior["INPUT.json"]), json.loads(prior["RUN.json"])
spec = copy.deepcopy(old_spec)
spec["source_sha256"] = source_pin["sha256"]
for row in spec["inputs"].values():
    need(row["path"].startswith(OLD_TASK + "/"), "old role in old namespace")
    row["path"] = TASK + row["path"][len(OLD_TASK):]
input_delta = changes(old_spec, spec)
need({r["path"] for r in input_delta} == {"/source_sha256"} | {"/inputs/" + k + "/path" for k in spec["inputs"]}, "only16 paths and source digest in INPUT")
input_raw = pretty(spec)
input_pin = add("INPUT.json", input_raw)
launcher = one(one(prior["launch.py"], OLD_TASK, TASK), OLD_UNIT, UNIT)
launcher_pin = add("launch.py", launcher)
need(all(v not in launcher for v in (b"--setenv=HOME=", b"--setenv=home=", b"--setenv=CODEX_HOME=")), "reserved environment not reassigned")
run = copy.deepcopy(old_run)
run.update(task_root=TASK, unit=UNIT, runner=source_pin, launcher=launcher_pin, science_input=input_pin)
run_raw = canonical(run)
run_pin = add("RUN.json", run_raw)
run_delta = changes(old_run, run)
need({r["path"] for r in run_delta} == {"/task_root", "/unit", "/runner/bytes", "/runner/sha256", "/runner/git_blob", "/launcher/sha256", "/launcher/git_blob", "/science_input/sha256", "/science_input/git_blob"}, "only9 identity leaves in RUN")
for key in ("science_resources", "science_evaluation_schedule", "properties", "carrier_caps", "unset_environment"):
    need(run[key] == old_run[key], "unchanged scientific/carrier contract: " + key)
old_wire = json.loads(prior["STAGE_INPUT.json"])
old_zipped = base64.b64decode(old_wire["payload_base64"], validate=True)
dec = zlib.decompressobj()
old_expanded = dec.decompress(old_zipped, (2 << 20) + 1)
need(dec.eof and not dec.unused_data and not dec.unconsumed_tail and len(old_expanded) <= 2 << 20, "old bounded single stream")
for name, raw in (("compressed", old_zipped), ("expanded", old_expanded)):
    need({k: pin(raw)[k] for k in old_wire[name]} == old_wire[name], "old wire identity: " + name)
need(zlib.compress(old_expanded, 9) == old_zipped, "old compression reproduced byte-exact")
old_conf = json.loads(old_expanded)
need(canonical(old_conf) == old_expanded and old_conf["task_root"] == OLD_TASK and old_conf["runner"] == old_run["runner"], "old complete wire contract")
old_payloads = {r["name"]: decode_payload(r) for r in old_conf["payloads"]}
need(len(old_payloads) == len(old_conf["payloads"]) == 21, "original21 unique staged payloads")
for name, raw in old_payloads.items():
    need((OLD / name).read_bytes() == raw, "old decoded local full bytes: " + name)
replacement = {"validate_index3.py": source, "INPUT.json": input_raw, "RUN.json": run_raw, "launch.py": launcher}
conf = copy.deepcopy(old_conf)
conf.update(task_root=TASK, runner=source_pin, science_input=input_pin)
old_origins = {r["name"]: r for r in json.loads(prior["TRANSPORT_ORIGINS.json"])["payloads"]}
manifest = []
for row in conf["payloads"]:
    name = row["name"]
    raw = replacement.get(name, old_payloads[name])
    if name in replacement:
        need(row["encoding"] == "utf-8", "changed payload UTF8")
        row.update(content=raw.decode(), **pin(raw))
    else:
        add(name, raw)
    manifest.append({"name": name, "remote_path": TASK + "/" + name, **pin(raw),
        "previous_v4_pin": pin(old_payloads[name]), "previous_v4_whole_bytes_unchanged": raw == old_payloads[name],
        "original_pin": old_origins[name]["original_pin"],
        "original_whole_bytes_unchanged": old_origins[name]["original_whole_bytes_unchanged"] and raw == old_payloads[name]})
need(sum(r["previous_v4_whole_bytes_unchanged"] for r in manifest) == 17, "exact17 unchanged input/provenance payloads")
need(sum(r["original_whole_bytes_unchanged"] for r in manifest) == 17, "all17 original inputs/provenance still unchanged")
expanded = canonical(conf)
compressed = zlib.compress(expanded, 9)
wire = copy.deepcopy(old_wire)
wire["payload_base64"] = base64.b64encode(compressed).decode()
for name, raw in (("compressed", compressed), ("expanded", expanded)):
    wire[name] = {k: pin(raw)[k] for k in old_wire[name]}
wire_raw = canonical(wire)
wire_pin = add("STAGE_INPUT.json", wire_raw)
add("STAGE_INPUT.expanded.json", expanded)
need(len(wire_raw) <= 1 << 20 and len(expanded) <= 2 << 20, "original1MiB wire2MiB expansion caps unchanged")
need(zlib.decompress(base64.b64decode(wire["payload_base64"], validate=True)) == expanded, "new wire inverse exact")

old_wire_pin = pin(prior["STAGE_INPUT.json"])
stage_literals = [
    ["TASK = Path('" + OLD_TASK + "')\n", "TASK = Path('" + TASK + "')\n"],
    ["WIRE_PATH = Path('" + OLD_TASK + ".STAGE_INPUT.json')\n", "WIRE_PATH = Path('" + WIRE_PATH + "')\n"],
    ["WIRE_PIN = " + repr({k: old_wire_pin[k] for k in ("bytes", "sha256")}) + "\n",
     "WIRE_PIN = " + repr({k: wire_pin[k] for k in ("bytes", "sha256")}) + "\n"]]
stage = prior["stage.py"]
for before, after in stage_literals:
    stage = one(stage, before, after)
stage_pin = add("stage.py", stage)
inverse = stage
for before, after in reversed(stage_literals):
    inverse = inverse.replace(after.encode(), before.encode(), 1)
need(inverse == prior["stage.py"], "exact inverse of only3 stage constants")
old_sr, old_cr = json.loads(prior["STAGE_PROCESS.json"]), json.loads(prior["SCIENCE_PROCESS.json"])
need(old_sr["args"][5].encode() == prior["stage.py"] and old_sr["stdin"] == "", "original stage source and empty stdin")
need(old_cr["stdin"].encode() == prior["RUN.json"], "original science whole carrier stdin")
sr, cr = copy.deepcopy(old_sr), copy.deepcopy(old_cr)
sr["args"][5], sr["args"][7], sr["args"][9] = stage.decode(), stage_pin["sha256"], wire_pin["sha256"]
sr["idempotency_key"] = STAGE_KEY
cr["args"][4], cr["args"][6], cr["args"][8] = TASK + "/launch.py", launcher_pin["sha256"], run_pin["sha256"]
cr.update(stdin=run_raw.decode(), cwd=TASK, idempotency_key=SCIENCE_KEY)
for label, old, new, allowed in (("stage", old_sr, sr, {"args", "idempotency_key"}),
                               ("science", old_cr, cr, {"args", "stdin", "cwd", "idempotency_key"})):
    need({k:v for k,v in old.items() if k not in allowed} == {k:v for k,v in new.items() if k not in allowed}, "unchanged request limits: " + label)
stage_request_pin = add("STAGE_PROCESS.json", canonical(sr))
science_request_pin = add("SCIENCE_PROCESS.json", canonical(cr))
need(sr["stdin"] == "" and len(canonical(sr)) < 32768 and len(stage) <= 32768 and len(run_raw) <= 32768, "all previous request/source caps")
upload_common = {"host":"desktop", "path":WIRE_PATH, "upload_id":UPLOAD_ID,
                 "size":len(wire_raw), "sha256":wire_pin["sha256"], "expected_version":"absent"}
chunks, reconstructed = [], bytearray()
for index, offset in enumerate(range(0, len(wire_raw), 65536)):
    raw = wire_raw[offset:offset+65536]
    need(0 < len(raw) <= 65536, "original64KiB chunk cap")
    request = {**upload_common, "action":"chunk", "offset":offset, "data_base64":base64.b64encode(raw).decode()}
    name = "upload/CHUNK_" + str(index).zfill(2) + ".json"
    request_pin = add(name, canonical(request))
    chunks.append({"index":index, "offset":offset, "decoded":pin(raw), "request_file":name, "request":request_pin})
    reconstructed.extend(base64.b64decode(request["data_base64"], validate=True))
need(len(chunks) == 16 and bytes(reconstructed) == wire_raw, "same16 chunks reconstruct exact new wire")
commit_pin = add("upload/COMMIT.json", canonical({**upload_common, "action":"commit"}))
info_pin = add("upload/FILE_INFO.json", canonical({"host":"desktop", "path":WIRE_PATH}))
abort_pin = add("upload/ABORT_OPTIONAL_NEVER_AUTOMATIC.json", canonical({"host":"desktop", "path":WIRE_PATH, "upload_id":UPLOAD_ID, "action":"abort"}))
plan = copy.deepcopy(json.loads(prior["BINARY_UPLOAD_PLAN.json"]))
plan.update(schema="hepta.index3.observable-transport-v5.binary-upload-plan.v1", wire=wire_pin,
    remote_path=WIRE_PATH, upload_id=UPLOAD_ID, chunks=chunks, chunk_request_count=16,
    commit_request={"file":"upload/COMMIT.json", **commit_pin},
    file_info_request={"file":"upload/FILE_INFO.json", **info_pin},
    optional_abort_request={"file":"upload/ABORT_OPTIONAL_NEVER_AUTOMATIC.json", **abort_pin})
plan["after_commit_require_normal_file_info"].update(path=WIRE_PATH, size=len(wire_raw), sha256=wire_pin["sha256"])
need(plan["expected_version"] == "absent" and plan["chunk_cap_bytes"] == 65536 and plan["no_automatic_retry_or_abort"] is True, "unchanged upload precondition and retry contract")
plan_pin = add("BINARY_UPLOAD_PLAN.json", pretty(plan))
driver_deltas = {}
for name, replacements in [
    ("ROOT_UPLOAD_CALL.js", [(pin(prior["BINARY_UPLOAD_PLAN.json"])["git_blob"],plan_pin["git_blob"]),
        (old_wire_pin["sha256"],wire_pin["sha256"]), (str(old_wire_pin["bytes"]),str(wire_pin["bytes"]))]),
    ("ROOT_STAGE_CALL.js", [(pin(prior["STAGE_PROCESS.json"])["git_blob"],stage_request_pin["git_blob"]),
        (pin(prior["stage.py"])["sha256"],stage_pin["sha256"]), (old_wire_pin["sha256"],wire_pin["sha256"]),
        (str(old_wire_pin["bytes"]),str(wire_pin["bytes"]))]),
    ("ROOT_SCIENCE_CALL.js", [(pin(prior["SCIENCE_PROCESS.json"])["git_blob"],science_request_pin["git_blob"]),
        (pin(prior["launch.py"])["sha256"],launcher_pin["sha256"])])]:
    raw = prior[name]
    applied = []
    for before, after in [("v4","v5"), *replacements]:
        b, a = before.encode(), after.encode()
        count = raw.count(b)
        need(count > 0 and a not in raw, "driver exact literal present: " + name + ":" + before)
        raw = raw.replace(b,a)
        applied.append({"before":before, "after":after, "occurrences":count})
    back = raw
    for row in reversed(applied):
        need(back.count(row["after"].encode()) == row["occurrences"], "driver inverse occurrence: " + name)
        back = back.replace(row["after"].encode(), row["before"].encode())
    need(back == prior[name], "driver complete inverse: " + name)
    add(name,raw)
    driver_deltas[name] = applied
budget = copy.deepcopy(json.loads(prior["BUDGET.json"]))
budget["schema"] = "hepta.two-stage-index3.actual-torch.prepared-budget.observable-transport.v5"
budget["source"] = {**source_pin,"lines":len(source.splitlines())}
budget["outer_proposal"]["source_sha256"] = launcher_pin["sha256"]
budget["staging"]["wire_bytes"], budget["staging"]["expanded_bytes"] = len(wire_raw), len(expanded)
budget_delta = changes(json.loads(prior["BUDGET.json"]), budget)
need({r["path"] for r in budget_delta} <= {"/schema","/source/bytes","/source/sha256","/source/git_blob","/source/lines","/outer_proposal/source_sha256","/staging/wire_bytes","/staging/expanded_bytes"}, "no existing budget limit modified")
budget["failure_trace"] = {"exception_path_only":True,"record_bytes_cap":8192,
    "shares_original_stage_stdout_bytes_cap":16384,"traceback_walk_cap":128,"retained_frames_cap":12,
    "frame_file_suffix_characters_cap":256,"frame_function_characters_cap":128,
    "new_signals_or_timers":0,"frame_locals_or_argv_or_environment":False,
    "original_stage_calls_unchanged":22,"original_signal_and_publication_gates_unchanged":True,
    "failure_logger_functional_execution_by_author":False}
add("BUDGET.json",pretty(budget))
contract = copy.deepcopy(json.loads(prior["PROCESS.json"]))
contract.update(schema="hepta.two-stage-index3.actual-torch.execution-contract.observable-transport.v5",
    source=source_pin,input=input_pin,stage_source=stage_pin,launcher_source=launcher_pin,
    stage_request=stage_request_pin,science_request=science_request_pin,upload_plan=plan_pin,
    uploaded_wire={"path":WIRE_PATH,**wire_pin})
contract["science_unit"]["name"] = UNIT
contract["invoked_science_argv"] = [spec["runtime_profile"]["invoked_executable"],"-I","-B","-u",TASK+"/validate_index3.py",source_pin["sha256"],TASK+"/INPUT.json",input_pin["sha256"],TASK+"/run_01"]
contract["sequence"][0] = "ROOT reviews exact v4-to-v5 identity deltas and accepted39-line module-level failure trace; v4 known failed/stopped; v2/v3 unknown histories preserved"
contract["accepted_failure_trace_proposal"] = {"source":source_pin,"diff":pin(source_diff),
    "diagnosis_delivery":{k:prep["diagnosis_delivery"][k] for k in ("bytes","sha256","git_blob")},
    "module_level_scope_review_correction":prep["scope_review_correction"],
    "new_standard_library_imports":0,"new_scientific_functions":0,"new_timers":0}
contract["predecessor_v4"] = {"stage_normal":pin(roots["ROOT_STAGE_NORMAL.json"]),
    "complete_failure_reception":pin(roots["ROOT_FAILURE_RECEPTION.json"]),
    "failure_scope_addendum":pin(roots["ROOT_FAILURE_SCOPE_ADDENDUM.json"]),
    "carrier_exit1_not_scientific_normal_exit1":True,"science_service_timeout_TERM":True,
    "unit_stopped_observed":True,"root_cause_not_established":True,
    "previous_delivery":pin(old_delivery_raw)}
add("PROCESS.json",pretty(contract))
dependencies = copy.deepcopy(json.loads(prior["DEPENDENCIES.json"]))
dependencies.update(schema="hepta.index3.observable-transport-v5.complete-input-pins.v1",
    staged_payloads=manifest,previous_v4_delivery=pin(old_delivery_raw),
    previous_v4_stage_request=pin(prior["STAGE_PROCESS.json"]),previous_v4_science_request=pin(prior["SCIENCE_PROCESS.json"]),
    uploaded_wire={"path":WIRE_PATH,**wire_pin})
for role,row in dependencies["roles"].items():
    row["path"] = spec["inputs"][role]["path"]
add("DEPENDENCIES.json",pretty(dependencies))
add("TRANSPORT_ORIGINS.json",pretty({"schema":"hepta.index3.observable-transport-v5.transport.v1",
    "source":source_pin,"input":input_pin,"launcher":launcher_pin,"run":run_pin,"stage":stage_pin,
    "wire":wire_pin,"compressed":pin(compressed),"expanded":pin(expanded),"payloads":manifest,
    "all_original_caps_unchanged":True,"compressed_bytes_embedded_in_wire":True,
    "wire_bytes_embedded_in_stage_request":False,"uploaded_wire_path":WIRE_PATH,"upload_plan":plan_pin,
    "uploaded_wire_initial_and_postimage_same_read_helper":True}))

for name,before,after in (
    ("LAUNCH.diff",prior["launch.py"],launcher),("STAGE.diff",prior["stage.py"],stage),
    ("INPUT.diff",prior["INPUT.json"],input_raw),("RUN.diff",prior["RUN.json"],run_raw),
    ("STAGE_PROCESS.diff",prior["STAGE_PROCESS.json"],canonical(sr)),
    ("SCIENCE_PROCESS.diff",prior["SCIENCE_PROCESS.json"],canonical(cr))):
    add(name,"".join(difflib.unified_diff(before.decode().splitlines(keepends=True),
        after.decode().splitlines(keepends=True),fromfile="observable_transport_v4/"+name[:-5],
        tofile="observable_transport_v5/"+name[:-5])).encode())
stage_request_delta = []
for row in changes(old_sr,sr):
    if row["path"] == "/args/5":
        stage_request_delta.append({"path":row["path"],"before_whole_bytes":pin(row["before"].encode()),
            "after_whole_bytes":pin(row["after"].encode()),"literal_source_delta_in_STAGE_diff":True})
    else:
        stage_request_delta.append(row)
add("EXACT_EXECUTION_DELTA.json",pretty({"schema":"hepta.index3.observable-transport-v5.exact-delta.v1",
    "before_delivery":pin(old_delivery_raw),"original_science_source":pin(old_source),
    "accepted_failure_trace_source":source_pin,"accepted39_line_diff":pin(source_diff),
    "source_success_prefix_and_all_original_function_bytes_unchanged":True,
    "source_only_insertion_bytes":2155,"source_only_insertion_lines":39,
    "source_module_level_exception_scope":True,"scope_review_correction":prep["scope_review_correction"],
    "launcher_literal_replacements":[[OLD_TASK,TASK],[OLD_UNIT,UNIT]],
    "stage_literal_replacements":stage_literals,"all_literal_changes_have_exact_inverse":True,
    "input_changed_fields":input_delta,"run_changed_fields":run_delta,
    "existing_budget_changed_fields":budget_delta,"new_failure_trace_metadata":budget["failure_trace"],
    "stage_request_changed_fields":stage_request_delta,"science_request_changed_fields":changes(old_cr,cr),
    "expanded_top_level_changes":changes({k:v for k,v in old_conf.items() if k!="payloads"},
                                       {k:v for k,v in conf.items() if k!="payloads"}),
    "payload_manifest":manifest,"changed_payload_names":sorted(replacement),
    "previous_v4_unchanged_payload_count":17,"original_inputs_and_provenance_unchanged_count":17,
    "ROOT_driver_literal_replacements":driver_deltas,"old_failure_prefix_preserved":True,
    "all_existing_science_stage_carrier_transport_caps_unchanged":True,
    "HOME_home_CODEX_HOME_not_reassigned":True,"H_or_science_AST_compile_import_ref_calls":0}))
version = {"schema":"hepta.index3.observable-transport-v5.frozen-identity.v1",
    "state":"FROZEN_PREPARED_NOT_EXECUTED_BY_AUTHOR","task_root":TASK,"unit":UNIT,
    "stage_key":STAGE_KEY,"science_key":SCIENCE_KEY,"upload_id":UPLOAD_ID,"uploaded_wire_path":WIRE_PATH,
    "previous_task_root":OLD_TASK,"previous_unit":OLD_UNIT,"previous_v4_delivery":pin(old_delivery_raw),
    "stage_request":stage_request_pin,"science_request":science_request_pin,"upload_plan":plan_pin,
    "accepted_failure_trace_source":source_pin,"original_v4_source":pin(old_source),
    "v4_known_failed_and_stopped":True,"v4_import_root_cause_unknown":True,
    "v2_v3_unknown_history_and_future_fence_scope_unchanged":True,"no_automatic_retry":True,
    "ROOT_sole_launcher_and_ref_writer":True}
add("VERSION_SCOPE.json",pretty(version))
fence_binding = copy.deepcopy(json.loads(prior["RECOVERY_FENCE_BINDING.json"]))
fence_binding["schema"] = "hepta.index3.observable-transport-v5.recovery-fence-binding.v1"
fence_binding["new_preparation"].update(task_root=TASK,upload_id=UPLOAD_ID,wire=wire_pin,science_source=source_pin)
fence_binding["predecessor_v4"] = contract["predecessor_v4"]
add("RECOVERY_FENCE_BINDING.json",pretty(fence_binding))
for name,raw in prior.items():
    if name.startswith("history/") or name.startswith("provenance/accepted_proposal."):
        add(name,raw)
add("API_DESCRIPTIONS.json",prior["API_DESCRIPTIONS.json"])
add("CURRENT_API_DESCRIPTIONS.json",pretty({"schema":"hepta.index3.transport-v5.current-api-descriptions.v1",
    "descriptions":prep["current_api_descriptions"],"metadata_only_no_H_calls":True}))
add("history/observable_v4.DELIVERY.json",old_delivery_raw)
add("history/observable_v4.HISTORY.json",prior["HISTORY.json"])
add("history/observable_v4.METADATA_NORMAL.json",prior["METADATA_NORMAL.json"])
add("history/observable_v4.RECOVERY_FENCE_BINDING.json",prior["RECOVERY_FENCE_BINDING.json"])
for name,raw in roots.items():
    add("history/observable_v4."+name,raw)
for name,raw in actuals.items():
    add("history/observable_v4.carrier."+name,raw)
for name in ("validate_index3.py","launch.py","INPUT.json","RUN.json","stage.py","STAGE_PROCESS.json","SCIENCE_PROCESS.json"):
    add("history/observable_v4."+name,prior[name])
diagnosis_delivery = checked(Path(prep["diagnosis_delivery"]["path"]),prep["diagnosis_delivery"])
add("provenance/failure_trace.DELIVERY.json",diagnosis_delivery)
add("SCOPE_REVIEW_CORRECTION.json",pretty({"schema":"hepta.index3.failure-trace.scope-review-correction.v1",
    "original_proposal_source":source_pin,"original_proposal_diff":pin(source_diff),
    **prep["scope_review_correction"],"old_proposal_executed":False,
    "v5_source_identical_to_original39_line_proposal":True,
    "reason":"The inserted assignment is at module scope under __main__ except. The main function prefix is byte-identical. No global declaration or counter simplification was added in response to the withdrawn review claim."}))
add("PRIOR_V4_PINS.json",pretty({"schema":"hepta.index3.observable-transport-v5.prior-pins.v1",
    "delivery":pin(old_delivery_raw),"payloads":[{"name":name,**pin(raw)} for name,raw in prior.items()],
    "all76_full_originals_checked":True,"raw_root_history":[{"name":name,**pin(raw)} for name,raw in roots.items()],
    "previous_frozen_package_unchanged":True}))
add("HISTORY.json",pretty({"schema":"hepta.index3.observable-transport-v5.history.v1",
    "previous_v4_delivery":pin(old_delivery_raw),"v4_stage_normal":pin(roots["ROOT_STAGE_NORMAL.json"]),
    "v4_complete_failure":pin(roots["ROOT_FAILURE_RECEPTION.json"]),
    "v4_failure_scope_addendum":pin(roots["ROOT_FAILURE_SCOPE_ADDENDUM.json"]),
    "v4_job_id":failure["scientific_job"],"v4_request_digest":failure["request_digest"],
    "v4_carrier_exit":1,"v4_science_service_result":"timeout/killed TERM",
    "v4_unit_stopped_observed":True,"v4_policy_calls":0,"v4_scientific_products":0,
    "v4_exact_failed_frame_not_known":True,
    "v2_v3_execution_history_remains_unknown":True,"v2_v3_current_process_quiescence_not_proven":True,
    "v2_v3_future_original_launch_fenced_and_original_request_replay_prohibited":True,
    "c1b8_failure_and_import_only_diagnostic_preserved":True,
    "prior_v4_metadata_attempt1_fingerprint_discrepancy_preserved":True,
    "preparation_read_failures":prep["preparation_failures"],
    "scope_review_correction":prep["scope_review_correction"],
    "proposal_source_unchanged_after_correction":True,
    "H_calls_by_author":0,"project_source_AST_compile_import_execution":False,
    "Git_ref_updates":0,"scientific_success_claimed":False}))
for name,raw in BODIES.items():
    need(not (OUT/name).exists(),"create-only local output: "+name)
for name,raw in BODIES.items():
    path=OUT/name
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    need(path.read_bytes()==raw,"complete local output readback: "+name)
need((OLD/"DELIVERY.json").read_bytes()==old_delivery_raw,"old delivery postimage")
for name,raw in prior.items():
    need((OLD/name).read_bytes()==raw,"old frozen postimage: "+name)
for name,raw in roots.items():
    need((OLD/name).read_bytes()==raw,"ROOT history postimage: "+name)
need(Path(prep["proposal_source"]["path"]).read_bytes()==source,"accepted proposal postimage")
need((OUT/"PREPARATION_INPUTS.json").read_bytes()==prep_raw,"preparation input postimage")
validation={"schema":"hepta.index3.observable-transport-v5.byte-validation.v1","all_passed":True,
    "checks":CHECKS.copy(),"check_count":len(CHECKS),"source":source_pin,"input":input_pin,
    "launcher":launcher_pin,"run":run_pin,"stage":stage_pin,"stage_request":stage_request_pin,
    "science_request":science_request_pin,"wire":wire_pin,"expanded":pin(expanded),
    "wire_headroom_bytes":(1<<20)-len(wire_raw),"payloads":21,"original_inputs_and_provenance_unchanged":17,
    "upload_chunks":16,"chunk_cap_bytes":65536,"stage_stdin_bytes":0,
    "old_science_source_bytes":len(old_source),"new_science_source_bytes":len(source),
    "only_source_insertion_lines":39,"module_level_assignment_no_main_scope_change":True,
    "all_original_resource_caps_unchanged":True,"candidate_and_scientific_menu_unchanged":True,
    "functional_logger_test_not_performed":True,"scientific_execution":False,"AST_compile_import":False,
    "H_calls":0,"ref_updates":0}
validation_raw=pretty(validation)
with (OUT/"METADATA_VALIDATION.json").open("xb") as stream:
    stream.write(validation_raw)
need((OUT/"METADATA_VALIDATION.json").read_bytes()==validation_raw,"validation full readback")
BODIES["METADATA_VALIDATION.json"]=validation_raw
derived={"STAGE_INPUT.expanded.json"}|set(name for name in BODIES if name.startswith("inputs/") or name.startswith("provenance/constructor."))
inventory={"schema":"hepta.index3.observable-transport-v5.local-generated-index.v1",
    "files":[{"name":name,**pin(raw),"publish":name not in derived} for name,raw in BODIES.items()],
    "derived_names":sorted(derived),"public_files":sum(name not in derived for name in BODIES),
    "publication_also_requires_preparation_input_builder_contract_normal_and_delivery":True}
with (OUT/"GENERATED_INDEX.json").open("xb") as stream:
    stream.write(pretty(inventory))
print(json.dumps({"all_metadata_checks_passed":True,"checks":validation["check_count"],
    "files_written":len(BODIES)+1,"public_generated_files":inventory["public_files"],
    "source":source_pin,"input":input_pin,"launcher":launcher_pin,"run":run_pin,"stage":stage_pin,
    "stage_request":stage_request_pin,"science_request":science_request_pin,"upload_plan":plan_pin,
    "wire":wire_pin,"wire_headroom_bytes":(1<<20)-len(wire_raw),"upload_chunks":16,"stage_stdin_bytes":0,
    "source_execution":False,"H_calls":0,"ref_updates":0},sort_keys=True))
