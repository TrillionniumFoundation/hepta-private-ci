"""One frozen synthetic run; no real head, cache, or model is read."""
import os
for _key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_key] = "1"
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import time
import traceback
sys.dont_write_bytecode = True
import numpy as np
ROOT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "_fit_risk_tiny", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
_package = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _package
_spec.loader.exec_module(_package)
from _fit_risk_tiny import tiny_oracle as oracle
from _fit_risk_tiny import cache_io
from _fit_risk_tiny.audit import postcheck
from _fit_risk_tiny.risk import MarginSystem, upper_cvar
from _fit_risk_tiny.solver import Budget, LimitReached, JointEvaluator, make_problem, solve_once, MARGIN


def rejection(call):
    try:
        call()
    except (ValueError, LimitReached) as exc:
        return {"type": type(exc).__name__, "message": str(exc)}
    raise AssertionError("expected rejection")


def error(a, b):
    return float(np.max(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))))


def checks():
    arrays, parent, edit_parent = oracle.fixture()
    geometry, risk, margins = make_problem(arrays, 7)
    u = np.asarray([[0.3, -0.4], [0.15, 0.2]])
    actual = risk.evaluate(u)
    dense = oracle.dense_evaluate(arrays, parent, edit_parent, u, geometry.L)
    raw = {"fixture": {"arrays": {k: v.tolist() for k, v in arrays.items()},
                       "full_parent_logits": parent.tolist(),
                       "full_edit_parent_logits": edit_parent.tolist(), "U": u.tolist()},
           "decimal_reference": {k: [str(v) for v in dense[k]]
                                 for k in ("rows", "kls", "moments")},
           "production_rows": {k: actual[k].tolist() for k in
                               ("row_nll_change", "row_kl", "row_directional_moment")}}
    groups = []
    def case(name, function):
        try:
            data = function()
            groups.append({"name": name, "passed": True, "observations": data})
        except Exception as exc:
            groups.append({"name": name, "passed": False,
                           "error": {"type": type(exc).__name__, "message": str(exc),
                                     "traceback": traceback.format_exc()}})
    def geometry_check():
        c = geometry.coefficients(u)
        rhs = np.concatenate([np.zeros((2, 2)), geometry.L @ u])
        residual = error(arrays["anchor_gram"] @ c, rhs)
        norms = abs(dense["rkhs_squared"] - np.sum(u * u))
        coeff = error(c, dense["coefficients"])
        assert max(residual, norms, coeff) < 1e-10
        return {"residual": residual, "norm_error": float(norms), "coefficient_error": coeff}
    case("schur_vs_full_gram_minimum_norm", geometry_check)
    def dense_check():
        errors = {key: error(actual[key], dense[reference]) for key, reference in
                  (("row_nll_change", "rows"), ("row_kl", "kls"),
                   ("row_directional_moment", "moments"))}
        assert max(errors.values()) < 5e-12
        return errors
    case("decimal_dense_full_vocabulary", dense_check)
    def gradient_check():
        h = 2.0**-17
        row_jac, article_jac = [], []
        for j in range(u.size):
            direction = np.zeros_like(u)
            direction.flat[j] = h
            plus = oracle.dense_evaluate(arrays, parent, edit_parent, u + direction, geometry.L)
            minus = oracle.dense_evaluate(arrays, parent, edit_parent, u - direction, geometry.L)
            row_jac.append((np.asarray(plus["rows"], float) - np.asarray(minus["rows"], float)) / (2*h))
            article_jac.append((plus["articles"] - minus["articles"]) / (2*h))
        er = error(np.asarray(row_jac).T, actual["row_jacobian"])
        ea = error(np.asarray(article_jac).T, actual["article_jacobian"])
        assert max(er, ea) < 5e-7
        return {"row_gradient_error": er, "article_gradient_error": ea, "step": h}
    case("independent_dense_finite_difference_gradient", gradient_check)
    def cvar_check():
        a = dense["articles"]
        expected = oracle.exhaustive_cvar(a, 2)
        got = upper_cvar(actual["article_nll_change"], 2)
        epigraph = min(float(t + np.maximum(a - t, 0).sum() / 2) for t in a)
        assert max(abs(got - expected), abs(epigraph - expected)) < 5e-12
        return {"subsets": 28, "dense_cvar": expected, "compressed": got, "epigraph": epigraph}
    case("article_cvar_exhaustive_subsets", cvar_check)
    def margin_check():
        values = margins.values(u)
        minima = [min(float(v) for v, identity in zip(values, margins.identities)
                      if identity[0] == i) for i in range(2)]
        assert error(minima, dense["margins"]) < 5e-12
        return {"targets": [1, 6], "compressed_minima": minima, "dense_minima": dense["margins"]}
    case("active_and_inactive_target_full_rivals", margin_check)
    def immutable_check():
        m = MarginSystem(np.ones((1, 1)), np.asarray([0]), 3, np.zeros((1, 1)),
                         np.asarray([1]), np.zeros(1), np.asarray([2.0]), np.asarray([2]))
        conflicts = m.immutable_conflicts(MARGIN)
        assert conflicts == [1] and np.all(m.matrix[1] == 0)
        return {"conflicts": conflicts, "fixed_margin": float(m.offset[1])}
    case("inactive_target_immutable_rival_conflict", immutable_check)
    def zero_check():
        zero = risk.evaluate(np.zeros_like(u))
        maximum = max(float(np.max(np.abs(zero[k]))) for k in
                      ("row_nll_change", "row_kl", "row_directional_moment"))
        assert maximum < 5e-14
        sums = actual["active_candidate_prob"].sum(axis=1)
        assert np.all(sums < 1) and np.all(sums > 0)
        return {"zero_error": maximum, "active_mass_min": float(sums.min()),
                "active_mass_max": float(sums.max())}
    case("baseline_and_outside_probability_mass", zero_check)
    def audit_check():
        report = postcheck(geometry, u, arrays, 7)
        e1 = error(report["row_nll_change"], dense["rows"])
        e2 = error(report["target_margins"], dense["margins"])
        assert max(e1, e2) < 5e-12
        return {"nll_error": e1, "margin_error": e2, "report": report}
    case("independent_saved_style_postcheck", audit_check)
    def budget_check():
        b = Budget(4, 180)
        evaluate = JointEvaluator(risk, b)
        evaluate(u)
        evaluate(u)
        evaluate(u + 0.01)
        evaluate(u + 0.02)
        refused = rejection(lambda: evaluate(u + 0.03))
        b.charge("independent_final_check")
        refused_again = rejection(lambda: b.charge("second_task_without_reset"))
        assert b.evaluations == 4 and b.cache_hits == 1
        return {"ledger": b.report(), "reserved_rejection": refused, "shared_rejection": refused_again}
    case("one_cumulative_budget_with_final_reservation", budget_check)
    def solver_check():
        fixture = oracle.analytic_solver_fixture()
        result, chosen, coefficients, d = solve_once(fixture, 3, Budget())
        expected = np.asarray([[MARGIN, 0.0]])
        expected_objective = 0.5 * MARGIN**2 / (1 - np.exp(-4.0))
        assert result["numerical_candidate_accepted"] is True
        assert result["solver_calls"] == 1 and error(d, expected) < 2e-6
        assert abs(result["objective"] - expected_objective) < 2e-6
        return {"result": result, "D": d.tolist(), "analytic_D": expected.tolist(),
                "analytic_objective": float(expected_objective)}
    case("single_slsqp_vs_analytic_minimum", solver_check)
    def exhausted_solver_check():
        fixture = oracle.analytic_solver_fixture()
        b = Budget(2, 180)
        result, chosen, coefficients, d = solve_once(fixture, 3, b)
        assert result["status"] == "budget_exhausted"
        assert result["numerical_candidate_accepted"] is False
        assert result["solver_calls"] == 1 and b.evaluations <= 2
        return result
    case("solver_exhaustion_preserves_one_attempt", exhausted_solver_check)
    def invalid_check():
        records = []
        mutations = [
            ("normalizer", "fit_parent_logsumexp_all", lambda a: a.__setitem__(0, a[0] + 0.01)),
            ("duplicate_active", "active_columns", lambda a: a.__setitem__(1, a[0])),
            ("article_counts", "fit_article_index", lambda a: a.__setitem__(0, 1)),
            ("nan", "fit_parent_active_logits", lambda a: a.__setitem__((0, 0), np.nan)),
            ("outside_id_is_active", "edit_outside_rival_id", lambda a: a.__setitem__(0, 1)),
            ("target_logit_mismatch", "edit_parent_target_logits", lambda a: a.__setitem__(0, a[0]+0.1)),
        ]
        for name, key, mutate in mutations:
            copied = {k: a.copy() for k, a in arrays.items()}
            mutate(copied[key])
            records.append({"case": name, **rejection(lambda: make_problem(copied, 7))})
        records.append({"case": "max_budget", **rejection(lambda: Budget(5001, 180))})
        records.append({"case": "wall_budget", **rejection(lambda: Budget(1, 181))})
        return records
    case("invalid_problem_and_budget_inputs", invalid_check)
    case("cache_admission_and_identity_negatives", cache_checks)
    case("file_and_complete_job_byte_limits", byte_checks)
    return {"groups": groups, "raw": raw, "passed": all(g["passed"] for g in groups)}


def cache_checks():
    schema = json.loads((ROOT / "CACHE_SCHEMA.json").read_text())
    identity = json.loads((ROOT / "PINNED_IDENTITY.json").read_text())
    identity = {k: ("synthetic_" + k if isinstance(v, str) else
                    {s: "synthetic_" + s for s in v}) for k, v in identity.items()}
    arrays = {name: np.zeros(spec["shape"], dtype=spec["dtype"])
              for name, spec in schema["arrays"].items()}
    arrays["active_columns"][:] = np.arange(16)
    arrays["variance"][:] = 1
    arrays["fit_article_index"][:] = np.repeat(np.arange(128), 2)
    arrays["fit_source_article_index"][:] = np.arange(128) + 1000
    arrays["edit_outside_rival_id"][:] = 16
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        source, inputs = root / "source", root / "input"
        source.mkdir()
        inputs.mkdir()
        (source / "CACHE_SCHEMA.json").write_text(json.dumps(schema))
        (source / "PINNED_IDENTITY.json").write_text(json.dumps(identity))
        def emit(values, mutate=None):
            np.savez(inputs / "CACHE_ARRAYS.npz", **values)
            meta = {k: "synthetic_fixture_only" for k in schema["metadata_required"]}
            meta.update(identity)
            meta.update(schema="hepta.fit-risk-cache.v1", endpoint_dtype="<f8", fits=0,
                        no_diagnostic_access=True,
                        fit_parent_full_stream_sha256=identity["expected_first_run_parent_stream_hashes"]["old_fit"],
                        edit_parent_full_stream_sha256=identity["expected_first_run_parent_stream_hashes"]["target"],
                        cache_npz_sha256=hashlib.sha256((inputs / "CACHE_ARRAYS.npz").read_bytes()).hexdigest(),
                        cache_input_bytes=(inputs / "CACHE_ARRAYS.npz").stat().st_size,
                        array_records={k: {"shape": list(a.shape), "dtype": a.dtype.str,
                                              "raw_sha256": hashlib.sha256(a.tobytes()).hexdigest()}
                                       for k, a in values.items()})
            if mutate:
                mutate(meta)
            (inputs / "CACHE_METADATA.json").write_text(json.dumps(meta))
        emit(arrays)
        admitted, _ = cache_io.load_cache(inputs, source)
        assert admitted["fit_source_article_index"].shape == (128,)
        records = []
        for name, mutation in (
                ("stale_parent", lambda m: m.__setitem__("parent_f32_raw_sha256", "stale")),
                ("diagnostic_access", lambda m: m.__setitem__("no_diagnostic_access", False)),
                ("stream_mismatch", lambda m: m.__setitem__("fit_parent_full_stream_sha256", "wrong")),
                ("raw_hash", lambda m: m["array_records"]["initial_D"].__setitem__("raw_sha256", "wrong"))):
            emit(arrays, mutation)
            records.append({"case": name, **rejection(lambda: cache_io.load_cache(inputs, source))})
        for name in ("duplicate_columns", "source_article_shape", "missing_outside"):
            copied = {k: a.copy() for k, a in arrays.items()}
            if name == "duplicate_columns":
                copied["active_columns"][1] = 0
            elif name == "source_article_shape":
                copied["fit_source_article_index"] = np.zeros(256, dtype="<i8")
            else:
                del copied["fit_parent_logsumexp_outside"]
            emit(copied)
            records.append({"case": name, **rejection(lambda: cache_io.load_cache(inputs, source))})
        return {"scope": "synthetic metadata admission fixture; not a real-parent or mathematical cache authenticity test",
                "positive_source_article_shape": [128], "rejections": records}


def byte_checks():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "a").write_bytes(b"x")
        valid = cache_io.input_inventory(root)["total_bytes"]
        with (root / "a").open("wb") as f:
            f.truncate(4 * 1024**2 + 1)
        first = rejection(lambda: cache_io.input_inventory(root))
        with (root / "a").open("wb") as f:
            f.truncate(4 * 1024**2)
        with (root / "b").open("wb") as f:
            f.truncate(4 * 1024**2)
        (root / "c").write_bytes(b"x")
        total = rejection(lambda: cache_io.input_inventory(root))
        return {"valid_bytes": valid, "per_file": first, "complete_job": total}

def main():
    manifest = json.loads((ROOT / "FROZEN_MANIFEST.json").read_text())
    for record in manifest["files"]:
        path = ROOT / record["path"]
        assert path.stat().st_size == record["bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
    output = ROOT / "tiny_run_0001"
    output.mkdir(exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    (output / "STARTED.json").write_text(json.dumps({
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_manifest_sha256": hashlib.sha256((ROOT / "FROZEN_MANIFEST.json").read_bytes()).hexdigest(),
        "executions_before_this_request": 0}))
    import scipy
    from threadpoolctl import threadpool_limits, threadpool_info
    with threadpool_limits(limits=1):
        result = checks()
        result["environment"] = {"python": sys.version, "numpy": np.__version__,
                                 "scipy": scipy.__version__, "threadpools": threadpool_info()}
    result.update(schema="hepta.fit-risk-tiny-result.v1",
                  completed_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu,
                  source_manifest_sha256=hashlib.sha256((ROOT / "FROZEN_MANIFEST.json").read_bytes()).hexdigest(),
                  real_head_loads=0, real_cache_reads=0, real_candidate_fits=0)
    (output / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": result["passed"],
                      "groups": [{"name": g["name"], "passed": g["passed"]} for g in result["groups"]],
                      "result": str(output / "result.json")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
