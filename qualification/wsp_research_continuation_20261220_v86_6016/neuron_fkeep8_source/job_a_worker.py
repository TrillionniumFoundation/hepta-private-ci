"""The single scientifically admitted A call. No own runtime/account allocation."""
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import os
import struct
import time
import fkeep_inputs
import fkeep_core
import exact_f32_round
import retention
from artifact_binding import ParentBundle, SidecarBinding, Pin, load_sidecar
from semantic_policy import verify_loaded_program

PROGRAM = "9504b90af0e78a8972dc3d5948e1ade93d733e38467fa2e1d40e3f9248559e29"

def need(ok, message):
    if not ok: raise ValueError(message)

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def raw_readback(path, raw):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:]); need(n > 0, "full immutable candidate write"); offset += n
        os.fsync(fd)
    finally: os.close(fd)
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        got = os.read(fd, len(raw)+1)
        need(got == raw and not os.read(fd, 1), "actual candidate complete byte readback")
    finally: os.close(fd)
    return got

def run(np, linprog, spec, input_reader, parent_sources, owned_work,
        evidence, budget, count):
    cpu0, wall0 = time.process_time(), time.monotonic()
    bound, pages = fkeep_inputs.load(spec, input_reader, budget, count, evidence.json)
    bundle = ParentBundle(bound["model_raw"], tuple(sorted(parent_sources.items())))
    program = verify_loaded_program(PROGRAM)
    result = fkeep_core.solve_and_validate(np, linprog, bound, pages, exact_f32_round, retention,
        budget, count, evidence.json, evidence.raw, evidence.record)
    evidence.flush_all()
    candidate = result.get("candidate")
    transfer = None
    if candidate is not None:
        binding = SidecarBinding(hashlib.sha256(bundle.model_gzip).hexdigest(), bundle.source_sha256, PROGRAM)
        header = encoded({"__metadata__": binding.metadata(), "semantic.q12": {
            "dtype": "F32", "shape": [2, 5], "data_offsets": [0, 40]}}).rstrip(b"\n")
        raw = struct.pack("<Q", len(header))+header+struct.pack("<10I", *candidate)
        got = raw_readback(Path(owned_work)/"SOLE_SIDECAR.safetensors", raw)
        sidecar = load_sidecar(got, Pin(len(got), hashlib.sha256(got).hexdigest()), binding)
        need(tuple(sidecar.words) == candidate and sidecar.words[7] == sidecar.words[8] == 0,
             "exact unique storage and forced positive zeros")
        storage_pin = evidence.raw("SOLE_SIDECAR.safetensors", got)
        # This retains exactly the already-used metadata and dot products. It computes no second point.
        row_pages = []
        for first in range(0, 18251, 256):
            last = min(first+256, 18251)
            values = [{"index": r.index, "family": r.family, "identity": list(r.identity),
                "target": r.target, "opponent": r.opponent, "members": [list(m) for m in r.members],
                "strict": r.strict, "fixed_Q_dot_exact": str(result["fixed_Q_row_dots"][r.index])}
                for r in result["rows"][first:last]]
            item = evidence.raw("QUALITY_ROW_SEED_%03d.json.gz" % (first//256),
                                gzip.compress(encoded(values), mtime=0))
            row_pages.append({"first": first, "last": last, "raw": item})
        seed = {"schema": "fkeep-sole-candidate-quality-seed-v85", "candidate": storage_pin,
            "sidecar_binding": binding.metadata(), "source_program": program,
            "cases": list(bound["bound"].cases), "public_word_tables": bound["public_word_tables"],
            "row_pages": row_pages,
            "actual_storage_passed": result["actual_storage_passed"],
            "same_16_bound_passed": result["same_16_bound_passed"],
            "exact_saved_system_passed": result["exact_saved_system_passed"],
            "quality_role": "diagnostic_only" if not result["exact_saved_system_passed"] else "fixed_candidate_exposed_set_evaluation",
            "R3_model_sha256": binding.parent_sha256, "no_external_unexposed_data": True,
            "no_reselection_repair_or_new_LP_in_B": True}
        transfer = evidence.raw("QUALITY_BINDING_SEED.json.gz", gzip.compress(encoded(seed), mtime=0))
        evidence.json("CANDIDATE_TO_B_BINDING.json", {"candidate": storage_pin, "quality_seed": transfer,
             "frozen_parent": binding.parent_sha256, "quality_role": seed["quality_role"],
             "B_scientific_execution_not_yet_run": True, "candidate_points": 1,
             "owner_or_production_admission": False})
    public_result = {k: v for k, v in result.items() if k not in ("candidate", "fixed_Q_row_dots", "rows")}
    final = {"schema": "fkeep-A-single-candidate-result-v85", "completed": True,
        "scientific_result": public_result, "counts": count, "B_seed": transfer,
        "candidate_created": candidate is not None, "candidate_count": int(candidate is not None),
        "whole_original_R3_preserved": True, "F_round_family_claimed": False,
        "native_owner_qualified": False, "phase_B_model_or_DP_calls": 0, "Fresh6_read": False,
        "cost": {"cpu_seconds": time.process_time()-cpu0, "wall_seconds": time.monotonic()-wall0}}
    evidence.json("A_SCIENTIFIC_RESULT.json", final)
    return final
