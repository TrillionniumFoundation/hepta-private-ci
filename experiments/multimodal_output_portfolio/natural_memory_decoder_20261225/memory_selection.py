"""Training-only acceptance; development evaluation never changes selection."""
from decimal import Context, Decimal

NAMES = ("legacy_anchor", "memory_anchor", "pooled_step_1_8", "pooled_step_1_32",
         "pooled_step_1_128", "conditional_step_1_8", "conditional_step_1_32", "conditional_step_1_128")
MARGIN = Decimal("0.00000001")
MODAL_TOLERANCE = 1e-12


def select(panels):
    decimal_context = Context(prec=100)
    if tuple(panels) != NAMES:
        raise ValueError("All eight predeclared neural candidates, in fixed order")
    legacy, memory = panels[NAMES[0]], panels[NAMES[1]]
    results = []
    for index, name in enumerate(NAMES):
        candidate = panels[name]
        references = () if index == 0 else (legacy,) if index == 1 else (legacy, memory)
        checks = []
        for baseline in references:
            checks.append({
                "root_ce_increased": Decimal(candidate["pooled_ce_decimal"])
                    > decimal_context.add(Decimal(baseline["pooled_ce_decimal"]), MARGIN),
                "all_modal_means_nondecreasing": all(a+MODAL_TOLERANCE >= b for a, b in
                    zip(candidate["modal_quality"], baseline["modal_quality"])),
                "nonempty_text_nondecreasing": candidate["nonempty_text_probability"]
                    + MODAL_TOLERANCE >= baseline["nonempty_text_probability"],
                "valid_four_output_nondecreasing": candidate["valid_four_output_probability"]
                    + MODAL_TOLERANCE >= baseline["valid_four_output_probability"],
            })
        accepted = all(all(c.values()) for c in checks)
        results.append({"index": index, "name": name, "eligible": accepted, "checks": checks})
    eligible = [r["index"] for r in results if r["eligible"]]
    selected = min(eligible, key=lambda i: (Decimal(panels[NAMES[i]]["pooled_ce_decimal"]).copy_negate(),
                  panels[NAMES[i]]["expected_fee"], i))
    return {"selected_index": selected, "selected_name": NAMES[selected], "candidates": results,
            "selection_data": "eight development train contexts only", "evaluation_used": False,
            "finite_training_gate_is_not_a_generalization_guarantee": True,
            "rejected_parameters_never_overwrite_anchor": True}
