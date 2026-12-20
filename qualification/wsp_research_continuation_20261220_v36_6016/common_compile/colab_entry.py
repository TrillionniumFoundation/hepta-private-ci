"""Normal private-input entry; fixed output set, no retry or allocation."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
KEY = "wsp601614-q147-same939b-common-20261220-v1"
PROTOCOL_SHA256 = "aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab"
SHARED_NAMES = ["SHARED_H_OLD.f64le","SHARED_H_NEW.f64le","SHARED_NEW_GROUP_IDS.i32le","SHARED_ROW_IDENTITIES.i32le","SHARED_RHS.f64le","SHARED_PARAMETERS.f64le","SHARED_R3_MODEL.json.gz","SHARED_EXACT_CONTRACT.zip"]
START_WALL = time.monotonic()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write(path, raw):
    need(len(raw) <= 4 << 20, "per-file bound")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def main():
    output = Path.cwd() / KEY
    output.mkdir()
    science = output / "scientific"
    source = output / "source"
    science.mkdir(); source.mkdir()
    stage, code, imported = "entry_started", 2, False
    result = {"scientific_key": KEY, "worker_import_started": False,
              "scientific_completed": False, "automatic_retry": False}
    try:
        root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        stage = "protocol_and_source_binding"
        raw_protocol = (root / "PROTOCOL_FROZEN.json").read_bytes()
        need(hashlib.sha256(raw_protocol).hexdigest() == PROTOCOL_SHA256, "frozen protocol")
        protocol = json.loads(raw_protocol)
        need(protocol["scientific_key"] == KEY, "same owning scientific key")
        names = {item["name"] for item in protocol["data_inputs"]}
        names.update(("SOURCE_BUNDLE.zip", "PROTOCOL_FROZEN.json"))
        need(len(names) == 13 and {p.name for p in root.iterdir()} == names,
             "exact thirteen normal private inputs")
        for item in protocol["data_inputs"]:
            path = root / item["name"]
            need(path.name == item["name"] and path.is_file() and not path.is_symlink(),
                 "data leaf")
            need(pin(path.read_bytes()) == {"bytes": item["bytes"], "sha256": item["sha256"]},
                 "all data complete SHA before import")
        bundle = root / "SOURCE_BUNDLE.zip"
        need(bundle.is_file() and not bundle.is_symlink()
             and pin(bundle.read_bytes()) == protocol["source_bundle"], "source bundle original bytes")
        with zipfile.ZipFile(bundle) as z:
            files = protocol["source_files"]
            expected = {item["name"] for item in files} | {"SOURCE_MANIFEST.json"}
            need(len(z.namelist()) == len(expected) and set(z.namelist()) == expected,
                 "exact source members")
            need(json.loads(z.read("SOURCE_MANIFEST.json"))["files"] == files,
                 "source manifest exact declaration")
            for item in files:
                name = item["name"]
                need(Path(name).name == name, "source leaf")
                raw = z.read(name)
                need(pin(raw) == {"bytes": item["bytes"], "sha256": item["sha256"]},
                     "complete reviewed source")
                write(source / name, raw)
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
            os.environ[name] = "1"
        active = ("compile_only_worker", "compile_same_q147_rows",
                  "shared_q147_codec", "runtime_guard")
        need(all(name not in sys.modules for name in active) and "numpy" not in sys.modules,
             "fresh source and numerical namespace")
        sys.path.insert(0, str(source.resolve()))
        stage = "worker_import"
        result["worker_import_started"] = True
        imported = True
        worker = importlib.import_module("compile_only_worker")
        need(Path(worker.__file__).resolve() == (source / "compile_only_worker.py").resolve(),
             "only reviewed worker")
        protocol["_original_sha256"] = PROTOCOL_SHA256
        stage = "scientific_worker"
        code = worker.run(root, protocol, science, START_WALL)
        actual = json.loads((science / "RESULT.json").read_text())
        result.update(scientific_completed=actual["scientific_completed"],
                      worker_exit_code=code, worker_result=pin((science / "RESULT.json").read_bytes()))
        need(code == actual["exit_code"], "actual worker exit agrees with result")
        need((root / "PROTOCOL_FROZEN.json").read_bytes() == raw_protocol
             and pin(bundle.read_bytes()) == protocol["source_bundle"], "protocol/source unchanged")
        stage = "worker_returned"
    except BaseException as exc:
        result.update(error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
        code = 2

    finally:
        # Preserve all actual/partial files. Missing output slots are explicit
        # unavailability receipts, never fabricated matrices or rerun work.
        matrix_pins = []
        for k in range(7):
            p = science / ("MATRIX_%d.npz" % k)
            missing = not p.exists()
            if missing:
                from io import BytesIO
                buf = BytesIO()
                with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
                    z.writestr("UNAVAILABLE.json", encode({"available": False, "part": k,
                        "reason": "no completed block was retained before entry termination",
                        "last_entry_stage": stage, "scientific_execution_repeated": False}))
                write(p, buf.getvalue())
            matrix_pins.append({"path": p.name, "unavailable_placeholder": missing, **pin(p.read_bytes())})
        shared_pins = []
        for name in SHARED_NAMES:
            p = science / name
            missing = not p.exists()
            if missing:
                write(p, encode({"available": False, "name": name,
                    "reason": "no completed shared file retained before termination",
                    "last_entry_stage": stage, "scientific_execution_repeated": False}))
            shared_pins.append({"path": name, "unavailable_placeholder": missing, **pin(p.read_bytes())})
        if imported and "worker" in locals():
            result["last_known_worker_counts"] = dict(worker.COUNTS)
            result["last_known_worker_stage"] = dict(worker.LAST)
        result.update(exit_code=code, last_entry_stage=stage,
                      process_CPU_before_archive=time.process_time(),
                      wall_before_archive=time.monotonic()-START_WALL,
                      archive_finalization_cost_not_yet_in_these_snapshots=True,
                      matrix_files=matrix_pins, shared_files=shared_pins,
                      file_presence_is_not_semantic_completion=True,
                      actual_Actor_NDU_or_deployment_qualified=False)
        write(science / "ENTRY_RESULT.json", encode(result))
        parts = [p for p in sorted(science.iterdir()) if p.is_file() and not p.name.startswith(("MATRIX_", "SHARED_"))]
        manifest = {"scientific_key": KEY, "files": [{"path": p.name, **pin(p.read_bytes())} for p in parts],
                    "matrix_files_separately_collected": matrix_pins,
                    "shared_files_separately_collected": shared_pins,
                    "RESULT_flags_required_before_any_scientific_claim": True}
        from io import BytesIO
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in parts:
                z.writestr(p.name, p.read_bytes())
            z.writestr("ARCHIVE_MANIFEST.json", encode(manifest))
        raw_archive = buf.getvalue()
        write(output / "OUTPUTS.zip", raw_archive)
        print(json.dumps({"key": KEY, "entry_exit_code": code,
            "scientific_completed": result["scientific_completed"],
            "last_stage": stage, "archive": pin(raw_archive),
            "process_CPU_after_archive": time.process_time(),
            "wall_after_archive": time.monotonic()-START_WALL,
            "automatic_retry": False}, sort_keys=True), flush=True)
    return code

if __name__ == "__main__":
    raise SystemExit(main())
