"""Finite input assembly; no subprocess launch, retry, or label-bearing Rust input."""
import datetime
import pathlib
from bindings import MAX_ACTIVE_NS, require, integer, pinned, decode, digest, unit, token, put_json, ARMS, SEEDS
from curator_inputs import Window
from training_binding import TrainingBatch
from incremental_cost import VerifiedCostPrefix

STAGES = {"train", "validation_parent", "validation_candidate", "next_use",
          "E_theta0", "E_adopted1", "E_adopted2"}

def actual_head_sha(head):
    require(type(head) is dict and head.get("kind") in {"file", "owner"}, "head input kind")
    if head["kind"] == "file":
        require(set(head) == {"kind", "artifact"}, "exact file head")
        pinned(head["artifact"], 65536)
        return head["artifact"]["sha256"]
    require(set(head) == {"kind", "selection"}, "exact original owner selection")
    return digest(decode(pinned(head["selection"], 65536))["head"]["json_sha256"])

def caller_clock(sample, remaining_ns, maximum_span_ns):
    """Sample is the actual outer begin before this assembly and its I/O."""
    integer(sample["monotonic_ns"], 0, (1 << 63) - 1, "actual caller monotonic time")
    integer(sample["unix_ns"], 0, (1 << 63) - 1, "actual caller wall time")
    integer(remaining_ns, 1, MAX_ACTIVE_NS, "decreasing original unit budget")
    integer(maximum_span_ns, 1, remaining_ns, "fixed invocation span")
    require(type(sample["boot_id"]) is str and sample["boot_id"]
            and type(sample["time_namespace"]) is str and sample["time_namespace"], "actual clock domain")
    expires_ms = (sample["unix_ns"] + maximum_span_ns) // 1_000_000
    def stamp(ms):
        return datetime.datetime.fromtimestamp(ms // 1000, datetime.timezone.utc).replace(
            microsecond=(ms % 1000) * 1000).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {"boot_id": sample["boot_id"], "time_namespace": sample["time_namespace"],
            "caller_monotonic_ns": sample["monotonic_ns"],
            "deadline_monotonic_ns": sample["monotonic_ns"] + maximum_span_ns,
            "remaining_unit_active_ns": remaining_ns, "original_expires_unix_ms": expires_ms,
            "observed_rfc3339": stamp(sample["unix_ns"] // 1_000_000), "deadline_rfc3339": stamp(expires_ms)}

def assemble(*, arm, seed, generation, stage, ordinal, checkpoint_slot, windows, head,
             expected_head_sha, profile_pin, binary_sha, a2_source_manifest_sha,
             original_cost_records, references, outer_begin_sample, span_ns,
             unit_root, transport_root, chain=None, training_batch=None):
    identity = unit(arm, seed)
    integer(generation, 0, 2, "two learning generations and original slot")
    integer(ordinal, 0, 255, "bounded phase chunk/batch index")
    require(stage in STAGES, "fixed A2 scientific stage")
    require(type(windows) is list and all(type(w) is Window for w in windows),
            "actual admitted curator windows")
    training_binding = None
    if stage == "train":
        require(type(training_batch) is TrainingBatch, "actual complete role and original schedule binding")
        training_binding = training_batch.binding()
        require(training_batch.arm == arm and training_batch.seed == seed
                and training_batch.role.generation == generation
                and windows == list(training_batch.windows), "exact original unit and scheduled rows")
        permitted = (2*training_batch.step, 2*training_batch.step+1) if arm == "two_sided" else (training_batch.step,)
        require(ordinal in permitted, "actual fixed Reader batch ordinal")
    else:
        require(training_batch is None, "training binding cannot relabel another scientific phase")
    mode = "owner_head_readback" if checkpoint_slot == "parent_reload" else "train_batch" if stage == "train" else "owned_chunk"
    if mode == "owner_head_readback":
        require(stage == "next_use" and generation == 2, "gen2 original parent reload is a read-only next-use phase")
    require((mode == "train_batch" and len(windows) == 16)
            or (mode == "owned_chunk" and 1 <= len(windows) <= 64)
            or (mode == "owner_head_readback" and not windows and head["kind"] == "owner"),
            "original A2 call-size/mode boundary")
    if stage in {"train", "validation_parent", "validation_candidate", "next_use"}:
        require(generation in (1, 2), "original generation domain")
    profile = decode(pinned(profile_pin, 65536))
    require(profile["source_kind"] == "har_science" and seed in profile["seeds"], "actual shared scientific profile")
    require(actual_head_sha(head) == expected_head_sha, "exact preselected complete head bytes")

    if stage.startswith("E_"):
        require(chain is not None and type(chain) is references["chain_ledger"].StudyChain
                and chain.phase == "E", "qualified chain has actually released E")
        slot = ("E_theta0", "E_adopted1", "E_adopted2").index(stage)
        state = chain.state(arm, seed)
        require(generation == slot and len(state["e"]) == slot and not state["blocked"]
                and state["heads"][slot].json_sha256 == expected_head_sha, "actual retained E slot")
    elif chain is not None:
        require(chain.phase == "SELECTIONS", "no new fitting/selection after E")
    require(type(original_cost_records) is VerifiedCostPrefix, "owned immutable cost prefix")
    costs = original_cost_records.unit_report(identity)
    require(not costs["unresolved_phases"]
            and all(costs["counts"][k]["exact"] is not None for k in ("reader_calls", "native_calls")),
            "no replacement work after unknown original work")
    require(all(v != "VIOLATION" for v in costs["budget_status"].values()), "previous resource violation")
    used = 0 if costs["phase_count"] == 0 else costs["active_ns"]
    require(used is not None and used < MAX_ACTIVE_NS, "original unit active budget available")
    remaining = MAX_ACTIVE_NS - used
    if stage == "train":
        reserved = costs["training_reader_reservation_by_generation"][str(generation)]
        require(reserved + len(windows) <= 1024, "same whole-generation Reader reservation cap")
    stage_code = {"train": "tr", "validation_parent": "vp", "validation_candidate": "vc",
                  "next_use": "nu", "E_theta0": "e0", "E_adopted1": "e1", "E_adopted2": "e2"}[stage]
    slot_code = {"theta0": "t0", "parent": "p", "candidate": "c", "adopted1": "a1",
                 "adopted2": "a2", "parent_reload": "pl", "selected_next_use": "sn"}[checkpoint_slot]
    operation = token(f"a2.a{ARMS.index(arm)}.s{SEEDS.index(seed)}.g{generation}.{stage_code}.{slot_code}.{ordinal:03d}")
    unit_root, transport_root = pathlib.Path(unit_root), pathlib.Path(transport_root)
    require(unit_root.is_absolute() and unit_root.is_dir() and transport_root.is_absolute(),
            "original private unit and transport roots")
    output, transport = unit_root / operation, transport_root / operation
    require(not output.exists(), "never retry or replace an existing original invocation")
    require(len(str(transport)) <= 72 and not transport.exists(), "new bounded original socket directory")
    value = {"schema": "hepta.research.har.a2-invocation.v1", "mode": mode,
             "unit_id": identity, "arm": arm, "seed": seed, "learning_generation": generation,
             "checkpoint_slot": checkpoint_slot, "phase": stage, "ordinal": ordinal,
             "invocation_id": operation, "scope_id": operation + ".scope", "run_id": operation + ".run",
             "executable_sha256": digest(binary_sha), "frozen_source_manifest_sha256": digest(a2_source_manifest_sha),
             "profile": profile_pin, "head": head, "windows": [w.a2() for w in windows],
             "clock": caller_clock(outer_begin_sample, remaining, span_ns),
             "output_directory": str(output), "unit_output_directory": str(unit_root),
             "transport_directory": str(transport) if mode == "owned_chunk" else None}
    # The outer one-shot dispatcher consumes this exact artifact and remaining
    # budget. Preparing an input does not claim that the model was executed.
    binding_pin = None if training_binding is None else put_json(
        unit_root / (operation + ".TRAINING_BINDING.json"), training_binding, 65536)
    pin = put_json(unit_root / (operation + ".INPUT.json"), value, 1048576)
    return {"input": pin, "training_binding": binding_pin, "reader_reserved": len(windows), "native_reserved": 0,
            "unit": identity, "phase_id": operation, "remaining_active_ns_at_original_begin": remaining,
            "cost_guard": costs, "actual_execution": False}
