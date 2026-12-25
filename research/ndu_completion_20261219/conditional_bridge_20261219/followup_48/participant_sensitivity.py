"""Post-score composition sensitivity; no population inference or retraining."""
import csv
import hashlib
import json
from decimal import Decimal, localcontext
from pathlib import Path


def analyze(source):
    raw = source.read_bytes()
    rows = list(csv.DictReader(raw.decode().splitlines()))
    arms = ("conditional_nll", "ndu")
    participants = sorted({row["participant_id"] for row in rows})
    if len(participants) != 6 or len(rows) != 144:
        raise ValueError("expected the frozen six-participant, three-arm follow-up")
    comparisons = []
    with localcontext() as context:
        context.prec = 80
        for omitted in (None, *participants):
            values = {}
            for arm in arms:
                group = [row for row in rows if row["arm"] == arm
                         and row["participant_id"] != omitted]
                wanted = 48 if omitted is None else 40
                if len(group) != wanted or len({row["packet_index"] for row in group}) != wanted:
                    raise ValueError("missing or duplicate arm/context")
                count = Decimal(len(group))
                ratio = sum(Decimal(row["log_risk_ratio"]).exp() for row in group)/count
                values[arm] = {
                    "contexts": len(group),
                    "ce_rho_2": str(-ratio.ln()/2),
                    "expected_missing_accuracy": str(sum(
                        Decimal(row["expected_missing_accuracy"]) for row in group)/count),
                    "mean_exact_caption_probability": str(sum(
                        Decimal(row["conditional_reference_probability"]) for row in group)/count),
                }
            deltas = {key: str(Decimal(values["ndu"][key])-Decimal(values["conditional_nll"][key]))
                      for key in values["ndu"] if key != "contexts"}
            comparisons.append({"omitted_participant": omitted, "values": values,
                                "ndu_minus_conditional_nll": deltas})
    return {
        "schema": "hepta.ndu.prospective-participant-sensitivity.v1",
        "source": str(source), "source_sha256": hashlib.sha256(raw).hexdigest(),
        "rho": 2, "arithmetic": "80-digit Decimal on previously saved float64-derived inputs",
        "status": "post-score descriptive sensitivity; not preregistered, no new model calls",
        "scope": "Finite frozen cohort composition only; no p-value or population confidence interval",
        "comparisons": comparisons,
        "negative_leave_one_participant_out_ce_differences": sum(
            Decimal(row["ndu_minus_conditional_nll"]["ce_rho_2"]) < 0 for row in comparisons[1:]),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    result = analyze(root / "scores/EXACT_CONDITIONAL_CONTEXTS.csv")
    result["source"] = "scores/EXACT_CONDITIONAL_CONTEXTS.csv"
    result["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    destination = root / "PARTICIPANT_SENSITIVITY.json"
    if destination.exists():
        raise FileExistsError("retain the original sensitivity output")
    destination.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"comparisons": [
        {"omitted": row["omitted_participant"], **row["ndu_minus_conditional_nll"]}
        for row in result["comparisons"]]}, indent=2))
