"""One analytic two-group instance and seven resource-price decisions."""
from fractions import Fraction as F
import hashlib
import json
from activation_frontier import select_mode
from build_mode_quality import build_mode_quality


def qualify(journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh analytic qualification journal")
    journal.update(schema="hepta.activation-frontier.analytic-qualification.v1",
                   status="STARTED", checks=[], quality={}, selections=[], rejects=[],
                   synthetic_resources=True, model_calls=0, first_error=None)

    def check(label, passed):
        journal["checks"].append(dict(label=label, passed=bool(passed)))
        if not passed:
            raise AssertionError(label)

    try:
        # y_image=-1-(w-1/4)^2; y_speech=-1-(w-3/4)^2.
        old = (F(-17, 16),) * 64 + (F(-25, 16),) * 64
        new = (F(-25, 16),) * 64 + (F(-17, 16),) * 64
        answer = build_mode_quality(old, new, (F(1),) * 128, F(0), journal["quality"])
        check("original constrained box", answer["limits"] == (F(1, 2), F(1)))
        expected = {"OO": F(-21, 16), "ON": F(-17, 16), "OD": F(-33, 32),
                    "DO": F(-41, 32), "DN": F(-33, 32), "DD": F(-1)}
        check("complete six-mode menu", answer["mode_order"] == tuple(expected))
        rows = []
        for row in answer["rows"]:
            name = row["mode"]
            check(name + ".analytic optimum", row["lower"] == row["upper"]
                  == row["optimal_upper"] == expected[name])
            weights = tuple(F(0) if kind == "O" else F(1) if kind == "N"
                            else (F(1, 4) if index == 0 else F(3, 4))
                            for index, kind in enumerate(name))
            check(name + ".physical weights", row["weights"] == weights)
            rows.append(dict(row, resources=(sum(2 if kind == "D" else 1 for kind in name),)))
        table_raw = json.dumps({"scope": "analytic fixture only", "unit": "synthetic branch unit",
            "rows": [{"mode": row["mode"], "resources": row["resources"]} for row in rows]},
            sort_keys=True, separators=(",", ":")) + "\n"
        table_identity = hashlib.sha256(table_raw.encode()).hexdigest()
        journal.update(resource_table_original=table_raw, resource_identity=table_identity)
        cases = [(F(0), 4, "DD"), (F(1, 64), 4, "DD"), (F(1, 32), 4, "ON"),
                 (F(1, 16), 4, "ON"), (F(0), 3, "OD"), (F(0), 2, "ON"),
                 (F(0), 1, None)]
        for price, budget, selected in cases:
            detail = {}
            journal["selections"].append(detail)
            result = select_mode(tuple(rows), answer["limits"], ("synthetic branch unit",),
                                 (price,), (budget,), table_identity, detail)
            check("price-budget selection " + str((price, budget)), result["selected"] == selected)
            if selected is not None:
                check("exact full-menu gap " + str((price, budget)), result["global_gap_upper"] == 0)
                charge = price * next(row["resources"][0] for row in rows if row["mode"] == selected)
                check("net value " + str((price, budget)), result["net_lower"] == expected[selected] - charge)
        for label, candidate, price in (("missing mode", tuple(rows[:-1]), F(0)),
                                         ("negative price", tuple(rows), F(-1))):
            detail = {}
            journal["rejects"].append(dict(label=label, journal=detail))
            try:
                select_mode(candidate, answer["limits"], ("synthetic branch unit",),
                            (price,), (4,), table_identity, detail)
            except ValueError:
                check(label + ".retained rejection", detail["status"] == "FAILED")
            else:
                check(label + ".must reject", False)
        check("declared solver count", journal["quality"]["calls_entered"]
              == journal["quality"]["calls_returned"] == 6)
        journal.update(status="COMPLETE", check_count=len(journal["checks"]))
        return dict(status="PASS", check_count=len(journal["checks"]),
                    quality_modes=6, selection_cases=7, expected_rejections=2,
                    actual_model_resource_claim=False)
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
