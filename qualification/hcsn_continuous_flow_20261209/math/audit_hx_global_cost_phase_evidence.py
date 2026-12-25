"""Audit frozen JSON only: no candidate, oracle, model, or third-party imports.

The Decimal exponent range is deliberately enlarged: some saved first-passage
references have decimal exponents below -10 million.  Reconstructing saved
central differences is evidence arithmetic, not a new model evaluation.
"""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time

RESULT_SHA = "5f6c31718ac382b143dd2ac76b57c070cb6246324f462fbb77ccd348e656dbbf"
MANIFEST_SHA = "07f834b42d252a5b9204dc90962532b1b647e20c9b8c8b400c1643d5071331b4"
FIELDS = ("boundary", "boundary_squared", "value_excess", "risk", "risk_cubed")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def D(value):
    return Decimal.from_float(value) if isinstance(value, float) else Decimal(value)


def near_decimal(a, b, relative="2e-74", scale=None):
    a, b = D(a), D(b)
    bound = D(relative) * (max(abs(a), abs(b)) if scale is None else D(scale))
    assert abs(a-b) <= bound, (str(a), str(b), str(bound))


def near_float(a, b):
    assert math.isclose(float(a), b, rel_tol=4e-13,
                        abs_tol=2*float.fromhex("0x0.0000000000001p-1022")), (str(a), b)


def audit(root, result_path, summary_path):
    started = time.monotonic()
    here = root / "hx_global_cost_phase"
    assert sha(result_path) == RESULT_SHA
    assert sha(here / "SOURCE_MANIFEST.json") == MANIFEST_SHA
    r = json.loads(result_path.read_text())
    manifest = json.loads((here / "SOURCE_MANIFEST.json").read_text())
    cases = json.loads((here / "cases.json").read_text())
    sidecar = json.loads(summary_path.read_text())
    assert r["source_sha256"] == manifest["source_sha256"]
    assert len(manifest["source_sha256"]) == 25
    for name, expected in manifest["source_sha256"].items():
        assert sha(root/name) == expected, name
    assert r["expected_manifest_sha256"] == MANIFEST_SHA
    assert sidecar == {**r["summary"], "result_sha256": RESULT_SHA,
                       "manifest_sha256": MANIFEST_SHA}
    assert r["precision_digits"] == cases["high_precision_digits"] == 80
    assert not r["configuration_failures"]
    assert len(r["configurations"]) == 3 and len(r["rows"]) == 60
    assert not any("failure" in row for row in r["rows"])
    gates = cases["gates"]
    check_used, repr_used, sem_used = [], [], []
    fd_count, term_count = 0, 0
    fd_max_relative = D(0)
    expected_semantics = []
    index = {(row["identity"]["configuration"], row["identity"]["case_id"]): row
             for row in r["rows"]}
    assert len(index) == 60

    def numeric(idx, label, identity, actual, ref, gate):
        check_used.append(idx)
        rec = r["checks"][idx]
        assert rec["label"] == label and rec["identity"] == identity
        assert rec["gate"] == gate and rec["actual"] == actual
        ref = D(ref)
        # Logs were originally evaluated at 80 digits; the saved reference itself
        # has at most 80 significant digits, printed as 90 characters.
        near_decimal(rec["reference_80digit"], ref,
                     scale=max(abs(ref), D(1)) if gate.startswith("log_") else None)

    def represent(idx, label, identity, actual, ref, log_abs, underflow):
        repr_used.append(idx)
        rec = r["representation_checks"][idx]
        assert rec["label"] == label and rec["identity"] == identity
        assert rec["actual"] == actual and rec["candidate_log_abs"] == log_abs
        assert rec["candidate_underflow"] == underflow
        assert D(rec["reference_80digit"]) == D(ref)

    def semantic(label, identity, passed, evidence=None):
        expected_semantics.append(dict(label=label, identity=identity,
                                       passed=bool(passed), evidence=evidence))

    for config, spec in zip(r["configurations"], cases["configurations"]):
        name = spec["id"]
        assert config["configuration"] == spec and config["id"] == name
        setup, oc = config["candidate_setup"], config["oracle_constants"]
        params = {**cases["base"], **{k: spec[k] for k in ("r", "delta", "maturity", "liquidity")}}
        assert config["parameters"] == params
        x = float(spec["reset_gap"] + cases["observation_offset"])
        times = [float(s*spec["delay"]) for s in cases["time_multipliers"]]
        assert config["x"] == x and config["times"] == times
        assert len(config["constant_checks"]) == 7
        for i, (field, ref) in zip(config["constant_checks"], oc.items()):
            numeric(i, "shape constant "+field, {"configuration": name}, setup[field], ref, "constant")
        semantic("exact registered exponents", {"configuration": name},
                 setup["gamma"] == spec["gamma"] == float(D(oc["gamma"]))
                 and setup["eta"] == spec["eta"] == float(D(oc["eta"])))
        # Independently reconstruct conservative source quantities from saved MP
        # boundary and original exact-binary financial inputs, without pricing.
        p = D(params["principal"])/D(params["maturity"])
        q = D(params["r"])+D(params["liquidity"])
        coupon_rate = D(params["coupon"])/D(params["maturity"])
        recovery = D(params["recovery"])*D(oc["boundary"])/D(params["maturity"])
        fzero = (D(params["delta"])*D(oc["boundary"])+recovery
                 -(D(1)-D(params["tax"]))*D(params["coupon"])-p)
        assert recovery < min(p, coupon_rate/q) and fzero < 0
        semantic("conservative source domain", {"configuration": name},
                 setup["cash_zero"] < 0 and setup["recovery_margin"] > 0
                 and setup["kmax"] > setup["k0"] > 0)
        roster = []
        for prefix, values in (("small", cases["log_costs_small"]),
                               ("matched", [setup["matched_ell"]+s for s in cases["matched_offsets"]]),
                               ("active", cases["log_costs_active"]),
                               ("phase", cases["log_costs_phase_or_inactive"])):
            roster.extend(dict(case_id=prefix+"_"+str(i), ell=float(e)) for i,e in enumerate(values))
        assert config["roster"] == roster and len(roster) == 20
        for row_spec in roster:
            row = index[name, row_spec["case_id"]]
            identity = {"configuration": name, **row_spec}
            assert row["identity"] == identity
            actual, ref, dr = row["actual"], row["reference"], row["reference_derivative"]
            assert actual["ell"] == row_spec["ell"] and actual["x"] == x
            ell, sol = row_spec["ell"], actual["solution"]
            ci, ri = iter(row["checks"]), iter(row["representation_checks"])
            if ell < 0:
                numeric(next(ci), "threshold", identity, sol["threshold"], ref["threshold"], "threshold")
                semantic("active root invariants", identity,
                         sol["threshold"] < spec["reset_gap"] < x and sol["rho"] > 0
                         and sol["q_over_y"] > 0 and sol["delta"] > 0
                         and sol["root_residual_normalized"] <= gates["residual_normalized"],
                         {"residual": sol["root_residual_normalized"]})
                near_decimal(dr["step"], D("1e-20")*min(D(1), abs(D(ell))))
                pairs = [(dr["plus"]["values"][f], dr["minus"]["values"][f], dr["values"][f]) for f in FIELDS]
                pairs += list(zip(dr["plus"]["density"], dr["minus"]["density"], dr["density"]))
                for plus, minus, saved in pairs:
                    rebuilt = (D(plus)-D(minus))/(2*D(dr["step"]))
                    relative = abs(rebuilt-D(saved))/abs(D(saved)) if D(saved) else abs(rebuilt)
                    assert relative <= D("1e-48"), (identity, str(relative))
                    fd_max_relative = max(fd_max_relative, relative)
                    fd_count += 1
            else:
                semantic("no finite surrogate threshold", identity, sol["threshold"] is None)
                assert dr["step"] is None and dr["plus"] is None and dr["minus"] is None
            for field in FIELDS:
                value, target = actual["values"][field], D(ref["values"][field])
                numeric(next(ci), field, identity, value, target, "state")
                represent(next(ri), field, identity, value, target, actual["log_values"][field],
                          actual["value_underflow"][field])
                if target:
                    numeric(next(ci), field+" log magnitude", identity,
                            actual["log_values"][field], abs(target).ln(), "log_state")
                dactual, dtarget = actual["ell_derivatives"][field], dr["values"][field]
                undefined = ell == 0 and (field == "boundary" or field == "risk" and spec["gamma"] <= 1)
                if undefined:
                    semantic(field+" undefined phase derivative", identity,
                             dtarget is None and dactual is None
                             and actual["derivative_status"][field] == "undefined_at_phase")
                else:
                    numeric(next(ci), field+" ell derivative", identity, dactual, dtarget, "derivative")
                    represent(next(ri), field+" ell derivative", identity, dactual, dtarget,
                              actual["log_abs_ell_derivatives"][field], actual["derivative_underflow"][field])
                    if D(dtarget):
                        numeric(next(ci), field+" derivative log magnitude", identity,
                                actual["log_abs_ell_derivatives"][field], abs(D(dtarget)).ln(), "log_state")
                    status = "active_implicit" if ell < 0 else "phase_C1" if ell == 0 else "inactive_constant"
                    semantic(field+" derivative status", identity, actual["derivative_status"][field] == status)
            assert len(actual["activity"]) == len(ref["density"]) == len(dr["density"]) == 3
            for j, (item, target, dtarget) in enumerate(zip(actual["activity"], ref["density"], dr["density"])):
                fid = {**identity, "time_index": j, "time": times[j]}
                assert item["time"] == times[j]
                for label, value, target_value, log_abs, underflow in (
                        ("density", item["density"], target, item["log_density"], item["density_underflow"]),
                        ("density ell derivative", item["ell_derivative"], dtarget,
                         item["log_abs_ell_derivative"], item["derivative_underflow"])):
                    numeric(next(ci), label, fid, value, target_value, "flow")
                    represent(next(ri), label, fid, value, target_value, log_abs, underflow)
                    if D(target_value):
                        numeric(next(ci), label+" log magnitude", fid, log_abs, abs(D(target_value)).ln(), "log_flow")
                if ell < 0:
                    expected_n = [n for n in range(math.floor(times[j]/spec["delay"])+1)
                                  if times[j]-n*spec["delay"] > 0]
                    assert item["generations"] == len(expected_n) == len(item["terms"])
                    for n, term in zip(expected_n, item["terms"]):
                        assert term["generation"] == n
                        assert term["elapsed"] == times[j]-n*spec["delay"]
                        assert term["gap"] == math.fsum((x, n*spec["reset_gap"], -(n+1)*sol["threshold"]))
                        assert term["elapsed"] > 0 and term["gap"] > 0
                        term_count += 1
                else:
                    assert item["generations"] == 0 and item["terms"] == []
            if ell == 0:
                traces = row["reference_phase_traces"]
                gamma, kmax, b0 = D(oc["gamma"]), D(oc["kmax"]), D(oc["boundary"])
                near_decimal(traces["boundary"], -kmax*gamma/(gamma+1))
                if gamma < 1:
                    assert traces["risk"] == "-infinity"
                elif gamma == 1:
                    near_decimal(traces["risk"], -kmax/(2*b0*D(x).exp()))
                else:
                    assert D(traces["risk"]) == 0
                for field, target in traces.items():
                    left = actual["phase_traces"][field]["left"]
                    assert actual["phase_traces"][field]["right"] == 0
                    if target == "-infinity":
                        semantic(field+" infinite left trace", identity, left == target)
                    else:
                        numeric(next(ci), field+" left phase trace", identity, left, target, "derivative")
            assert list(ci) == [] and list(ri) == []
            sem_used.extend(row["semantic_checks"])
    first_tau = cases["configurations"][0]["delay"]
    count = sum(256*first_tau-n*first_tau > 0 for n in range(257))
    semantic("positive-elapsed generation endpoint", {"time": 256*first_tau, "delay": first_tau}, count == 256)
    assert r["semantic_checks"] == expected_semantics
    assert len(expected_semantics) == 368 and all(v["passed"] for v in expected_semantics)
    unattached_sem = set(range(368))-set(sem_used)
    assert len(unattached_sem) == 7
    assert all(r["semantic_checks"][i]["label"] in ("exact registered exponents", "conservative source domain",
               "positive-elapsed generation endpoint") for i in unattached_sem)
    assert sorted(check_used) == list(range(1797)) and len(check_used) == 1797
    assert sorted(repr_used) == list(range(955)) and len(repr_used) == 955
    assert fd_count == 384

    maxima = {}
    for rec in r["checks"]:
        ref, actual = D(rec["reference_80digit"]), D(rec["actual"])
        assert math.isfinite(rec["actual"])
        absolute = abs(actual-ref)
        normalized = absolute/(1+abs(ref))
        relative = absolute/abs(ref) if ref else None
        scale = max(abs(actual), abs(ref), absolute)
        near_decimal(absolute, rec["absolute_error_80digit"], scale=scale)
        near_float(normalized, rec["normalized_error"])
        if relative is None:
            assert rec["relative_error"] is None
        else:
            near_float(relative, rec["relative_error"])
        gate = rec["gate"]
        limits = {"absolute": gates[gate+"_absolute"]} if gate.startswith("log_") else gates[gate]
        is_absolute = "absolute" in limits
        limit = limits.get("absolute", limits.get("normalized"))
        extra = "relative" in limits and abs(ref) >= D(limits["relative_floor"])
        passed = (absolute if is_absolute else normalized) <= D(limit) and (not extra or relative <= D(limits["relative"]))
        assert rec["primary_absolute"] == is_absolute and rec["primary_limit"] == limit
        assert rec["relative_gate_applied"] == extra and rec["relative_limit"] == limits.get("relative")
        assert rec["passed"] == passed is True
        m = maxima.setdefault(gate, dict(normalized=0, absolute=0, relative_including_below_floor=0, gated_relative=0))
        m["normalized"] = max(m["normalized"], float(normalized))
        m["absolute"] = max(m["absolute"], float(absolute))
        m["relative_including_below_floor"] = max(m["relative_including_below_floor"], float(relative or 0))
        if extra:
            m["gated_relative"] = max(m["gated_relative"], float(relative))
    smallest = D(float.fromhex("0x0.0000000000001p-1022"))
    for rec in r["representation_checks"]:
        ref, actual, logabs, underflow = D(rec["reference_80digit"]), rec["actual"], rec["candidate_log_abs"], rec["candidate_underflow"]
        if ref == 0:
            classification = "exact_zero"
            passed = actual == 0 and logabs is None and not underflow
        elif abs(ref) >= 16*smallest:
            classification = "nonzero_representable"
            passed = actual != 0 and math.isfinite(actual) and (actual > 0) == (ref > 0) and not underflow and logabs is not None and math.isfinite(logabs)
        elif abs(ref) < smallest/2:
            classification = "natural_underflow"
            passed = actual == 0 and underflow and logabs is not None and math.isfinite(logabs)
        else:
            classification = "subnormal_rounding_band"
            passed = underflow == (actual == 0) and logabs is not None and math.isfinite(logabs) and (actual == 0 or (actual > 0) == (ref > 0))
        assert rec["classification"] == classification and rec["passed"] == passed is True

    negative = r["negative_controls"]
    assert {k: len(v) for k,v in negative.items()} == dict(naive_distance=3, raw_boundary_derivative=3, raw_risk_derivative=2, missing_reset_gap=6)
    configs = {c["id"]:c for c in r["configurations"]}
    for item in negative["naive_distance"]:
        sol = index[item["configuration"], "active_5"]["actual"]["solution"]
        assert item["ell"] == -1e-18 and item["naive_delta"] == configs[item["configuration"]]["candidate_setup"]["kmax"]-sol["displayed_cost"] == 0
        assert item["stable_delta"] == sol["delta"] > 0 and item["passed"]
    for item in negative["raw_boundary_derivative"] + negative["raw_risk_derivative"]:
        phase = index[item["configuration"], "phase_0"]
        field = "boundary" if "wrong_ordinary_derivative" in item else "risk"
        assert item["reference_left"] == phase["reference_phase_traces"][field]
        assert item["reference_left"] == "-infinity" or D(item["reference_left"]) != 0
        assert phase["actual"]["ell_derivatives"][field] is None and item["passed"]
    for item in negative["missing_reset_gap"]:
        row = index[item["configuration"], item["case_id"]]
        assert item["case_id"] in cases["negative_control_flow_case_ids"]
        assert item["correct"] == row["actual"]["activity"][-1]["ell_derivative"]
        assert item["wrong"] == row["actual"]["activity"][-1]["wrong_without_reset"]
        ref = D(row["reference_derivative"]["density"][-1])
        assert D(item["reference_80digit"]) == ref
        gap = abs(D(item["wrong"])-ref)/abs(ref)
        near_float(gap, item["relative_gap"])
        eligible = abs(ref) >= D(cases["negative_control_flow_reference_floor"])
        assert item["eligible"] == eligible
        assert item["separated"] == (eligible and gap > D(cases["negative_control_flow_relative_gap"]))
    assert any(v["separated"] for v in negative["missing_reset_gap"]) and r["negative_controls_passed"]
    refusal_names = ["nan_ell", "infinite_ell", "below_log_range", "above_log_range", "below_active_distance_floor",
                     "initial_stopping_branch", "nonfinite_state", "zero_time", "negative_time", "infinite_time",
                     "empty_times", "too_many_generations", "finite_time_ratio_overflow"]
    assert [v["label"] for v in r["refusals"]] == refusal_names
    assert all(v["passed"] and v["exception"]["type"] == "PhaseDomainError" for v in r["refusals"])
    # Initial 20 completed solve records are each primary row, in roster order.
    for config in r["configurations"]:
        attempts = config["solve_attempts"]
        assert len(attempts) >= 20
        for spec, attempt in zip(config["roster"], attempts[:20]):
            assert attempt["status"] == "completed" and attempt["input"] == spec["ell"]
            assert attempt["result"] == index[config["id"], spec["case_id"]]["actual"]["solution"]
    for group in ("failed_numeric_indices", "failed_representation_indices", "failed_semantic_indices"):
        assert r[group] == []
    counts = Counter(v["classification"] for v in r["representation_checks"])
    assert counts == dict(nonzero_representable=625, natural_underflow=143, exact_zero=187)
    summary = r["summary"]
    assert {k:summary[k] for k in ("case_count", "numeric_checks", "representation_checks", "semantic_checks", "natural_underflows", "refusals_passed")} == dict(case_count=60, numeric_checks=1797, representation_checks=955, semantic_checks=368, natural_underflows=143, refusals_passed=13)
    for gate, fields in maxima.items():
        for field, value in fields.items():
            near_float(D(value), summary["maxima_by_gate"][gate][field])
    assert r["passed"] and summary["passed"]
    assert r["raw_boundary_C1_at_phase"] is False
    assert r["uniform_floating_error_proof"] is False
    assert r["physical_parameter_gradients_implemented"] is False
    assert r["previous_torch_network_extended_to_phase"] is False
    active_rows = [v for v in r["rows"] if v["identity"]["ell"] < 0]
    worst_root = max(active_rows, key=lambda v:v["actual"]["solution"]["root_cost_relative_residual"])
    surviving_derivatives = []
    for row in active_rows:
        for field in FIELDS:
            a = row["actual"]
            if a["values"][field] == 0 and a["ell_derivatives"][field] != 0:
                surviving_derivatives.append({**row["identity"], "field":field, "value":0.0,
                    "derivative":a["ell_derivatives"][field], "log_abs_derivative":a["log_abs_ell_derivatives"][field]})
    return dict(schema="hepta.hcsn.global-cost-phase.independent-saved-audit.v1", passed=True,
                result_sha256=RESULT_SHA, manifest_sha256=MANIFEST_SHA,
                audited_source_count=25, configurations=3, cases=60, numeric_gates=1797,
                representation_gates=955, semantic_gates=368,
                reconstructed_saved_central_difference_values=fd_count,
                max_saved_difference_reconstruction_relative=str(fd_max_relative),
                saved_flow_generation_geometry_terms=term_count,
                representation_classifications=dict(counts), refusals=13,
                negative_control_counts={k:len(v) for k,v in negative.items()},
                wrong_reset_controls_separated=sum(v["separated"] for v in negative["missing_reset_gap"]),
                maxima_by_gate=maxima, worst_relative_inverse_residual={**worst_root["identity"], **worst_root["actual"]["solution"]},
                underflowed_values_with_nonzero_derivatives=surviving_derivatives,
                model_or_oracle_imports=0, new_forward_evaluations=0, new_fits=0,
                original_qualification_wall_seconds=r["wall_seconds"],
                audit_wall_seconds=time.monotonic()-started,
                limitations=["The saved 80-digit oracle is audited, not regenerated or interval bounded.",
                             "Tiny K passes normalized residual gates; worst relative inverse residual exceeds 5.",
                             "Natural underflow is kept; representable derivatives are not forced to zero.",
                             "Scalar ell-coordinate qualification does not extend the prior Torch network across the phase."])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--math-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--result", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Create-only audit result already exists")
    result = args.result or args.math_root/"hx_global_cost_phase/result_v1.json"
    summary = args.summary or args.math_root/"hx_global_cost_phase/result_v1_summary.json"
    with localcontext() as ctx:
        ctx.prec = 120
        ctx.Emin = -999999999999999999
        ctx.Emax = 999999999999999999
        report = audit(args.math_root, result, summary)
    report["auditor_sha256"] = sha(Path(__file__))
    with args.out.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k:report[k] for k in ("passed", "audited_source_count", "cases", "numeric_gates", "representation_gates", "semantic_gates", "reconstructed_saved_central_difference_values", "audit_wall_seconds")}, indent=2))


if __name__ == "__main__":
    main()
