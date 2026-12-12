"""Audit saved map-v2 evidence only; import no candidate/oracle/HX module."""
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
HERE = ROOT / "hx_admissible_map_v2"
RESULT_SHA = "c291577f3351a1fb347ae79058287fa98979daed1e726af0344a74c1cff7cf21"
MANIFEST_SHA = "c198361bbb306057cbf88fc46344cc7dbe341cbca9d23f4b7a7413d697949437"
V1_RESULT_SHA = "46bf811495e0b2cc0a5f3581f7d855492159752b104a044fe382787396a26502"
V1_MANIFEST_SHA = "7d43acf3a161e3b12c0f24c8a1cf316054c196c57516faadec3788e93226dc51"
OUTPUTS = ("P", "alpha", "b", "R")
INPUTS = ("C", "zeta", "z_alpha")
LIMITS = {
    "oracle_64_96_scaled": "1e-35", "oracle_imaginary_scaled": "1e-35",
    "value_relative": "5e-10", "jacobian_scaled": "2e-9",
    "jacobian_relative_meaningful": "2e-7", "homogeneity_scaled": "5e-12",
    "jvp_scaled": "2e-9", "materialization_relative": "1e-8",
    "materialization_error_bound_excess": "1e-60",
    "existing_float64_entry_relative": "1e-8",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def D(x):
    return Decimal.from_float(x) if isinstance(x, float) else Decimal(x)


def cmag(value):
    return (value[0]*value[0]+value[1]*value[1]).sqrt()


def domain(values, internal, margin=False):
    P, alpha, b, r = values
    valid = (all(v.is_finite() for v in values + tuple(internal[k] for k in ("N", "p", "g", "M_h")))
             and P > 0 and internal["N"] > 0 and b > 0 and 0 < alpha < 1
             and 0 < r < internal["M_h"] < min(internal["p"], internal["g"]))
    beta = D(1023)/1024
    return valid and (not margin or (alpha < beta and r < beta*internal["M_h"]))


def key(row):
    return tuple(row.get(k) for k in ("name", "input", "output", "derivative", "direction", "condition"))


def near(actual, saved, relative="3e-13", absolute="1e-58"):
    value = D(saved)
    assert abs(actual-value) <= D(relative)*max(abs(actual), abs(value))+D(absolute), (actual, value)


def audit():
    started = time.monotonic()
    assert sha(HERE/"result_v2.json") == RESULT_SHA
    assert sha(HERE/"SOURCE_MANIFEST.json") == MANIFEST_SHA
    result = json.loads((HERE/"result_v2.json").read_text())
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    roster = json.loads((HERE/"ROSTER.json").read_text())
    receipt = json.loads((HERE/"RUN_RECEIPT.json").read_text())
    assert manifest["files"] == result["source_pins"]["file_sha256"]
    assert result["source_pins"]["manifest_sha256"] == MANIFEST_SHA
    assert len(manifest["files"]) == 10
    for name, expected in manifest["files"].items():
        assert sha(HERE/name) == expected, name
    v1 = ROOT/"hx_admissible_map"
    assert sha(v1/"result_v1.json") == V1_RESULT_SHA
    assert sha(v1/"SOURCE_MANIFEST.json") == V1_MANIFEST_SHA
    for name, expected in json.loads((v1/"SOURCE_MANIFEST.json").read_text())["files"].items():
        assert sha(v1/name) == expected, name
    assert receipt["result_sha256"] == RESULT_SHA and receipt["source_manifest_sha256"] == MANIFEST_SHA
    assert receipt["exit_code"] == 0
    assert receipt["stdout_sha256"] == sha(HERE/"run_v2.stdout.txt")
    assert receipt["stderr_sha256"] == sha(HERE/"run_v2.stderr.txt")
    assert (HERE/"run_v2.stderr.txt").read_bytes() == b""
    assert manifest["v1_result_sha256"] == V1_RESULT_SHA and manifest["v1_manifest_sha256"] == V1_MANIFEST_SHA
    v1roster = json.loads((v1/"ROSTER.json").read_text())
    assert v1roster["physical_shapes"] == roster["physical_shapes"]
    assert v1roster["coordinate_rows"] == roster["coordinate_rows"]
    for old, new in zip(v1roster["pressure_cases"], roster["pressure_cases"]):
        assert {k:v for k,v in old.items() if k != "expected_candidate"} == {k:v for k,v in new.items() if k != "expected_candidate"}

    expected_names = Counter(shape["name"]+"/"+row["name"] for shape in roster["physical_shapes"]
                             for row in roster["coordinate_rows"])
    shapes = {r["name"]:r for r in roster["physical_shapes"]}
    coordinates = {r["name"]:r for r in roster["coordinate_rows"]}
    pressure_coords = {r["name"]:r for r in roster["pressure_cases"]}
    assert Counter(r["case"] for r in result["main_cases"]) == expected_names and len(expected_names) == 45
    assert Counter(r["case"] for r in result["pressure_cases"]) == Counter(pressure_coords.keys())
    all_metrics, integrated = [], []
    checked_count = 0
    refusal_count = supplemental_count = 0
    for row in result["main_cases"]+result["pressure_cases"]:
        pressure = "/" not in row["case"]
        if pressure:
            assert row["coordinates"] == pressure_coords[row["case"]]
            assert row["shape"] == shapes[row["coordinates"]["shape"]]
        else:
            shape_name, coordinate_name = row["case"].split("/")
            assert row["shape"] == shapes[shape_name] and row["coordinates"] == coordinates[coordinate_name]
        refused = pressure and row["coordinates"]["expected_candidate"] == "numerical_admission_rejection"
        checks = {key(c):c for c in row["checks"]}
        assert len(checks) == len(row["checks"])
        used = set()

        def assertion(name, passed, **context):
            k = key({"name":name, **context}); original = checks[k]
            assert original["passed"] == bool(passed) is True, (row["case"], k)
            used.add(k)

        def metric(name, value, *, uncertainty=Decimal(0), **context):
            k = key({"name":name, **context}); original = checks[k]
            assert original["threshold"] == LIMITS[name]
            assert value.is_finite() and value+uncertainty < D(LIMITS[name]), (row["case"], k, value)
            assert original["passed"] is True
            observed = D(original["value"])
            tolerance = uncertainty+D("3e-13")*max(abs(value),abs(observed))+D("1e-90")
            assert abs(observed-value) <= tolerance, (row["case"], k, observed, value, tolerance)
            all_metrics.append({"case":row["case"], "name":name, **context,
                                "recomputed":str(value), "stored":original["value"],
                                "serialization_envelope":str(uncertainty)})
            used.add(k)

        oracle = row["oracle"]
        y = tuple(D(oracle["values"][k]) for k in OUTPUTS)
        f = {k:D(v) for k,v in oracle["fixed_shape"].items()}
        internal = {k:D(v) for k,v in oracle["internal"].items() if k != "chain"}
        assertion("oracle_final_strict_domain", domain(y, internal, margin=True))
        if refused:
            assert row["candidate_outcome"] == "numerical_admission_rejection"
            assert row["candidate_exception"]["type"] == "NumericalAdmissionError"
            assert row["qualified_map_point"] is False and "candidate" not in row
            assertion("expected_numerical_admission_rejection", True)
            assert row["passed_as_pressure_diagnostic"] is True
            assert used == set(checks)
            refusal_count += 1; checked_count += len(checks)
            continue

        chain = tuple(D(v) for v in oracle["internal"]["chain"])
        assertion("oracle_intermediate_chain_strict", all(a < b for a,b in zip(chain,chain[1:])))
        candidate = row["candidate"]
        assert candidate["input_names"] == list(INPUTS) and candidate["output_names"] == list(OUTPUTS)
        cv = tuple(D(candidate["values"][k]) for k in OUTPUTS)
        shape, coords = row["shape"], row["coordinates"]
        C, zeta = D(coords["C"]), D(coords["zeta"])
        scales = (C,zeta,D(1))
        p = cv[0]/D(shape["maturity"])
        g = C/(D(shape["maturity"])*(D(shape["r"])+D(shape["liquidity"])))
        own_domain = {"N":D(candidate["diagnostics"]["N"]),"p":p,"g":g,"M_h":p*g/(p+g)}
        assertion("candidate_admitted", True)
        assertion("candidate_final_strict_domain", domain(cv,own_domain,margin=True))
        assertion("candidate_domain_self_report_consistent", candidate["diagnostics"]["strict_final_domain"] == domain(cv,own_domain,margin=True))
        assert row["passed"] is True
        assert not any(k in row for k in ("candidate_exception","fatal_exception","integration_qualification_exception"))
        if pressure:
            assert row["candidate_outcome"] == "admitted" and row["qualified_map_point"] is True
            assert row["pressure_role"] == "supplemental_point_with_all_main_checks" and row["passed_as_pressure_diagnostic"] is True
            supplemental_count += 1

        columns = []
        def contours(record, label, scale):
            d64 = [tuple(D(x) for x in pair) for pair in record["nodes_64"]]
            d96 = [tuple(D(x) for x in pair) for pair in record["nodes_96"]]
            for i, output in enumerate(OUTPUTS):
                den = max(abs(y[i]),D("1e-300"))
                # This bounds serialization uncertainty of saved 80-digit
                # components; it is not a quadrature error estimate.
                envelope = D("3e-78")*(cmag(d64[i])+cmag(d96[i]))*scale/den
                delta = (d64[i][0]-d96[i][0],d64[i][1]-d96[i][1])
                metric("oracle_64_96_scaled",cmag(delta)*scale/den,uncertainty=envelope,derivative=label,output=output)
                metric("oracle_imaginary_scaled",max(abs(d64[i][1]),abs(d96[i][1]))*scale/den,
                       uncertainty=envelope,derivative=label,output=output)
            return [pair[0] for pair in d96]

        assert len(row["oracle_derivative_contours"]) == 3
        for j, record in enumerate(row["oracle_derivative_contours"]):
            assert record["input"] == INPUTS[j]
            assert abs(D(record["radius"])-scales[j]/8) < D("1e-70")*scales[j]
            columns.append(contours(record,INPUTS[j],scales[j]))
        assert row["oracle_jacobian"] == [[record["nodes_96"][i][0] for record in row["oracle_derivative_contours"]] for i in range(4)]
        for i, output in enumerate(OUTPUTS):
            den = max(abs(y[i]),D("1e-300"))
            metric("value_relative",abs(cv[i]-y[i])/den,uncertainty=D("3e-78"),output=output)
            for j, input_name in enumerate(INPUTS):
                reference, actual = columns[j][i], D(candidate["jacobian"][i][j])
                error, signal = abs(actual-reference),abs(reference)*scales[j]/den
                metric("jacobian_scaled",error*scales[j]/den,uncertainty=D("3e-78")*signal,input=input_name,output=output)
                if signal >= D("1e-7"):
                    metric("jacobian_relative_meaningful",error/abs(reference),uncertainty=D("3e-78"),input=input_name,output=output)
                else:
                    assert key({"name":"jacobian_relative_meaningful","input":input_name,"output":output}) not in checks
            target = D(0) if output == "alpha" else cv[i]
            metric("homogeneity_scaled",abs(D(row["homogeneity_jvp"][i])-target)/max(abs(cv[i]),D("1e-300")),output=output)
        assertion("structural_P_z_alpha_zero",candidate["jacobian"][0][2] == 0)
        expected_dirs = [(coords["C"]/3.,-coords["zeta"]/4.,.2),(-coords["C"]/5.,coords["zeta"]/6.,-.3)]
        assert len(row["directional_checks"]) == 2
        for j, record in enumerate(row["directional_checks"]):
            assert record["direction"] == list(expected_dirs[j])
            reference = contours(record,"direction_"+str(j),D(1))
            for i, output in enumerate(OUTPUTS):
                den = max(abs(y[i]),D("1e-300"))
                metric("jvp_scaled",abs(D(record["candidate_jvp"][i])-reference[i])/den,
                       uncertainty=D("3e-78")*abs(reference[i])/den,direction=j,output=output)

        # Materialization reconstruction uses only the saved oracle moments
        # and the exact binary values of returned parameters, no HX entry.
        diagnostic = row["separately_materialized_financial_parameters"]
        N = cv[0]/f["m"]*f["J"]+C*f["n_C"]
        b = N/(f["A0"]+cv[1]*f["I_G"]/f["m"])
        R = cv[1]*b/f["m"]
        actual_mat = {"N":N,"b":b,"R":R}
        reference_mat = {"N":internal["N"],"b":y[2],"R":y[3]}
        pmat,gmat = cv[0]/f["m"],C/(f["m"]*f["q"])
        mat_domain = {"N":N,"p":pmat,"g":gmat,"M_h":pmat*gmat/(pmat+gmat)}
        assert diagnostic["mandatory_materialization_gate"] is True and diagnostic["N_sign"] == "positive"
        assert D(diagnostic["exact_binary_P64"]) == cv[0] and D(diagnostic["exact_binary_alpha64"]) == cv[1]
        assertion("materialized_final_strict_domain",domain((cv[0],cv[1],b,R),mat_domain))
        assert diagnostic["materialized_final_strict_domain"] is True
        observed_errors = {name:abs(actual_mat[name]-reference_mat[name])/abs(reference_mat[name]) for name in actual_mat}
        eP,eA = abs(cv[0]-y[0])/abs(y[0]),abs(cv[1]-y[1])/abs(y[1])
        d=1025*eP; beta=D(1023)/1024
        bounds={"N":d,"b":(d+eA)/(1-eA),"R":((1+eA)*d+eA)/(1-eA)}
        slacks={"numerator_positive":1-d,"alpha_positive":1-eA,"alpha_below_one":1-beta*(1+eA),
                "harmonic_recovery_domain":(1-eP)-beta*(1+bounds["R"])}
        kappa=y[0]/f["m"]*f["J"]/internal["N"]
        proof=diagnostic["materialization_proof"]
        near(eP,proof["e_P"]);near(eA,proof["e_alpha"]);near(kappa,proof["kappa_N"])
        assertion("numerator_amplification_below_1025",kappa < 1025)
        for name,value in slacks.items():
            near(value,proof["condition_slacks"][name])
            assertion("materialization_proof_condition",value > 0,condition=name)
        assert proof["all_strict_conditions_hold"] is True
        for name, value in actual_mat.items():
            near(value,diagnostic["values"][name],relative="1e-58",absolute="1e-90")
            signed=(value-reference_mat[name])/abs(reference_mat[name])
            near(signed,diagnostic["signed_relative_differences_from_latent"][name])
            near(abs(signed),diagnostic["relative_differences_from_latent"][name])
            near(observed_errors[name],proof["observed_relative_errors"][name])
            near(bounds[name],proof["error_bounds"][name])
            metric("materialization_relative",observed_errors[name],uncertainty=D("1e-58"),output=name)
            assertion("materialization_error_bound_finite",bounds[name].is_finite(),output=name)
            metric("materialization_error_bound_excess",max(D(0),observed_errors[name]-bounds[name]),output=name)

        # Validate the actually saved legacy-entry outputs without invoking it.
        entry=row["existing_float64_entry"]
        assert entry["source"] == "../hx_exact_reference.py" and entry["call"] == "boundary(Parameters(...))"
        assert entry["actual_entry_invocation"] is True and "exception" not in entry
        eb,er=D(entry["values"]["b"]),D(entry["values"]["R"])
        assert entry["values"]["R"] == candidate["values"]["alpha"]*entry["values"]["b"]/shape["maturity"]
        assertion("existing_float64_entry_completed",True)
        assertion("existing_float64_entry_strict_domain",domain((cv[0],cv[1],eb,er),mat_domain))
        assert entry["final_strict_domain"] is True
        entry_errors={"b":abs(eb-y[2])/abs(y[2]),"R":abs(er-y[3])/abs(y[3])}
        for name,error in entry_errors.items():
            near(error,entry["relative_errors"][name])
            metric("existing_float64_entry_relative",error,uncertainty=D("3e-78"),output=name)
        assertion("integration_qualification_completed",True)
        integrated.append({"case":row["case"],"supplemental":pressure,
                           "materialization_relative":{k:str(v) for k,v in observed_errors.items()},
                           "proof_slacks":{k:str(v) for k,v in slacks.items()},
                           "e_P":str(eP),"e_alpha":str(eA),"kappa_N":str(kappa),
                           "existing_entry_relative":{k:str(v) for k,v in entry_errors.items()}})
        assert used == set(checks), (row["case"],set(checks)-used)
        checked_count += len(checks)

    assert checked_count == 4721 and len(integrated) == 46 and supplemental_count == 1 and refusal_count == 3
    summary=result["summary"]
    assert summary["scalar_checks"] == summary["scalar_checks_passed"] == checked_count
    assert summary["main_passed"] == summary["main_cases"] == summary["main_admitted"] == 45
    assert summary["pressure_cases"] == summary["pressure_diagnostics_passed"] == 4
    assert summary["supplemental_admitted_pressure_points_fully_checked"] == 1
    assert summary["expected_pressure_rejections"] == 3
    assert summary["main_failures"] == summary["pressure_failures"] == [] and result["passed"] is True
    envelope=summary["finite_envelope"]
    assert envelope["existing_float64_entry"]["actual_invocations"] == envelope["existing_float64_entry"]["completed_invocations"] == 46
    assert envelope["existing_float64_entry"]["exceptions"] == envelope["existing_float64_entry"]["strict_domain_failures"] == []
    assert envelope["separately_materialized_financial_parameters"]["observed_cases"] == 46
    assert envelope["separately_materialized_financial_parameters"]["nonpositive_numerators"] == []
    assert envelope["separately_materialized_financial_parameters"]["final_domain_failures"] == []
    maxima={name:max((m for m in all_metrics if m["name"]==name),key=lambda m:D(m["recomputed"])) for name in LIMITS}
    for name, maximum in maxima.items():
        near(D(maximum["recomputed"]),summary["maxima"][name]["value"],absolute="1e-70")
    minimum_slacks={name:min((r for r in integrated),key=lambda r:D(r["proof_slacks"][name])) for name in
                    ("numerator_positive","alpha_positive","alpha_below_one","harmonic_recovery_domain")}
    for name,record in minimum_slacks.items():
        saved=envelope["separately_materialized_financial_parameters"]["minimum_proof_condition_slacks"][name]
        assert saved["case"] == record["case"]
        near(D(record["proof_slacks"][name]),saved["value"])
    return {
        "schema":"hepta.hcsn.independent-admissible-map-evidence-audit.v2",
        "result_sha256":RESULT_SHA,"manifest_sha256":MANIFEST_SHA,
        "all_10_source_pins_verified":True,"v1_nine_source_pins_and_result_preserved":True,
        "all_4721_saved_checks_recomputed_and_verified":True,
        "main_rows":45,"main_passed":45,"supplemental_fully_checked":1,"expected_refusals":3,
        "actual_legacy_entry_calls_in_saved_evidence":46,
        "maxima_recomputed":maxima,"integration_diagnostics_recomputed":integrated,
        "minimum_proof_slacks":{k:{"case":v["case"],"value":v["proof_slacks"][k]} for k,v in minimum_slacks.items()},
        "intermediate_float64_chain_equality_retained":envelope["float64_intermediate_equalities_or_reversals"],
        "original_wall_seconds":result["wall_seconds"],"original_process_cpu_seconds":result["process_cpu_seconds"],
        "whole_process_wall_seconds":receipt["whole_process_wall_seconds"],"audit_wall_seconds":time.monotonic()-started,
        "candidate_imports":0,"oracle_imports":0,"new_existing_hx_calls":0,"new_fits":0,"new_model_forwards":0,
        "scope":"Finite three-coordinate new-family latent, materialized and actual legacy-F64 evidence; no physical-shape derivatives or network qualification",
    }


if __name__ == "__main__":
    with localcontext() as context:
        context.prec=120
        output=audit()
    path=ROOT/"hx_admissible_map_v2_independent_audit.json"
    with path.open("x") as handle:
        json.dump(output,handle,indent=2,allow_nan=False);handle.write("\n")
    print(json.dumps({k:v for k,v in output.items() if k not in ("integration_diagnostics_recomputed","maxima_recomputed")},indent=2))
