"""Exactly 64 training-only updates; floating diagnostics are not certificates."""
import math

from .config import CUES, DIMENSION, HIDDEN, ITERATIONS, MM_ATOL, WORLDS


def training_means(train, budget):
    if len(train) != WORLDS or any(row.split != "train" for row in train):
        raise ValueError("training_mean_domain")
    budget.add("mean_scalar_terms", WORLDS * CUES * DIMENSION)
    return tuple(tuple(math.fsum(row.values[m][j] for row in train) / WORLDS
                       for j in range(DIMENSION)) for m in range(CUES))


def assess(y, target, budget):
    if len(y) != HIDDEN or len(target) != WORLDS:
        raise ValueError("fixed_mm_shape")
    budget.add("mm_distance_cells", WORLDS * HIDDEN)
    distances = tuple(math.fsum((x - t) ** 2 for x, t in zip(y, row, strict=True))
                      for row in target)
    budget.add("mm_alpha_evaluations", WORLDS)
    alpha = tuple(3.0 / (WORLDS * (3.0 + d) ** 2) for d in distances)
    total = math.fsum(alpha)
    loss = math.fsum(d / (3.0 + d) for d in distances) / WORLDS
    if (not all(math.isfinite(x) and x >= 0 for x in distances)
            or not all(math.isfinite(x) and x > 0 for x in alpha)
            or not math.isfinite(total) or total <= 0 or not 0 <= loss < 1):
        raise ValueError("finite_mm_arithmetic_domain")
    return {"loss": loss, "distance_squared": list(distances),
            "alpha": list(alpha), "alpha_sum": total}


def fit(target, means, cue, budget, writer, retained):
    state = {"cue": cue, "complete": False, "iterations": [], "current": None,
             "machine_gap_certificate": False, "float_descent_tolerance": MM_ATOL}
    retained.append(state)
    budget.add("mm_initial_copy_words", HIDDEN)
    y = tuple(x for m in range(CUES) if m != cue for x in means[m])
    current = {"iteration": 0, "stage": "initial_assessment", "vector": y}
    state["current"] = current
    old = assess(y, target, budget)
    initial_pin = writer.vector(f"cue{cue}-iterate00.f64le", y)
    state["initial"] = {**old, "vector": initial_pin}
    for iteration in range(1, ITERATIONS + 1):
        budget.add("mm_iterations", 1)
        current = {"iteration": iteration, "stage": "weighted_mean",
                   "prior_vector_file": f"cue{cue}-iterate{iteration - 1:02d}.f64le",
                   "before": old, "proposal": None}
        state["current"] = current
        budget.add("mm_weighted_cells", WORLDS * HIDDEN)
        proposed = tuple(math.fsum(a * row[j] for a, row in zip(old["alpha"], target, strict=True))
                         / old["alpha_sum"] for j in range(HIDDEN))
        current.update(stage="proposal_assessment", proposal=proposed)
        if not all(math.isfinite(x) and abs(x) <= 1.0 + MM_ATOL for x in proposed):
            raise ValueError("floating_weighted_mean_domain")
        new = assess(proposed, target, budget)
        budget.add("mm_displacement_cells", HIDDEN)
        displacement = math.fsum((a - b) ** 2 for a, b in zip(proposed, y, strict=True))
        predicted = old["alpha_sum"] * displacement
        decrease = old["loss"] - new["loss"]
        pin = writer.vector(f"cue{cue}-iterate{iteration:02d}.f64le", proposed)
        row = {"iteration": iteration, "before_loss": old["loss"], **new,
               "displacement_squared": displacement, "float_descent": decrease,
               "float_mm_lower": predicted, "float_margin": decrease - predicted,
               "vector": pin, "accepted_with_fixed_tolerance": decrease + MM_ATOL >= predicted}
        state["iterations"].append(row)
        current.update(stage="descent_check", proposal=None, vector=pin)
        if not row["accepted_with_fixed_tolerance"]:
            raise ArithmeticError("floating_mm_descent_check")
        y, old = proposed, new
    state["current"] = {"iteration": ITERATIONS, "stage": "gradient_diagnostic"}
    budget.add("mm_gradient_cells", WORLDS * HIDDEN)
    gradient = tuple(2.0 * math.fsum(a * (y[j] - row[j])
                     for a, row in zip(old["alpha"], target, strict=True)) for j in range(HIDDEN))
    budget.add("mm_gradient_square_cells", HIDDEN)
    norm_squared = math.fsum(x * x for x in gradient)
    if not math.isfinite(norm_squared):
        raise ArithmeticError("nonfinite_gradient_diagnostic")
    state.update(complete=True, current=None, final_loss=old["loss"],
                 final_gradient_norm_squared=norm_squared,
                 final_vector_file=f"cue{cue}-iterate{ITERATIONS:02d}.f64le",
                 diagnostic_scope="floating residual only; no certified global gap")
    return y


def complete_predictions(fitted, means):
    if len(fitted) != CUES:
        raise ValueError("four_fitted_cues")
    out = []
    for cue, hidden in enumerate(fitted):
        if len(hidden) != HIDDEN:
            raise ValueError("hidden_prediction_shape")
        position, modes = 0, []
        for mode in range(CUES):
            if mode == cue:
                modes.append(means[mode])
            else:
                modes.append(hidden[position:position + DIMENSION])
                position += DIMENSION
        out.append(tuple(modes))
    return tuple(out)


def score(predictions, contexts, name, budget, retained):
    if len(predictions) != CUES or len(contexts) != 16:
        raise ValueError("all_sixteen_contexts_four_cues")
    state = {"name": name, "complete": False, "rows": [],
             "current": None, "fresh_holdout": False, "control": "explicit STOP"}
    retained.append(state)
    for context in contexts:
        for cue in range(CUES):
            state["current"] = {"context": context.index, "cue": cue}
            budget.add("score_squared_error_cells", CUES * DIMENSION)
            mse = [math.fsum((p - t) ** 2 for p, t in zip(predictions[cue][m], context.values[m], strict=True))
                   / DIMENSION for m in range(CUES)]
            hidden_sse = DIMENSION * math.fsum(mse[m] for m in range(CUES) if m != cue)
            loss = hidden_sse / (3.0 + hidden_sse)
            if not all(math.isfinite(x) and x >= 0 for x in mse) or not 0 <= loss < 1:
                raise ArithmeticError("scoring_domain")
            state["rows"].append({"context": context.index, "split": context.split,
                "cue": cue, "per_modality_mean_squared_error": mse,
                "hidden_sse": hidden_sse, "bounded_loss": loss,
                "terminal_utility": -loss, "fee": 0.0, "clock": 0.0})
    state["summary"] = {}
    for split in ("train", "eval"):
        rows = [row for row in state["rows"] if row["split"] == split]
        if len(rows) != 32:
            raise ValueError("eight_worlds_four_cues_per_split")
        state["summary"][split] = {"rows": len(rows), "contexts": 8,
            "ndu_root": -math.fsum(row["bounded_loss"] for row in rows) / 32,
            "risk_neutral_root": -math.fsum(row["bounded_loss"] for row in rows) / 32,
            "per_cue_loss": [math.fsum(row["bounded_loss"] for row in rows if row["cue"] == q) / 8
                             for q in range(CUES)],
            "per_modality_mse": [math.fsum(row["per_modality_mean_squared_error"][m] for row in rows) / 32
                                 for m in range(CUES)]}
    state.update(complete=True, current=None)
    return state
