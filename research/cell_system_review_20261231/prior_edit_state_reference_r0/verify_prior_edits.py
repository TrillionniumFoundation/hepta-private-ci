"""One deterministic finite reference; never installs a model."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import time

from prior_edit_exact import Model, advance, replace_prior, replay, saved, seed, summaries
from path_oracle import posterior_from_paths


def rational_json(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


def rejected(call):
    try:
        call()
    except ValueError as error:
        return str(error)
    raise AssertionError("expected rejection")


def run():
    started = time.monotonic()
    atoms = ((F(5, 8), F(1, 16)), (F(5, 8), F(3, 8)),
             (F(7, 8), F(1, 16)), (F(7, 8), F(3, 8)))
    base = Model(atoms, (F(1, 4),) * 4)
    candidates = {
        "forward_tilt": Model(atoms, (F(1, 10), F(2, 10), F(3, 10), F(4, 10))),
        "reverse_tilt": Model(atoms, (F(4, 10), F(3, 10), F(2, 10), F(1, 10))),
        "stable_point": Model(atoms, (F(), F(), F(1), F())),
        "two_endpoints": Model(atoms, (F(1, 2), F(), F(), F(1, 2))),
    }
    cases, identity_checks, composition_checks = [], 0, 0
    commutation_checks, hidden_path_visits = 0, 0
    evidence_sums = {(name, t): F() for name in candidates for t in range(6)}
    for length in range(6):
        for history in product((-1, 1), repeat=length):
            before = replay(base, history)
            assert replace_prior(before, base) == before
            identity_checks += 1
            composed = replace_prior(replace_prior(before, candidates["forward_tilt"]),
                                     candidates["reverse_tilt"])
            assert composed == replace_prior(before, candidates["reverse_tilt"])
            composition_checks += 1
            for name, model in candidates.items():
                after = replace_prior(before, model)
                joint, evidence, visited = posterior_from_paths(atoms, model.weights, history)
                hidden_path_visits += visited
                assert after.joint == joint and after.evidence == evidence
                assert after.cursor == before.cursor and before.model == base
                assert after == replay(model, history)
                evidence_sums[name, length] += evidence
                cases.append({"candidate": name, "history": history,
                              "old": saved(before), "new": saved(after),
                              "evidence_ratio": after.evidence / before.evidence})
                if length < 5:
                    for observation in (-1, 1):
                        assert advance(after, observation) == replace_prior(advance(before, observation), model)
                        commutation_checks += 1
    assert all(value == 1 for value in evidence_sums.values())
    history = (1, 1, -1, 1, -1)
    before = replay(base, history)
    frozen_before = saved(before)
    support_drop = replace_prior(before, candidates["stable_point"])
    support_rejection = rejected(lambda: replace_prior(support_drop, base))
    changed_atoms = atoms[:2] + ((F(3, 4), atoms[2][1]),) + atoms[3:]
    changed = Model(changed_atoms, base.weights)
    dynamics_rejection = rejected(lambda: replace_prior(before, changed))
    changed_replay = replay(changed, history)
    assert (before.joint, before.evidence) != (changed_replay.joint, changed_replay.evidence)
    assert saved(before) == frozen_before
    naive_reset = seed(candidates["stable_point"])
    migrated = replace_prior(before, candidates["stable_point"])
    assert naive_reset.cursor != migrated.cursor
    assert summaries(naive_reset) != summaries(migrated)
    impossible_atoms = ((F(1), F()), (F(1, 2), F()))
    possible = replay(Model(impossible_atoms, (F(1, 2), F(1, 2))), (1, -1))
    impossible = Model(impossible_atoms, (F(1), F()))
    zero_rejection = rejected(lambda: replace_prior(possible, impossible))
    assert posterior_from_paths(impossible.atoms, impossible.weights, (1, -1))[1] == 0
    malformed = [
        lambda: seed(Model(atoms, (F(1, 3),) * 4)),
        lambda: seed(Model(atoms, (F(-1), F(1), F(1), F()))),
        lambda: seed(Model(((0.625, F(1, 16)),), (F(1),))),
        lambda: advance(before, True),
        lambda: replay(base, (1,) * 9),
        lambda: seed(Model(atoms + atoms + atoms[:1], (F(1, 9),) * 9)),
    ]
    malformed_rejections = [rejected(call) for call in malformed]
    same_marginal_a = ((F(3, 8), F(1, 8)), (F(1, 8), F(3, 8)))
    same_marginal_b = same_marginal_a[::-1]
    ratio = (F(3, 2), F(1, 2))
    plus_a = sum(r * pair[1] for r, pair in zip(ratio, same_marginal_a))
    plus_b = sum(r * pair[1] for r, pair in zip(ratio, same_marginal_b))
    assert sum(x[1] for x in same_marginal_a) == sum(x[1] for x in same_marginal_b) == F(1, 2)
    assert plus_a == F(3, 8) and plus_b == F(5, 8)
    likelihood_diagnostic = {}
    for name, observed in (("calibration", (-1,) * 5), ("contrast", (-1, 1, -1, 1, -1))):
        original = replay(base, observed)
        candidate = replace_prior(original, candidates["stable_point"])
        likelihood_diagnostic[name] = {"history": observed,
                                      "old_evidence": original.evidence,
                                      "candidate_evidence": candidate.evidence}
    assert likelihood_diagnostic["calibration"]["candidate_evidence"] > likelihood_diagnostic["calibration"]["old_evidence"]
    assert likelihood_diagnostic["contrast"]["candidate_evidence"] < likelihood_diagnostic["contrast"]["old_evidence"]
    checks = ["joint_reweight_equals_independent_path_oracle",
              "joint_reweight_equals_new_model_recursive_replay", "identity_edit",
              "composition_of_positive_prior_edits", "advance_reweight_commutation",
              "all_observation_evidence_sums_to_one", "support_expansion_rejected",
              "changed_dynamics_rejected_and_stale_state_differs", "reset_is_not_migration",
              "zero_candidate_evidence_rejected", "malformed_inputs_rejected",
              "equal_marginals_do_not_determine_prior_edit", "likelihood_improves_one_history_and_worsens_another"]
    result = {
        "schema": "hepta.prior-only-edit.exact-reference.r0", "status": "passed",
        "scope": "Finite mathematical reference, not native execution, training, or business-owner migration.",
        "summary_check_count": len(checks), "checks": checks, "cases": cases,
        "exact_migration_cases": len(cases), "unique_histories": identity_checks,
        "identity_checks": identity_checks, "composition_checks": composition_checks,
        "commutation_checks": commutation_checks,
        "independent_hidden_path_visits_including_initial_signs": hidden_path_visits,
        "observation_evidence_normalizations": len(evidence_sums),
        "rejections": {"support_expansion": support_rejection, "dynamics_edit": dynamics_rejection,
                       "zero_evidence": zero_rejection, "malformed": malformed_rejections},
        "original_state_unchanged": saved(before) == frozen_before,
        "changed_dynamics": {"old": saved(before), "correct_replay": saved(changed_replay)},
        "reset_counterexample": {"reset": saved(naive_reset), "migration": saved(migrated)},
        "equal_marginals": {"scope": "Algebraic joint laws, no claim of common-history reachability.",
                            "law_a": same_marginal_a, "law_b": same_marginal_b,
                            "prior_ratios": ratio, "new_plus_a": plus_a, "new_plus_b": plus_b},
        "likelihood_diagnostic": likelihood_diagnostic,
        "source_sha256": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                          for name in ("prior_edit_exact.py", "path_oracle.py", "verify_prior_edits.py")},
        "random_draws": 0, "scientific_samples": 0, "HIA_native_calls": 0,
        "owner_adoptions": 0, "source_model_replaced": False,
        "wall_seconds_before_result": time.monotonic() - started,
    }
    Path("RESULT_R0.json").write_text(json.dumps(result, default=rational_json, ensure_ascii=False,
                                               sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "summary_check_count", "exact_migration_cases",
                     "unique_histories", "commutation_checks")}))


if __name__ == "__main__":
    run()
