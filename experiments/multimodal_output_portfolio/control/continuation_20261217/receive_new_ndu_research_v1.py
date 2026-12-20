"""ROOT independent reception of original finite evidence; no candidate import."""
import hashlib
import json
import math
from fractions import Fraction as F
from pathlib import Path

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
CHECKS = 0

def need(value, name):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(name)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def rational(pair):
    need(isinstance(pair, list) and len(pair) == 2 and all(type(x) is str for x in pair), "rational pair")
    a, b = map(int, pair)
    need(b > 0 and pair == [str(a), str(b)], "canonical integers")
    value = F(a, b)
    need([str(value.numerator), str(value.denominator)] == pair, "reduced fraction")
    return value

def eq(row, name, expected):
    need(rational(row[name]) == expected, "independent value: " + name)

def seal(directory, value):
    value["receiver"] = identity(Path(__file__).read_bytes())
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    target = directory / "ROOT_NORMAL.json"
    with target.open("xb") as stream:
        stream.write(raw)
    need(target.read_bytes() == raw, "receiver output readback")
    return identity(raw)

def receive_bridge():
    initial = CHECKS
    d = BASE / "ndu_shared_parameter_bridge_v1"
    actual = d / "actual_one"
    need({p.name for p in actual.iterdir()} == {"RESULT.json", "TEST_LOG.txt"}, "bridge namespace")
    raw = (actual / "RESULT.json").read_bytes()
    need(identity(raw) == {"bytes": 3854, "sha256": "0567b0bf592f174aec60ebee37ee04bead1082b8b148708608d70c418bf6115a",
                          "git_blob": "f0410067a2c35e3d4ed4927e650552e8c97e4ffa"}, "original result identity")
    result = json.loads(raw)
    observation = json.loads((d / "ROOT_EXECUTION_OR_PUBLICATION.json").read_text())
    terminal = observation["original_terminal"]
    need(terminal["exit_code"] == 0, "original bridge terminal")
    observed = json.loads(terminal["output"])
    need(observed["result"] == identity(raw), "terminal bound result")
    need(result["tests_run"] == 8 and result["passed"] == 6 and len(result["skipped"]) == 2, "bridge counts")
    need(not result["failures"] and not result["errors"] and result["successful_available_checks"], "bridge available checks")
    need(result["torch_installed"] is False and result["torch_execution_complete"] is False, "torch skips retained")
    need(result["actual_media_model_trained"] is False and result["native_hia_executed"] is False, "scope retained")
    input_raw = (d / "INPUT.json").read_bytes()
    need(identity(input_raw) == result["input"], "bridge input postimage")
    source_rows = []
    for row in result["sources"]:
        file_raw = (d / row["path"]).read_bytes()
        need(identity(file_raw) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "bridge source postimage")
        source_rows.append(row)
    need(len(source_rows) == 4, "four frozen sources")
    log = (actual / "TEST_LOG.txt").read_text()
    need(log.count(" ... ok\n") == 6 and log.count(" ... skipped ") == 2 and "OK (skipped=2)" in log, "complete test log")
    metrics = result["metrics"]["shared_gradient_cases"]
    need([r["seed"] for r in metrics] == [7, 23, 101], "fixed bridge seeds")
    for row in metrics:
        need(row["parameters"] == 24, "fixed shared parameter dimension")
        need(0 <= row["maximum_absolute_gradient_error"] < 2e-7, "observed finite difference residual")
        need(0 <= row["maximum_implicit_residual"] < 1e-12, "observed implicit residual")
        need(row["value_after_single_small_gradient_step"] > row["value_before"], "observed single-step increase")
        need(len(row["gradient_norms_encoder_flow_decoder_policy"]) == 4 and
             all(math.isfinite(x) and x > 0 for x in row["gradient_norms_encoder_flow_decoder_policy"]), "four connected parameter blocks")
    floor = result["metrics"]["floor_mixture"]
    need(0 <= floor["maximum_absolute_gradient_error"] < 2e-7, "floor mixture chain")
    need(floor["incorrect_softmax_chain_error_norm"] > 0.03, "incorrect chain is separated in fixture")
    value = {"schema": "hepta.ndu.shared-parameter-bridge.root-reception.v1",
             "accepted": True, "verification_checks": CHECKS - initial,
             "original_terminal": terminal, "original_outputs": [
                 {"name": p.name, **identity(p.read_bytes())} for p in sorted(actual.iterdir())],
             "frozen_sources": source_rows, "tests_run": 8, "passed": 6, "skipped": result["skipped"],
             "metrics": result["metrics"], "scope": "Fixed synthetic DAG functional evidence, first derivatives only",
             "scientific_experiment_replayed": False, "candidate_imported": False,
             "torch_validation_complete": False, "media_training_complete": False, "global_optimality_proved": False}
    return seal(d, value)

def receive_assumptions():
    initial = CHECKS
    d = BASE / "continuous_time_stochastic_assumption_checks_v1"
    actual = d / "actual_one"
    expected_names = {"ADMISSION.json", "VECTORS.json", "CASE_CHECKS.json", "SCALE_CHECKS.json",
                      "PROOF_MAP.json", "RESULT.json", "RECEIPT.json", "MANIFEST.json"}
    need({p.name for p in actual.iterdir()} == expected_names, "exact original eight outputs")
    raws = {name: (actual / name).read_bytes() for name in expected_names}
    data = {name: json.loads(raw) for name, raw in raws.items()}
    observation = json.loads((d / "ROOT_EXECUTION_OR_PUBLICATION.json").read_text())
    terminal = observation["original_terminal"]
    need(terminal["exit_code"] == 0, "original assumptions terminal")
    stdout = json.loads(terminal["output"])
    need(stdout["publication_complete"] and stdout["exit_code"] == 0 and stdout["files"] == 8, "terminal complete")
    need(sum(map(len, raws.values())) == stdout["bytes"] == 42204, "all original bytes")
    manifest = data["MANIFEST.json"]
    need(manifest["manifest_excludes_itself"] and
         {r["name"] for r in manifest["files"]} == expected_names - {"MANIFEST.json"}, "original manifest names")
    for row in manifest["files"]:
        need(identity(raws[row["name"]]) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "manifest postimage")
    process = json.loads((d / "PROCESS.json").read_text())
    result = data["RESULT.json"]
    need(result["status"] == process["normal_status"] and result["complete"] and result["exit_code"] == 0, "result state")
    for name, count in process["expected_menu"].items():
        need(result["counts"][name] == count, "fixed counter: " + name)
    need(result["counts"] == data["RECEIPT.json"]["counts"] == stdout["primary"]["counts"], "original count snapshots")
    need(data["RECEIPT.json"]["all_input_postimages_verified"], "runner postimages")
    for row in data["ADMISSION.json"]["input_pins"].values():
        raw = Path(row["path"]).read_bytes()
        need(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"], "independent input postimage")
    laws = {}
    slots = 0
    for row in data["VECTORS.json"]["all_primary_and_conditional_laws"]:
        key = (row["n"], row["name"])
        need(key not in laws and row["complete"], "unique complete law")
        atoms = [(rational(a["value"]), rational(a["probability"])) for a in row["atoms"]]
        need(all(p > 0 for _, p in atoms) and sum(p for _, p in atoms) == 1, "probability law")
        moments = [sum(p * x ** k for x, p in atoms) for k in range(1, 5)]
        mu = moments[0]
        variance = sum(p * (x - mu) ** 2 for x, p in atoms)
        need(moments[1] - mu ** 2 == variance, "independent variance")
        need([rational(x) for x in row["raw_moments_1_to_4"]] == moments, "all original moments")
        for name in ("variance", "central_variance", "pair_variance"):
            eq(row, name, variance)
        eq(row, "mean", mu)
        eq(row, "probability_sum", F(1))
        eq(row, "absolute_third_moment", sum(p * abs(x) ** 3 for x, p in atoms))
        laws[key] = {"row": row, "atoms": atoms, "moments": moments, "mean": mu, "variance": variance}
        slots += len(atoms)
    need(len(laws) == 36 and slots == 88, "all laws and atoms")
    need(sum(v["row"]["conditional"] for v in laws.values()) == 8, "conditional laws separated")
    for n in (2, 3, 4, 5):
        h, s = F(1, 4 ** n), F(1, 2 ** n)
        definitions = {
            "quartic_rare": [(F(-1), h/2), (F(0), 1-h), (F(1), h/2)],
            "quartic_diffusion": [(-s, F(1, 2)), (s, F(1, 2))],
            "cubic_skew": [(-s, F(2, 3)), (2*s, F(1, 3))],
            "cubic_symmetric": [(-2*s, F(1, 4)), (F(0), F(1, 2)), (2*s, F(1, 4))],
            "random_reset_mixture": [(F(1, 2)-s/4, (1-h/2)/2), (F(1, 2)+s/4, (1-h/2)/2), (F(0), h/4), (F(1, 2), h/4)],
            "random_reset_conditional_diffusion": [(F(1, 2)-s/4, F(1, 2)), (F(1, 2)+s/4, F(1, 2))],
            "random_reset_conditional_mark": [(F(0), F(1, 2)), (F(1, 2), F(1, 2))],
            "monotonicity_low_high_5_over_2": [(F(0), 1-h), (F(5, 2), h)],
            "monotonicity_low_high_3": [(F(0), 1-h), (F(3), h)]}
        for name, atoms in definitions.items():
            need(laws[(n, name)]["atoms"] == atoms, "frozen law reproduced from original atoms")
    cases = data["CASE_CHECKS.json"]["cases"]
    scales = data["SCALE_CHECKS.json"]["cases"]
    need(len(cases) == 24 and len(scales) == 12, "all case records")
    keys = set()
    for row in cases + scales:
        n = row["n"]; h, s = F(1, 4 ** n), F(1, 2 ** n)
        need(n in (2, 3, 4, 5), "case grid")
        panel = row["panel"]
        key = (n, panel, row.get("law", row.get("scale", "pair")))
        need(key not in keys, "unique case")
        keys.add(key)
        eq(row, "h", h)
        if panel in ("same_moments_quartic", "signed_third_cubic"):
            law = laws[(n, row["law"])]
            eq(row, "mean", law["mean"]); eq(row, "variance", law["variance"])
            power = 4 if panel == "same_moments_quartic" else 3
            residual = law["moments"][power-1]
            eq(row, "one_step_residual", residual)
            eq(row, "local_diffusion_generator_at_zero", F(0))
            eq(row, "quartic_expectation" if power == 4 else "cubic_expectation", residual)
            eq(row, "absolute_third_divided_by_h_sqrt_h", sum(p*abs(x)**3 for x,p in law["atoms"])/(h*s))
            if power == 4:
                eq(row, "residual_divided_by_h", residual/h)
            else:
                eq(row, "residual_divided_by_h_sqrt_h", residual/(h*s))
                eq(row, "residual_divided_by_h_squared", residual/(h*h))
                eq(row, "fourth_moment_divided_by_h_squared", law["moments"][3]/(h*h))
        elif panel == "random_reset_variance":
            combined = laws[(n, "random_reset_mixture")]
            noevent = laws[(n, "random_reset_conditional_diffusion")]
            mark = laws[(n, "random_reset_conditional_mark")]
            gap2 = (mark["mean"]-noevent["mean"])**2
            jump = mark["variance"] + gap2
            gamma = noevent["variance"]/h + F(1, 2)*jump
            expected = {"current_value": F(1,2), "hazard": F(1,2), "no_event_probability":1-h/2, "event_probability":h/2,
                        "conditional_diffusion_mean":noevent["mean"], "conditional_diffusion_variance":noevent["variance"],
                        "mark_mean":mark["mean"], "mark_variance":mark["variance"], "mark_mean_difference_squared":gap2,
                        "jump_square":jump, "Gamma":gamma, "mean":combined["mean"], "variance":combined["variance"],
                        "total_variance_decomposition":(1-h/2)*noevent["variance"]+h/2*mark["variance"]+(1-h/2)*h/2*gap2,
                        "variance_minus_h_Gamma":combined["variance"]-h*gamma,
                        "missing_rate_if_mean_mark_only":F(1,2)*mark["variance"],
                        "missing_rate_if_mark_variance_only":F(1,2)*gap2}
            for name, value in expected.items(): eq(row, name, value)
            need(gamma == F(1,8) and combined["variance"] == h/8-F(3,64)*h*h, "reset closed formula")
        elif panel == "coefficient_scaling":
            alpha = {"fixed":F(1,4), "times_h":h/4, "divided_by_h":1/(4*h)}[row["scale"]]
            variance = laws[(n, "random_reset_mixture")]["variance"]
            expected = {"alpha_h":alpha, "variance":variance, "risk_penalty_per_step":alpha*variance,
                        "risk_penalty_per_unit_time":alpha*variance/h, "analytical_rate":alpha*variance/h,
                        "two_alpha_interval_width":2*alpha}
            for name, value in expected.items(): eq(row, name, value)
            need(row["common_interval_sufficient_monotonicity_gate"] == (2*alpha <= 1), "scale monotonicity gate")
            need([rational(x) for x in row["common_interval"]] == [F(0), F(1)], "scale common interval")
        elif panel == "outside_domain_monotonicity":
            low = laws[(n, row["lower_law"])]; high = laws[(n, row["upper_law"])]
            need(all(a <= b and p == q for (a,p),(b,q) in zip(low["atoms"], high["atoms"])), "pathwise order")
            celow, cehigh = low["mean"]-low["variance"]/4, high["mean"]-high["variance"]/4
            for name, value in {"alpha":F(1,4), "two_alpha_support_width":F(3,2), "CE_lower_law":celow,
                                "CE_upper_law":cehigh, "CE_upper_minus_lower":cehigh-celow,
                                "analytical_difference":h*(11*h-3)/16}.items(): eq(row, name, value)
            need(cehigh < celow and row["inverse_evaluated"] is False, "monotonicity counterexample retained")
        else:
            raise AssertionError("unexpected panel")
    expected_panels = {"same_moments_quartic":8, "signed_third_cubic":8, "random_reset_variance":4,
                       "coefficient_scaling":12, "outside_domain_monotonicity":4}
    for panel, count in expected_panels.items():
        need(sum(row["panel"] == panel for row in cases+scales) == count, "panel coverage")
    need(not result["PDE_comparison_or_shared_network_optimum_proved"] and
         not result["actual_multimodal_quality_verified"] and not result["adopted_as_real_model_validation"], "scope boundaries")
    value = {"schema":"hepta.continuous-time-stochastic-assumptions.root-reception.v1", "accepted":True,
             "verification_checks":CHECKS-initial, "original_terminal":terminal,
             "original_outputs":[{"name":n, **identity(raws[n])} for n in sorted(raws)],
             "laws":36, "atom_slots":88, "case_records":36, "independent_rational_recomputation":True,
             "scientific_experiment_replayed":False, "candidate_imported":False,
             "actual_model_training_complete":False, "PDE_or_shared_network_global_optimum_proved":False}
    return seal(d, value)

if __name__ == "__main__":
    bridge = receive_bridge()
    assumptions = receive_assumptions()
    print(json.dumps({"bridge_ROOT_NORMAL":bridge, "assumptions_ROOT_NORMAL":assumptions, "checks":CHECKS}))

