"""Genuine HIA direct emission adapter; source-only until an approved outer calls it.
The outer owns fixed source/runtime admission, create-only storage, wall/memory
limits, original command capture, and final durable failure-prefix publication.
This module never loads or executes the emitted target.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import stat
import time

ENTRY = "ndu_actor_q24_row_v1"
TARGET = "x86_64-unknown-linux-gnu"
PROFILE = "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1"
CORE_PIN = {"bytes": 184450,
            "sha256": "e313d63637ce99dd3ebcc7b058e5dfe4de20dc0fed163fad50e22b21fc0a9212"}
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
MAX_TEXT_BYTES = 16 * 1024 * 1024
MAX_FRAME_BYTES = 64 * 1024


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    need(type(raw) is bytes, "immutable bytes")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_artifact(path):
    """Whole no-follow read, retaining exact before/after metadata."""
    path = Path(path)
    key = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
                     s.st_nlink, s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= MAX_ARTIFACT_BYTES,
         "bounded ordinary artifact")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        need(key(os.fstat(fd)) == key(before), "artifact open identity")
        pieces, remaining = [], before.st_size
        while remaining:
            part = os.read(fd, min(65536, remaining))
            need(bool(part), "complete artifact read")
            pieces.append(part)
            remaining -= len(part)
        need(os.read(fd, 1) == b"", "artifact exact end")
        need(key(os.fstat(fd)) == key(before) == key(path.lstat()),
             "artifact unchanged through whole read")
        return b"".join(pieces), list(key(before))
    finally:
        os.close(fd)


def emit_actor(core_raw, output_path, linker_path, save, tick, out, *,
               absolute_deadline, before_import_check, after_work_check):
    """Invoke the unchanged original HIA APIs.

    save(name, bytes) must create a new durable member or fail; it returns a pin.
    tick() enforces the approved outer's shared work deadline.
    The two environment callbacks must validate the complete approved closure.
    They are outer admission hooks, not an alternative compiler/target executor.
    absolute_deadline is that same monotonic deadline, never a fresh retry budget.
    """
    need(pin(core_raw) == CORE_PIN, "fixed actor Core source pin")
    need(type(absolute_deadline) in (int, float)
         and 0 < absolute_deadline - time.monotonic() <= 150,
         "finite shared emission work deadline")
    output_path, linker_path = Path(output_path), Path(linker_path)
    need(output_path.is_absolute() and output_path.parent.is_dir()
         and not output_path.exists() and not output_path.is_symlink(),
         "fresh artifact in the approved new directory")
    need(linker_path.is_absolute(), "explicit admitted linker path")
    out.update(schema="hepta.hia.additive-actor-emission.v1", complete=False,
               phase="before_import", core=CORE_PIN, entry=ENTRY,
               target=TARGET, native_target_executions=0,
               emit_api_attempts=0, emit_api_returns=0,
               compile_api_attempts=0, compile_api_returns=0,
               command_log=[], outputs=[], first_error=None, after_identity_attempts=0)
    try:
        out["environment_before"] = before_import_check()
        tick()
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import emit_program_machine, compile_program_machine
        out["phase"] = "Core_admission"
        program = verify_program(core_raw)
        need(program.as_dict()["schema"] == "hepta.hia.program.v9",
             "actual admitted Core v9")
        out["admitted_core_sha256"] = program.sha256
        out["admitted_input_sha256"] = program.input_sha256
        out["outputs"].append(save("CORE_CANONICAL.json", program.canonical_bytes))
        tick()
        out["phase"] = "direct_emission"
        out["emit_api_attempts"] += 1
        image = emit_program_machine(program, target=TARGET, machine_plan=None,
                                     foreign_buffer_exports=((ENTRY, 25632),))
        out["emit_api_returns"] += 1
        need(image.target == TARGET and image.profile == PROFILE
             and image.exports == (ENTRY,)
             and image.foreign_buffer_exports == ((ENTRY, 25632),)
             and image.core_sha256 == program.sha256
             and image.input_sha256 == program.input_sha256,
             "actual direct borrowed-byte image identity")
        need(len(image.text_bytes) <= MAX_TEXT_BYTES
             and len(image.object_bytes) <= MAX_ARTIFACT_BYTES
             and pin(image.object_bytes)["sha256"] == image.sha256,
             "unchanged producer object and text limits")
        frames = dict(image.function_frames)
        need(set(frames) == {"ndu_dot_rne_q24_v1", ENTRY}
             and all(type(v) is int and 0 < v <= MAX_FRAME_BYTES for v in frames.values()),
             "actual emitted function frames")
        out["image"] = {"core_sha256": image.core_sha256,
                        "implementation_sha256": image.implementation_sha256,
                        "object": pin(image.object_bytes), "text": pin(image.text_bytes),
                        "function_frames": frames, "profile": image.profile,
                        "foreign_buffer_exports": [list(x) for x in image.foreign_buffer_exports]}
        out["outputs"].append(save("ACTOR_OBJECT.o", image.object_bytes))
        out["outputs"].append(save("ACTOR_MACHINE_TEXT.bin", image.text_bytes))
        tick()
        remaining = absolute_deadline - time.monotonic()
        need(remaining > 0, "remaining shared emission budget")
        out["phase"] = "original_link_and_publication"
        out["compile_api_attempts"] += 1
        # The original compile API re-emits and compares the whole image.
        # That is a second real emission, not another experiment or fallback.
        receipt = compile_program_machine(
            image, program=program, output=output_path, kind="shared",
            linker=str(linker_path), command_log=out["command_log"],
            machine_plan=None, parent_death_guard=True, timeout_seconds=remaining)
        out["compile_api_returns"] += 1
        out["build_receipt"] = receipt
        need(receipt["schema"] == "hepta.hia.program.direct-native.v1"
             and receipt["ok"] is True
             and receipt["status"] == "native_emitted_not_executed"
             and receipt["target"] == TARGET and receipt["profile"] == PROFILE
             and receipt["exports"] == [ENTRY]
             and receipt["foreign_buffer_exports"] == [[ENTRY, 25632]]
             and receipt["core_sha256"] == program.sha256
             and receipt["implementation_sha256"] == image.implementation_sha256
             and receipt["object_sha256"] == image.sha256,
             "actual original producer receipt")
        need(receipt["claims"]["direct_machine_code"] is True
             and receipt["claims"]["native_execution_qualified"] is False
             and receipt["claims"]["backend_refinement_proved"] is False
             and receipt["parent_death_guarded_linker"] is True,
             "producer qualification boundary")
        tick()
        raw, metadata = read_artifact(output_path)
        need(pin(raw) == {"bytes": receipt["artifact_bytes"],
                          "sha256": receipt["artifact_sha256"]},
             "whole published original ELF pin")
        out["artifact"] = dict(name=output_path.name, **pin(raw), metadata=metadata)
        out["phase"] = "environment_after"
        out["after_identity_attempts"] += 1
        out["environment_after"] = after_work_check()
        tick()
        out["complete"] = True
        out["phase"] = "complete"
        out["claim"] = "actual HIA direct emission and original ELF publication only"
        out["native_target_executions"] = 0
        out["old_181_proof_applies"] = False
        return out
    except BaseException as error:
        out["first_error"] = {"type": type(error).__name__, "message": str(error)}
        out["complete"] = False
        try:
            if out["after_identity_attempts"] == 0:
                out["after_identity_attempts"] += 1
                out["environment_after_failure"] = after_work_check()
        except BaseException as final_error:
            out["environment_after_error"] = {
                "type": type(final_error).__name__, "message": str(final_error)}
        raise
