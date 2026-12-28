"""Independent KKT, actual-bank, scale and retained-v1 regression qualification."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import platform

import numpy as np

from . import graph_edit as old
from . import graph_edit_v2 as ge
from .qualify_graph_edit import oracle, require
from ..knowledge.typed_knowledge import build_default_bank


def fraction(record):
    return F(int(record["numerator"]), int(record["denominator"]))


def regressions(contract):
    records = []
    prior = float.fromhex("0x1.7d783ffffffffp+26")
    cases = [
        ("materialization_radius", [[prior], [0.0]], [[1.0, 1.0]], np.eye(2),
         [[1e8]], 1.2e-8, [[1e8], [2.0 ** -27]]),
        ("quadratic_underflow", [[0.0]], [[1.0]], [[1e-300]],
         [[1e-20]], 1e-180, [[1e-20]]),
    ]
    for name, initial, boundary, metric, target, radius, expected in cases:
        shard = ge.Shard("single", tuple(range(len(initial))), initial, boundary, metric, contract)
        before, old_report = old.solve([shard], target, trust_radius=radius)
        after, new_report = ge.solve([shard], target, trust_radius=radius)
        def norm_squared(weights):
            delta = [F(float(weights[i][0])) - F(float(initial[i][0])) for i in range(len(initial))]
            return sum(delta[i] * F(float(shard.metric[i, j])) * delta[j]
                       for i in range(len(delta)) for j in range(len(delta)))
        require(before is not None and old_report["accepted"], "frozen v1 comparison changed")
        require(norm_squared(before) > F(radius)**2, "v1 trust violation not reproduced")
        require(after is None and new_report["reason"] == "exact_materialized_trust_radius", new_report)
        require(fraction(new_report["metric_norm_squared_exact"]) == norm_squared(expected),
                "materialized rational norm differs from independent explicit candidate")
        expected_hash = hashlib.sha256(np.asarray(expected, dtype="<f8").tobytes()).hexdigest()
        require(new_report["weight_sha256"] == expected_hash, "rejected candidate identity differs")
        require(new_report["metric_norm_decimal"] != "0", "positive norm displayed as zero")
        records.append(dict(name=name, input=dict(shard=shard.payload(), target=target, trust_radius=radius),
            v1_weights=before.tolist(), v1_report=old_report, v2_report=new_report,
            v2_rejected_materialization=expected, v1_exact_norm_squared=ge.rational(norm_squared(before))))
    shard = ge.Shard("single", (0,), [[0]], [[1e-8]], [[1]], contract)
    before, old_report = old.solve([shard], [[1e-8]], trust_radius=2)
    after, new_report = ge.solve([shard], [[1e-8]], trust_radius=2)
    require(before is None and old_report["reason"] == "incompatible_boundary_constraints", "v1 rank comparison changed")
    require(new_report["accepted"] and np.array_equal(after, [[1.0]]), "scaled feasible row not restored")
    require(F(1e-8)*F(float(after[0, 0]))-F(1e-8) == 0, "scalar exact candidate failed")
    records.append(dict(name="absolute_rank_floor", input=dict(shard=shard.payload(), target=[[1e-8]], trust_radius=2),
                        v1_report=old_report, v2_weights=after.tolist(), v2_report=new_report))
    return records


def qualify(output):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.hcsn.parameter-field-qualification.v2", passed=False)
    try:
        contract = ge.identity(dict(coordinates="dimensionless declared field coefficients", version=1))
        boundary = np.array([[1, 2, 0, 1, 0, 1], [0, 1, 2, 0, 1, -1], [1, 0, 0, 0, 0, 0]], dtype=float)
        prior = np.array([.25, -.5, .125, .25, -.25, .5])
        cases, maximum = [], 0.0
        for coupling, shift0, shift1 in itertools.product((0, .25, 2), (-.25, 0, .5), (-.5, .125, .75)):
            shards = [ge.Shard(owner, ids, prior[list(ids), None], boundary[:, ids],
                      ge.graph_metric([1, 2], [] if coupling == 0 else [(0, 1, coupling)]), contract)
                      for owner, ids in zip(("perception", "prediction", "control"), ((0, 3), (1, 4), (2, 5)))]
            target = boundary@prior + np.array([shift0, shift1, 0.0])
            weights, metadata = ge.solve(shards, target[:, None], trust_radius=10.0)
            require(metadata["accepted"], metadata)
            expected = oracle(shards, target)
            error = float(np.max(np.abs(weights[:, 0] - expected)))
            maximum = max(maximum, error)
            require(error < 3e-12, "independent rational KKT mismatch")
            require(weights[0, 0] == prior[0], "exact protected anchor changed")
            for permutation in itertools.permutations(shards):
                permuted, permuted_report = ge.solve(permutation, target[:, None], trust_radius=10.0)
                require(np.array_equal(permuted, weights) and permuted_report == metadata, "owner order changed output")
            cases.append(dict(coupling=coupling, shifts=[shift0, shift1], error=error, report=metadata))
        require(len(cases) == 27, "case inventory differs")

        scaled_cases = []
        for scales in ([2.0**-900, 1, 2.0**24], [2.0**24, 2.0**-400, 2.0**-900], [2.0**-400, 2.0**24, 1]):
            scale = np.array(scales)
            scaled_shards = [ge.Shard(shard.owner, shard.coordinates, shard.prior,
                            shard.boundary * scale[:, None], shard.metric, contract) for shard in shards]
            scaled, scaled_report = ge.solve(scaled_shards, target[:, None] * scale[:, None], trust_radius=10.0)
            require(scaled_report["accepted"] and np.array_equal(scaled, weights), "equivalent row scaling changed weights")
            scaled_cases.append(dict(scales=scales, report=scaled_report))

        scalar = [ge.Shard(name, (i,), [[0]], [[1]], [[1]], contract) for i, name in enumerate(("left", "right"))]
        shared, shared_report = ge.solve(scalar, [[1]], trust_radius=2)
        require(shared_report["accepted"] and np.array_equal(shared, [[.5], [.5]]), "shared residual split failed")

        controls = []
        for metric_value, radius in [(1e-300, 1e-150), (float.fromhex("0x0.0000000000001p-1022"), 2.0**-536), (1e8, 1e4)]:
            shard = ge.Shard("single", (0,), [[0]], [[2.0**-900]], [[metric_value]], contract)
            value, metadata = ge.solve([shard], [[2.0**-901]], trust_radius=radius)
            require(metadata["accepted"] and np.array_equal(value, [[.5]]), "extreme scalar metric control failed")
            require(fraction(metadata["metric_norm_squared_exact"]) == F(metric_value)/4, "positive exact norm lost")
            require(metadata["metric_norm_decimal"] != "0" and metadata["metric_norm"] != 0, "positive display underflow")
            controls.append(dict(metric=metric_value, radius=radius, report=metadata))

        zero_shard = ge.Shard("zero", (0,), [[.25]], [[0]], [[1]], contract)
        zero_value, zero_report = ge.solve([zero_shard], [[0]], trust_radius=1)
        require(zero_report["accepted"] and np.array_equal(zero_value, [[.25]]), "compatible zero row failed")
        _, impossible_zero = ge.solve([zero_shard], [[float.fromhex("0x0.0000000000001p-1022")]], trust_radius=1)
        require(impossible_zero["reason"] == "exactly_incompatible_zero_boundary", "nonzero zero-row target accepted")
        mixed = ge.Shard("mixed", (0,), [[0]], [[1], [0]], [[1]], contract)
        mixed_value, mixed_report = ge.solve([mixed], [[1], [0]], trust_radius=2)
        require(mixed_report["accepted"] and np.array_equal(mixed_value, [[1]]), "inactive zero row changed solution")
        redundant = ge.Shard("redundant", (0,), [[0]], [[1], [2]], [[1]], contract)
        redundant_value, redundant_report = ge.solve([redundant], [[1], [2]], trust_radius=2)
        require(redundant_report["accepted"] and redundant_report["boundary_rank"] == 1
                and np.array_equal(redundant_value, [[1]]), "redundant compatible rows failed")
        _, conflicting_report = ge.solve([redundant], [[1], [3]], trust_radius=2)
        require(conflicting_report["reason"] == "exactly_incompatible_coordinate_anchors", "conflicting exact anchors accepted")
        tiny_rhs = ge.Shard("tiny", (0,), [[0]], [[1]], [[1e-300]], contract)
        _, tiny_report = ge.solve([tiny_rhs], [[float.fromhex("0x0.0000000000001p-1022")]], trust_radius=1e-180)
        require(tiny_report["reason"] == "unsupported_scaled_rhs_range", "unsupported RHS claimed feasible")

        bank = build_default_bank(); before = bank.snapshot(); prices = bank.coefficients("execution_cost")
        price_contract = ge.identity(dict(names=["bias", "time_price", "energy_price", "resource_price"],
            normalized_by=[1, 1, 1, 1], units=["utility", "utility/second", "utility/joule", "utility/resource"],
            interpretation="declared dimensionless prior metric after listed coordinate normalizers"))
        price_a = np.array([[1, 0, 0, 0], [1, 2, 10, 1]], dtype=float)
        authored = np.array([0, .06, .003, .08])
        price_shards = [ge.Shard("cost-prior", (0, 1), prices[:2, None], price_a[:, :2], ge.graph_metric([8, 2], [(0, 1, .25)]), price_contract),
                        ge.Shard("resource-prior", (2, 3), prices[2:, None], price_a[:, 2:], ge.graph_metric([3, 1], [(0, 1, .5)]), price_contract)]
        edited, price_report = ge.solve(price_shards, (price_a@authored)[:, None], trust_radius=.5)
        require(price_report["accepted"] and edited[0, 0] == 0 and np.min(edited) >= 0, "price edit failed")
        proposed = edited[:, 0].tolist()
        candidate = bank.propose_edit({"execution_cost": proposed})
        require(candidate.accepted, candidate.diagnostics)
        bank.adopt(candidate, expected_generation=bank.generation)
        require(np.array_equal(bank.coefficients("execution_cost"), edited[:, 0]), "bank changed gated weights")
        require(all(np.array_equal(bank.coefficients(name), np.asarray(before["weights"])[:, index])
                    for index, name in enumerate(bank.names) if name != "execution_cost"), "other typed knowledge changed")
        actual_endpoint = price_a@bank.coefficients("execution_cost")
        require(np.max(np.abs(actual_endpoint-price_a@authored)) < 3e-12, "bank endpoint differs")

        rejected = []
        def rejects(name, run):
            try:
                run()
            except (ValueError, np.linalg.LinAlgError):
                rejected.append(name)
            else:
                raise ValueError("invalid case accepted: " + name)
        rejects("duplicate_owner", lambda: ge.solve([scalar[0], scalar[0]], [[1]], trust_radius=2))
        rejects("missing_coordinate", lambda: ge.solve([scalar[1]], [[1]], trust_radius=2))
        rejects("wrong_target_shape", lambda: ge.solve(scalar, [[1], [2]], trust_radius=2))
        rejects("indefinite_metric", lambda: ge.Shard("bad", (0,), [[0]], [[1]], [[-1]], contract))
        rejects("boolean_target", lambda: ge.solve(scalar, [[True]], trust_radius=2))
        rejects("negative_graph_weight", lambda: ge.graph_metric([1, 1], [(0, 1, -1)]))
        rejects("duplicate_graph_edge", lambda: ge.graph_metric([1, 1], [(0, 1, 1), (0, 1, 1)]))
        rejects("wrong_coordinate_contract", lambda: ge.solve([scalar[0], ge.Shard("other", (1,), [[0]], [[1]], [[1]], "a"*64)], [[1]], trust_radius=2))
        rejects("returned_weights_mutation", lambda: shared.setflags(write=True))
        _, small_report = ge.solve(scalar, [[1]], trust_radius=.1)
        require(small_report["reason"] == "exact_materialized_trust_radius", "ordinary trust bound ignored")
        report.update(passed=True, python=platform.python_version(), numpy=np.__version__,
            rational_kkt_cases=len(cases), owner_order_cases=6*len(cases), max_rational_oracle_error=maximum,
            cases=cases, v1_regressions=regressions(contract), row_scale_equivalence=scaled_cases,
            extreme_metric_controls=controls, compatible_zero=zero_report, impossible_zero=impossible_zero,
            mixed_zero=mixed_report, redundant_rows=redundant_report, conflicting_anchors=conflicting_report,
            unsupported_rhs=tiny_report, shared_residual=shared_report, rejected=rejected,
            ordinary_trust_rejection=small_report, price_edit=price_report, applied_price_coefficients=proposed,
            actual_bank_before=before, actual_bank_after=bank.snapshot(), typed_entries_preserved=len(bank.names)-1,
            reconstructed_endpoint=actual_endpoint.tolist(), price_target=(price_a@authored).tolist(),
            v1_source_sha256=hashlib.sha256(Path(old.__file__).read_bytes()).hexdigest(),
            implementation_sha256=hashlib.sha256(Path(ge.__file__).read_bytes()).hexdigest(),
            qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            scope="Exact trust on actual stored weights; finite FP64 retained-rank KKT profile with explicit residual checks, not a guarantee of exact rank or arbitrary-condition solution accuracy.")
    except Exception as error:
        report.update(error_type=type(error).__name__, error_message=str(error))
        raise
    finally:
        (output/"QUALIFICATION.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print(json.dumps({key: report[key] for key in ("passed", "rational_kkt_cases", "owner_order_cases", "max_rational_oracle_error", "typed_entries_preserved")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    qualify(parser.parse_args().output)
