"""SOURCE_ONLY symbolic latent-label pairing; no probability/value execution."""
from fractions import Fraction as Q
from gate_vertex_law import GateBoxRefusal, need, validate_box, vertices


def symbolic_latent_classes(box, journal):
    need(type(journal) is dict and not journal, "fresh symmetry journal")
    journal.update(status="STARTED", first_error=None, rows=[],
                   mask_law_calls=0, risk_calls=0, H_calls=0, model_calls=0)
    try:
        box = validate_box(box)
        journal["box"] = box
        need(box[0][0]+box[0][1] == 1, "complementary weight endpoints")
        need(box[1] == box[3] and box[2] == box[4],
             "identical latent rate intervals")
        corners = vertices(box)
        ids = {row["bits"]: row["id"] for row in corners}
        degenerate_weight = box[0][0] == box[0][1]
        for corner in corners:
            b = corner["bits"]
            swapped = (0 if degenerate_weight else 1-b[0], b[3], b[4], b[1], b[2])
            need(swapped in ids, "symbolic swap stays in the full vertex index")
            other = ids[swapped]
            journal["rows"].append({"id": corner["id"], "partner": other,
                                    "representative": min(corner["id"], other)})
        groups = {}
        for row in journal["rows"]:
            groups.setdefault(row["representative"], []).append(row["id"])
        result = {
            "status": "SYMBOLIC_LATENT_LABEL_CLASSES",
            "all_corner_ids": tuple(row["id"] for row in corners),
            "rows": tuple(journal["rows"]),
            "groups": tuple({"representative": key, "members": tuple(groups[key])}
                            for key in sorted(groups)),
            "class_count": len(groups), "full_corner_count": len(corners),
            "all_original_ids_retained": True,
            "label_invariant_payoff_and_cost_required": True,
            "machine_bitwise_equivalence_established": False,
            "risk_or_H_evaluations_performed": 0,
        }
        need(len(groups) <= 16, "symmetric box has at most sixteen classes")
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
