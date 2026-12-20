"""Byte/JSON-only transport-v4 assembly. Never import/compile/execute project sources."""
from pathlib import Path
import base64
import copy
import difflib
import hashlib
import json
import zlib

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
OLD = BASE / "continuous_policy_two_stage_torch_observable_recovery_v3"
OUT = BASE / "continuous_policy_two_stage_torch_observable_transport_v4"
OLD_TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v3"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4"
OLD_UNIT = "hepta-two-stage-index3-torch-observable-v3.service"
UNIT = "hepta-two-stage-index3-torch-observable-v4.service"
OLD_STAGE_KEY = "ndu-two-stage-index3-torch-observable-stage-v3"
STAGE_KEY = "ndu-two-stage-index3-torch-observable-stage-v4"
OLD_SCIENCE_KEY = "ndu-two-stage-index3-torch-observable-science-v3"
SCIENCE_KEY = "ndu-two-stage-index3-torch-observable-science-v4"
WIRE_PATH = TASK + ".STAGE_INPUT.json"
UPLOAD_ID = "ndu-two-stage-index3-torch-observable-wire-v4"
CHUNK_CAP = 65536
BODIES, CHECKS = {}, []

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def need(ok, label):
    assert ok, label
    CHECKS.append(label)

def add(name, raw):
    need(name not in BODIES and isinstance(raw, bytes), "unique bytes: " + name)
    BODIES[name] = raw
    return pin(raw)

def one(raw, before, after):
    before, after = before.encode(), after.encode()
    need(raw.count(before) == 1 and after not in raw, "single replacement: " + before.decode())
    result = raw.replace(before, after, 1)
    need(result.replace(after, before, 1) == raw, "inverse replacement: " + after.decode())
    return result

def changes(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        need(set(a) == set(b), "same JSON keys: " + path)
        return [row for key in a for row in changes(a[key], b[key], path + "/" + key)]
    if isinstance(a, list) and isinstance(b, list):
        need(len(a) == len(b), "same JSON list length: " + path)
        return [row for i, (x, y) in enumerate(zip(a, b)) for row in changes(x, y, path + "/" + str(i))]
    return [] if a == b else [{"path": path, "before": a, "after": b}]

def decode_payload(row):
    need(row["encoding"] in ("utf-8", "base64"), "declared payload encoding: " + row["name"])
    raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
    need(pin(raw) == {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "payload pin: " + row["name"])
    return raw

old_delivery_raw = (OLD / "DELIVERY.json").read_bytes()
need(pin(old_delivery_raw) == {"bytes": 32193, "sha256": "2e950e0ebb85f180a1115f9cdd842326b90986004cf45571da5e2e1c8a6293a5",
     "git_blob": "d89f59b9a6ee6dbf6de9e5cece6f01f85a69b405"}, "exact frozen v3 delivery")
old_delivery = json.loads(old_delivery_raw)
prior = {}
for row in old_delivery["files"]:
    raw = (OLD / row["name"]).read_bytes()
    need(pin(raw) == {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "prior file: " + row["name"])
    prior[row["name"]] = raw
need(len(prior) == 46, "all 46 prior frozen payloads")
fence_name = "history/observable_v3.ROOT_STAGE_OBSERVATIONS_AND_FENCE.json"
fence_raw = (OUT / fence_name).read_bytes()
need(pin(fence_raw) == {"bytes": 30950, "sha256": "f8e0df0fb1306f4d071bb14c0b546136ec6667ec2e803cf6aaa70dd9ae84926c",
     "git_blob": "73b1a37e784dc9e17df25d44cc511788c3b76e47"}, "exact ROOT v3 raw observations and fence")
fence = json.loads(fence_raw)
retirement = fence["retirement"]
need(retirement["state"] == "retired_unobserved"
     and retirement["future_original_launch_fenced"] is True
     and retirement["retirement_publication_confirmed"] is True
     and retirement["historical_execution_outcome"] == "unknown"
     and retirement["current_process_quiescence_verified"] is False
     and retirement["original_request_must_not_be_replayed"] is True, "v3 future fence preserves uncertainty")
need(retirement["job_id"] == "1a2937ab190-774e-c4cd"
     and retirement["request_digest"] == "b2438388828e713db37ec53281bec8d77a9da4fb979b15692446cd9be67ae1ce",
     "v3 exact fenced original identity")
need(fence["interpretation"]["science_request_never_invoked"] is True
     and fence["interpretation"]["transport_root_cause_not_established"] is True, "v3 actual science and root-cause scope")
reconciled = json.loads(fence["same_key_reconciliation"]["content"][0]["text"])
need(reconciled["reused"] is False, "same-key reused-false record retained")
need(set(reconciled["job"]) == set(fence["job_identity"])
     and {k: v for k, v in reconciled["job"].items() if k != "request_fingerprint"}
     == {k: v for k, v in fence["job_identity"].items() if k != "request_fingerprint"},
     "raw job identity fields except separately retained numeric fingerprint")
need(reconciled["job"]["request_fingerprint"] == 12845255184519950653
     and fence["job_identity"]["request_fingerprint"] == 12845255184519950000,
     "exact pre-existing raw-text versus JSON numeric-copy discrepancy retained")
old_spec = json.loads(prior["INPUT.json"])
old_run = json.loads(prior["RUN.json"])
old_stage_request = json.loads(prior["STAGE_PROCESS.json"])
old_science_request = json.loads(prior["SCIENCE_PROCESS.json"])
need(old_run["task_root"] == OLD_TASK and old_run["unit"] == OLD_UNIT, "prior task and unit")
need(old_stage_request["idempotency_key"] == OLD_STAGE_KEY and old_science_request["idempotency_key"] == OLD_SCIENCE_KEY, "prior keys")
need(old_science_request["stdin"].encode() == prior["RUN.json"] == canonical(old_run), "prior science stdin full bytes")
old_wire_raw = old_stage_request["stdin"].encode()
old_wire = json.loads(old_wire_raw)
old_compressed = base64.b64decode(old_wire["payload_base64"], validate=True)
old_dec = zlib.decompressobj()
old_expanded = old_dec.decompress(old_compressed, (2 << 20) + 1)
need(old_dec.eof and not old_dec.unused_data and not old_dec.unconsumed_tail
     and len(old_expanded) <= 2 << 20, "prior bounded single-stream expansion")
for name, raw in (("compressed", old_compressed), ("expanded", old_expanded)):
    need({k: pin(raw)[k] for k in old_wire[name]} == old_wire[name], "prior wire " + name)
need(zlib.compress(old_expanded, 9) == old_compressed, "prior exact zlib encoding")
old_conf = json.loads(old_expanded)
need(canonical(old_conf) == old_expanded and old_conf["task_root"] == OLD_TASK, "prior expanded canonical identity")
old_payloads = {row["name"]: row for row in old_conf["payloads"]}
need(len(old_payloads) == len(old_conf["payloads"]) == 21, "prior 21 unique payloads")
old_payload_bytes = {name: decode_payload(row) for name, row in old_payloads.items()}
for name, raw in old_payload_bytes.items():
    need(raw == (OLD / name).read_bytes(), "prior local payload full equality: " + name)
need(old_stage_request["args"][5].encode() == prior["stage.py"], "prior inline stage full equality")

source_pin = add("validate_index3.py", prior["validate_index3.py"])
need(source_pin == old_run["runner"] == {k: old_delivery["source"][k] for k in ("bytes", "sha256", "git_blob")}, "science exact prior blob")
need(source_pin["git_blob"] == "249b50503347323d5dc9c4c194ac735fbe55c694", "accepted 22-marker scientific source unchanged")
spec = copy.deepcopy(old_spec)
for row in spec["inputs"].values():
    need(row["path"].startswith(OLD_TASK + "/"), "old input stays in old task")
    row["path"] = TASK + row["path"][len(OLD_TASK):]
input_changes = changes(old_spec, spec)
need({x["path"] for x in input_changes} == {"/inputs/" + k + "/path" for k in spec["inputs"]}, "only 16 input paths change")
need(len(input_changes) == 16 and pretty(old_spec) == prior["INPUT.json"], "16 input paths and serialization")
input_raw = pretty(spec)
input_pin = add("INPUT.json", input_raw)
launcher = one(one(prior["launch.py"], OLD_TASK, TASK), OLD_UNIT, UNIT)
launcher_pin = add("launch.py", launcher)
need(all(x not in launcher for x in (b"--setenv=HOME=", b"--setenv=home=", b"--setenv=CODEX_HOME=")), "reserved environment not assigned")
run = copy.deepcopy(old_run)
run.update(task_root=TASK, unit=UNIT, launcher=launcher_pin, science_input=input_pin)
run_changes = changes(old_run, run)
need({x["path"] for x in run_changes} == {"/task_root", "/unit", "/launcher/sha256", "/launcher/git_blob",
     "/science_input/sha256", "/science_input/git_blob"}, "only six RUN identity and hash leaves")
run_raw = canonical(run)
run_pin = add("RUN.json", run_raw)
for key in ("runner", "science_resources", "properties", "science_evaluation_schedule", "carrier_caps", "unset_environment"):
    need(run[key] == old_run[key], "unchanged RUN scientific/carrier field: " + key)
replacement = {"INPUT.json": input_raw, "RUN.json": run_raw, "launch.py": launcher}
conf = copy.deepcopy(old_conf)
conf.update(task_root=TASK, science_input=input_pin)
origins = {row["name"]: row for row in json.loads(prior["TRANSPORT_ORIGINS.json"])["payloads"]}
manifest = []
for row in conf["payloads"]:
    name = row["name"]
    raw = replacement.get(name, old_payload_bytes[name])
    if name in replacement:
        need(row["encoding"] == "utf-8", "changed payload UTF-8: " + name)
        row.update(content=raw.decode(), **pin(raw))
    elif name not in BODIES:
        add(name, raw)
    manifest.append({"name": name, "remote_path": TASK + "/" + name, **pin(raw),
        "previous_v3_pin": pin(old_payload_bytes[name]),
        "previous_v3_whole_bytes_unchanged": raw == old_payload_bytes[name],
        "original_pin": origins[name]["original_pin"],
        "original_whole_bytes_unchanged": origins[name]["original_whole_bytes_unchanged"]})
need(len(manifest) == 21 and sum(x["previous_v3_whole_bytes_unchanged"] for x in manifest) == 18, "18 unchanged v3 payloads")
need(sum(x["original_whole_bytes_unchanged"] for x in manifest) == 17, "17 original inputs/provenance unchanged")
expanded = canonical(conf)
compressed = zlib.compress(expanded, 9)
wire = copy.deepcopy(old_wire)
wire["payload_base64"] = base64.b64encode(compressed).decode()
for name, raw in (("compressed", compressed), ("expanded", expanded)):
    wire[name] = {key: pin(raw)[key] for key in old_wire[name]}
wire_raw = canonical(wire)
wire_pin = pin(wire_raw)
need(len(wire_raw) <= 1 << 20 and len(expanded) <= 2 << 20, "original wire and expansion caps")
need(zlib.decompress(base64.b64decode(json.loads(wire_raw)["payload_base64"], validate=True)) == expanded, "new wire inverse exact")
add("STAGE_INPUT.expanded.json", expanded)
add("STAGE_INPUT.json", wire_raw)
need(Path(WIRE_PATH).parent == Path(TASK).parent and not WIRE_PATH.startswith(TASK + "/"), "independent file beside new task")
stage_changes_exact = [
    [OLD_TASK, TASK],
    ["TASK = Path('" + TASK + "')\n",
     "TASK = Path('" + TASK + "')\nWIRE_PATH = Path('" + WIRE_PATH + "')\nWIRE_PIN = " + repr({k: wire_pin[k] for k in ("bytes", "sha256")}) + "\n"],
    ["        raw=sys.stdin.buffer.read((1<<20)+1)\n        need(len(raw)<=1<<20 and sha(raw)==args.input_sha256,'full_wire_input')\n",
     "        need(args.input_sha256==WIRE_PIN['sha256'],'fixed_wire_argument_identity')\n        raw=read(WIRE_PATH,WIRE_PIN,1<<20)\n        need(len(raw)<=1<<20 and sha(raw)==args.input_sha256,'full_wire_input')\n"],
    ["        need(len(WRITES)==25,'exact_staging_count_before_report')\n",
     "        need(len(WRITES)==25,'exact_staging_count_before_report')\n        need(read(WIRE_PATH,WIRE_PIN,1<<20)==raw,'whole_uploaded_wire_postimage')\n"],
    ["                      original_checkpoint_unchanged=True,wire_bytes=len(raw),wire_sha256=sha(raw))",
     "                      original_checkpoint_unchanged=True,wire_bytes=len(raw),wire_sha256=sha(raw),\n                      wire_path=str(WIRE_PATH),wire_postimage_unchanged=True)"]
]
stage = prior["stage.py"]
for before, after in stage_changes_exact:
    stage = one(stage, before, after)
inverse = stage
for before, after in reversed(stage_changes_exact):
    need(inverse.count(after.encode()) == 1, "stage exact inverse occurrence")
    inverse = inverse.replace(after.encode(), before.encode(), 1)
need(inverse == prior["stage.py"], "complete stage transport delta inverse exact")
stage_pin = add("stage.py", stage)
need(len(stage) <= 32768 and len(launcher) <= 65536 and len(run_raw) <= 32768, "original source and RUN caps")
stage_request = copy.deepcopy(old_stage_request)
stage_request["args"][5] = stage.decode()
stage_request["args"][7] = stage_pin["sha256"]
stage_request["args"][9] = wire_pin["sha256"]
stage_request.update(stdin="", idempotency_key=STAGE_KEY)
science_request = copy.deepcopy(old_science_request)
science_request["args"][4] = TASK + "/launch.py"
science_request["args"][6] = launcher_pin["sha256"]
science_request["args"][8] = run_pin["sha256"]
science_request.update(stdin=run_raw.decode(), cwd=TASK, idempotency_key=SCIENCE_KEY)
for label, old, new, allowed in (
    ("stage", old_stage_request, stage_request, {"args", "stdin", "idempotency_key"}),
    ("science", old_science_request, science_request, {"args", "stdin", "cwd", "idempotency_key"})):
    need({k: v for k, v in old.items() if k not in allowed} == {k: v for k, v in new.items() if k not in allowed},
         label + " fixed nonidentity request fields unchanged")
stage_request_pin = add("STAGE_PROCESS.json", canonical(stage_request))
science_request_pin = add("SCIENCE_PROCESS.json", canonical(science_request))
need(len(canonical(stage_request)) < 32768 and stage_request["stdin"] == "", "bounded stage request without wire stdin")
upload_common = {"host": "desktop", "path": WIRE_PATH, "upload_id": UPLOAD_ID,
                 "size": len(wire_raw), "sha256": wire_pin["sha256"], "expected_version": "absent"}
chunks = []
reconstructed = bytearray()
for index, offset in enumerate(range(0, len(wire_raw), CHUNK_CAP)):
    raw = wire_raw[offset:offset + CHUNK_CAP]
    need(0 < len(raw) <= CHUNK_CAP, "bounded upload chunk")
    request = {**upload_common, "action": "chunk", "offset": offset, "data_base64": base64.b64encode(raw).decode()}
    name = "upload/CHUNK_" + str(index).zfill(2) + ".json"
    request_pin = add(name, canonical(request))
    reconstructed.extend(base64.b64decode(request["data_base64"], validate=True))
    chunks.append({"index": index, "offset": offset, "decoded": pin(raw), "request_file": name, "request": request_pin})
need(bytes(reconstructed) == wire_raw and len(chunks) == 16, "all 16 chunks reconstruct full wire")
commit_request_pin = add("upload/COMMIT.json", canonical({**upload_common, "action": "commit"}))
file_info_request_pin = add("upload/FILE_INFO.json", canonical({"host": "desktop", "path": WIRE_PATH}))
abort_request_pin = add("upload/ABORT_OPTIONAL_NEVER_AUTOMATIC.json", canonical({"host": "desktop", "path": WIRE_PATH, "upload_id": UPLOAD_ID, "action": "abort"}))
upload_plan = {"schema": "hepta.index3.observable-transport-v4.binary-upload-plan.v1",
    "state": "FROZEN_PREPARED_NOT_EXECUTED", "wire": wire_pin, "remote_path": WIRE_PATH, "upload_id": UPLOAD_ID,
    "expected_version": "absent", "chunk_cap_bytes": CHUNK_CAP, "chunks": chunks,
    "chunk_request_count": len(chunks), "commit_request": {"file": "upload/COMMIT.json", **commit_request_pin},
    "file_info_request": {"file": "upload/FILE_INFO.json", **file_info_request_pin},
    "optional_abort_request": {"file": "upload/ABORT_OPTIONAL_NEVER_AUTOMATIC.json", **abort_request_pin},
    "same_upload_identity_and_exact_offsets_required": True, "no_automatic_retry_or_abort": True,
    "after_commit_require_normal_file_info": {"path": WIRE_PATH, "size": len(wire_raw), "sha256": wire_pin["sha256"],
        "metadata.link_count": 1, "nonempty_version": True},
    "upload_response_schema_not_guessed": True,
    "normal_chunk_responses_do_not_replace_complete_commit_and_file_info": True,
    "ROOT_sole_dispatcher": True, "stage_and_science_not_started_by_upload_driver": True}
upload_plan_pin = add("BINARY_UPLOAD_PLAN.json", pretty(upload_plan))
contract = copy.deepcopy(json.loads(prior["PROCESS.json"]))
contract.update(schema="hepta.two-stage-index3.actual-torch.execution-contract.observable-transport.v4",
    input=input_pin, stage_source=stage_pin, launcher_source=launcher_pin,
    stage_request=stage_request_pin, science_request=science_request_pin)
contract["science_unit"]["name"] = UNIT
contract["invoked_science_argv"] = [spec["runtime_profile"]["invoked_executable"], "-I", "-B", "-u",
    TASK + "/validate_index3.py", source_pin["sha256"], TASK + "/INPUT.json", input_pin["sha256"], TASK + "/run_01"]
contract["sequence"] = [
    "ROOT reviews exact v3-to-v4 source/request delta; v3 future fence is raw-bound, old history remains unknown",
    "ROOT uploads only frozen chunks under one new upload_id/path with expected_version absent; stop on abnormal result",
    "commit verifies complete size/SHA; require normal file_info exact path/size/SHA/link_count/version before staging",
    "ROOT may issue isolated STAGE_PROCESS once; empty stdin and fixed-pin bounded uploaded-file read; no science",
    "require normal stage exit0, complete namespace/environment and uploaded-wire plus all input postimages",
    "ROOT may issue frozen SCIENCE_PROCESS once after stage gate",
    "require normal scientific exit0, observed stopped same unit, all seven originals and full manifest",
    "retain unknowns/failures; no automatic replay, budget change, candidate reselection or adoption"]
contract["upload_plan"] = upload_plan_pin
contract["uploaded_wire"] = {"path": WIRE_PATH, **wire_pin}
contract["recovery"] = {"raw_v3_observations_and_fence": pin(fence_raw), "previous_v3_delivery": pin(old_delivery_raw),
    "previous_v3_stage_request": pin(prior["STAGE_PROCESS.json"]), "previous_v2_recovery_binding": pin(prior["RECOVERY_FENCE_BINDING.json"]),
    "old_execution_history_remains_unknown": True, "old_current_process_quiescence_verified": False,
    "original_request_replay_prohibited": True, "new_transport_preparation_authorized_by_ROOT": True,
    "transport_timeout_root_cause_not_established": True, "child_H_observations": 0}
add("PROCESS.json", pretty(contract))
budget = copy.deepcopy(json.loads(prior["BUDGET.json"]))
budget["schema"] = "hepta.two-stage-index3.actual-torch.prepared-budget.observable-transport.v4"
budget["outer_proposal"]["source_sha256"] = launcher_pin["sha256"]
budget["staging"]["wire_bytes"] = len(wire_raw)
budget["staging"]["expanded_bytes"] = len(expanded)
budget_changes = changes(json.loads(prior["BUDGET.json"]), budget)
need({x["path"] for x in budget_changes} <= {"/schema", "/outer_proposal/source_sha256",
     "/staging/wire_bytes", "/staging/expanded_bytes"}, "no original budget limits change")
add("BUDGET.json", pretty(budget))
dependencies = copy.deepcopy(json.loads(prior["DEPENDENCIES.json"]))
dependencies["schema"] = "hepta.index3.observable-transport-v4.complete-input-pins.v1"
dependencies["staged_payloads"] = manifest
for role, row in dependencies["roles"].items():
    row["path"] = spec["inputs"][role]["path"]
dependencies["previous_v3_delivery"] = pin(old_delivery_raw)
dependencies["previous_v3_stage_request"] = pin(prior["STAGE_PROCESS.json"])
dependencies["previous_v3_science_request"] = pin(prior["SCIENCE_PROCESS.json"])
dependencies["uploaded_wire"] = {"path": WIRE_PATH, **wire_pin}
add("DEPENDENCIES.json", pretty(dependencies))
add("TRANSPORT_ORIGINS.json", pretty({"schema": "hepta.index3.observable-transport-v4.transport.v1",
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "run": run_pin, "stage": stage_pin,
    "wire": wire_pin, "compressed": pin(compressed), "expanded": pin(expanded), "payloads": manifest,
    "all_original_caps_unchanged": True, "compressed_bytes_embedded_in_wire": True,
    "wire_bytes_embedded_in_stage_request": False, "uploaded_wire_path": WIRE_PATH,
    "upload_plan": upload_plan_pin, "uploaded_wire_initial_and_postimage_same_read_helper": True}))
for name, before, after in (("LAUNCH.diff", prior["launch.py"], launcher), ("STAGE.diff", prior["stage.py"], stage),
    ("INPUT.diff", prior["INPUT.json"], input_raw), ("RUN.diff", prior["RUN.json"], run_raw),
    ("SCIENCE_PROCESS.diff", prior["SCIENCE_PROCESS.json"], canonical(science_request)),
    ("SOURCE.diff", prior["validate_index3.py"], BODIES["validate_index3.py"])):
    add(name, "".join(difflib.unified_diff(before.decode().splitlines(keepends=True),
        after.decode().splitlines(keepends=True), fromfile="observable_recovery_v3/" + name[:-5],
        tofile="observable_transport_v4/" + name[:-5])).encode())
request_stage_changes = []
for row in changes(old_stage_request, stage_request):
    if row["path"] in ("/stdin", "/args/5"):
        request_stage_changes.append({"path": row["path"], "before_full_bytes": pin(row["before"].encode()),
            "after_full_bytes": pin(row["after"].encode()), "exact_contents_available_in_both_frozen_requests": True})
    else:
        request_stage_changes.append(row)
add("EXACT_EXECUTION_DELTA.json", pretty({"schema": "hepta.index3.observable-transport-v4.exact-delta.v1",
    "before_delivery": pin(old_delivery_raw), "science_source_exact_whole_bytes_unchanged": source_pin,
    "source_diff_empty": True, "launcher_exact_literal_replacements": [[OLD_TASK, TASK], [OLD_UNIT, UNIT]],
    "stage_exact_literal_replacements": stage_changes_exact, "stage_inverse_restores_every_old_byte": True,
    "input_changed_fields": input_changes, "run_changed_fields": run_changes, "budget_changed_fields": budget_changes,
    "stage_request_changed_fields": request_stage_changes, "science_request_changed_fields": changes(old_science_request, science_request),
    "expanded_top_level_changes": changes({k: v for k, v in old_conf.items() if k != "payloads"},
                                        {k: v for k, v in conf.items() if k != "payloads"}),
    "payload_manifest": manifest, "changed_payload_names": sorted(replacement),
    "previous_v3_unchanged_payload_count": 18, "original_inputs_and_provenance_unchanged_count": 17,
    "observability_unchanged": budget["observability"], "HOME_home_CODEX_HOME_not_reassigned": True,
    "project_import_AST_compile_science_H_or_ref_calls": 0}))
add("VERSION_SCOPE.json", pretty({"schema": "hepta.index3.observable-transport-v4.frozen-identity.v1",
    "state": "FROZEN_PREPARED_NOT_EXECUTED_BY_AUTHOR", "task_root": TASK, "unit": UNIT,
    "stage_key": STAGE_KEY, "science_key": SCIENCE_KEY, "upload_id": UPLOAD_ID, "uploaded_wire_path": WIRE_PATH,
    "previous_task_root": OLD_TASK, "previous_unit": OLD_UNIT, "previous_stage_key": OLD_STAGE_KEY,
    "previous_science_key": OLD_SCIENCE_KEY, "previous_v3_delivery": pin(old_delivery_raw),
    "raw_v3_observations_and_fence": pin(fence_raw), "stage_request": stage_request_pin,
    "science_request": science_request_pin, "upload_plan": upload_plan_pin,
    "scientific_source_same_as_v2_v3": source_pin, "new_identity_does_not_resolve_old_execution_history": True,
    "no_automatic_retry": True, "ROOT_sole_launcher_and_ref_writer": True}))
add("history/observable_v3.DELIVERY.json", old_delivery_raw)
add("history/observable_v3.HISTORY.json", prior["HISTORY.json"])
add("history/observable_v3.RECOVERY_FENCE_BINDING.json", prior["RECOVERY_FENCE_BINDING.json"])
for name, raw in prior.items():
    if name.startswith("history/") or name.startswith("provenance/accepted_proposal."):
        add(name, raw)
add("PRIOR_V3_PINS.json", pretty({"schema": "hepta.index3.observable-transport-v4.prior-pins.v1",
    "delivery": pin(old_delivery_raw), "payloads": [{"name": name, **pin(raw)} for name, raw in prior.items()],
    "all_46_whole_original_bytes_verified": True, "previous_frozen_package_not_modified": True}))
add("HISTORY.json", pretty({"schema": "hepta.index3.observable-transport-v4.history.v1",
    "previous_v3_delivery": pin(old_delivery_raw), "raw_v3_observations_and_fence": pin(fence_raw),
    "original_v3_first_call": "MCP timeout, no no-effect inference",
    "same_key_reconciliation_reused": False, "original_v3_job_id": retirement["job_id"],
    "original_v3_request_digest": retirement["request_digest"],
    "original_v3_launch_outcome": "unknown", "original_v3_current_process_quiescence_verified": False,
    "original_v3_future_launch_fenced": True, "original_v3_retirement_publication_confirmed": True,
    "original_request_must_not_be_replayed": True, "v3_science_never_called_ROOT_raw_record": True,
    "v2_unknown_and_future_fence_preserved": True, "prior_c1b8_failure_and_import_only_evidence_preserved": True,
    "timeout_root_cause_not_established": True, "H_calls_by_author": 0,
    "metadata_tool_display_history": [
        "Broad tool-description listing truncated; no source or API full-read credit derived; exact binary_upload/write/process_start/file_info descriptions captured separately.",
        "Initial old Python observation path absent; resolved exact RECOVERY/OLD_DESKTOP_PYTHON_OBSERVATION.json by rg --files; normal full read47b793 exit0.",
        "Batch12 frozen separately before this package; no new audit source coverage included.",
        "Metadata attempt1 f9474a failed before assembly: exact raw nested request_fingerprint12845255184519950653 differs from top-level numeric copy12845255184519950000. Both remain unchanged in raw ROOT record. Authority binds exact job_id/request_digest and all other job fields; PREPARATION_ATTEMPTS plus initial source preserve the failure."],
    "v4_upload_stage_or_science_executed_by_author": False, "scientific_completion_claimed": False}))
for name, raw in BODIES.items():
    need(not (OUT / name).exists(), "new output only: " + name)
for name, raw in BODIES.items():
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    need(path.read_bytes() == raw, "full written readback: " + name)
need((OLD / "DELIVERY.json").read_bytes() == old_delivery_raw, "old delivery postimage")
for name, raw in prior.items():
    need((OLD / name).read_bytes() == raw, "old frozen postimage: " + name)
need((OUT / fence_name).read_bytes() == fence_raw, "raw ROOT v3 fence postimage")
validation = {"schema": "hepta.index3.observable-transport-v4.byte-validation.v1", "all_passed": True,
    "checks": CHECKS.copy(), "check_count": len(CHECKS), "source": source_pin, "input": input_pin,
    "launcher": launcher_pin, "stage": stage_pin, "stage_request": stage_request_pin,
    "science_request": science_request_pin, "wire": wire_pin, "expanded": pin(expanded),
    "wire_headroom_bytes": (1 << 20) - len(wire_raw), "payloads": 21, "previous_v3_whole_unchanged": 18,
    "original_inputs_and_provenance_unchanged": 17, "upload_chunks": len(chunks), "upload_chunk_cap": CHUNK_CAP,
    "old_stage_request_bytes": len(prior["STAGE_PROCESS.json"]), "new_stage_request_bytes": len(canonical(stage_request)),
    "new_stage_stdin_bytes": 0, "science_execution": False, "project_import_AST_compile": False, "H_calls": 0, "ref_updates": 0}
validation_path = OUT / "METADATA_VALIDATION.json"
need(not validation_path.exists(), "new validation only")
validation_raw = pretty(validation)
validation_path.write_bytes(validation_raw)
need(validation_path.read_bytes() == validation_raw, "validation full written readback")
print(json.dumps({"all_metadata_checks_passed": True, "files_written": len(BODIES) + 1, "checks": validation["check_count"],
    "validation_publication_checks": len(CHECKS) - validation["check_count"],
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "stage": stage_pin,
    "stage_request": stage_request_pin, "science_request": science_request_pin, "upload_plan": upload_plan_pin,
    "wire": wire_pin, "wire_headroom_bytes": (1 << 20) - len(wire_raw), "upload_chunks": len(chunks),
    "stage_stdin_bytes": 0, "source_execution": False, "H_calls": 0, "ref_updates": 0}, sort_keys=True))
