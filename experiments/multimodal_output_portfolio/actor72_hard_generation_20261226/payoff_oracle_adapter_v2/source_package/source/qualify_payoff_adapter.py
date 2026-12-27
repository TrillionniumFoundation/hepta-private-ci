"""Eight synthetic-only conversion cases; no oracle or scientific replay."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import argparse
from payoff_export_adapter import project_saved_payoff
from actor72_io import save


def q(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def fixture():
    first = [[[a, s]] for a in (1, 2) for s in (-1, 1)]
    paths = [[]] + first + [p + [[a, s]] for p in first for a in (1, 2) for s in (-1, 1)]
    rows = []
    for i in (0, 1):
        rows.append({"context_id": "original-bank-train-" + str(8 + i),
            "extra_root_fee_exact": q(F(3458764513820541, 2305843009213693952)),
            "extra_root_fee_original_word": {"f64_be": "3f589374bc6a7efa", "python_hex": "0x1.89374bc6a7efap-10"},
            "static_external_net_reward": q(F(3, 4)),
            "terminals": [{"path": p, "external_net_reward": q(F((i + 1) * 100 + j, 1000))}
                          for j, p in enumerate(paths)],
            "innovations": [{"path": p, "action": a,
                "p_plus_f64_be": ("3fd8000000000000", "3fe4000000000000")[i],
                "p_plus_exact": q((F(3, 8), F(5, 8))[i]),
                "minus_mass_scope": "exact real complement for a later explicit-law diagnostic, not original np.log law"}
                for p in paths[:5] for a in (1, 2)]})
    return {"schema": "ndu.actor72.saved-payoff-export.failed-original-postreadback.v1",
        "source_kind": "retained_failed_G_outputs_pending_root_composed_admission",
        "original_G_status": "FAILED", "original_G_exit_code": 1,
        "direct_oracle_or_C_authorization": False, "exact_arithmetic_only": True,
        "new_exp_log_Bellman_or_optimization_calls": 0,
        "event_law_scope": "p is an exact saved F64 value, minus is its real complement; this is not original F64 log-mass evaluation",
        "rows": rows}


def run(output):
    out = Path(output); out.mkdir(parents=False, exist_ok=False)
    base = fixture()
    cases = [("S01_complete_exact_mapping", deepcopy(base), False)]
    x = deepcopy(base); x["rows"][0]["terminals"].pop(); cases.append(("R02_missing_terminal", x, True))
    x = deepcopy(base); x["rows"][0]["innovations"][1] = deepcopy(x["rows"][0]["innovations"][0]); cases.append(("R03_duplicate_law", x, True))
    x = deepcopy(base); x["rows"][0]["innovations"][0]["p_plus_f64_be"] = "7ff8000000000000"; cases.append(("R04_nonfinite_word", x, True))
    x = deepcopy(base); x["rows"][0]["innovations"][0]["p_plus_exact"] = q(F(1, 2)); cases.append(("R05_word_mismatch", x, True))
    x = deepcopy(base); x["rows"][0]["extra_root_fee_exact"] = q(F(3458764513820541, 1152921504606846976)); cases.append(("R06_double_fee", x, True))
    x = deepcopy(base); x["rows"].reverse(); cases.append(("R07_context_order", x, True))
    x = deepcopy(base); x["original_G_status"] = "PASSED"; cases.append(("R08_false_success", x, True))
    checks = []; returned = rejected = 0
    for index, (name, request, refusal) in enumerate(cases, 1):
        stem = f"{index:02d}_{name}"
        save(out / (stem + "_REQUEST.json"), {"export": request, "provenance": {"synthetic": True}, "admission": "synthetic"})
        try:
            value = project_saved_payoff(request, provenance={"synthetic": True}, admission="synthetic")
        except BaseException as e:
            save(out / (stem + "_EXCEPTION.json"), {"type": type(e).__name__, "message": str(e)})
            if not refusal or type(e) is not ValueError:
                raise
            rejected += 1
            checks.append({"case": name, "expected_refusal": True, "passed": True})
            continue
        save(out / (stem + "_RETURN.json"), value)
        returned += 1
        if refusal:
            raise AssertionError("Expected conversion refusal: " + name)
        rows = value["rows"]
        if (value["source_kind"] != "synthetic_verification" or len(rows) != 2
                or [len(r["terminals"]) for r in rows] != [21, 21]
                or [len(r["innovations"]) for r in rows] != [10, 10]
                or rows[0]["terminals"][0]["external_net_reward"] != q(F(1, 10))
                or rows[1]["terminals"][-1]["external_net_reward"] != q(F(11, 50))
                or rows[1]["terminals"][-1]["path"] != [[2, 1], [2, 1]]
                or {p["probability_plus_f64_be"] for p in rows[0]["innovations"]} != {"3fd8000000000000"}
                or {p["probability_plus_f64_be"] for p in rows[1]["innovations"]} != {"3fe4000000000000"}
                or any(r["extra_root_fee_exact"] != q(F(3458764513820541, 2305843009213693952)) for r in rows)):
            raise AssertionError("Independent closed-form mapping")
        checks.append({"case": name, "expected_refusal": False, "passed": True})
    result = {"schema": "ndu.actor72.payoff-adapter.synthetic8.v2", "passed": True,
        "requests": 8, "returns": returned, "expected_refusals": rejected, "operator_records": 16,
        "cases": checks, "actual_saved_input_reads": 0, "oracle_exp_log_Bellman_calls": 0,
        "model_codec_target_C0_gradient_calls": 0}
    if (returned, rejected) != (1, 7):
        raise AssertionError("Fixed eight-case matrix")
    save(out / "RESULT.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--output", required=True)
    print(json.dumps(run(p.parse_args().output), sort_keys=True))
