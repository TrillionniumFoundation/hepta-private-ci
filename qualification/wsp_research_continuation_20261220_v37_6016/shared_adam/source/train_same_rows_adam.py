"""Fixed Q147 pairwise-logistic Adam kernel, source-only until a frozen runner calls it.
The runner binds the original 13165 active rows, 147 directed bounds, R3 q0,
numeric profile, counters, and deadline. This file never loads a model.
"""

def require(ok, why):
    if not ok:
        raise ValueError(why)

def train_same_rows(np, A, rhs, q0, lower, upper, budget, count):
    """Exactly 1000 full-batch updates, no best-iterate or early candidate.
    A q >= rhs are the historical direct LP's active comparison rows.
    Returned q is only an intermediate vector; RN32/exact/Actor/value gates
    and creation of one complete checkpoint belong to the frozen runner.
    """
    require(A.shape == (13165, 147) and rhs.shape == (13165,), "same active row extent")
    require(q0.shape == lower.shape == upper.shape == (147,), "same Q147 extent")
    for a in (A, rhs, q0, lower, upper):
        require(a.dtype.str == "<f8" and a.flags.c_contiguous,
                "bound binary64 arrays, no hidden conversion")
        require(np.isfinite(a).all(), "finite fixed inputs")
    require(np.all(lower <= upper), "nonempty directed parameter box")
    require(np.all(lower <= q0) and np.all(q0 <= upper),
            "R3 must lie in same inner box; no silent initial projection")
    require(count.get("training_calls_started", 0) == 0, "unique training call")
    count["training_calls_started"] = 1
    q = q0.copy()
    first = np.zeros(147, dtype=np.float64)
    second = np.zeros(147, dtype=np.float64)
    b1_power, b2_power = 1.0, 1.0
    history = []
    for name in ("full_batch_loss_evaluations", "Aq_products",
                 "gradient_evaluations", "AT_gradient_products",
                 "training_steps_started", "training_steps_completed",
                 "coordinate_box_projections", "comparison_logit_evaluations"):
        require(count.get(name, 0) == 0, "fresh counters: " + name)
        count[name] = 0
    for step in range(1, 1001):
        budget("before_loss_and_gradient", step)
        count["training_steps_started"] += 1
        residual = rhs - A @ q
        count["Aq_products"] += 1
        count["comparison_logit_evaluations"] += 13165
        require(np.isfinite(residual).all(), "finite pairwise residual")
        e = np.exp(-np.abs(residual))
        loss = float(np.mean(np.maximum(residual, 0.0) + np.log1p(e)))
        count["full_batch_loss_evaluations"] += 1
        prob = np.where(residual >= 0.0, 1.0 / (1.0 + e), e / (1.0 + e))
        gradient = -(A.T @ prob) / 13165.0
        count["AT_gradient_products"] += 1
        count["gradient_evaluations"] += 1
        require(np.isfinite(gradient).all() and np.isfinite(loss), "finite loss/gradient")
        if (step - 1) % 100 == 0:
            history.append({"completed_updates": step - 1, "loss": loss})
        budget("before_adam_update", step)
        first = 0.9 * first + 0.1 * gradient
        second = 0.999 * second + 0.001 * (gradient * gradient)
        require(np.isfinite(first).all() and np.isfinite(second).all(), "finite Adam moments")
        b1_power *= 0.9
        b2_power *= 0.999
        unbiased_first = first / (1.0 - b1_power)
        unbiased_second = second / (1.0 - b2_power)
        proposal = q - 0.01 * unbiased_first / (np.sqrt(unbiased_second) + 1e-8)
        require(np.isfinite(proposal).all(), "finite Adam update")
        q = np.minimum(upper, np.maximum(lower, proposal))
        count["coordinate_box_projections"] += 147
        count["training_steps_completed"] += 1
        budget("after_adam_update", step)
    budget("before_final_loss", 1000)
    residual = rhs - A @ q
    count["Aq_products"] += 1
    count["comparison_logit_evaluations"] += 13165
    e = np.exp(-np.abs(residual))
    loss = float(np.mean(np.maximum(residual, 0.0) + np.log1p(e)))
    count["full_batch_loss_evaluations"] += 1
    require(np.isfinite(q).all() and np.isfinite(residual).all()
            and np.isfinite(loss), "finite frozen final iterate")
    history.append({"completed_updates": 1000, "loss": loss})
    require(count["training_steps_completed"] == 1000
            and count["full_batch_loss_evaluations"] == 1001
            and count["gradient_evaluations"] == 1000
            and count["coordinate_box_projections"] == 147000,
            "complete fixed training budget")
    budget("after_final_loss", 1000)
    count["training_calls_returned"] = 1
    return q, {"history": history, "selected_iterate": 1000,
               "best_iterate_selection": False, "loss": loss,
               "optimizer_objective_is_historical_Linf_LP_objective": False,
               "intermediate_comparisons_need_not_be_feasible": True,
               "full_model_created_here": False}
