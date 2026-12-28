"""Independent rational and actual typed-bank qualification of graph edits."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from . import graph_edit as ge
from ..knowledge.typed_knowledge import build_default_bank


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_solve(a, b):
    """Fraction Gauss-Jordan for the independent full-rank KKT oracle."""
    rows = [[F(float(x)) for x in row] + [F(float(y))] for row, y in zip(a, b)]
    n = len(rows)
    for column in range(n):
        pivot = next(i for i in range(column, n) if rows[i][column])
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [v / scale for v in rows[column]]
        for i in range(n):
            if i == column:
                continue
            scale = rows[i][column]
            rows[i] = [x - scale*y for x, y in zip(rows[i], rows[column])]
    return np.array([float(row[-1]) for row in rows])


def oracle(shards, target):
    n, d = len(target), sum(len(s.coordinates) for s in shards)
    metric, boundary, prior = np.zeros((d, d)), np.zeros((n, d)), np.zeros(d)
    for s in shards:
        metric[np.ix_(s.coordinates, s.coordinates)] = s.metric
        boundary[:, s.coordinates] = s.boundary
        prior[list(s.coordinates)] = s.prior[:, 0]
    kkt = np.block([[metric, -boundary.T], [boundary, np.zeros((n, n))]])
    rhs = np.r_[np.zeros(d), np.asarray(target).reshape(-1)-boundary@prior]
    delta = exact_solve(kkt, rhs)[:d]
    return prior + delta


def qualify(out):
    out.mkdir(parents=True, exist_ok=False)
    contract = ge.identity(dict(coordinates="dimensionless declared field coefficients", version=1))
    boundary = np.array([[1, 2, 0, 1, 0, 1], [0, 1, 2, 0, 1, -1], [1, 0, 0, 0, 0, 0]], dtype=float)
    prior = np.array([.25, -.5, .125, .25, -.25, .5])
    cases, maximum = [], 0.0
    for coupling, shift0, shift1 in itertools.product((0, .25, 2), (-.25, 0, .5), (-.5, .125, .75)):
        shards = []
        for owner, ids in zip(("perception", "prediction", "control"), ((0, 3), (1, 4), (2, 5))):
            edges = [] if coupling == 0 else [(0, 1, coupling)]
            shards.append(ge.Shard(owner, ids, prior[list(ids), None], boundary[:, ids], ge.graph_metric([1, 2], edges), contract))
        target = boundary@prior + np.array([shift0, shift1, 0.0])
        result, report = ge.solve(shards, target[:, None], trust_radius=10.0)
        require(report["accepted"], report)
        expected = oracle(shards, target)
        error = float(np.max(np.abs(result[:, 0] - expected)))
        maximum = max(maximum, error)
        require(error < 3e-12, "independent rational KKT mismatch")
        require(abs(result[0, 0]-prior[0]) < 3e-12, "protected anchor changed")
        for permutation in itertools.permutations(shards):
            permuted, metadata = ge.solve(permutation, target[:, None], trust_radius=10.0)
            require(np.array_equal(permuted, result) and metadata == report, "owner order changed result")
        cases.append(dict(coupling=coupling, shifts=[shift0, shift1], error=error, report=report))
    require(len(cases) == 27, "case inventory differs")

    # Known endpoint shared by two cells: independent corrections overshoot it.
    scalar = [ge.Shard(name, (i,), [[0.0]], [[1.0]], [[1.0]], contract) for i, name in enumerate(("left", "right"))]
    result, report = ge.solve(scalar, [[1.0]], trust_radius=2.0)
    require(report["accepted"] and np.array_equal(result, [[.5], [.5]]), "shared residual split failed")
    overcompensation = dict(target=1.0, coordinated_endpoint=float(result.sum()), independent_full_residual_endpoint=2.0)

    # Under-determined normalized price field: preserve bias, select one explicit
    # prior-dependent extension, and apply those actual weights to the typed bank.
    bank = build_default_bank(); before = bank.snapshot(); prices = bank.coefficients("execution_cost")
    price_contract = ge.identity(dict(names=["bias", "time_price", "energy_price", "resource_price"],
        normalized_by=[1, 1, 1, 1], units=["utility", "utility/second", "utility/joule", "utility/resource"],
        interpretation="declared dimensionless prior metric after listed coordinate normalizers"))
    price_a = np.array([[1, 0, 0, 0], [1, 2, 10, 1]], dtype=float)
    authored = np.array([0, .06, .003, .08])
    price_shards = [ge.Shard("cost-prior", (0, 1), prices[:2, None], price_a[:, :2], ge.graph_metric([8, 2], [(0, 1, .25)]), price_contract),
                    ge.Shard("resource-prior", (2, 3), prices[2:, None], price_a[:, 2:], ge.graph_metric([3, 1], [(0, 1, .5)]), price_contract)]
    edited, price_report = ge.solve(price_shards, (price_a@authored)[:, None], trust_radius=.5)
    require(price_report["accepted"] and np.min(edited) >= -1e-14, "price edit failed")
    proposed = edited[:, 0].tolist(); proposed[0] = 0.0
    candidate = bank.propose_edit({"execution_cost": proposed})
    require(candidate.accepted, candidate.diagnostics)
    bank.adopt(candidate, expected_generation=bank.generation)
    after = bank.snapshot()
    require(all(np.array_equal(bank.coefficients(name), np.asarray(before["weights"])[:, index])
                for index, name in enumerate(bank.names) if name != "execution_cost"), "other typed knowledge changed")
    actual_endpoint = price_a@bank.coefficients("execution_cost")
    require(np.max(np.abs(actual_endpoint-price_a@authored)) < 3e-12, "bank materialization changed endpoint")

    rejected = []
    def rejects(name, run):
        try:
            run()
        except (ValueError, np.linalg.LinAlgError):
            rejected.append(name)
        else:
            raise ValueError("invalid case accepted: "+name)
    rejects("duplicate_owner", lambda: ge.solve([scalar[0], scalar[0]], [[1.0]], trust_radius=2.0))
    rejects("missing_coordinate", lambda: ge.solve([scalar[1]], [[1.0]], trust_radius=2.0))
    rejects("wrong_target_shape", lambda: ge.solve(scalar, [[1.0], [2.0]], trust_radius=2.0))
    rejects("indefinite_metric", lambda: ge.Shard("bad", (0,), [[0]], [[1]], [[-1]], contract))
    rejects("boolean_target", lambda: ge.solve(scalar, [[True]], trust_radius=2.0))
    rejects("negative_graph_weight", lambda: ge.graph_metric([1, 1], [(0, 1, -1)]))
    rejects("duplicate_graph_edge", lambda: ge.graph_metric([1, 1], [(0, 1, 1), (0, 1, 1)]))
    rejects("wrong_coordinate_contract", lambda: ge.solve([scalar[0], ge.Shard("other", (1,), [[0]], [[1]], [[1]], "a"*64)], [[1]], trust_radius=2))
    impossible = ge.Shard("fixed", (0,), [[0]], [[1], [1]], [[1]], contract)
    bad_result, bad_report = ge.solve([impossible], [[0], [1]], trust_radius=2)
    require(bad_result is None and bad_report["reason"] == "incompatible_boundary_constraints", "incompatible endpoints accepted")
    small_result, small_report = ge.solve(scalar, [[1]], trust_radius=.1)
    require(small_result is None and small_report["reason"] == "trust_radius_or_residual_gate", "trust bound ignored")
    try:
        result.setflags(write=True)
    except ValueError:
        rejected.append("returned_weights_mutation")
    else:
        raise ValueError("returned weights were mutable")
    summary = dict(schema="hepta.hcsn.parameter-field-qualification.v1", passed=True,
        rational_kkt_cases=len(cases), owner_order_cases=6*len(cases), max_rational_oracle_error=maximum,
        cases=cases, shared_residual=overcompensation, price_edit=price_report,
        actual_bank_before=before, actual_bank_after=after, price_target=(price_a@authored).tolist(),
        applied_price_coefficients=proposed, reconstructed_endpoint=actual_endpoint.tolist(),
        typed_entries_preserved=len(bank.names)-1, rejected=rejected,
        incompatible_boundary=bad_report, trust_region_rejection=small_report,
        implementation_sha256=hashlib.sha256(Path(ge.__file__).read_bytes()).hexdigest(),
        qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="Known quadratic subproblem only; constraints and coordinate geometry explicitly supplied; no unseen semantic identification or distributed network protocol.")
    (out/"QUALIFICATION.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps({k:summary[k] for k in ("passed", "rational_kkt_cases", "owner_order_cases", "max_rational_oracle_error", "typed_entries_preserved")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    qualify(Path(parser.parse_args().output))
