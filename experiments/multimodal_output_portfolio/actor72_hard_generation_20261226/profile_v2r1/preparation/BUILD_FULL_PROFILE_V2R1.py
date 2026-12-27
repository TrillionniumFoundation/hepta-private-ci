"""Source-only assembly: immutable copies, SHA and AST/compile; no imports of them."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "full_profile_v2r1"
REMOTE = "/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1/full_profile_v2"
CORE_SHA = "eef56d97b8609aeca53e7e8e4eb3f44cf350a1a581480f9ed1172c5bfc7ec4c8"

def raw(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        if f.write(data) != len(data): raise OSError("Metadata short write")
    if path.read_bytes() != data: raise OSError("Source-only readback differs")

def data_expression(node):
    if isinstance(node, ast.Constant): return node.value
    if isinstance(node, ast.Dict):
        return {data_expression(k): data_expression(v) for k, v in zip(node.keys, node.values)}
    if isinstance(node, (ast.Tuple, ast.List)):
        return [data_expression(x) for x in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.LShift):
        return data_expression(node.left) << data_expression(node.right)
    raise ValueError("Only frozen literal metadata and integer shifts")

def assignment(text, name):
    for stmt in ast.parse(text).body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == name:
            return data_expression(stmt.value)
    raise ValueError("Missing literal metadata")

if TARGET.exists(): raise FileExistsError("Full source snapshot is create-only")
core_raw = (ROOT / "SOURCE_PACKET_CORE_V2.json").read_bytes()
if pin(core_raw)["sha256"] != CORE_SHA: raise ValueError("Original mirrored core snapshot")
core = json.loads(core_raw)
source = TARGET / "source"; executor = TARGET / "execution"
science_files = {}
for name, text in core["files"].items():
    data = text.encode()
    if (ROOT / name).read_bytes() != data: raise ValueError("Original core member changed")
    put(source / name, data); science_files[name] = text
new_names = ("actor72_io.py", "a72g_readback.py", "a72_prior_generation.py",
             "a72_consumer.py", "a72_success.py", "run_actor72.py")
for name in new_names:
    data = (ROOT / "execution_draft" / name).read_bytes()
    put(source / "runner" / name, data); science_files["runner/" + name] = data.decode()
note = (ROOT / "EXECUTION_CONTRACT_V2_ZH.md").read_bytes()
put(source / "EXECUTION_CONTRACT_ZH.md", note); science_files["EXECUTION_CONTRACT_ZH.md"] = note.decode()
resources = assignment(science_files["source/a72g_contract.py"], "RESOURCES")
calls = assignment(science_files["source/a72g_contract.py"], "GENERATION_CALLS")
calls.update(input_gate_admission=1, bank_postcheck=1)
if sum(calls.values()) != 1342: raise ValueError("Static original fixed matrix")
protocol = {"schema": "ndu.actor72.hard-profile.protocol.v2", "role_names": ["generate", "consume"],
    "resources": resources, "core_packet": pin(core_raw), "core_members_original": len(core["files"]),
    "new_scientific_runs_at_freeze": 0, "old_Bank_reward_targets_unmodified_and_unused": True,
    "new_target_gate_not_old_Tree_resealing": True,
    "generation_calls": calls, "generation_named_call_total": 1342,
    "generation_capture_count": 2514, "generation_event_count": 322, "generation_frame_count": 2836,
    "consumer_named_call_total": 35, "consumer_capture_count": 72, "consumer_event_count": 2,
    "consumer_frame_count": 74, "generator_trees": {"dynamic_N2": 1, "static_N2": 1},
    "actual_bundles": 44, "actual_payloads": 176, "original_target_file_reads": 8,
    "original_target_file_reads_scope": "first_release_admissions_only",
    "target_integrity_recheck_file_reads": 8, "target_payload_physical_file_reads": 16,
    "accounting_revision": "r1",
    "new_parameter_updates": 0, "new_recursive_NDU_C0_model_VJP_FD": 0,
    "cached_external_CE_derivative_FD_qualification": False,
    "new_owner_parameters": 829287, "actor_parameter_words": 72,
    "normative_extra_units": 3, "normative_unit_price": [1, 2000],
    "original_clock_cap": 52, "new_normative_path_budget": 55,
    "hardware_tariff_calibrated": False, "automatic_adoption": False,
    "only_actual_successful_G_can_supply_C": True,
    "cpu_soft_hard_seconds": {"generate": [186, 187], "consume": [66, 67]},
    "new_scalar_tests_or_random_fixtures": 0}
data = raw(protocol); put(source / "PROTOCOL.json", data); science_files["PROTOCOL.json"] = data.decode()
sf = {name: pin(text.encode()) for name, text in science_files.items()}
sm = raw({"schema": "ndu.actor72.source-manifest.v2", "files": sf})
put(source / "SOURCE_MANIFEST.json", sm); science_files["SOURCE_MANIFEST.json"] = sm.decode()
executor_files = {}
for name in ("actor72_io.py", "a72_success.py", "execute_actor72.py"):
    data = (ROOT / "execution_draft" / name).read_bytes()
    put(executor / name, data); executor_files[name] = data.decode()
plan = {"schema": "ndu.actor72.hard-profile.execution.v2", "profile_root": REMOTE,
        "source_manifest_sha256": pin(sm)["sha256"], "science_entry": "runner/run_actor72.py",
        "role_names": ["generate", "consume"], "resources": resources,
        "python": "/usr/bin/python3.14", "automatic_retry": False,
        "C_requires_successful_G_and_independent_root_publication": True}
data = raw(plan); put(executor / "PLAN.json", data); executor_files["PLAN.json"] = data.decode()
ef = {name: pin(text.encode()) for name, text in executor_files.items()}
em = raw({"schema": "ndu.actor72.executor-manifest.v2", "files": ef})
put(executor / "EXECUTOR_MANIFEST.json", em); executor_files["EXECUTOR_MANIFEST.json"] = em.decode()
def publication(role):
    return {"schema": "ndu.actor72.hard-profile.publication.v2", "commit": "PENDING_ROOT_PUBLICATION",
        "tree": "PENDING_ROOT_TREE", "source_manifest_sha256": pin(sm)["sha256"],
        "executor_manifest_sha256": pin(em)["sha256"],
        "authorize_once": "first_hard_generation_q1" if role == "generate" else "first_cache_consumer_q1",
        "source_full_readback_passed": True, "core_v2_source_mirror_verified": True,
        "new_target_release_contract_reviewed": True, "old_bank_tree_entries_unchanged": True,
        "normative_fees_not_measured_time": True,
        "generation_input_binding_sha256": None if role == "generate" else "PENDING_SUCCESSFUL_G_BINDING_SHA256",
        "automatic_retry": False, "automatic_adoption": False, "new_compile_runs": 0}
def request(role):
    output = "first_hard_generation_q1" if role == "generate" else "first_cache_consumer_q1"
    pub = "ROOT_GENERATION_PUBLICATION.json" if role == "generate" else "ROOT_CONSUMER_PUBLICATION.json"
    args = ["-I", "-B", REMOTE + "/execution/execute_actor72.py", "--role", role,
        "--source", REMOTE + "/source", "--executor", REMOTE + "/execution",
        "--output", REMOTE + "/" + output, "--source-manifest", pin(sm)["sha256"],
        "--executor-manifest", pin(em)["sha256"], "--published-commit", "PENDING_ROOT_PUBLICATION",
        "--publication", REMOTE + "/" + pub, "--publication-sha256", "PENDING_PUBLICATION_SHA256"]
    if role == "consume":
        args += ["--generation-binding", REMOTE + "/ROOT_GENERATION_SUCCESS_BINDING.json",
                 "--generation-binding-sha256", "PENDING_SUCCESSFUL_G_BINDING_SHA256"]
    return {"host": "rog", "executable": "/usr/bin/python3.14", "args": args, "cwd": REMOTE,
        "idempotency_key": "ndu-actor72-" + ("hard-generation" if role == "generate" else "cache-consumer") + "-first-q1-29c216-20261226",
        "timeout_seconds": 300 if role == "generate" else 150,
        "cpu_quota_percent": 100, "memory_max_bytes": 2 << 30, "nice": 15}
binding = {"schema": "ndu.actor72.successful-generation-input.v2", "source_commit": "PENDING_ROOT_PUBLICATION",
    "source_manifest_sha256": pin(sm)["sha256"], "executor_manifest_sha256": pin(em)["sha256"],
    "execution_authorized": True, "generation_root": REMOTE + "/first_hard_generation_q1",
    "generation_job_id": "PENDING_SUCCESSFUL_NORMAL_G_JOB",
    "normal": {name: {"path": REMOTE + "/controls_generation/NORMAL_" + name.upper() + ".original.json",
                      "bytes": "PENDING_ACTUAL_BYTES", "sha256": "PENDING_ACTUAL_SHA256"}
               for name in ("request", "start", "status", "logs")},
    "outer_receipt": {"path": REMOTE + "/first_hard_generation_q1.OUTER_RECEIPT.json",
                      "bytes": "PENDING_ACTUAL_BYTES", "sha256": "PENDING_ACTUAL_SHA256"},
    "outer_archive": {"path": REMOTE + "/first_hard_generation_q1.original.zip",
                      "bytes": "PENDING_ACTUAL_BYTES", "sha256": "PENDING_ACTUAL_SHA256"}}
templates = {"ROOT_GENERATION_PUBLICATION.template.json": raw(publication("generate")).decode(),
    "ROOT_CONSUMER_PUBLICATION.template.json": raw(publication("consume")).decode(),
    "PENDING_GENERATION_REQUEST.json": raw(request("generate")).decode(),
    "PENDING_CONSUMER_REQUEST.json": raw(request("consume")).decode(),
    "ROOT_GENERATION_SUCCESS_BINDING.template.json": raw(binding).decode()}
for name, text in templates.items(): put(TARGET / "templates" / name, text.encode())
ast_rows = []
for group, files in (("source", science_files), ("execution", executor_files)):
    for name, text in files.items():
        if name.endswith(".py"):
            ast.parse(text, filename=group + "/" + name)
            compile(text, group + "/" + name, "exec", dont_inherit=True)
            ast_rows.append({"path": group + "/" + name, **pin(text.encode())})
packet = {"schema": "ndu.actor72.complete-source-packet.v2", "remote_root": REMOTE,
    "science_files": science_files, "executor_files": executor_files, "templates": templates,
    "source_manifest_sha256": pin(sm)["sha256"], "executor_manifest_sha256": pin(em)["sha256"],
    "core_packet_original": pin(core_raw), "core_original_members_unchanged": len(core["files"]),
    "new_scientific_runs": 0, "source_complete_execution_profile": True,
    "accounting_revision": "r1",
    "execution_authorization_present": False}
pr = raw(packet); put(ROOT / "SOURCE_PACKET_FULL_V2R1.json", pr)
static = {"schema": "ndu.actor72.full-source-local-static.v2", "status": "PASSED",
    "packet": pin(pr), "science_members": len(science_files), "executor_members": len(executor_files),
    "core_original_members_unchanged": len(core["files"]), "AST_compile_only": ast_rows,
    "candidate_imports": 0, "new_scientific_calls": 0,
    "generation_static_count": {"calls": 1342, "captures": 2*1342-320+55+94+1,
        "events": 320+2, "frames": 2*1342-320+55+94+1+320+2},
    "consumer_static_count": {"calls": 35, "captures": 35*2+2, "events": 2, "frames": 35*2+4},
    "source_manifest": pin(sm), "executor_manifest": pin(em)}
put(ROOT / "LOCAL_AST_FULL_V2R1.json", raw(static))
print(json.dumps({k: v for k, v in static.items() if k != "AST_compile_only"}, sort_keys=True))
