"""SOURCE_ONLY finite synthetic entry; actual metadata producer unbound."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types
sys.dont_write_bytecode = True
KEY = "wsp601614-corewsp-adam-qual13-colab-20261221-v1"
PROTOCOL_SHA256 = "UNBOUND_METADATA_PRODUCER"
ORDER = ("functional_runtime", "scalar_reference13", "adam_dense_control",
         "qualify_thirteen", "control_artifacts")
SOURCE_CPU_STAGE_SECONDS, SOURCE_WALL_STAGE_SECONDS = 5.0, 15.0

def need(value, message):
    if not bool(value):
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_pin(path, pin):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "fixed real regular origin")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        first = os.fstat(f.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and first.st_size == pin["bytes"] and first.st_size <= 1048576,
             "whole bounded source/provenance file")
        raw = f.read(first.st_size + 1)
        final = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(first, k) == getattr(final, k) for k in fields), "stable input bytes")
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "exact pin")
    return raw

def write_json(path, value, cap=131072):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    need(len(raw) <= cap, "entry JSON cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    offset = 0
    try:
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            need(type(count) is int and 0 < count <= len(raw)-offset, "positive entry write")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    need(Path(path).read_bytes() == raw, "entry whole-byte readback")
    return {"bytes": len(raw), "sha256": digest(raw)}

def load_source(name, path, raw):
    need(name not in sys.modules, "fresh target namespace")
    m = types.ModuleType(name)
    m.__file__, m.__package__, m.__loader__ = str(path), "", None
    sys.modules[name] = m
    try:
        exec(compile(raw, str(path), "exec", dont_inherit=True), m.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return m

def error(stage, exc):
    return {"stage": stage, "type": type(exc).__name__,
            "message": str(exc)[:2000], "traceback": traceback.format_exc()[-8000:]}

def validate_metadata_producer(provenance):
    # Exact originals and root-reviewed handoff are pinned by the new protocol.
    # This consumes retained producer evidence; no live provider query occurs.
    metadata = json.loads(provenance["PCG64_DEPENDENCIES.json"])
    receipt = json.loads(provenance["METADATA_ENTRY_RESULT.json"])
    handoff = json.loads(provenance["QUALIFIED_METADATA_HANDOFF.json"])
    need(metadata["key"] == receipt["key"] == handoff["key"]
         == "wsp601614-corewsp-pcg64-metadata-20261221-v1", "metadata producer key")
    need(metadata["metadata_completed"] is True and not metadata["errors"]
         and not metadata["scientific_modules_observed"], "successful metadata body")
    mp = {"bytes": len(provenance["PCG64_DEPENDENCIES.json"]),
          "sha256": digest(provenance["PCG64_DEPENDENCIES.json"])}
    need(receipt["result"] == mp and receipt["entry_completed"] is True
         and receipt["metadata_completed"] is True and receipt["exit_code"] == 0,
         "producer entry/result binding")
    need(handoff["schema"] == "corewsp-pcg64-qualified-handoff-v1"
         and handoff["root_reviewed"] is True
         and handoff["normal_collection_complete"] is True
         and handoff["normal_provider_terminal_success"] is True
         and handoff["official_input_attestation_valid"] is True
         and handoff["official_resource_attestation_valid"] is True,
         "complete root-reviewed producer evidence required")
    need(handoff["metadata_result"] == mp and handoff["metadata_source_sha256"]
         == "dc078898c49325451ff539d88eee4aa70b6522670d7652504d0c2fd46c655b93",
         "actual producer source/result")
    required = handoff["retained_originals"]
    need(required and "hepta-input-attestation.json" in required
         and "hepta-process-resources.json" in required, "actual official originals")
    for name, pin in required.items():
        need(name in provenance and len(provenance[name]) == pin["bytes"]
             and digest(provenance[name]) == pin["sha256"],
             "complete upstream retained original " + name)
    need(metadata["training_calls"] == metadata["RNG_draw_calls"]
         == metadata["scientific_package_imports"] == 0, "metadata-only upstream")
    return metadata

def main():
    cpu0, wall0 = time.process_time(), time.monotonic()
    here, work = Path(__file__).resolve().parent, Path.cwd().resolve()
    need(work.name == KEY and len(PROTOCOL_SHA256) == 64
         and all(c in "0123456789abcdef" for c in PROTOCOL_SHA256),
         "SOURCE_ONLY/unbound entry or wrong unique work root")
    protocol_raw = (here / "PROTOCOL_FROZEN.json").read_bytes()
    need(digest(protocol_raw) == PROTOCOL_SHA256, "complete frozen protocol")
    protocol = json.loads(protocol_raw)
    need(protocol["key"] == KEY and protocol["ready_for_science"] is True
         and protocol["root_admission_required"] is True, "bound finite request")
    need(set(protocol["source_pins"]) == set(ORDER), "exact helper source set")
    modules, sources, provenance = {}, {}, {}
    denied = {"count": 0, "events": []}
    errors, sink, result, closeout, context = [], None, None, None, None
    np = threadpoolctl = None
    stage, source_unchanged, profile_after = "byte_preflight", False, None
    def checkpoint():
        need(time.process_time() - cpu0 <= SOURCE_CPU_STAGE_SECONDS,
             "synthetic entry cooperative CPU budget")
        need(time.monotonic() - wall0 <= SOURCE_WALL_STAGE_SECONDS,
             "synthetic entry cooperative wall budget")
    try:
        for name in ORDER:
            sources[name] = read_pin(here / "source" / (name + ".py"),
                                     protocol["source_pins"][name])
        for name, pin in protocol["provenance_pins"].items():
            need(Path(name).name == name and name not in ("", ".", ".."),
                 "flat provenance names")
            provenance[name] = read_pin(here / "provenance" / name, pin)
        metadata = validate_metadata_producer(provenance)
        for name in ORDER:
            modules[name] = load_source(name, here / "source" / (name + ".py"), sources[name])
        sink = modules["control_artifacts"].Artifacts(work / "scientific", None)
        sink.event("entry_intent", key=KEY, real_fixture_reads=0, target_calls_completed=0)
        stage = "runtime_pre_import"
        private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
        context = modules["functional_runtime"].before_import(
            metadata, work, private, checkpoint, denied)
        stage = "import_verified_dependencies"
        import numpy as np
        import threadpoolctl
        profile_before = modules["functional_runtime"].loaded_profile(
            context, np, threadpoolctl, "before", checkpoint)
        sink.json("RUNTIME_BEFORE.json", profile_before)
        stage = "one_synthetic_qualification"
        sink.event("synthetic_body_intent", maximum_gradient_calls=1,
                   maximum_reference_loss_calls=27, maximum_Adam_kernel_calls=1)
        result = modules["qualify_thirteen"].run(
            np, modules["adam_dense_control"], modules["scalar_reference13"], checkpoint)
        sink.json("RESULT.json", modules["qualify_thirteen"].encode_all_float_words(result))
        stage = "runtime_after"
        profile_after = modules["functional_runtime"].after(
            context, np, threadpoolctl, checkpoint, denied)
        sink.json("RUNTIME_AFTER.json", profile_after)
        sink.event("body_returned", science_body_completed=result["science_body_completed"],
                   errors=len(result["errors"]), denied=denied["count"])
        checkpoint()
    except BaseException as exc:
        errors.append(error(stage, exc))
    finally:
        try:
            need((here / "PROTOCOL_FROZEN.json").read_bytes() == protocol_raw,
                 "unchanged complete protocol")
            for name in ORDER:
                read_pin(here / "source" / (name + ".py"), protocol["source_pins"][name])
            for name, pin in protocol["provenance_pins"].items():
                read_pin(here / "provenance" / name, pin)
            source_unchanged = True
        except BaseException as exc:
            errors.append(error("source_and_provenance_closeout", exc))
        if sink is not None:
            try:
                if "RESULT.json" not in sink.records and not sink.poisoned:
                    sink.json("RESULT.json", {
                        "schema": "corewsp-synthetic-thirteen-entry-failure-v1",
                        "science_body_completed": False, "errors": errors,
                        "body_call_returned": result is not None,
                        "scope": "no numerical result is invented after failure"})
                if not sink.poisoned:
                    sink.event("terminal_intent", source_unchanged=source_unchanged,
                               body_call_returned=result is not None,
                               entry_errors=len(errors), denied=denied["count"])
            except BaseException as exc:
                errors.append(error("terminal_event", exc))
            try:
                closeout = sink.close("body_returned" if result is not None else "entry_failed")
            except BaseException as exc:
                errors.append(error("evidence_close", exc))
        try:
            checkpoint()
        except BaseException as exc:
            errors.append(error("final_cooperative_budget", exc))
    passed = bool(result is not None and result.get("science_body_completed") is True
                  and not result.get("errors") and profile_after is not None
                  and source_unchanged and denied["count"] == 0 and not errors
                  and closeout and closeout["all_evidence_closed_and_readback"])
    outcome = {"schema": "corewsp-functional13-entry-v1", "key": KEY,
               "entry_completed": passed, "scientific_completed": passed,
               "body_call_returned": result is not None,
               "body_completed": bool(result and result.get("science_body_completed")),
               "source_and_provenance_unchanged": source_unchanged,
               "errors": errors, "denied": denied, "closeout": closeout,
               "modules_loaded": list(modules),
               "entry_cpu_seconds_before_final_receipt": time.process_time()-cpu0,
               "entry_wall_seconds_before_final_receipt": time.monotonic()-wall0,
               "ordinary_provider_process_limit_CPU": [45, 46],
               "ordinary_provider_wall_limit_seconds": 60,
               "cooperative_entry_stage_limits": {"CPU": 5.0, "wall": 15.0},
               "entry_is_independent_watchdog": False,
               "normal_provider_terminal_and_input_resource_attestations_required": True,
               "no_automatic_retry": True, "real_control_training_admitted": False}
    pin = write_json(work / "ENTRY_RESULT.json", outcome)
    print(json.dumps({"key": KEY, "scientific_completed": passed,
                      "entry_result": pin}, sort_keys=True), flush=True)
    return 0 if passed else 2

if __name__ == "__main__":
    raise SystemExit(main())
