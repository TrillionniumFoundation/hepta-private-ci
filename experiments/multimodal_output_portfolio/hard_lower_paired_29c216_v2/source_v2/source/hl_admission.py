"""Source, normal and environment admission before candidate import/entry."""
from pathlib import Path
import hashlib
import json
import os
import platform
import struct
import sys
import zipfile
import hl_contract as C
from hl_io import read, load_pin, source_map, sha, pin_bytes, unwrap_tool


def configure(root):
    root = Path(root)
    names = ("source", "dependencies/lower/source", "dependencies/shared", "dependencies/direct",
             "dependencies/base/runner", "dependencies/base/research", "dependencies/base/core",
             "dependencies/base/vendor")
    for name in reversed(names): sys.path.insert(0, str(root / name))
    sys.dont_write_bytecode = True


def normal(status_raw, logs_raw, job, *, representation):
    """Parse the declared original representation without rewriting its bytes."""
    originals = tuple(json.loads(raw) for raw in (status_raw, logs_raw))
    if representation == "tool-envelope":
        status, logs = tuple(unwrap_tool(value) for value in originals)
    elif representation == "flat-json":
        if any(type(value) is not dict or "job_id" not in value
               or any(k in value for k in ("content", "structuredContent", "isError"))
               for value in originals):
            raise ValueError("These pinned originals are flat normal JSON, not tool envelopes")
        status, logs = originals
    else:
        raise ValueError("Original normal representation must be explicitly declared")
    if (status.get("job_id") != job or logs.get("job_id") != job or status.get("state") != "succeeded"
            or status.get("exit_code") != 0 or status.get("output_complete") is not True
            or status.get("output_durable") is not True or status.get("timed_out") is not False
            or status.get("cancelled") is not False or status.get("automatic_retry") is not False):
        raise ValueError("Original successful complete non-retried normal")
    streams = {}
    for name in ("stdout", "stderr"):
        item = logs[name]; raw = bytes.fromhex(item["bytes_hex"])
        if (item["offset"] != 0 or item["next_offset"] != len(raw) or item["size"] != len(raw)
                or item["eof"] is not True or item["text"].encode("utf8") != raw
                or status["log_bytes"][name] != {"seen": len(raw), "stored": len(raw)}
                or status["log_synced"][name] is not True or status["log_truncated"][name] is not False
                or status["log_errors"][name] is not None):
            raise ValueError("Complete original normal streams, not an excerpt")
        streams[name] = {**pin_bytes(raw), "raw": raw}
    return {"job_id": job, "status": status, "streams": streams}


def prerequisites(root):
    root = Path(root); reports = {}
    for arm in ("joint", "direct"):
        directory = root / "provenance" / (arm + "_normal")
        declaration = json.loads(read(directory / "ROOT_ADMISSION.json")[0])
        expected_schema = ("ndu.mm4-supervised.root-actual-normal-readback.v1" if arm == "joint"
                           else "ndu.mm4-direct.root-original-normal-readback.v1")
        if declaration.get("schema") != expected_schema:
            raise ValueError("The two historical admissions have distinct original schemas")
        summaries = []
        for row in declaration["rows"]:
            label = row["label"]
            sraw, spin = read(directory / (label + "_STATUS_001.original.json"))
            lraw, lpin = read(directory / (label + "_LOGS_001.original.json"))
            if spin != {k: row["status"][k] for k in ("bytes", "sha256")} or lpin != {k: row["logs"][k] for k in ("bytes", "sha256")}:
                raise ValueError("Pinned full previous normal originals")
            value = normal(sraw, lraw, row["job_id"], representation="tool-envelope")
            original_streams = row["script_streams"] if arm == "joint" else row["streams"]
            for name in ("stdout", "stderr"):
                raw, pin = read(directory / (label + "." + name + ".original"))
                if raw != value["streams"][name]["raw"] or pin != {k: original_streams[name][k] for k in ("bytes", "sha256")}:
                    raise ValueError("Prior raw stream original")
            summaries.append({"job_id": row["job_id"], "label": label,
                "status": spin, "logs": lpin, "historical_evidence": (
                    row["full_archive_identity"] if arm == "joint" else row["final_original_return"]),
                "root_original_scope": declaration["scope"]})
        if len(summaries) != 2: raise ValueError("Original science and independent reader normals")
        reports[arm] = summaries

    p = root / "provenance/lower_pure_actual"
    expected = json.loads(read(p / "PINS.json")[0])
    originals = {name: read(p / name, C.FILE_CAP, pin)[0] for name, pin in expected.items()}
    receipt = json.loads(originals["fixed_eight_first_v1.RECEIPT.original.json"])
    result = json.loads(originals["RESULT.json"]); process = json.loads(originals["PROCESS.json"])
    normal(originals["NORMAL_STATUS.original.json"], originals["NORMAL_LOGS.original.json"],
           "1a2b9b2e7aa-49c7-1876", representation="flat-json")
    counts = {"requests": 33, "returns": 25, "expected_rejections": 8}
    if (receipt.get("passed") is not True or receipt["source_manifest_sha256"] != C.LOWER_SOURCE
            or receipt["math_error"] is not None or receipt["counts"] != counts
            or receipt["preservation"].get("passed") is not True
            or receipt["preservation"]["complete_EOF_CRC_and_byte_readback"] is not True
            or result.get("passed") is not True or result["counts"] != counts
            or process["math_completed"] is not True or process["error"] is not None
            or process["counts"] != counts):
        raise ValueError("The actual fixed8 prerequisite must pass without altering old failures")
    archive_name = "fixed_eight_first_v1.ORIGINALS.original.zip"
    if expected[archive_name] != {k: receipt["preservation"]["archive"][k] for k in ("bytes", "sha256")}:
        raise ValueError("Same complete actual synthetic archive")
    members = receipt["preservation"]["full_members"]["$tuple"]
    with zipfile.ZipFile(p / archive_name) as z:
        if len(members) != 103 or z.namelist() != [x["name"] for x in members]:
            raise ValueError("All103 actual prerequisite archive members")
        for item in members:
            raw = z.read(item["name"])
            if pin_bytes(raw) != {k: item[k] for k in ("bytes", "sha256")}:
                raise ValueError("Prerequisite full EOF/CRC/SHA")
    reports["lower_pure"] = {"normal_job": "1a2b9b2e7aa-49c7-1876", "source": C.LOWER_SOURCE,
        "archive": expected[archive_name], "members": len(members), "counts": counts,
        "new_qualification_reruns": 0, "live_outer_not_admitted_by_pure8": True}
    return reports


def admit_source(root, expected, binding_path, binding_sha):
    root = Path(root)
    source = source_map(root, expected)
    original = source_map(root / "dependencies/base", C.BASE_SOURCE)
    lower = source_map(root / "dependencies/lower", C.LOWER_SOURCE)
    raw, pin = read(binding_path)
    if pin["sha256"] != sha(binding_sha): raise ValueError("Root-owned immutable run binding")
    b = json.loads(raw)
    required = {"schema", "profile", "source_manifest_sha256", "normal_key", "output_root",
        "publication", "resource_limits", "stage", "no_retry", "automatic_adoption"}
    if (set(b) != required or b["schema"] != "ndu.mm4.hard-lower.root-run-binding.v1"
            or b["profile"] != C.PROFILE or b["source_manifest_sha256"] != expected
            or b["normal_key"] != C.NORMAL_KEY or b["stage"] != "previously-exposed-development"
            or b["resource_limits"] != C.limits() or b["no_retry"] is not True
            or b["automatic_adoption"] is not False or not Path(b["output_root"]).is_absolute()):
        raise ValueError("Exact separately approved new normal/source/resource contract")
    pub = b["publication"]
    if (type(pub) is not dict or set(pub) != {"commit", "source_manifest_sha256", "root_review"}
            or type(pub["commit"]) is not str or len(pub["commit"]) != 40
            or any(c not in "0123456789abcdef" for c in pub["commit"])
            or pub["source_manifest_sha256"] != expected):
        raise ValueError("Actual root publication binding, not a null template")
    review_raw, review_pin = load_pin(pub["root_review"])
    review = json.loads(review_raw)
    if (review.get("source_manifest_sha256") != expected or review.get("source_review_passed") is not True
            or review.get("scientific_start_authorized_by_root") is not True):
        raise ValueError("Root review is required; this source never authorizes its own run")
    return {"root_binding": b, "binding_pin": pin, "binding_identity": pin["sha256"],
            "source": source, "original_source": original, "lower_source": lower,
            "root_review": {"pin": review_pin, "value": review}, "prerequisites": prerequisites(root)}


def environment(root):
    lock = json.loads(read(Path(root) / "dependencies/base/bindings/ENVIRONMENT_LOCK.json")[0])
    checked = {}
    for label, item in [("python", lock["python"]), *lock["dependency_files"].items()]:
        raw, pin = read(item["path"], 16 << 20, {k: item[k] for k in ("bytes", "sha256")})
        checked[label] = {"path": item["path"], **pin}
    if (Path(sys.executable).resolve() != Path(lock["python"]["path"]).resolve()
            or sys.version.split()[0] != lock["version"] or sys.byteorder != "little"
            or platform.python_implementation() != "CPython" or platform.machine() != "x86_64"):
        raise ValueError("Original ROG CPU Python environment; no implicit backend replacement")
    return {"lock": lock, "exact_files": checked, "cuda_or_foundation_encoder_admitted": False}


def loaded_files():
    """Observed library identities, without claiming the full OS was prelocked."""
    records = {}
    for module in tuple(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if type(name) is not str: continue
        path = Path(name).resolve()
        if not path.is_file() or path.suffix not in (".py", ".so"): continue
        if str(path) in records: continue
        st = path.stat()
        if st.st_size > 64 << 20: raise ValueError("Loaded-library identity cap")
        raw = path.read_bytes(); end = path.stat()
        if (st.st_size, st.st_mtime_ns, st.st_ctime_ns) != (end.st_size, end.st_mtime_ns, end.st_ctime_ns):
            raise ValueError("Loaded source changed while recording identity")
        records[str(path)] = {**pin_bytes(raw), "nlink": st.st_nlink}
    return {"files": records, "selected_numerical_files_prelocked_separately": True,
            "complete_OS_identity_claimed": False}
