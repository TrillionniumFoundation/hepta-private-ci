"""Independently audit saved map-v1 evidence without candidate/oracle imports."""
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
HERE = ROOT / "hx_admissible_map"
RESULT_SHA = "46bf811495e0b2cc0a5f3581f7d855492159752b104a044fe382787396a26502"
MANIFEST_SHA = "7d43acf3a161e3b12c0f24c8a1cf316054c196c57516faadec3788e93226dc51"
OUTPUTS = ("P", "alpha", "b", "R")
INPUTS = ("C", "zeta", "z_alpha")
LIMITS = {
    "oracle_64_96_scaled": "1e-35", "oracle_imaginary_scaled": "1e-35",
    "value_relative": "5e-10", "jacobian_scaled": "2e-9",
    "jacobian_relative_meaningful": "2e-7", "homogeneity_scaled": "5e-12",
    "jvp_scaled": "2e-9",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def D(x):
    return Decimal.from_float(x) if isinstance(x, float) else Decimal(x)


def cmag(value):
    return (value[0] * value[0] + value[1] * value[1]).sqrt()


def domain(values, internal):
    p, alpha, b, r = values
    return (all(v.is_finite() for v in values + tuple(internal[k] for k in ("N", "p", "g", "M_h")))
            and p > 0 and internal["N"] > 0 and b > 0 and 0 < alpha < 1
            and 0 < r < internal["M_h"] < min(internal["p"], internal["g"]))


def key(row):
    return tuple(row.get(k) for k in ("name", "input", "output", "derivative", "direction"))


def audit():
    started = time.monotonic()
    assert sha(HERE / "result_v1.json") == RESULT_SHA
    assert sha(HERE / "SOURCE_MANIFEST.json") == MANIFEST_SHA
    result = json.loads((HERE / "result_v1.json").read_text())
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    roster = json.loads((HERE / "ROSTER.json").read_text())
    assert manifest["files"] == result["source_pins"]["file_sha256"]
    assert result["source_pins"]["manifest_sha256"] == MANIFEST_SHA
    for name, expected in manifest["files"].items():
        assert sha(HERE / name) == expected, name
    expected_names = Counter(shape["name"] + "/" + row["name"]
                             for shape in roster["physical_shapes"] for row in roster["coordinate_rows"])
    assert Counter(row["case"] for row in result["main_cases"]) == expected_names
    assert Counter(row["case"] for row in result["pressure_cases"]) == Counter(r["name"] for r in roster["pressure_cases"])
    assert len(expected_names) == 45 and len(result["pressure_cases"]) == 4

    all_metrics, materialized, materialization_decomposition = [], [], []
    checked_count = 0
    for row in result["main_cases"] + result["pressure_cases"]:
        pressure = "/" not in row["case"]
        checks = {key(c): c for c in row["checks"]}
        assert len(checks) == len(row["checks"])
        used = set()
        def assertion(name, passed):
            k = key({"name": name}); original = checks[k]
            assert original["passed"] == bool(passed) is True, (row["case"], name)
            used.add(k)
        def metric(name, value, *, uncertainty=Decimal(0), **context):
            k = key({"name": name, **context}); original = checks[k]
            assert original["threshold"] == LIMITS[name]
            # Stored 80-significant-digit complex components can lose an error
            # much smaller than 1e-78 of the component magnitude. Verify an
            # upper rounding envelope remains below the fixed gate as well.
            limit = D(LIMITS[name])
            assert value.is_finite() and value + uncertainty < limit, (row["case"], k, value)
            assert original["passed"] is True
            observed = D(original["value"])
            tolerance = uncertainty + D("3e-13") * max(abs(value), abs(observed)) + D("1e-90")
            assert abs(observed - value) <= tolerance, (row["case"], k, observed, value, tolerance)
            all_metrics.append({"case": row["case"], "name": name, **context,
                                "recomputed": str(value), "stored": original["value"],
                                "serialization_envelope": str(uncertainty)})
            used.add(k)

        oracle = row["oracle"]
        y = tuple(D(oracle["values"][k]) for k in OUTPUTS)
        f = {k: D(v) for k, v in oracle["fixed_shape"].items()}
        internal = {k: D(v) for k, v in oracle["internal"].items() if k != "chain"}
        assertion("oracle_final_strict_domain", domain(y, internal))
        if pressure:
            assert row["candidate_outcome"] == "numerical_admission_rejection"
            assert row["candidate_exception"]["type"] == "NumericalAdmissionError"
            assert row["qualified_map_point"] is False
            assertion("expected_numerical_admission_rejection", True)
            assert row["passed_as_pressure_diagnostic"] is True
            assert used == set(checks)
            checked_count += len(checks)
            continue

        chain = tuple(D(v) for v in oracle["internal"]["chain"])
        assertion("oracle_intermediate_chain_strict", all(a < b for a, b in zip(chain, chain[1:])))
        candidate = row["candidate"]
        assert candidate["input_names"] == list(INPUTS) and candidate["output_names"] == list(OUTPUTS)
        cv = tuple(D(candidate["values"][k]) for k in OUTPUTS)
        shape, coordinates = row["shape"], row["coordinates"]
        C, zeta = D(coordinates["C"]), D(coordinates["zeta"])
        scales = (C, zeta, D(1))
        p = cv[0] / D(shape["maturity"])
        g = C / (D(shape["maturity"]) * (D(shape["r"]) + D(shape["liquidity"])))
        own_domain = {"N": D(candidate["diagnostics"]["N"]), "p": p, "g": g, "M_h": p*g/(p+g)}
        assertion("candidate_admitted", True)
        assertion("candidate_final_strict_domain", domain(cv, own_domain))
        assertion("candidate_domain_self_report_consistent", candidate["diagnostics"]["strict_final_domain"] == domain(cv, own_domain))
        assert row["passed"] is True and "candidate_exception" not in row and "fatal_exception" not in row

        columns = []
        def contours(record, label, scale):
            d64 = [tuple(D(x) for x in pair) for pair in record["nodes_64"]]
            d96 = [tuple(D(x) for x in pair) for pair in record["nodes_96"]]
            for i, output in enumerate(OUTPUTS):
                den = max(abs(y[i]), D("1e-300"))
                envelope = D("3e-78") * (cmag(d64[i]) + cmag(d96[i])) * scale / den
                delta = (d64[i][0]-d96[i][0], d64[i][1]-d96[i][1])
                metric("oracle_64_96_scaled", cmag(delta)*scale/den,
                       uncertainty=envelope, derivative=label, output=output)
                metric("oracle_imaginary_scaled", max(abs(d64[i][1]), abs(d96[i][1]))*scale/den,
                       uncertainty=envelope, derivative=label, output=output)
            return [pair[0] for pair in d96]

        assert len(row["oracle_derivative_contours"]) == 3
        for j, record in enumerate(row["oracle_derivative_contours"]):
            assert record["input"] == INPUTS[j]
            assert abs(D(record["radius"]) - scales[j]/8) < D("1e-70") * scales[j]
            columns.append(contours(record, INPUTS[j], scales[j]))
        assert row["oracle_jacobian"] == [[record["nodes_96"][i][0]
                                          for record in row["oracle_derivative_contours"]] for i in range(4)]
        for i, output in enumerate(OUTPUTS):
            den = max(abs(y[i]), D("1e-300"))
            metric("value_relative", abs(cv[i]-y[i])/den, uncertainty=D("3e-78"), output=output)
            for j, input_name in enumerate(INPUTS):
                reference, actual = columns[j][i], D(candidate["jacobian"][i][j])
                error, signal = abs(actual-reference), abs(reference)*scales[j]/den
                uncertainty = D("3e-78") * abs(reference)*scales[j]/den
                metric("jacobian_scaled", error*scales[j]/den,
                       uncertainty=uncertainty, input=input_name, output=output)
                if signal >= D("1e-7"):
                    metric("jacobian_relative_meaningful", error/abs(reference),
                           uncertainty=D("3e-78"), input=input_name, output=output)
                else:
                    assert key({"name": "jacobian_relative_meaningful", "input": input_name, "output": output}) not in checks
            target = D(0) if output == "alpha" else cv[i]
            metric("homogeneity_scaled", abs(D(row["homogeneity_jvp"][i])-target)/max(abs(cv[i]),D("1e-300")), output=output)
        assertion("structural_P_z_alpha_zero", candidate["jacobian"][0][2] == 0)
        expected_dirs = [(coordinates["C"]/3., -coordinates["zeta"]/4., .2),
                         (-coordinates["C"]/5., coordinates["zeta"]/6., -.3)]
        assert len(row["directional_checks"]) == 2
        for j, record in enumerate(row["directional_checks"]):
            assert record["direction"] == list(expected_dirs[j])
            reference = contours(record, "direction_"+str(j), D(1))
            for i, output in enumerate(OUTPUTS):
                den = max(abs(y[i]), D("1e-300"))
                metric("jvp_scaled", abs(D(record["candidate_jvp"][i])-reference[i])/den,
                       uncertainty=D("3e-78")*abs(reference[i])/den, direction=j, output=output)

        # Reconstruct the already-declared materialization diagnostic from saved
        # moments and parameters; this evaluates no HX kernel or contour oracle.
        diagnostic = row["separately_materialized_financial_parameters"]
        N = (cv[0]/f["m"])*f["J"] + C*f["n_C"]
        b = N/(f["A0"]+cv[1]*f["I_G"]/f["m"])
        R = cv[1]*b/f["m"]
        actual_materialized = {"N": N, "b": b, "R": R}
        reference_materialized = {"N": internal["N"], "b": y[2], "R": y[3]}
        assert diagnostic["diagnostic_only_not_a_gate"] is True
        assert diagnostic["N_sign"] == ("positive" if N > 0 else "negative" if N < 0 else "zero")
        pmat, gmat = cv[0]/f["m"], C/(f["m"]*f["q"])
        mdomain = domain((cv[0],cv[1],b,R), {"N":N,"p":pmat,"g":gmat,"M_h":pmat*gmat/(pmat+gmat)})
        assert diagnostic["materialized_final_strict_domain"] == mdomain
        diffs = {}
        for name, value in actual_materialized.items():
            reference = reference_materialized[name]
            signed = (value-reference)/max(abs(reference),D("1e-300"))
            recorded_value = D(diagnostic["values"][name])
            assert abs(value-recorded_value) < D("1e-58") * max(abs(value),D("1e-300"))
            saved = D(diagnostic["signed_relative_differences_from_latent"][name])
            assert abs(saved-signed) <= D("3e-13")*abs(signed)+D("1e-58")
            diffs[name] = float(abs(signed))
        materialized.append({"case":row["case"],"domain":mdomain,"relative_differences":diffs})
        # Attribute only the final binary rounding vs the remaining candidate
        # parameter approximation. The latter is NOT assigned to one kernel.
        nearest_P = D(float(oracle["values"]["P"]))
        total_delta = cv[0]-y[0]
        round_delta = nearest_P-y[0]
        excess_delta = cv[0]-nearest_P
        sensitivity = f["J"]/(f["m"]*internal["N"])
        materialization_decomposition.append({
            "case":row["case"], "P_candidate": candidate["values"]["P"],
            "P_reference_nearest_float64":float(nearest_P),
            "P_total_error_relative":float(total_delta/y[0]),
            "N_relative_contribution_from_total_P_error":float(total_delta*sensitivity),
            "N_relative_contribution_from_nearest_reference_P_rounding":float(round_delta*sensitivity),
            "N_relative_contribution_from_excess_candidate_P_approximation":float(excess_delta*sensitivity),
            "N_relative_materialized_error":float((N-internal["N"])/internal["N"]),
            "contribution_identity_residual":str((total_delta-round_delta-excess_delta)*sensitivity),
            "candidate_P_difference_from_nearest_reference_in_ulps":float(excess_delta/D(math.ulp(float(nearest_P)))),
            "scope":"Saved-value decomposition; excess includes all candidate moment/evaluation approximation and is not attributed to one source",
        })
        assert used == set(checks), (row["case"], set(checks)-used)
        checked_count += len(checks)

    assert checked_count == 3735
    assert result["summary"]["scalar_checks"] == result["summary"]["scalar_checks_passed"] == checked_count
    assert result["summary"]["main_failures"] == result["summary"]["pressure_failures"] == []
    assert result["summary"]["pressure_points_added_to_qualified_domain"] == 0
    assert result["passed"] is True
    largest = max(materialized, key=lambda row:row["relative_differences"]["N"])
    largest_split = next(row for row in materialization_decomposition if row["case"]==largest["case"])
    maxima = {name:max((m for m in all_metrics if m["name"]==name),key=lambda m:D(m["recomputed"])) for name in LIMITS}
    return {
        "schema":"hepta.hcsn.independent-admissible-map-evidence-audit.v1",
        "result_sha256":RESULT_SHA,"manifest_sha256":MANIFEST_SHA,
        "all_9_source_pins_verified":True,"all_3735_saved_checks_recomputed_and_verified":True,
        "main_rows":45,"main_passed":45,"pressure_rows":4,"pressure_expected_refusals":4,
        "pressure_points_added_to_qualified_domain":0,"maxima_recomputed":maxima,
        "materialization_diagnostics":materialized,"materialization_error_decomposition":materialization_decomposition,
        "largest_materialization_error":largest,"largest_materialization_error_decomposition":largest_split,
        "original_wall_seconds":result["wall_seconds"],"original_process_cpu_seconds":result["process_cpu_seconds"],
        "audit_wall_seconds":time.monotonic()-started,
        "candidate_imports":0,"oracle_imports":0,"new_fits":0,"new_model_forwards":0,
        "scope":"Saved-evidence and source audit; finite three-coordinate latent map; separately materialized parameters retain measured discrepancy",
    }


if __name__ == "__main__":
    with localcontext() as ctx:
        ctx.prec = 120
        output = audit()
    path = ROOT / "hx_admissible_map_independent_audit.json"
    with path.open("x") as handle:
        json.dump(output,handle,indent=2,allow_nan=False);handle.write("\n")
    print(json.dumps({k:v for k,v in output.items() if k not in
                     ("materialization_diagnostics","materialization_error_decomposition","maxima_recomputed")},indent=2))
