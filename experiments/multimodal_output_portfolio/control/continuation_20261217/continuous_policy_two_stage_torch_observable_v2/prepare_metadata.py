"""Byte-only assembly of the accepted observable-v2 package; executes no source."""
from pathlib import Path
import base64
import copy
import difflib
import hashlib
import json
import zlib

OUT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_two_stage_torch_observable_v2")
OLD = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/promise_child_reset_recovery_v1")
PROP = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/torch_index3_observability_proposal_v2")
REC = OUT / "RECOVERY"
WRITTEN = {}

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def put(name, raw):
    path = OUT / name
    assert not path.exists(), ("existing preparation output", name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    assert path.read_bytes() == raw
    WRITTEN[name] = pin(raw)
    return WRITTEN[name]

def replace_one(raw, before, after):
    before, after = before.encode(), after.encode()
    assert raw.count(before) == 1, before
    result = raw.replace(before, after, 1)
    assert result.count(after) == 1 and result.replace(after, before, 1) == raw
    return result

def json_changed(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        assert set(a) == set(b), ("changed key namespace", prefix)
        result = []
        for key in a:
            result += json_changed(a[key], b[key], prefix + "/" + key)
        return result
    if isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), ("changed list length", prefix)
        result = []
        for index, (x, y) in enumerate(zip(a, b)):
            result += json_changed(x, y, prefix + "/" + str(index))
        return result
    return [] if a == b else [{"path": prefix, "before": a, "after": b}]

old_delivery_raw = (REC / "OLD_DELIVERY.json").read_bytes()
assert pin(old_delivery_raw)["git_blob"] == "1ade773c2c2525bd721aafeabb7e904d41fcaca9"
old_delivery = json.loads(old_delivery_raw)
old_contract = json.loads((REC / "OLD_PROCESS.json").read_bytes())
old_science_raw = (REC / "OLD_SCIENCE_PROCESS.json").read_bytes()
old_science = json.loads(old_science_raw)
old_stage_raw = (REC / "OLD_STAGE_PROCESS.json").read_bytes()
old_stage = json.loads(old_stage_raw)
for name in ("PROCESS.json", "SCIENCE_PROCESS.json", "BUDGET.json", "DEPENDENCIES.json",
             "DESKTOP_PYTHON_OBSERVATION.json", "DESKTOP_CHECKPOINT_OBSERVATION.json"):
    expected = next(x for x in old_delivery["files"] if x["name"] == name)
    assert pin((REC / ("OLD_" + name)).read_bytes()) == {k: expected[k] for k in ("bytes", "sha256", "git_blob")}
assert pin(old_stage_raw) == old_contract["stage_request"]
assert pin(old_science_raw) == old_contract["science_request"]
scope = json.loads((PROP / "VERSION_SCOPE.json").read_bytes())
preserved = json.loads((PROP / "PRESERVED_CONTRACT.json").read_bytes())
delta = json.loads((PROP / "EXACT_DELTA.json").read_bytes())
new_task, new_unit = scope["proposed_task_root"], scope["proposed_unit"]
old_input_raw = (OLD / "original_torch_payloads/INPUT.json").read_bytes()
old_input = json.loads(old_input_raw)
old_run_raw = (OLD / "original_torch_payloads/RUN.json").read_bytes()
old_run = json.loads(old_run_raw)
old_task, old_unit = old_run["task_root"], old_run["unit"]
assert new_task != old_task and new_unit != old_unit
assert old_science["stdin"].encode() == old_run_raw and canonical(old_run) == old_run_raw
old_wire_raw = old_stage["stdin"].encode()
old_wire = json.loads(old_wire_raw)
old_compressed = base64.b64decode(old_wire["payload_base64"], validate=True)
old_expanded = zlib.decompress(old_compressed)
assert old_expanded == (OLD / "torch_stage_expanded.metadata.json").read_bytes()
assert zlib.compress(old_expanded, 9) == old_compressed
old_conf = json.loads(old_expanded)
assert canonical(old_conf) == old_expanded
assert old_conf["task_root"] == old_task
old_payloads = {row["name"]: row for row in old_conf["payloads"]}
assert len(old_payloads) == 21
for name, row in old_payloads.items():
    raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
    assert raw == (OLD / "original_torch_payloads" / name).read_bytes()
    assert pin(raw) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}

old_source = (OLD / "original_torch_payloads/validate_index3.py").read_bytes()
source = (PROP / "validate_index3.observability_v2.py").read_bytes()
assert pin(old_source) == scope["original_source"] == delta["original"]
assert pin(source) == scope["proposed_source"] == delta["proposed"] == preserved["new_source"]
reverse = source.decode()
for edit in reversed(delta["edits"]):
    assert reverse.count(edit["after"]) == 1
    reverse = reverse.replace(edit["after"], edit["before"], 1)
assert reverse.encode() == old_source
assert len(preserved["unchanged_complete_top_level_text_regions"]) == 28
assert delta["maximum_stage_calls_on_success"] == preserved["source_stages"] == 22
source_pin = put("validate_index3.py", source)

spec = copy.deepcopy(old_input)
spec["source_sha256"] = source_pin["sha256"]
for row in spec["inputs"].values():
    assert row["path"].startswith(old_task + "/")
    row["path"] = new_task + row["path"][len(old_task):]
assert spec["runtime_profile"] == old_input["runtime_profile"] == preserved["runtime_profile"]
assert spec["candidate_origin"] == old_input["candidate_origin"] == preserved["original_candidate_origin"]
input_raw = pretty(spec)
input_pin = put("INPUT.json", input_raw)
assert pretty(old_input) == old_input_raw
input_changes = json_changed(old_input, spec)
assert {x["path"] for x in input_changes} == {"/source_sha256"} | {"/inputs/" + role + "/path" for role in spec["inputs"]}

old_launcher = (OLD / "original_torch_payloads/launch.py").read_bytes()
assert pin(old_launcher) == old_run["launcher"]
launcher = replace_one(old_launcher, old_task, new_task)
launcher = replace_one(launcher, old_unit, new_unit)
assert launcher.replace(new_task.encode(), old_task.encode(), 1).replace(new_unit.encode(), old_unit.encode(), 1) == old_launcher
assert b"--setenv=HOME=" not in launcher and b"--setenv=home=" not in launcher and b"--setenv=CODEX_HOME=" not in launcher
launcher_pin = put("launch.py", launcher)
old_stage_source = (REC / "OLD_STAGE_SOURCE.py").read_bytes()
assert pin(old_stage_source) == old_contract["stage_source"]
assert old_stage["args"][5].encode() == old_stage_source
stage = replace_one(old_stage_source, old_task, new_task)
stage_pin = put("stage.py", stage)

run = copy.deepcopy(old_run)
run.update(task_root=new_task, unit=new_unit, runner=source_pin, science_input=input_pin, launcher=launcher_pin)
assert run["science_resources"] == preserved["science_resources"] == old_run["science_resources"]
assert run["science_evaluation_schedule"] == preserved["science_evaluation_schedule"] == old_run["science_evaluation_schedule"]
assert run["properties"] == preserved["service_properties"] == old_run["properties"]
assert run["carrier_caps"] == preserved["original_carrier_caps"] == old_run["carrier_caps"]
assert run["outer_h_timeout_seconds"] == preserved["outer_h_timeout_seconds"] == 120
run_raw = canonical(run)
run_pin = put("RUN.json", run_raw)

replacement = {"INPUT.json": input_raw, "RUN.json": run_raw, "launch.py": launcher, "validate_index3.py": source}
conf = copy.deepcopy(old_conf)
conf.update(task_root=new_task, runner=source_pin, science_input=input_pin)
manifest = []
for row in conf["payloads"]:
    name = row["name"]
    if name in replacement:
        assert row["encoding"] == "utf-8"
        raw = replacement[name]
        row.update(content=raw.decode(), **pin(raw))
    else:
        raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
        put(name, raw)
    manifest.append({"name": name, "remote_path": new_task + "/" + name, **pin(raw),
                     "original_pin": {k: old_payloads[name][k] for k in ("bytes", "sha256", "git_blob")},
                     "original_whole_bytes_unchanged": name not in replacement})
assert len(manifest) == 21 and sum(x["original_whole_bytes_unchanged"] for x in manifest) == 17
expanded = canonical(conf)
compressed = zlib.compress(expanded, 9)
wire = copy.deepcopy(old_wire)
wire["payload_base64"] = base64.b64encode(compressed).decode()
for name, raw in (("compressed", compressed), ("expanded", expanded)):
    wire[name] = {key: pin(raw)[key] for key in old_wire[name]}
wire_raw = canonical(wire)
assert len(wire_raw) <= 1 << 20 and len(expanded) <= 2 << 20
assert len(source) <= 65536 and len(stage) <= 32768 and len(run_raw) <= 32768
assert zlib.decompress(base64.b64decode(json.loads(wire_raw)["payload_base64"], validate=True)) == expanded
put("STAGE_INPUT.expanded.json", expanded)
put("STAGE_INPUT.json", wire_raw)

stage_request = copy.deepcopy(old_stage)
stage_request["args"][5] = stage.decode()
stage_request["args"][stage_request["args"].index("--source-sha256") + 1] = stage_pin["sha256"]
stage_request["args"][stage_request["args"].index("--input-sha256") + 1] = pin(wire_raw)["sha256"]
stage_request["stdin"] = wire_raw.decode()
stage_request["idempotency_key"] = scope["proposed_stage_key"]
assert {k: v for k, v in stage_request.items() if k not in ("args", "stdin", "idempotency_key")} == {k: v for k, v in old_stage.items() if k not in ("args", "stdin", "idempotency_key")}
stage_request_pin = put("STAGE_PROCESS.json", canonical(stage_request))

science_request = copy.deepcopy(old_science)
science_request["args"][4] = new_task + "/launch.py"
science_request["args"][science_request["args"].index("--source-sha256") + 1] = launcher_pin["sha256"]
science_request["args"][science_request["args"].index("--input-sha256") + 1] = run_pin["sha256"]
science_request.update(stdin=run_raw.decode(), cwd=new_task, idempotency_key=scope["proposed_science_key"])
assert {k: v for k, v in science_request.items() if k not in ("args", "stdin", "cwd", "idempotency_key")} == {k: v for k, v in old_science.items() if k not in ("args", "stdin", "cwd", "idempotency_key")}
science_request_pin = put("SCIENCE_PROCESS.json", canonical(science_request))
assert stage_request["idempotency_key"] != old_stage["idempotency_key"]
assert science_request["idempotency_key"] != old_science["idempotency_key"]

contract = copy.deepcopy(old_contract)
contract.update(schema="hepta.two-stage-index3.actual-torch.execution-contract.observable.v2",
                source=source_pin, input=input_pin, stage_source=stage_pin, launcher_source=launcher_pin,
                stage_request=stage_request_pin, science_request=science_request_pin)
contract["science_unit"]["name"] = new_unit
contract["invoked_science_argv"] = [spec["runtime_profile"]["invoked_executable"], "-I", "-B", "-u",
    new_task + "/validate_index3.py", source_pin["sha256"], new_task + "/INPUT.json", input_pin["sha256"], new_task + "/run_01"]
contract["accepted_observability_proposal"] = {"source": scope["proposed_source"], "version_scope": pin((PROP / "VERSION_SCOPE.json").read_bytes())}
contract["old_failure_preserved"] = True
contract["original_scientific_menu_and_budget_unchanged"] = True
contract["execution_identity_is_new"] = True
contract["ROOT_reported_T_normal_terminal"] = {"operation_id": "1a293377fff-774e-c30e", "report": "ROOT message: normal exit 0 and stopped; author issued no independent H observation."}
put("PROCESS.json", pretty(contract))

budget = json.loads((REC / "OLD_BUDGET.json").read_bytes())
budget["schema"] = "hepta.two-stage-index3.actual-torch.prepared-budget.observable.v2"
budget["source"] = {**source_pin, "lines": len(source.splitlines())}
budget["outer_proposal"]["source_sha256"] = launcher_pin["sha256"]
budget["staging"]["wire_bytes"] = len(wire_raw)
budget["staging"]["expanded_bytes"] = len(expanded)
budget["observability"] = {"schema": scope["observability_schema"], "success_stage_calls": 22,
    "stage_call_cap": 32, "one_record_bytes_cap": 1024, "total_stage_stdout_bytes_cap": 16384,
    "counts_against_original_CPU_wall_and_carrier_stdout_limits": True,
    "new_model_or_solver_calls": 0, "new_signal_timers_or_budget_resets": 0}
put("BUDGET.json", pretty(budget))
dependencies = {"schema": "hepta.index3.observable-v2.complete-input-pins.v1",
    "runtime_profile_unchanged": spec["runtime_profile"],
    "checkpoint_source_unchanged": {"path": conf["checkpoint_source"], **conf["checkpoint_pin"]},
    "roles": {}, "staged_payloads": manifest,
    "original_delivery": pin(old_delivery_raw), "original_stage_request": pin(old_stage_raw),
    "original_science_request": pin(old_science_raw), "checkpoint_not_downloaded_or_created_by_author": True}
for role, row in spec["inputs"].items():
    relative = row["path"][len(new_task) + 1:]
    dependencies["roles"][role] = {**row, "git_blob": None if role == "checkpoint" else old_payloads[relative]["git_blob"]}
put("DEPENDENCIES.json", pretty(dependencies))
put("TRANSPORT_ORIGINS.json", pretty({"schema": "hepta.index3.observable-v2.transport.v1",
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "run": run_pin, "stage": stage_pin,
    "wire": pin(wire_raw), "compressed": pin(compressed), "expanded": pin(expanded),
    "payloads": manifest, "all_original_caps_unchanged": True,
    "compressed_bytes_embedded_in_wire": True, "wire_bytes_embedded_in_stage_request": True}))

for name, before, after in (("LAUNCH.diff", old_launcher, launcher), ("STAGE.diff", old_stage_source, stage),
                           ("INPUT.diff", old_input_raw, input_raw), ("RUN.diff", old_run_raw, run_raw),
                           ("SCIENCE_PROCESS.diff", old_science_raw, canonical(science_request))):
    diff = "".join(difflib.unified_diff(before.decode().splitlines(keepends=True),
        after.decode().splitlines(keepends=True), fromfile="original/" + name[:-5], tofile="observable_v2/" + name[:-5]))
    put(name, diff.encode())
put("SOURCE.diff", (PROP / "SOURCE.diff").read_bytes())
put("EXACT_EXECUTION_DELTA.json", pretty({"schema": "hepta.index3.observable-v2.execution-text-delta.v1",
    "source_exact_accepted_blob": source_pin, "source_inverse_restores_original": True,
    "original_source": pin(old_source), "unchanged_top_level_regions_in_accepted_contract": 28,
    "launcher_only_task_and_unit_literals": True, "stage_only_task_literal": True,
    "input_changed_fields": input_changes, "run_changed_fields": json_changed(old_run, run),
    "stage_request_fixed_nonpayload_fields_unchanged": True,
    "science_request_fixed_nonidentity_nonpayload_fields_unchanged": True,
    "all_17_noncarrier_payloads_unchanged": True,
    "HOME_home_CODEX_HOME_not_reassigned": True, "science_AST_import_compile_or_execution": False}))
for name in ("VERSION_SCOPE.json", "PRESERVED_CONTRACT.json", "EXACT_DELTA.json", "EVIDENCE_PINS.json", "REVIEW_ZH.md"):
    put("provenance/accepted_proposal." + name, (PROP / name).read_bytes())
put("VERSION_SCOPE.json", pretty({"schema": "hepta.index3.observable-v2.frozen-execution-identity.v1",
    "state": "FROZEN_PREPARED_NOT_EXECUTED_BY_AUTHOR", "accepted_version_scope": pin((PROP / "VERSION_SCOPE.json").read_bytes()),
    "task_root": new_task, "unit": new_unit, "stage_key": stage_request["idempotency_key"],
    "science_key": science_request["idempotency_key"], "original_task_root": old_task, "original_unit": old_unit,
    "old_task_or_run_01_never_reused": True, "old_failure_never_replaced": True,
    "no_automatic_retries": True, "ROOT_sole_launcher_and_ref_writer": True,
    "stage_request": stage_request_pin, "science_request": science_request_pin}))
history_origins = [
    ("c1b8.science.stdout.txt", OLD / "b1e6e1ec0392be9db1cb0c3760925cdc7417e6e1.txt", "b1e6e1ec0392be9db1cb0c3760925cdc7417e6e1"),
    ("c1b8.carrier.RECEIPT.json", OLD / "d2c55adff1eb106d801e9c8469cca54ee8d9b88c.txt", "d2c55adff1eb106d801e9c8469cca54ee8d9b88c"),
    ("import_only.ROOT_NORMAL.json", PROP.parent / "torch_import_only_profile_v1/ROOT_NORMAL.json", "d365f16fcb33afdc4b78531edb0809a938ff61c1"),
    ("import_only.STDOUT.actual.txt", PROP.parent / "torch_import_only_profile_v1/STDOUT.actual.txt", "a18f79b1d685f7281f6f0a3b3f734374f823406a"),
    ("import_only.STDERR.actual.txt", PROP.parent / "torch_import_only_profile_v1/STDERR.actual.txt", "9f1b09e0f5bf50197e92b49a98dd22cb5033f09e")]
for name, origin, expected_blob in history_origins:
    raw = origin.read_bytes()
    assert pin(raw)["git_blob"] == expected_blob
    put("history/" + name, raw)
put("HISTORY.json", pretty({"schema": "hepta.index3.observable-v2.preparation-history.v1",
    "events": [
        {"kind": "prior_batch11_file_write_aborted_before_dispatch", "no_source_read_credit": True, "selection_git_blob": "8b439f3b58e7fcb95a047899e3be2b4fdf7a0f4e"},
        {"kind": "large_original_expanded_JSON_read_truncated", "chunk_id": "2a93a0", "read_credit": False,
         "resolution": "Complete bytes verified by decoded original wire and all 21 payload pins in cb6d50; executable source separately read in bounded complete chunks."},
        {"kind": "historical_failure_read_aborted_before_dispatch", "read_credit": False,
         "resolution": "Original bytes preserved with exact immutable pins in history/; no new scientific run."}],
    "old_failure_originals_unchanged": True, "no_science_code_or_AST_or_import_or_compile": True,
    "H_calls": 0, "Git_ref_calls": 0, "automatic_retries": 0}))
put("PREPARATION.json", pretty({"schema": "hepta.index3.observable-v2.byte-assembly.v1",
    "state": "COMPLETE_STATIC_BYTE_ASSEMBLY_NOT_EXECUTED", "prepared_files_before_this_record": WRITTEN.copy(),
    "source_science_execution": False, "AST_compile_import": False, "H_calls": 0, "Git_ref_calls": 0,
    "wire_bytes": len(wire_raw), "original_wire_cap": 1 << 20, "expanded_bytes": len(expanded),
    "new_source_bytes": len(source), "unchanged_scientific_functions": 28, "stage_records": 22,
    "staged_payload_count": 21, "unchanged_payload_count": 17,
    "original_failure_preserved": True, "new_version_identity_from_accepted_scope": True,
    "all_original_budget_caps_unchanged": True}))
print(json.dumps({"all_metadata_checks_passed": True, "prepared_files": len(WRITTEN),
    "source": source_pin, "input": input_pin, "launcher": launcher_pin, "stage": stage_pin,
    "stage_request": stage_request_pin, "science_request": science_request_pin,
    "wire_bytes": len(wire_raw), "wire_cap": 1 << 20, "science_executed": False}, sort_keys=True))
