"""Byte-only recovery-v3 assembly. No project import, AST, compile, H or science."""
from pathlib import Path
import base64
import copy
import difflib
import hashlib
import json
import zlib

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
OLD = BASE / "continuous_policy_two_stage_torch_observable_v2"
OUT = BASE / "continuous_policy_two_stage_torch_observable_recovery_v3"
OLD_TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v2"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v3"
OLD_UNIT = "hepta-two-stage-index3-torch-observable-v2.service"
UNIT = "hepta-two-stage-index3-torch-observable-v3.service"
OLD_STAGE_KEY = "ndu-two-stage-index3-torch-observable-stage-v2"
STAGE_KEY = "ndu-two-stage-index3-torch-observable-stage-v3"
OLD_SCIENCE_KEY = "ndu-two-stage-index3-torch-observable-science-v2"
SCIENCE_KEY = "ndu-two-stage-index3-torch-observable-science-v3"
BODIES = {}
CHECKS = []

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
    raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
    need(pin(raw) == {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "payload pin: " + row["name"])
    return raw

old_delivery_raw = (OLD / "DELIVERY.json").read_bytes()
need(pin(old_delivery_raw) == {"bytes": 25976, "sha256": "4b01dbb2ecfbf19d6a388a8cfac880a61df538063d904c49da9aad0e91541bf5",
     "git_blob": "b81e0c5cab2b12de58c3ed3d4e8211e681bb6252"}, "exact frozen v2 delivery")
old_delivery = json.loads(old_delivery_raw)
prior = {}
for row in old_delivery["files"]:
    raw = (OLD / row["name"]).read_bytes()
    need(pin(raw) == {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "prior file: " + row["name"])
    prior[row["name"]] = raw
need(len(prior) == 37, "all 37 prior frozen payloads")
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
old_expanded = zlib.decompress(old_compressed)
for name, raw in (("compressed", old_compressed), ("expanded", old_expanded)):
    need({k: pin(raw)[k] for k in old_wire[name]} == old_wire[name], "prior wire " + name)
need(zlib.compress(old_expanded, 9) == old_compressed, "prior exact zlib encoding")
old_conf = json.loads(old_expanded)
need(canonical(old_conf) == old_expanded and old_conf["task_root"] == OLD_TASK, "prior expanded canonical identity")
old_payloads = {row["name"]: row for row in old_conf["payloads"]}
need(len(old_payloads) == 21, "prior 21 unique payloads")
old_payload_bytes = {name: decode_payload(row) for name, row in old_payloads.items()}
for name, raw in old_payload_bytes.items():
    need(raw == (OLD / name).read_bytes(), "prior local payload full equality: " + name)
need(old_stage_request["args"][5].encode() == prior["stage.py"], "prior inline stage full equality")

source_pin = add("validate_index3.py", prior["validate_index3.py"])
need(source_pin == old_run["runner"] == {k: old_delivery["source"][k] for k in ("bytes", "sha256", "git_blob")},
     "science exact prior blob")
need(source_pin["git_blob"] == "249b50503347323d5dc9c4c194ac735fbe55c694", "accepted 22-marker source unchanged")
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
stage = one(prior["stage.py"], OLD_TASK, TASK)
stage_pin = add("stage.py", stage)
need(all(x not in launcher for x in (b"--setenv=HOME=", b"--setenv=home=", b"--setenv=CODEX_HOME=")), "reserved environment not assigned")
run = copy.deepcopy(old_run)
run.update(task_root=TASK, unit=UNIT, launcher=launcher_pin, science_input=input_pin)
run_changes = changes(old_run, run)
need({x["path"] for x in run_changes} == {"/task_root", "/unit", "/launcher/sha256", "/launcher/git_blob",
     "/science_input/sha256", "/science_input/git_blob"}, "only six RUN identity and hash leaves")
run_raw = canonical(run)
run_pin = add("RUN.json", run_raw)
need(run["runner"] == source_pin and run["science_resources"] == old_run["science_resources"], "science source and resources unchanged")
need(run["properties"] == old_run["properties"] and run["science_evaluation_schedule"] == old_run["science_evaluation_schedule"], "service and numerical menu unchanged")
need(run["carrier_caps"] == old_run["carrier_caps"] and run["unset_environment"] == old_run["unset_environment"], "carrier caps and environment unchanged")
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
        "previous_v2_pin": pin(old_payload_bytes[name]),
        "previous_v2_whole_bytes_unchanged": raw == old_payload_bytes[name],
        "original_pin": origins[name]["original_pin"],
        "original_whole_bytes_unchanged": origins[name]["original_whole_bytes_unchanged"]})
need(len(manifest) == 21 and sum(x["previous_v2_whole_bytes_unchanged"] for x in manifest) == 18, "18 unchanged v2 payloads")
need(sum(x["original_whole_bytes_unchanged"] for x in manifest) == 17, "17 original inputs/provenance unchanged")
expanded = canonical(conf)
compressed = zlib.compress(expanded, 9)
wire = copy.deepcopy(old_wire)
wire["payload_base64"] = base64.b64encode(compressed).decode()
for name, raw in (("compressed", compressed), ("expanded", expanded)):
    wire[name] = {key: pin(raw)[key] for key in old_wire[name]}
wire_raw = canonical(wire)
need(len(wire_raw) <= 1 << 20 and len(expanded) <= 2 << 20, "original wire and expansion caps")
need(len(stage) <= 32768 and len(launcher) <= 65536 and len(run_raw) <= 32768, "original source and RUN caps")
need(zlib.decompress(base64.b64decode(json.loads(wire_raw)["payload_base64"], validate=True)) == expanded, "new wire inverse exact")
add("STAGE_INPUT.expanded.json", expanded)
add("STAGE_INPUT.json", wire_raw)
stage_request = copy.deepcopy(old_stage_request)
stage_request["args"][5] = stage.decode()
stage_request["args"][7] = stage_pin["sha256"]
stage_request["args"][9] = pin(wire_raw)["sha256"]
stage_request.update(stdin=wire_raw.decode(), idempotency_key=STAGE_KEY)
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
parent_report_raw = (OUT / "history/ROOT_RETIREMENT_REPORT.json").read_bytes()
parent_report = json.loads(parent_report_raw)
need(parent_report["future_original_launch_fenced"] and parent_report["retirement_publication_confirmed"]
     and not parent_report["current_process_quiescence_verified"], "parent-reported fence preserves uncertainty")
need(parent_report["job_id"] == "1a2935c966e-774e-c40f" and parent_report["historical_launch_outcome"] == "unknown", "parent original launch identity")
contract = copy.deepcopy(json.loads(prior["PROCESS.json"]))
contract.update(schema="hepta.two-stage-index3.actual-torch.execution-contract.observable-recovery.v3",
    input=input_pin, stage_source=stage_pin, launcher_source=launcher_pin,
    stage_request=stage_request_pin, science_request=science_request_pin)
contract["science_unit"]["name"] = UNIT
contract["invoked_science_argv"] = [spec["runtime_profile"]["invoked_executable"], "-I", "-B", "-u",
    TASK + "/validate_index3.py", source_pin["sha256"], TASK + "/INPUT.json", input_pin["sha256"], TASK + "/run_01"]
contract["sequence"] = ["ROOT reviews full frozen v3 package and exact v2 delta",
    "ROOT retains original v2 launch_unknown and parent-reported retired_unobserved fence; never replay original request",
    "ROOT may issue only this isolated data STAGE_PROCESS once after review; it executes no science",
    "require normal v3 stage exit 0, complete namespace, environment and all input postimages",
    "ROOT may issue only this frozen SCIENCE_PROCESS once after review and stage gate",
    "require normal scientific exit 0, observed stopped same unit, all seven originals and full manifest",
    "retain failures and prefixes; no automatic retry, budget change, candidate reselection or adoption"]
contract["recovery"] = {"parent_report": pin(parent_report_raw), "previous_v2_delivery": pin(old_delivery_raw),
    "previous_v2_stage_request": pin(prior["STAGE_PROCESS.json"]),
    "old_execution_history_remains_unknown": True, "old_current_process_quiescence_verified": False,
    "original_request_replay_prohibited": True, "new_isolated_data_stage_authorized_by_ROOT": True,
    "child_has_not_independently_observed_retirement": True}
add("PROCESS.json", pretty(contract))
budget = copy.deepcopy(json.loads(prior["BUDGET.json"]))
budget["schema"] = "hepta.two-stage-index3.actual-torch.prepared-budget.observable-recovery.v3"
budget["outer_proposal"]["source_sha256"] = launcher_pin["sha256"]
budget["staging"]["wire_bytes"] = len(wire_raw)
budget["staging"]["expanded_bytes"] = len(expanded)
budget_changes = changes(json.loads(prior["BUDGET.json"]), budget)
need({x["path"] for x in budget_changes} <= {"/schema", "/outer_proposal/source_sha256",
     "/staging/wire_bytes", "/staging/expanded_bytes"}, "no budget limits change")
add("BUDGET.json", pretty(budget))
dependencies = copy.deepcopy(json.loads(prior["DEPENDENCIES.json"]))
dependencies["schema"] = "hepta.index3.observable-recovery-v3.complete-input-pins.v1"
dependencies["staged_payloads"] = manifest
for role, row in dependencies["roles"].items():
    row["path"] = spec["inputs"][role]["path"]
dependencies["previous_v2_delivery"] = pin(old_delivery_raw)
dependencies["previous_v2_stage_request"] = pin(prior["STAGE_PROCESS.json"])
dependencies["previous_v2_science_request"] = pin(prior["SCIENCE_PROCESS.json"])
add("DEPENDENCIES.json", pretty(dependencies))
add("TRANSPORT_ORIGINS.json", pretty({"schema": "hepta.index3.observable-recovery-v3.transport.v1",
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "run": run_pin, "stage": stage_pin,
    "wire": pin(wire_raw), "compressed": pin(compressed), "expanded": pin(expanded), "payloads": manifest,
    "all_original_caps_unchanged": True, "compressed_bytes_embedded_in_wire": True,
    "wire_bytes_embedded_in_stage_request": True}))
for name, before, after in (("LAUNCH.diff", prior["launch.py"], launcher), ("STAGE.diff", prior["stage.py"], stage),
    ("INPUT.diff", prior["INPUT.json"], input_raw), ("RUN.diff", prior["RUN.json"], run_raw),
    ("SCIENCE_PROCESS.diff", prior["SCIENCE_PROCESS.json"], canonical(science_request)),
    ("SOURCE.diff", prior["validate_index3.py"], BODIES["validate_index3.py"])):
    add(name, "".join(difflib.unified_diff(before.decode().splitlines(keepends=True),
        after.decode().splitlines(keepends=True), fromfile="observable_v2/" + name[:-5],
        tofile="observable_recovery_v3/" + name[:-5])).encode())
stage_changes = []
for row in changes(old_stage_request, stage_request):
    if row["path"] in ("/stdin", "/args/5"):
        stage_changes.append({"path": row["path"], "before_full_bytes": pin(row["before"].encode()),
            "after_full_bytes": pin(row["after"].encode()), "exact_contents_available_in_both_frozen_requests": True})
    else:
        stage_changes.append(row)
add("EXACT_EXECUTION_DELTA.json", pretty({"schema": "hepta.index3.observable-recovery-v3.exact-delta.v1",
    "before_delivery": pin(old_delivery_raw), "science_source_exact_whole_bytes_unchanged": source_pin,
    "source_diff_empty": True, "launcher_exact_literal_replacements": [[OLD_TASK, TASK], [OLD_UNIT, UNIT]],
    "stage_exact_literal_replacements": [[OLD_TASK, TASK]], "input_changed_fields": input_changes,
    "run_changed_fields": run_changes, "budget_changed_fields": budget_changes,
    "stage_request_changed_fields": stage_changes, "science_request_changed_fields": changes(old_science_request, science_request),
    "expanded_top_level_changes": changes({k: v for k, v in old_conf.items() if k != "payloads"},
                                        {k: v for k, v in conf.items() if k != "payloads"}),
    "payload_manifest": manifest, "changed_payload_names": sorted(replacement),
    "previous_v2_unchanged_payload_count": 18, "original_inputs_and_provenance_unchanged_count": 17,
    "observability_unchanged": budget["observability"], "HOME_home_CODEX_HOME_not_reassigned": True,
    "project_import_AST_compile_science_H_or_ref_calls": 0}))
add("VERSION_SCOPE.json", pretty({"schema": "hepta.index3.observable-recovery-v3.frozen-identity.v1",
    "state": "FROZEN_PREPARED_NOT_EXECUTED_BY_AUTHOR", "task_root": TASK, "unit": UNIT,
    "stage_key": STAGE_KEY, "science_key": SCIENCE_KEY, "previous_task_root": OLD_TASK, "previous_unit": OLD_UNIT,
    "previous_stage_key": OLD_STAGE_KEY, "previous_science_key": OLD_SCIENCE_KEY,
    "previous_v2_delivery": pin(old_delivery_raw), "previous_v2_publication": "ec6af6b",
    "stage_request": stage_request_pin, "science_request": science_request_pin,
    "scientific_source_same_as_v2": source_pin, "new_identity_does_not_resolve_old_execution_history": True,
    "no_automatic_retry": True, "ROOT_sole_launcher_and_ref_writer": True, "parent_report": pin(parent_report_raw)}))
add("history/observable_v2.DELIVERY.json", old_delivery_raw)
add("history/observable_v2.HISTORY.json", prior["HISTORY.json"])
for name, raw in prior.items():
    if name.startswith("history/") or name.startswith("provenance/accepted_proposal."):
        add(name, raw)
root_observation_pins = {}
for name in ("ROOT_STAGE_OBSERVATIONS.json", "ROOT_STAGE_NATIVE_RECOVERY.json",
             "ROOT_STAGE_NATIVE_STATUS.json", "ROOT_STAGE_NATIVE_FILES.json"):
    raw = (OLD / name).read_bytes()
    root_observation_pins[name] = add("history/observable_v2." + name, raw)
add("HISTORY.json", pretty({"schema": "hepta.index3.observable-recovery-v3.history.v1",
    "previous_v2_delivery": pin(old_delivery_raw), "preserved_original_observations": root_observation_pins,
    "parent_retirement_report": pin(parent_report_raw), "original_launch_outcome": "unknown",
    "original_current_process_quiescence_verified": False, "original_request_never_replayed": True,
    "prior_c1b8_failure_and_import_only_evidence_preserved": True,
    "v3_stage_or_science_executed_by_author": False, "scientific_completion_claimed": False}))
add("PRIOR_V2_PINS.json", pretty({"schema": "hepta.index3.observable-recovery-v3.prior-pins.v1",
    "delivery": pin(old_delivery_raw), "payloads": [{"name": name, **pin(raw)} for name, raw in prior.items()],
    "all_37_whole_original_bytes_verified": True, "previous_frozen_package_not_modified": True}))
add("METADATA_VALIDATION.json", pretty({"schema": "hepta.index3.observable-recovery-v3.byte-validation.v1",
    "all_passed": True, "checks": CHECKS.copy(), "source": source_pin, "input": input_pin,
    "launcher": launcher_pin, "stage": stage_pin, "stage_request": stage_request_pin,
    "science_request": science_request_pin, "wire": pin(wire_raw), "expanded": pin(expanded),
    "wire_headroom_bytes": (1 << 20) - len(wire_raw), "payloads": 21,
    "previous_v2_whole_unchanged": 18, "original_inputs_and_provenance_unchanged": 17,
    "science_execution": False, "project_import_AST_compile": False, "H_calls": 0, "ref_updates": 0}))
for name, raw in BODIES.items():
    path = OUT / name
    need(not path.exists(), "new output only: " + name)
for name, raw in BODIES.items():
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    need(path.read_bytes() == raw, "full written readback: " + name)
need((OLD / "DELIVERY.json").read_bytes() == old_delivery_raw, "old delivery postimage")
for name, raw in prior.items():
    need((OLD / name).read_bytes() == raw, "old frozen postimage: " + name)
print(json.dumps({"all_metadata_checks_passed": True, "files_written": len(BODIES), "checks": len(CHECKS),
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "stage": stage_pin,
    "stage_request": stage_request_pin, "science_request": science_request_pin,
    "wire_bytes": len(wire_raw), "wire_headroom_bytes": (1 << 20) - len(wire_raw),
    "source_execution": False, "H_calls": 0, "ref_updates": 0}, sort_keys=True))
