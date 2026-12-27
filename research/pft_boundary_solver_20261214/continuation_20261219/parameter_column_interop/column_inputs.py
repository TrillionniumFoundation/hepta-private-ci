"""Four-field admission and durable late-oracle barrier; no transport."""
import io
from pathlib import Path
import time

import numpy as np
import column_reference as reference
import column_wire as wire


def checked_field(archive, name, spec, reads):
    value = np.ascontiguousarray(archive[name])
    expected_dtype = "<f8" if spec["dtype"] == "float64" else "<f4"
    reference.checked(value, tuple(spec["shape"]), expected_dtype, name)
    wire.need(value.nbytes == spec["bytes"] and wire.sha(value.tobytes()) == spec["raw_bytes_sha256"],
              "input_field_hash_" + name)
    reads.append(name)
    return value


def make_request(packet, packet_spec, phase, source_sha, dual=None, stage1_record=None):
    request = {"schema": "pft.parameter-column.request.v1", "run_id": packet["run_id"],
        "phase": phase, "owner_id": packet["owner_id"], "columns": packet["columns"],
        "packet_sha256": packet_spec["sha256"], "source_freeze_sha256": source_sha,
        "dual_sha256": None}
    if phase == "update":
        request.update(dual=wire.encode(dual), dual_sha256=reference.identity(dual)["sha256"],
                       stage1_completion=stage1_record)
    return request


def prepare(root, design, execution, source_sha):
    started, cpu = time.monotonic(), time.process_time()
    archive_root = Path(design["reference_run"])
    construction_spec = design["input_archives"]["construction"]
    installation_spec = design["input_archives"]["installation"]
    construction = wire.pinned(archive_root / construction_spec["filename"], construction_spec)
    installation = wire.pinned(archive_root / installation_spec["filename"], installation_spec)
    reads = []
    with np.load(io.BytesIO(construction), allow_pickle=False) as archive:
        fields = {name: checked_field(archive, name, design["allowed_initial_array_fields"][name], reads)
                  for name in ("H", "P", "C")}
    with np.load(io.BytesIO(installation), allow_pickle=False) as archive:
        parent_fields = {"parent_two_rows": checked_field(archive, "parent_two_rows",
            design["allowed_initial_installation_field"]["parent_two_rows"], reads)}
    wire.need(reads == ["H", "P", "C", "parent_two_rows"], "initial_field_read_order")
    a, b, parent = reference.allowed_inputs(fields, parent_fields)
    problem = wire.write_npz(root / "FRESH_PROBLEM.npz", A=a, B=b, parent=parent)
    owners = []
    for owner in (0, 1):
        start, end = owner * 64, (owner + 1) * 64
        packet = {"schema": "pft.parameter-column.packet.v1", "run_id": execution["run_id"],
            "owner_id": owner, "columns": [start, end], "A": wire.encode(a[:, start:end]),
            "parent": wire.encode(parent[:, start:end])}
        packet_spec = wire.write_json(root / ("PACKET_%d.json" % owner), packet)
        request = make_request(packet, packet_spec, "gram", source_sha)
        request_spec = wire.write_json(root / ("REQUEST_gram_%d.json" % owner), request)
        owners.append({"owner_id": owner, "packet": packet_spec, "gram_request": request_spec})
    value = {"schema": "pft.parameter-column.prepared.v1", "run_id": execution["run_id"],
        "source_freeze_sha256": source_sha, "problem": problem, "owners": owners,
        "materialized_historical_fields": reads, "old_installed_array_materialized": False,
        "whole_archive_bytes_hashed_including_unindexed_members": True,
        "arrays": {name: reference.identity(value) for name, value in (("A", a), ("B", b), ("parent", parent))},
        "input_archives": design["input_archives"],
        "cost": {"wall_seconds": time.monotonic() - started, "cpu_seconds": time.process_time() - cpu}}
    return value, wire.write_json(root / "INPUTS_SEALED.json", value)


def verify_prepared(spec, source_sha, run_id):
    value = wire.parse(wire.pinned(Path(spec["path"]), spec))
    wire.need(value.get("schema") == "pft.parameter-column.prepared.v1"
              and value.get("source_freeze_sha256") == source_sha
              and value.get("run_id") == run_id
              and value.get("materialized_historical_fields") == ["H", "P", "C", "parent_two_rows"]
              and value.get("old_installed_array_materialized") is False, "prepared_identity")
    return value


def seal_and_compare(root, arrays, assembly, design, context):
    """No old installed array is indexed until every fresh candidate artifact is durable."""
    candidate = wire.write_npz(root / "CANDIDATE.npz", **arrays)
    assembly_spec = wire.write_json(root / "ASSEMBLY.json", assembly)
    seal = {"schema": "pft.parameter-column.candidate-seal.v1", "candidate": candidate,
            "assembly": assembly_spec, "context": context, "old_installed_array_materialized": False}
    seal_spec = wire.write_json(root / "CANDIDATE_SEALED.json", seal)
    # All writes above include file fsync, directory fsync and exact readback.
    wire.pinned(Path(seal_spec["path"]), seal_spec)
    for item in (candidate, assembly_spec):
        wire.pinned(Path(item["path"]), item)
    source = design["input_archives"]["installation"]
    raw = wire.pinned(Path(design["reference_run"]) / source["filename"], source)
    reads = []
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        old = checked_field(archive, "installed_two_rows",
            design["delayed_comparison_field"]["installed_two_rows"], reads)
    late = wire.write_npz(root / "LATE_REFERENCE_WORDS.npz", installed_two_rows=old,
                         candidate_words=arrays["installed_rows"].view("<u4"), reference_words=old.view("<u4"))
    comparison = reference.compare_words_after_durable_seal(arrays["installed_rows"], old)
    comparison.update(candidate_seal=seal_spec, late_reference=late,
                      late_materialized_historical_fields=reads,
                      candidate_persisted_and_readback_verified_before_reference=True)
    wire.write_json(root / "WORD_COMPARISON.json", comparison)
    return comparison
