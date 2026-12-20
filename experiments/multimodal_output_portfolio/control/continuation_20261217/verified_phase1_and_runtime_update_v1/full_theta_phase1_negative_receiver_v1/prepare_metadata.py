"""Static packaging only: read/copy/hash JSON and source bytes. No candidate import."""
import base64
import hashlib
import json
from pathlib import Path

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
HERE = BASE / "full_theta_phase1_negative_receiver_v1"
ORIGINAL = BASE / "full_theta_phase1_restoration_v1"
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1"
UNIT = "hepta-phase1-negative-receiver-v1.service"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def pin(raw, path=None):
    result = {"bytes": len(raw), "sha256": sha(raw),
              "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
    if path is not None:
        result["path"] = str(path)
    return result


def save(name, raw):
    path = HERE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("refuse to overwrite a different prepared artifact: " + name)
    else:
        with path.open("xb") as handle:
            if handle.write(raw) != len(raw):
                raise OSError("incomplete metadata write")
    if path.read_bytes() != raw:
        raise ValueError("metadata readback differs")
    return pin(raw, path)


payloads = []


def stage_file(relative, source):
    raw = Path(source).read_bytes()
    local = save("upload_payload/" + relative, raw)
    target = pin(raw, TASK + "/" + relative)
    payloads.append({"relative": relative, "local": local, "target": target})
    return target


original_raw = (ORIGINAL / "INPUT.json").read_bytes()
original = json.loads(original_raw)
receiver = stage_file("source/receive_negative.py", HERE / "receive_negative.py")
core = stage_file("source/subspace_receiver_core.py", BASE / "full_theta_phase1_subspace_receiver_core_v1/subspace_receiver_core.py")
rational = stage_file("source/receive_rational.py", BASE / "full_theta_rational_receiver_v1/receive_rational.py")
media = stage_file("inputs/media_result.original.json", BASE / "full_theta_media_receiver_v1/actual_one/RESULT.json")
media_execution = stage_file("inputs/media_execution.original.json", BASE / "full_theta_media_receiver_v1/ROOT_EXECUTION_ORIGINALS.json")
old_acceptance = stage_file("inputs/old_media_acceptance.original.json", ORIGINAL / "ROOT_MEDIA_ACCEPTANCE.original.json")
observations = []
for name in ("phase1_science_status6", "phase1_science_read1", "phase1_science_read2",
             "phase1_science_read3", "phase1_science_read4"):
    observations.append(stage_file("inputs/" + name + ".original.json", ORIGINAL / "observations" / (name + ".json")))
for name in ("ROOT_SCIENCE_REQUEST", "ROOT_SCIENCE_START"):
    observations.append(stage_file("inputs/" + name + ".original.json", ORIGINAL / (name + ".json")))
old_manifest_local = BASE / "full_theta_recursive_actual_v1/actual_one/ARTIFACT_MANIFEST.json"
old_manifest_remote = str(Path(original["baseline_assessment"]["path"]).parent.parent / "ARTIFACT_MANIFEST.json")
bank_local = BASE / "neural_media_original_bank_reception_v1/bank_01/BANK_MANIFEST.json"
bank = json.loads(bank_local.read_bytes())
train = [packet for packet in bank["packets"] if packet["split"] == "train"]
texts = [{"path": original["bank_root"] + "/" + packet["targets"][0]["name"],
          "bytes": packet["targets"][0]["bytes"], "sha256": packet["targets"][0]["sha256"]} for packet in train]
manifest_local = ORIGINAL / "actual_one/ARTIFACT_MANIFEST.json"
manifest_remote = original["science_output"] + "/ARTIFACT_MANIFEST.json"
spec = {
    "schema": "phase-I-negative-result-data-input.v1",
    "prepared_statically": True,
    "execution_authority": "ROOT-only-reviewed-data-reception",
    "original_science_reexecution_authorized": False,
    "receiver_source": receiver,
    "data_core": core,
    "rational_receiver": rational,
    "output_root": TASK + "/actual_one",
    "runtime": {"python_executable": original["runtime"]["python_executable"]["path"],
                "python_version": [int(x) for x in original["runtime"]["python_version"].split(".")],
                "original_interpreter_file_pin": original["runtime"]["python_executable"],
                "carrier": {"memory_max_bytes": 1073741824, "memory_swap_max_bytes": 0,
                            "cpu_quota_percent": 100, "affinity": [0], "nice": 15}},
    "producer": {"actual_root": original["science_output"],
                 "manifest": pin(manifest_local.read_bytes(), manifest_remote),
                 "input": pin(original_raw, original["task_root"] + "/INPUT.json"),
                 "sources": original["sources"],
                 "normal_observation_pins": observations,
                 "terminal_observation": observations[0],
                 "original_job_id": "1a295681260-d253-ed9",
                 "original_request_digest": "070dc18123d29944db3ddb548b67748b8dd86afc461d3872a695db4498c01b7c"},
    "references": {"original_manifest": pin(old_manifest_local.read_bytes(), old_manifest_remote),
                   "media_receipt": media, "media_execution": media_execution,
                   "normal_observation_pins": [media_execution, old_acceptance],
                   "bank_manifest": original["bank_manifest"],
                   "baseline_checkpoint": original["checkpoint"],
                   "baseline_assessment": original["baseline_assessment"],
                   "baseline_trees": original["baseline_trees"],
                   "original_bundle": original["original_bundle"],
                   "train_text_targets": texts},
    "budget": json.loads((HERE / "WORK_BUDGET.json").read_bytes()),
    "scope": "saved complete original files only; conditional exact-media inheritance; actual negative decision",
}
input_raw = encoded(spec)
input_local = save("INPUT.json", input_raw)
input_remote = stage_file("INPUT.json", HERE / "INPUT.json")
template = json.loads((ORIGINAL / "ROOT_SCIENCE_REQUEST.json").read_bytes())
args = list(template["args"])
for i, value in enumerate(args):
    if value.startswith("--unit="):
        args[i] = "--unit=" + UNIT
    elif value.startswith("--description="):
        args[i] = "--description=hepta-phase1-negative-data:" + receiver["sha256"] + ":" + input_remote["sha256"]
    elif value.startswith("--working-directory="):
        args[i] = "--working-directory=" + TASK
    elif value == "--property=RuntimeMaxSec=255s":
        args[i] = "--property=RuntimeMaxSec=110s"
    elif value.startswith("--setenv=TMPDIR="):
        args[i] = "--setenv=TMPDIR=" + TASK + "/tmp"
    elif value == original["task_root"] + "/source/run_restoration.py":
        args[i] = TASK + "/source/receive_negative.py"
    elif value == original["task_root"] + "/INPUT.json":
        args[i] = TASK + "/INPUT.json"
    elif value == sha(original_raw):
        args[i] = sha(input_raw)
if any(value.startswith(("--setenv=HOME=", "--setenv=home=", "--setenv=CODEX_HOME=")) for value in args):
    raise ValueError("no protected home environment overwrite")
process = {**template, "args": args, "cwd": TASK,
           "idempotency_key": "ndu-phase1-negative-receiver-data-v1", "timeout_seconds": 125}
save("PROCESS.json", encoded(process))
save("STAGE_FILES.json", encoded({"schema": "phase-I-negative-data-stage-files.v1", "task": TASK,
                                   "files": payloads, "file_count": len(payloads),
                                   "bytes": sum(row["target"]["bytes"] for row in payloads)}))
wire = {"schema": "phase-I-negative-data-stage-input.v1", "task": TASK, "files": []}
for row in payloads:
    raw = Path(row["local"]["path"]).read_bytes()
    wire["files"].append({"relative": row["relative"], "bytes": len(raw), "sha256": sha(raw),
                          "base64": base64.b64encode(raw).decode("ascii")})
wire_raw = encoded(wire)
wire_pin = save("STAGE_INPUT.json", wire_raw)
save("PREPARATION_RECEIPT.json", encoded({"schema": "phase-I-negative-data-static-packaging.v1",
     "candidate_imports_or_executions": 0, "science_or_codec_runs": 0,
     "receiver_source": receiver, "input_local": input_local, "input_remote": input_remote,
     "staging_wire": wire_pin, "staged_file_count": len(payloads),
     "staged_bytes": sum(row["target"]["bytes"] for row in payloads),
     "original_process_template": pin((ORIGINAL / "ROOT_SCIENCE_REQUEST.json").read_bytes()),
     "original_scientific_sources_modified": False, "original_bytes_modified": False}))
print(json.dumps({"normal_metadata_only": True, "input": input_remote,
                  "wire": wire_pin, "payload_files": len(payloads),
                  "payload_bytes": sum(row["target"]["bytes"] for row in payloads)}, sort_keys=True))
