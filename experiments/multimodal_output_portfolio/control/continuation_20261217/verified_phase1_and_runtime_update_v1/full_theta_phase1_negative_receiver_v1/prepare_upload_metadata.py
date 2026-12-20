"""Prepare exact upload/staging JSON requests. No external API or receiver execution."""
import base64
import hashlib
import json
from pathlib import Path

HERE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_negative_receiver_v1")
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1"
DESTINATION = TASK + ".STAGE_INPUT.json"
UPLOAD_ID = "ndu-phase1-negative-receiver-wire-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    path = HERE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("different prepared upload metadata already exists")
    else:
        with path.open("xb") as handle:
            if handle.write(raw) != len(raw):
                raise OSError("incomplete metadata write")
    if path.read_bytes() != raw:
        raise ValueError("metadata full readback mismatch")
    return {"file": name, **pin(raw)}


wire = (HERE / "STAGE_INPUT.json").read_bytes()
if len(wire) != 834069 or sha(wire) != "90b3f8a6fe6356cdab3377b94df1a7b9d0885080eac9053a61da7abb279d55fd":
    raise ValueError("frozen wire identity changed")
chunks, restored = [], bytearray()
for index, offset in enumerate(range(0, len(wire), 65536)):
    raw = wire[offset:offset + 65536]
    request = {"action": "chunk", "host": "desktop", "path": DESTINATION,
               "upload_id": UPLOAD_ID, "expected_version": "absent", "offset": offset,
               "data_base64": base64.b64encode(raw).decode("ascii")}
    request_pin = save("upload/CHUNK_%02d.json" % index, request)
    decoded = base64.b64decode(request["data_base64"], validate=True)
    if decoded != raw:
        raise ValueError("chunk roundtrip mismatch")
    restored.extend(decoded)
    chunks.append({"index": index, "offset": offset, "decoded": pin(raw), "request": request_pin})
if bytes(restored) != wire:
    raise ValueError("whole chunk concatenation differs")
commit = save("upload/COMMIT.json", {"action": "commit", "host": "desktop", "path": DESTINATION,
              "upload_id": UPLOAD_ID, "expected_version": "absent", "size": len(wire), "sha256": sha(wire)})
info = save("upload/FILE_INFO.json", {"host": "desktop", "path": DESTINATION})
plan = {"schema": "phase-I-negative-receiver-binary-upload.v1", "prepared_statically": True,
        "ROOT_sole_dispatcher": True, "wire": pin(wire), "remote_path": DESTINATION,
        "upload_id": UPLOAD_ID, "expected_version": "absent", "chunk_bytes": 65536,
        "chunk_count": len(chunks), "chunks": chunks, "commit_request": commit,
        "file_info_request": info, "no_automatic_retry_or_abort": True,
        "normal_commit_and_full_file_info_required_before_stage": True,
        "required_post_commit": {"bytes": len(wire), "sha256": sha(wire), "link_count": 1,
                                  "nonempty_version": True, "regular_file": True},
        "stage_and_receiver_not_started_by_upload": True}
save("BINARY_UPLOAD_PLAN.json", plan)
stage_raw = (HERE / "stage.py").read_bytes()
python = json.loads((HERE / "INPUT.json").read_bytes())["runtime"]["python_executable"]
stage_process = {"host": "desktop", "executable": python, "args": ["-I", "-B", "-c", stage_raw.decode("utf-8")],
                 "cwd": "/home/qian-qi/HeptaRuntimeTasks", "env": {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                 "stdin": "", "idempotency_key": "ndu-phase1-negative-receiver-stage-v1",
                 "cpu_quota_percent": 100, "memory_max_bytes": 134217728, "nice": 15, "timeout_seconds": 35}
save("STAGE_PROCESS.json", stage_process)
save("STAGE_SOURCE_PIN.json", {"source": pin(stage_raw), "wire": pin(wire),
     "scientific_or_receiver_execution": False, "prepared_only": True,
     "work_cpu_seconds": 5, "work_wall_seconds": 20, "cpu_soft": 8, "cpu_hard": 9,
     "alarm_seconds": 30, "outer_timeout_seconds": 35})
print(json.dumps({"normal_metadata_only": True, "upload_chunks": len(chunks),
                  "wire": pin(wire), "stage_source": pin(stage_raw)}, sort_keys=True))
