"""Six fixed training arms from original A2/native returns; no work at import.

Internal entry for an admitted UnitSession. parent_a2 is the complete object
returned by session.a2 for an already costed ordinary parent read. All data reads,
method calculations, numerical return checks and retained head writes occur in
session.host or session.a2. The frozen arm never enters this function.
"""
import pathlib

from bindings import ARMS, SEEDS, require, pinned, pin, decode, put, put_json, json_bytes
import training_binding
import native_inputs
import native_update_result
import feature_native
import baseline_bridge
import immutable_heads
from head_artifacts import checked_profile, validate_document
from raw_projection import original_invocation

MINIBATCH_ARMS = ("hia_local", "last_row", "shuffled_credit", "reverse_mode")
STEPS = {"hia_local": 64, "last_row": 64, "shuffled_credit": 64,
         "reverse_mode": 64, "two_sided": 32, "box_lsq": 1}


def _phase_id(session, generation, part, index=None):
    suffix = part if index is None else f"{part}.{index:03d}"
    return f"optimizer.a{ARMS.index(session.arm)}.s{SEEDS.index(session.seed)}.g{generation}.{suffix}"


def _parent_from_costed_original(session, generation, parent_pin, parent_a2, profile_pin, modules):
    facts = original_invocation(parent_a2["input"], session.config["a2_qualification"],
                                modules["a2_retained_checker"], capacity_config=session.config)
    inv, record = facts["invocation"], parent_a2["cost"]["cost_record"]
    require(inv["unit_id"] == session.identity and inv["arm"] == session.arm
            and inv["seed"] == session.seed and inv["learning_generation"] == generation
            and inv["mode"] in ("owned_chunk", "owner_head_readback")
            and inv["phase"] in ("validation_parent", "next_use")
            and inv["profile"] == profile_pin, "same original ordinary parent before this fit; never E")
    require(record in session.records and record["status"] == "COMPLETE"
            and record["phase_id"] == inv["invocation_id"]
            and record["unit"] == session.identity,
            "parent Reader work already has its original complete cost row")
    actual = pin(pathlib.Path(inv["output_directory"]) / "SELECTED_HEAD.bytes", 65536)
    immutable_heads.same_payload(parent_pin, actual)
    validate_document(decode(pinned(parent_pin, 65536)), checked_profile(profile_pin))
    return facts


def _prepare(session, generation, parent_pin, parent_a2, curator, schedule_pin,
             profile_pin, chain, modules, phase):
    require(type(chain) is modules["chain_ledger"].StudyChain and chain.phase == "SELECTIONS",
            "candidate fitting precedes the fixed E release")
    _parent_from_costed_original(session, generation, parent_pin, parent_a2, profile_pin, modules)
    role = training_binding.from_curator(curator, generation)
    binding = put_json(phase.root / "TRAINING_ROLE.json", training_binding.role_binding(role), 65536)
    slot = immutable_heads.reserve_generation(
        session.root, session.arm, session.seed, generation, parent_pin, binding, schedule_pin)
    require(immutable_heads.STEPS[session.arm] == STEPS[session.arm], "same fixed method step count")
    if session.arm == "box_lsq":
        batches = ()
    else:
        epochs = 2 if session.arm == "two_sided" else 4
        batches = tuple(batch for epoch in range(epochs)
                        for batch in training_binding.batches(
                            role, schedule_pin, session.seed, generation, epoch, session.arm))
        require(len(batches) == STEPS[session.arm]
                and [batch.step for batch in batches] == list(range(STEPS[session.arm])),
                "complete original epoch/batch order")
    receipt = put_json(phase.root / "PREPARED_GENERATION.json", {
        "schema": "hepta.learn.har.a4-generation-prepared.v3",
        "unit": session.identity, "learning_generation": generation, "arm": session.arm,
        "generation_parent": parent_pin, "actual_parent_input": parent_a2["input"],
        "actual_parent_cost_receipt_sha256": parent_a2["cost"]["cost_record"]["receipt_sha256"],
        "whole_training_role": binding, "schedule": schedule_pin, "candidate_slot": slot,
        "fixed_method_steps": STEPS[session.arm],
        "training_reader_calls_planned": 0 if session.arm == "box_lsq" else 1024,
        "native_calls_planned": (256 if session.arm == "box_lsq" else
                                 0 if session.arm == "two_sided" else
                                 1024 if session.arm == "reverse_mode" else 1088),
        "automatic_retries": 0, "adoption_authority": False,
    }, 65536)
    phase.receipts.append(receipt)
    return {"role": role, "binding": binding, "slot": slot, "batches": batches}


def _training_a2(session, generation, batch, head, ordinal, profile_pin, chain):
    # "parent" is the current step's input slot. The unchanged generation
    # regularization parent is separately bound in every actual method result.
    return session.a2(
        generation=generation, stage="train", ordinal=ordinal, checkpoint_slot="parent",
        windows=batch.windows, head={"kind": "file", "artifact": head},
        expected_head_sha=head["sha256"], profile_pin=profile_pin,
        chain=chain, training_batch=batch)


def _actual_training(session, returned, batch, expected_head, modules):
    actual = native_inputs.training_batch(
        returned["input"], session.config["a2_qualification"], batch, modules,
        capacity_config=session.config)
    immutable_heads.same_payload(expected_head, actual.head_pin)
    record = returned["cost"]["cost_record"]
    require(record in session.records and record["status"] == "COMPLETE"
            and record["phase_id"] == actual.facts["invocation"]["invocation_id"],
            "this actual training batch is already accounted")
    return actual


def _eligibility_rows(phase, actual, modules):
    rows = []
    for index in range(16):
        directory = phase.root / f"eligibility.{index:02d}"
        directory.mkdir()
        prepared = native_inputs.eligibility_input(directory, actual, index, modules["wire"])
        returned = phase.native(prepared)
        rows.append(native_inputs.checked_eligibility(
            prepared, returned, actual, index, modules["wire"]))
        # Declared logical work of the extra eligibility kernel, in addition
        # to the separately counted real Reader work; not an instruction count.
        phase.counts["source_rows"] += 16
        phase.counts["attention_pairs"] += 136
    return rows


def _write_step(session, generation, step, prepared, current, method_return, profile_pin, modules, phase):
    output = immutable_heads.write_step_head(
        session.root / f"head.g{generation}.step.{step:03d}.json",
        profile_pin, prepared["slot"], current, method_return, step, modules)
    phase.receipts.extend([method_return, output["origin"]])
    return output


def _minibatch_step(session, generation, batch, current, parent_pin, actual_a2,
                    prepared, profile_pin, modules, dependencies, dependency_pin, phase):
    actual = _actual_training(session, actual_a2, batch, current, modules)
    rows = _eligibility_rows(phase, actual, modules)
    if session.arm == "reverse_mode":
        method = baseline_bridge.reverse_step(
            phase.root, actual, parent_pin, rows, modules, dependencies, dependency_pin)
    else:
        credit = native_inputs.credits(phase.root, session.arm, actual, rows, modules)
        directory = phase.root / "update"
        directory.mkdir()
        update = native_inputs.update_input(directory, actual, parent_pin, credit, modules["wire"])
        returned = phase.native(update)
        method = native_update_result.record_native_step(
            phase.root, actual, parent_pin, update, returned, modules["wire"])
    return _write_step(session, generation, batch.step, prepared, current,
                       method, profile_pin, modules, phase)


def _two_probes(session, generation, step, current, schedule_pin, profile_pin, modules, phase):
    profile = checked_profile(profile_pin)
    raw = pinned(current, 65536)
    document = validate_document(decode(raw), profile)
    direction = baseline_bridge.scheduled_direction(schedule_pin, session.seed, generation, step)
    plus, minus = modules["exact_learning"].two_sided_points(
        native_inputs.parameters(document)[24:], direction)
    outputs = []
    for name, theta in (("plus", plus), ("minus", minus)):
        probe = dict(document)
        probe.update(value_q24=theta[:12], local_q24=theta[12:24], bias_q24=theta[24])
        validate_document(probe, profile)
        outputs.append(put(phase.root / (name + ".head.json"),
                           raw if probe == document else json_bytes(probe), 65536))
    receipt = put_json(phase.root / "PROBE_ORIGIN.json", {
        "schema": "hepta.learn.har.a4-two-probes.v3", "unit": session.identity,
        "learning_generation": generation, "step": step, "current_head": current,
        "schedule": schedule_pin, "direction": direction, "plus": outputs[0], "minus": outputs[1],
        "rule": "original exact_learning.two_sided_points; fixed projected plus/minus order",
        "Reader_calls": 0, "native_calls": 0, "adoption_authority": False,
    }, 65536)
    phase.receipts.append(receipt)
    return tuple(outputs)


def _two_sided_step(session, generation, batch, current, parent_pin, probes, returns,
                    prepared, schedule_pin, profile_pin, modules, phase):
    plus = _actual_training(session, returns[0], batch, probes[0], modules)
    minus = _actual_training(session, returns[1], batch, probes[1], modules)
    method = baseline_bridge.two_sided_step(
        phase.root, current, parent_pin, plus, minus, schedule_pin, batch.step, modules)
    return _write_step(session, generation, batch.step, prepared, current,
                       method, profile_pin, modules, phase)


def _box_step(session, generation, parent_pin, parent_a2, prepared, profile_pin,
              modules, dependencies, dependency_pin, phase):
    parent = feature_native.parent_from_original(
        parent_a2["input"], session.config["a2_qualification"], modules,
        capacity_config=session.config)
    immutable_heads.same_payload(parent_pin, parent.head_pin)
    feature_batch = feature_native.begin_features(phase.root, parent, prepared["role"])
    rows = []
    for index in range(256):
        directory = phase.root / f"eligibility.{index:03d}"
        directory.mkdir()
        original = feature_native.feature_input(directory, feature_batch, index, modules["wire"])
        returned = phase.native(original)
        rows.append(feature_native.returned_features(feature_batch, index, returned, modules["wire"]))
        phase.counts["source_rows"] += 16
        phase.counts["attention_pairs"] += 136
    method = baseline_bridge.box_fit(
        phase.root, feature_batch, rows, modules, dependencies, dependency_pin)
    return _write_step(session, generation, 0, prepared, parent_pin,
                       method, profile_pin, modules, phase)


def train_candidate(*, session, generation, parent_pin, parent_a2, curator, schedule_pin,
                    profile_pin, chain, modules, dependencies, dependency_pin):
    """Return only the complete final candidate/origin chain; never select an intermediate."""
    require(session.arm in STEPS and type(generation) is int and generation in (1, 2),
            "six fixed candidate-producing arms and two original generations")
    prepared, _ = session.host(
        _phase_id(session, generation, "setup"), generation, "train",
        lambda phase: _prepare(session, generation, parent_pin, parent_a2, curator,
                               schedule_pin, profile_pin, chain, modules, phase))
    current, origins = parent_pin, []
    if session.arm == "box_lsq":
        result, _ = session.host(
            _phase_id(session, generation, "step", 0), generation, "train",
            lambda phase: _box_step(session, generation, parent_pin, parent_a2, prepared,
                                   profile_pin, modules, dependencies, dependency_pin, phase),
            native_cap=256)
        current, origins = result["head"], [result["origin"]]
    else:
        for batch in prepared["batches"]:
            if session.arm == "two_sided":
                probes, _ = session.host(
                    _phase_id(session, generation, "probes", batch.step), generation, "train",
                    lambda phase: _two_probes(session, generation, batch.step, current,
                                              schedule_pin, profile_pin, modules, phase))
                returns = tuple(_training_a2(
                    session, generation, batch, probes[sign], 2*batch.step+sign, profile_pin, chain)
                                for sign in range(2))
                result, _ = session.host(
                    _phase_id(session, generation, "step", batch.step), generation, "train",
                    lambda phase: _two_sided_step(
                        session, generation, batch, current, parent_pin, probes, returns,
                        prepared, schedule_pin, profile_pin, modules, phase))
            else:
                require(session.arm in MINIBATCH_ARMS, "fixed native or reverse-mode batch arm")
                actual_a2 = _training_a2(
                    session, generation, batch, current, batch.step, profile_pin, chain)
                result, _ = session.host(
                    _phase_id(session, generation, "step", batch.step), generation, "train",
                    lambda phase: _minibatch_step(
                        session, generation, batch, current, parent_pin, actual_a2,
                        prepared, profile_pin, modules, dependencies, dependency_pin, phase),
                    native_cap=16 if session.arm == "reverse_mode" else 17)
            current = result["head"]
            origins.append(result["origin"])

    def close(phase):
        require(len(origins) == STEPS[session.arm], "all original fixed steps returned")
        candidate = immutable_heads.finish_candidate(prepared["slot"], origins, profile_pin, modules)
        require(candidate["candidate"]["sha256"] == current["sha256"],
                "candidate is the last original step, never a selected intermediate")
        receipt = put_json(phase.root / "GENERATION_RESULT.json", {
            "schema": "hepta.learn.har.a4-generation-result.v3", "status": "CANDIDATE_ONLY",
            "unit": session.identity, "learning_generation": generation, "arm": session.arm,
            "prepared_slot": prepared["slot"], "original_step_count": len(origins),
            "complete_candidate": candidate, "automatic_retries": 0,
            "validation_has_not_selected": True, "adoption_authority": False,
        }, 65536)
        phase.receipts.append(receipt)
        return candidate

    candidate, _ = session.host(
        _phase_id(session, generation, "finish"), generation, "train", close)
    return candidate
