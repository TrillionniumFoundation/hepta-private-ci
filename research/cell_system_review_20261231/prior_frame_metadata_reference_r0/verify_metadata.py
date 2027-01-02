"""Authored bounded checks for new metadata semantics; no production execution."""
from dataclasses import asdict, replace
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import os
import struct

from frozen.prior_edit_exact import Model, replay, summaries
from frame_metadata import ExactFrame, Material, migrate_metadata, undo_last_observation
from frame_binding import SnapshotClaim, TargetClaim, prepare_proposal, revalidate_proposal
from history_oracle import original_history_metadata
from packed_prior import inspect_prior_pair, rne_word, seed_prior_sum_word

HISTORIES = ((), (1,), (-1,), (1, 1), (1, -1), (1, 1, 1))
ATOMS = ((F(3, 4), F()), (F(3, 4), F(1, 4)))


def material(raw, atoms=ATOMS):
    return Material(Model(atoms, tuple(x / sum(raw) for x in raw)), raw)


def capture(model, history, generation=17):
    state = replay(model.model, history)
    if history:
        previous = replay(model.model, history[:-1])
        conditional = state.evidence / previous.evidence
        forecast = summaries(previous)["forecast_plus"]
    else:
        conditional, forecast = F(1), F(1, 2)
    result = ExactFrame(model, state, history, generation, len(history),
                        conditional, forecast, sum(model.raw_prior, F()))
    result.validate()
    return result


def owner_claim(frame):
    # Writer revisions deliberately differ from numeric cursor/sequence.
    digest = lambda label: sha256(label.encode()).hexdigest()
    parent = (digest("checkpoint:" + capture(frame.material, frame.history[:-1],
                                             frame.generation).digest())
              if frame.history else "0" * 64)
    return SnapshotClaim(digest("synthetic-owner"), digest("scope"),
                         digest("old-definition"), digest("source-frontier"),
                         frame.material.digest(), digest("checkpoint:" + frame.digest()),
                         parent, frame.digest(), frame.generation, 3,
                         1000 + 7 * frame.sequence, 100 + frame.sequence, False, False)


def target_claim(candidate):
    return TargetClaim(sha256(b"synthetic-selection").hexdigest(), candidate.digest(),
                       sha256(b"candidate-definition").hexdigest(), 18)


def reject(call):
    try:
        call()
    except ValueError as error:
        return str(error)
    raise AssertionError("expected refusal")


def packed_fixture(weight_word, label):
    model = bytearray(1712)
    model[:8] = b"GPMODR00"
    struct.pack_into("<3Q", model, 8, 1, 33, 64)
    for offset, name in ((32, label), (64, "synthetic-p-rule"), (96, "synthetic-h-rule")):
        model[offset:offset + 32] = sha256(name.encode()).digest()
    for offset, value in ((128, F(3, 4)), (392, F(1, 4)), (656, F(1, 4)),
                          (920, F(3, 4)), (1448, F(1, 64))):
        struct.pack_into("<33Q", model, offset, *(rne_word(value),) * 33)
    struct.pack_into("<33Q", model, 1184, *(weight_word,) * 33)
    return bytes(model)


def run():
    base = material((F(1), F(1)))
    candidate = material((F(3), F(1)))
    cases, hidden_visits = [], 0
    requests = [(base, candidate, history, "original_two_atom") for history in HISTORIES]
    singular_atoms = ((F(3, 4), F(1, 2)), (F(5, 8), F(1, 2)))
    requests.append((material((F(1), F(1)), singular_atoms),
                     material((F(3), F(1)), singular_atoms),
                     (1, -1, 1), "singular_transition"))
    for case_base, case_candidate, history, label in requests:
        before = capture(case_base, history)
        prefix = capture(case_base, history[:-1]) if history else None
        current = owner_claim(before)
        after = migrate_metadata(before, case_candidate, 18, prefix)
        oracle = original_history_metadata(case_candidate, history)
        hidden_visits += oracle["hidden_path_visits"]
        expected = {"joint": after.after.state.joint,
                    "evidence": after.after.state.evidence,
                    "conditional": after.after.conditional,
                    "forecast_before": after.after.forecast_before,
                    "prior_sum": after.after.prior_sum,
                    "cursor": after.after.state.cursor,
                    "sequence": after.after.sequence}
        assert expected == {key: oracle[key] for key in expected}
        if history:
            current_only = undo_last_observation(after.after.state, history[-1])
            assert current_only == {"conditional": oracle["conditional"],
                                    "forecast_before": oracle["forecast_before"]}
        else:
            current_only = None
        assert after.after.history == before.history
        assert after.after.generation == 18 and before.generation == 17
        plan = prepare_proposal(current, current, before, prefix,
                                owner_claim(prefix) if prefix else None,
                                case_candidate, target_claim(case_candidate))
        assert revalidate_proposal(plan, current) == plan
        assert plan.math == after
        assert before == capture(case_base, history)
        cases.append({"case": label, "history": history, "source": asdict(before),
                      "migration": asdict(after), "current_only_metadata": current_only,
                      "independent_oracle": oracle})

    before = capture(base, (1, 1, 1))
    prefix = capture(base, (1, 1))
    after = migrate_metadata(before, candidate, 18, prefix)
    assert before.conditional == F(49, 76)
    assert after.current_ratio == F(15, 14) and after.prefix_ratio == F(39, 38)
    assert after.after.conditional == after.after.forecast_before == F(35, 52)
    wrong = before.conditional * after.current_ratio
    assert wrong == F(105, 152) and wrong != after.after.conditional
    assert before.conditional != after.after.conditional
    assert before.forecast_before != after.after.forecast_before
    assert before.prior_sum == 2 and after.after.prior_sum == 4

    refusals = {}
    calls = {
        "missing_prefix": lambda: migrate_metadata(before, candidate, 18, None),
        "wrong_prefix_history": lambda: migrate_metadata(
            before, candidate, 18, capture(base, (1, -1))),
        "wrong_prefix_generation": lambda: migrate_metadata(
            before, candidate, 18, replace(prefix, generation=16)),
        "wrong_prefix_model": lambda: migrate_metadata(
            before, candidate, 18, capture(candidate, (1, 1))),
        "cumulative_z_as_last_factor": lambda: migrate_metadata(
            replace(before, conditional=before.state.evidence,
                    forecast_before=before.state.evidence), candidate, 18, prefix),
        "dynamics_change": lambda: migrate_metadata(
            before, material((F(3), F(1)), ((F(5, 8), F()), ATOMS[1])), 18, prefix),
        "generation_reuse": lambda: migrate_metadata(before, candidate, 17, prefix),
        "stale_prior_sum": lambda: replace(after.after, prior_sum=before.prior_sum).validate(),
    }
    dropped = material((F(1), F()))
    calls["support_expansion"] = lambda: migrate_metadata(
        capture(dropped, (1, 1)), base, 18, capture(dropped, (1,)))
    zero_atoms = ((F(1), F()), (F(1, 2), F()))
    possible = material((F(1), F(1)), zero_atoms)
    impossible = material((F(1), F()), zero_atoms)
    calls["zero_new_evidence"] = lambda: migrate_metadata(
        capture(possible, (1, -1)), impossible, 18, capture(possible, (1,)))
    calls["inverse_zero_likelihood"] = lambda: undo_last_observation(
        capture(possible, (1,)).state, 1)
    for name, call in calls.items():
        refusals[name] = reject(call)

    current = owner_claim(before)
    plan = prepare_proposal(current, current, before, prefix, owner_claim(prefix),
                            candidate, target_claim(candidate))
    changes = {"scope": "1" * 64, "owner_identity": "2" * 64,
               "definition": "3" * 64, "source_frontier": "4" * 64,
               "writer_epoch": 4, "revision": 8, "generation": 18,
               "model_digest": candidate.digest(), "checkpoint_digest": "5" * 64,
               "frame_digest": after.after.digest(), "last_observation_micros": 104,
               "previous_checkpoint_digest": "6" * 64,
               "pending": True, "fenced": True}
    for name, value in changes.items():
        refusals["stale_owner_" + name] = reject(
            lambda name=name, value=value: revalidate_proposal(
                plan, replace(current, **{name: value})))
    tampered = replace(plan, math=replace(plan.math, current_ratio=F(1)))
    refusals["mixed_proposal_components"] = reject(
        lambda: revalidate_proposal(tampered, current))
    wrong_generation = replace(plan.math.after, generation=19)
    refusals["candidate_generation_outside_selection"] = reject(
        lambda: revalidate_proposal(
            replace(plan, math=replace(plan.math, after=wrong_generation)), current))
    refusals["candidate_model_outside_selection"] = reject(
        lambda: prepare_proposal(current, current, before, prefix, owner_claim(prefix),
                                 candidate, replace(target_claim(candidate),
                                                    model_digest=base.digest())))
    refusals["cross_owner_prefix_claim"] = reject(
        lambda: prepare_proposal(current, current, before, prefix,
                                 replace(owner_claim(prefix), owner_identity="7" * 64),
                                 candidate, target_claim(candidate)))
    assert current == owner_claim(before) and before == capture(base, (1, 1, 1))

    old_packed = packed_fixture(rne_word(F(1, 64)), "old-model")
    new_packed = packed_fixture(rne_word(F(1, 32)), "new-model")
    pair = inspect_prior_pair(old_packed, new_packed)
    assert pair["old_prior_sum_word"] == rne_word(F(1089, 4096))
    assert pair["new_prior_sum_word"] == rne_word(F(1089, 2048))
    assert seed_prior_sum_word(new_packed) != seed_prior_sum_word(old_packed)
    altered = bytearray(new_packed)
    struct.pack_into("<Q", altered, 128, rne_word(F(5, 8)))
    struct.pack_into("<Q", altered, 392, rne_word(F(3, 8)))
    refusals["packed_dynamics_change"] = reject(
        lambda: inspect_prior_pair(old_packed, bytes(altered)))
    reused = bytearray(new_packed)
    reused[32:64] = old_packed[32:64]
    refusals["packed_opaque_tag_reuse"] = reject(
        lambda: inspect_prior_pair(old_packed, bytes(reused)))
    zero = bytearray(new_packed)
    struct.pack_into("<Q", zero, 1184, 0)
    refusals["packed_zero_weight"] = reject(
        lambda: inspect_prior_pair(old_packed, bytes(zero)))
    assert rne_word(F(1) + F(1, 1 << 53)) == 0x3FF0000000000000
    assert rne_word(F(1) + F(3, 1 << 53)) == 0x3FF0000000000002
    return {"schema": "hepta.prior-frame-metadata.reference.r0", "status": "passed",
            "migration_cases": cases, "independent_hidden_path_visits": hidden_visits,
            "wrong_conditional_without_prefix_ratio": wrong, "refusals": refusals,
            "packed_prior_pair": pair, "original_state_unchanged": True,
            "scientific_samples": 0, "native_calls": 0, "live_owner_writes": 0,
            "legacy_reference_grid_rerun": False}


if __name__ == "__main__":
    result = run()
    def rational(value):
        if type(value) is F:
            return [str(value.numerator), str(value.denominator)]
        raise TypeError(type(value).__name__)
    raw = (json.dumps(result, default=rational, sort_keys=True, indent=2) + "\n").encode()
    with Path("RESULT_R0.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open('.', os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps({"status": result["status"], "cases": len(result["migration_cases"]),
                      "refusals": len(result["refusals"])}))
