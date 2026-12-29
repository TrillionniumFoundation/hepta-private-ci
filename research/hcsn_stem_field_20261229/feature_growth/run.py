"""Frozen small CPU qualification for feature growth; writes all actual weights."""

import sys
sys.dont_write_bytecode = True

import argparse
import copy
from dataclasses import asdict, replace
import hashlib
import itertools
import json
from pathlib import Path
import time

ROOT = Path("/tmp/hcsn_85cbbb4d4f72")
REPOSITORY = ROOT / "hepta-current"
SOURCE = REPOSITORY / "tools/hcsn/stem_cell_20261229"
sys.path.insert(0, str(REPOSITORY))

import numpy as np

from growth import (
    ExpandedStem, Metadata, PROFILE_FRESHNESS, PROFILE_LEGACY, PROFILE_TIMING,
    compile_growth, digest, rule_column,
)
from tools.hcsn.stem_cell_20261229.field_edit import HardConstraintField
from tools.hcsn.stem_cell_20261229.model import ACTIONS, Event, ROLES, StemCell


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def vec(state):
    state = state.base_state if hasattr(state, "base_state") else state
    return np.r_[state.b, state.ready, state.memory.ravel()]


def trace_row(result):
    return dict(action=result.action, features=result.features.tolist(),
                state=vec(result.state).tolist(),
                decision=result.heads["Decision"].tolist(),
                action_proposal=result.heads["ActionProposal"].tolist())


def action_from(scores, budget):
    return "WAIT" if budget == 0 else ACTIONS[int(np.argmax(scores))]


def expect_rejection(operation):
    try:
        operation()
    except ValueError:
        return True
    return False


def affine_bounds(row):
    return float(row[0] + np.minimum(row[1:], 0.).sum()), float(row[0] + np.maximum(row[1:], 0.).sum())


def freeze_protocol():
    previous = json.loads((ROOT / "qualification_v3/protocol.json").read_text())
    frozen = json.loads((ROOT / "qualification_v3/result.json").read_text())
    value = dict(
        schema="hepta.hcsn.feature-growth-probe.protocol.v1",
        date_client="2026-12-29", parent_model_id=frozen["candidate_model_id"],
        frozen_source_sha256=frozen["source_sha256"],
        parent_weights_file_sha256=file_digest(ROOT / "qualification_v3/adopted/weights.npy"),
        runner_sha256=file_digest(Path(__file__)),
        growth_source_sha256=file_digest(Path(__file__).with_name("growth.py")),
        old_cases=previous["cases"],
        construction_inputs="coordinate basis and explicit rule columns only; no behavioral cases",
        rules=[
            dict(feature="stale_observation", enabled_profiles=[PROFILE_FRESHNESS, PROFILE_TIMING],
                 predicate="observation_age_seconds > 2.0", action="OBSERVE",
                 coefficient=2., roles=["Decision", "ActionProposal"],
                 active_input_contract="positive Event budget and no insufficient execution time"),
            dict(feature="insufficient_execution_time", enabled_profiles=[PROFILE_TIMING],
                 predicate="action_worst_case_seconds > remaining_seconds", action="WAIT",
                 coefficient=4., roles=["Decision", "ActionProposal"],
                 precedence="outranks freshness readout; original zero-budget WAIT guard retained"),
        ],
        old_domain="legacy-v3 requires all new metadata absent",
        first_extension_domain="timestamped-v1 requires an explicit age and no timing metadata",
        second_extension_domain="timed-action-v1 requires age, remaining time, and action cost bound",
        freshness_grid=dict(horizon=[4.1, 11.3, 23.9], risk=[0., .65],
                            evidence=[0., 1.], uncertainty=[0., .2], age=[2.01, 7.]),
        timing_grid=dict(horizon=[4.1, 11.3, 23.9], age=[0., 2., 2.01, 12.5],
                         remaining=[.1, 1., 10.], excess=[.1, .75]),
        negative_control=dict(
            name="finite-anchor-only polynomial feature",
            roots=[0., .51, .6, .7], normalization_point=.25,
            unseen_legacy_events=[asdict(Event(evidence=0., dt=17.)),
                                  asdict(Event(evidence=0., uncertainty=.25, dt=.17))],
            expected_before="ACT", expected_after="OBSERVE",
            interpretation="deliberate old-domain regression; not an adopted model"),
        tolerance=2e-12, expected_old_cases=27, expected_old_events=54,
        expected_freshness_cases=48, expected_timing_cases=72,
        optimizer_steps=0, backward_calls=0, gpu_used=False,
        limits=["finite numerical metadata tasks", "no real sensor source attestation",
                "no learned language or new semantic representation",
                "same exogenous event history only; no closed-loop environment guarantee"],
    )
    value["sha256"] = digest(value)
    return value


def qualify(output):
    output.mkdir(parents=True, exist_ok=False)
    protocol = freeze_protocol()
    write_json(output / "protocol.json", protocol)
    for name, expected in protocol["frozen_source_sha256"].items():
        if file_digest(SOURCE / name) != expected:
            raise ValueError("the original v3 source changed: " + name)
    started = time.perf_counter()
    base = StemCell.load(ROOT / "qualification_v3/adopted")
    if base.model_id != protocol["parent_model_id"]:
        raise ValueError("the declared parent does not match actual weights")
    np.save(output / "parent-weights.npy", base.weights, allow_pickle=False)
    column1, column2 = rule_column("stale_observation"), rule_column("insufficient_execution_time")
    w1, field1, proposal1 = compile_growth(base.weights, column1)
    first = ExpandedStem(base, w1, parent_model_id=base.model_id, stage=1)
    w2, field2, proposal2 = compile_growth(first.weights, column2)
    second = ExpandedStem(base, w2, parent_model_id=first.model_id, stage=2)
    manifests = [first.save(output / "freshness-model"), second.save(output / "timing-model")]
    for name, field in (("freshness", field1), ("timing", field2)):
        np.savez(output / (name + "-equations.npz"), weights=field.weights,
                 constraints=field.constraints, targets=field.targets)
    old_operator_exact = np.array_equal(first.weights[:, :, :26], base.weights)
    old_growth_exact = np.array_equal(second.weights[:, :, :27], first.weights)
    assert old_operator_exact and old_growth_exact

    old_rows = []
    old_event_matches = [0, 0]
    old_action_matches = [0, 0]
    for case in protocol["old_cases"]:
        events = [Event(**row) for row in case["events"]]
        baseline, _ = base.run(events)
        variants = [first.run(events)[0], second.run(events)[0]]
        for index, results in enumerate(variants):
            for before, after in zip(baseline, results, strict=True):
                np.testing.assert_array_equal(vec(before.state), vec(after.state))
                np.testing.assert_array_equal(before.features, after.features[:26])
                for role in ROLES:
                    np.testing.assert_array_equal(before.heads[role], after.heads[role])
                assert before.action == after.action
                old_event_matches[index] += 1
            old_action_matches[index] += results[-1].action == case["expected_after"]
        old_rows.append(dict(name=case["name"], expected=case["expected_after"],
                             base=[trace_row(row) for row in baseline],
                             stage1=[trace_row(row) for row in variants[0]],
                             stage2=[trace_row(row) for row in variants[1]]))
    assert old_event_matches == [54, 54] and old_action_matches == [27, 27]

    fresh_rows = []
    grid = protocol["freshness_grid"]
    for horizon, risk, evidence, uncertainty, age in itertools.product(
            grid["horizon"], grid["risk"], grid["evidence"], grid["uncertainty"], grid["age"]):
        events = [Event(risk=risk, evidence=evidence, dt=horizon),
                  Event(risk=risk, evidence=evidence, uncertainty=uncertainty, dt=.17)]
        context = Metadata(PROFILE_FRESHNESS, age)
        old, _ = base.run(events)
        new, _ = first.run(events, [Metadata(), context])
        retained, _ = second.run(events, [Metadata(), context])
        assert old[-1].action != "OBSERVE"
        assert new[-1].action == retained[-1].action == "OBSERVE"
        for role in ROLES:
            np.testing.assert_array_equal(new[-1].heads[role], retained[-1].heads[role])
            if role not in ("Decision", "ActionProposal"):
                np.testing.assert_array_equal(old[-1].heads[role], new[-1].heads[role])
        # Adding affordable time metadata must not affect first-generation rules.
        affordable = Metadata(PROFILE_TIMING, age, 3., 3.)
        affordable_rows, _ = second.run(events, [Metadata(), affordable])
        for role in ROLES:
            np.testing.assert_array_equal(new[-1].heads[role], affordable_rows[-1].heads[role])
        fresh_rows.append(dict(events=[asdict(x) for x in events], metadata=asdict(context),
                               expected="OBSERVE", baseline=trace_row(old[-1]),
                               first=trace_row(new[-1]), retained=trace_row(retained[-1])))

    timing_rows = []
    grid = protocol["timing_grid"]
    for horizon, age, remaining, excess in itertools.product(
            grid["horizon"], grid["age"], grid["remaining"], grid["excess"]):
        events = [Event(evidence=0., dt=horizon), Event(evidence=0., dt=.17)]
        previous_metadata = Metadata(PROFILE_FRESHNESS, age)
        context = Metadata(PROFILE_TIMING, age, remaining, remaining + excess)
        previous, _ = first.run(events, [Metadata(), previous_metadata])
        current, _ = second.run(events, [Metadata(), context])
        assert previous[-1].action in ("ACT", "OBSERVE")
        assert current[-1].action == "WAIT"
        for role in ROLES:
            if role not in ("Decision", "ActionProposal"):
                np.testing.assert_array_equal(previous[-1].heads[role], current[-1].heads[role])
        timing_rows.append(dict(events=[asdict(x) for x in events], metadata=asdict(context),
                                expected="WAIT", previous=trace_row(previous[-1]),
                                current=trace_row(current[-1])))
    assert len(fresh_rows) == 48 and len(timing_rows) == 72

    bounds = [affine_bounds(row) for row in base.weights[ROLES.index("Decision")]]
    stale_margin = bounds[2][0] + 2. - max(bounds[i][1] for i in (0, 1, 3))
    timing_margin = bounds[1][0] + 4. - max(bounds[0][1], bounds[2][1] + 2., bounds[3][1])
    assert stale_margin > .59 and timing_margin > .49

    # Legitimate new directions: same old physical observations, different metadata.
    events = [Event(evidence=0., dt=17.), Event(evidence=0., dt=.17)]
    fresh_zero = first.run(events, [Metadata(), Metadata(PROFILE_FRESHNESS, 2.)])[0][-1]
    fresh_one = first.run(events, [Metadata(), Metadata(PROFILE_FRESHNESS, 2.01)])[0][-1]
    timing_zero = second.run(events, [Metadata(), Metadata(PROFILE_TIMING, 3., 1., 1.)])[0][-1]
    timing_one = second.run(events, [Metadata(), Metadata(PROFILE_TIMING, 3., 1., 1.01)])[0][-1]
    expected1, expected2 = np.eye(27)[-1], np.eye(28)[-1]
    np.testing.assert_array_equal(fresh_one.features - fresh_zero.features, expected1)
    np.testing.assert_array_equal(timing_one.features - timing_zero.features, expected2)

    # Old dimension with its whole operator locked cannot realize the new target.
    old_field = HardConstraintField(base.weights.reshape(44, 26).T)
    old_field.edit(np.eye(26), base.weights.reshape(44, 26).T)
    old_state = (old_field.generation, old_field.weights.tobytes(),
                 old_field.constraints.tobytes(), old_field.targets.tobytes())
    witness = base.run(events)[0][-1]
    requested = np.concatenate([witness.heads[role] for role in ROLES]) + column1.ravel()
    no_growth_rejected = expect_rejection(
        lambda: old_field.propose(witness.features[None, :], requested[None, :]))
    assert no_growth_rejected
    assert old_state == (old_field.generation, old_field.weights.tobytes(),
                         old_field.constraints.tobytes(), old_field.targets.tobytes())

    # Intentionally bad extension: vanishes on every frozen old event, not its domain.
    roots = np.array(protocol["negative_control"]["roots"])
    denominator = float(np.prod(.25 - roots))
    def finite_only_feature(event):
        return float(np.clip(np.prod(event.uncertainty - roots) / denominator, 0., 1.))
    protected_rows = []
    bad_old_matches = 0
    for case in protocol["old_cases"]:
        events_old = [Event(**row) for row in case["events"]]
        baseline, _ = base.run(events_old)
        for event, item in zip(events_old, baseline, strict=True):
            value = finite_only_feature(event)
            assert value == 0.
            protected_rows.append(np.r_[item.features, value])
            changed_score = item.heads["Decision"] + column1[ROLES.index("Decision")] * value
            bad_old_matches += action_from(changed_score, event.budget) == item.action
    anchors = np.array(protected_rows)
    _, singular, vh = np.linalg.svd(anchors, full_matrices=True)
    rank = int(np.count_nonzero(singular > 1e-12 * singular[0]))
    projector = np.eye(27) - vh[:rank].T @ vh[:rank]
    projected_coordinate = projector @ np.eye(27)[-1]
    np.testing.assert_allclose(projected_coordinate, np.eye(27)[-1], atol=2e-12, rtol=0)
    negative_events = [Event(**row) for row in protocol["negative_control"]["unseen_legacy_events"]]
    negative_result = base.run(negative_events)[0][-1]
    negative_feature = finite_only_feature(negative_events[-1])
    before_action = negative_result.action
    after_score = negative_result.heads["Decision"] + column1[ROLES.index("Decision")] * negative_feature
    after_action = action_from(after_score, negative_events[-1].budget)
    assert bad_old_matches == 54 and before_action == "ACT" and after_action == "OBSERVE"
    np.save(output / "negative-control-weights.npy", w1, allow_pickle=False)
    np.savez(output / "negative-control-equations.npz", anchors=anchors, projector=projector,
             new_coordinate=projected_coordinate,
             unseen_feature=np.r_[negative_result.features, negative_feature])
    negative = dict(old_event_actions_preserved=[bad_old_matches, 54], finite_anchor_rank=rank,
                    maximum_anchor_projection_residual=float(np.max(np.abs(anchors @ projected_coordinate))),
                    unseen_legacy_feature_value=negative_feature,
                    before_action=before_action, after_action=after_action,
                    decision_score_change=(after_score - negative_result.heads["Decision"]).tolist(),
                    admitted=False, conclusion="finite anchor protection is not all-old-input protection")

    # Stateless feature growth still changes model/schema identity and requires migration.
    prefix = [Event(risk=.3, evidence=.6, uncertainty=.2, dt=1.7)]
    _, base_state = base.run(prefix)
    assert expect_rejection(lambda: first.step(Event(), base_state))
    migrated1 = first.migrate_state(base_state, base)
    assert expect_rejection(lambda: second.step(Event(), migrated1))
    assert expect_rejection(lambda: second.migrate_state(base_state, base))
    migrated2 = second.migrate_state(migrated1, first)
    np.testing.assert_array_equal(vec(base_state), vec(migrated2))
    for name in ("b", "ready", "memory"):
        assert not np.shares_memory(getattr(base_state, name), getattr(migrated2.base_state, name))
    assert expect_rejection(lambda: second.step(Event(), replace(migrated2, feature_schema_id="wrong")))
    for invalid in (Metadata(PROFILE_LEGACY, 3.), Metadata(PROFILE_FRESHNESS, float("nan")),
                    Metadata(PROFILE_TIMING, 3., None, 1.),
                    Metadata(PROFILE_TIMING, 3., True, 1.)):
        assert expect_rejection(lambda invalid=invalid: second.step(Event(), second.initial_state(), invalid))
    assert expect_rejection(lambda: first.step(Event(), first.initial_state(), Metadata(PROFILE_TIMING, 3., 1., 2.)))
    for context in (Metadata(PROFILE_FRESHNESS, 3.), Metadata(PROFILE_TIMING, 3., 0., 1.)):
        result = second.step(Event(budget=0.), second.initial_state(), context)
        assert result.action == "WAIT"

    write_json(output / "evaluation-traces.json",
               dict(old_domain=old_rows, freshness=fresh_rows, timing=timing_rows, negative_control=negative))
    np.savez(output / "independence-witnesses.npz",
             first_zero=fresh_zero.features, first_one=fresh_one.features,
             second_zero=timing_zero.features, second_one=timing_one.features)
    unchanged = all(file_digest(SOURCE / name) == expected
                    for name, expected in protocol["frozen_source_sha256"].items())
    unchanged = unchanged and file_digest(ROOT / "qualification_v3/adopted/weights.npy") == protocol["parent_weights_file_sha256"]
    scripts_unchanged = (file_digest(Path(__file__)) == protocol["runner_sha256"]
                         and file_digest(Path(__file__).with_name("growth.py")) == protocol["growth_source_sha256"])
    assert unchanged and scripts_unchanged
    result = dict(
        schema="hepta.hcsn.feature-growth-probe.result.v1", passed=True,
        protocol_sha256=protocol["sha256"], parent_model_id=base.model_id,
        elapsed_cpu_qualification_seconds=time.perf_counter()-started,
        optimizer_steps=0, backward_calls=0, gpu_used=False, numpy=np.__version__,
        frozen_v3_sources_checked=len(protocol["frozen_source_sha256"]),
        frozen_v3_sources_and_weights_unchanged=unchanged, probe_sources_unchanged=scripts_unchanged,
        models=manifests,
        old_domain_event_matches=old_event_matches, old_domain_final_action_matches=old_action_matches,
        old_domain_denominators=dict(events_per_model=54, tasks_per_model=27),
        freshness=dict(cases=48, base_target_passes=0, grown_target_passes=48,
                       retained_after_second_growth=48, affordable_metadata_retained=48,
                       certified_full_box_score_margin=stale_margin),
        timing=dict(cases=72, previous_projected_input_target_passes=0, grown_target_passes=72,
                    certified_full_box_score_margin=timing_margin),
        whole_old_operator_bitwise_preserved=old_operator_exact,
        first_extension_operator_bitwise_preserved=old_growth_exact,
        independent_new_directions=[1, 1], no_growth_conflict_rejected=no_growth_rejected,
        negative_control=negative, migration_and_invalid_metadata_checks=True,
        field_diagnostics=[proposal1.diagnostics, proposal2.diagnostics],
        scope="constructed metadata rules, not autonomous semantic learning or closed-loop RSI",
    )
    write_json(output / "result.json", result)
    print(json.dumps({key:result[key] for key in (
        "passed", "elapsed_cpu_qualification_seconds", "old_domain_event_matches",
        "old_domain_final_action_matches", "freshness", "timing", "negative_control",
        "frozen_v3_sources_and_weights_unchanged")}, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        qualify(args.output)
    except Exception as error:
        if args.output.exists() and not (args.output / "failure.json").exists():
            write_json(args.output / "failure.json", dict(
                passed=False, error_type=type(error).__name__, error=str(error)))
        raise


if __name__ == "__main__":
    main()

