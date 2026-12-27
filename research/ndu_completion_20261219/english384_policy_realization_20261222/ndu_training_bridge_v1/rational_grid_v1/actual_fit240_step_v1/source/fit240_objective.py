"""One exact full gradient, global trace smoothness, and loss-only readback."""
from fit240_exact import Q, wire


def objective(rows, columns, denominator, R, out, gradient):
    out.update(complete=False, gradient_requested=gradient, row_attempts=0,
               rows_completed=0, legal_pairs=0, active_pairs=0,
               gradient_evaluations=0, loss_evaluations=0,
               integer_gradient_accumulation_complete=False,
               gradient_coefficient_attempts=0, gradient_coefficient_returns=0)
    sums = [[0] * 801 for _ in range(4)] if gradient else None
    loss_num, smooth_num, radial_pair_num = 0, 0, 0
    affine = []
    try:
        for row in rows:
            R.tick()
            out["row_attempts"] += 1
            x = row["x"] + [Q]
            dots = []
            for column in columns:
                value = 0
                for p, v in zip(column, x):
                    value = R.add(value, R.mul(p, v))
                dots.append(value)
            affine.append(dots)
            out["last_returned_affine"] = {
                "index": row["index"], "numerators": list(map(str, dots)),
                "common_denominator": str(Q * Q)}
            coefficients = [0] * 4
            target, integer_weight = row["target"], row["integer_weight"]
            competitors = [b for b in range(4) if row["legal"][b] and b != target]
            for b in competitors:
                out["legal_pairs"] += 1
                difference = R.sub(dots[target], dots[b])
                numerator = R.add(R.sub(Q * Q, R.mul(64, difference)), 192 * Q)
                if numerator <= 0:
                    continue
                out["active_pairs"] += 1
                weighted = R.mul(integer_weight, numerator)
                loss_num = R.add(loss_num, R.mul(weighted, numerator))
                if gradient:
                    radial_pair_num = R.add(radial_pair_num, R.mul(weighted, difference))
                    coefficients[target] = R.sub(coefficients[target], weighted)
                    coefficients[b] = R.add(coefficients[b], weighted)
            if gradient:
                for a in range(4):
                    for j, value in enumerate(x):
                        sums[a][j] = R.add(sums[a][j],
                                          R.mul(coefficients[a], value))
                norm = 0
                for value in x:
                    norm = R.add(norm, R.mul(value, value))
                smooth_num = R.add(smooth_num, R.mul(
                    R.mul(integer_weight, len(competitors)), norm))
            out["rows_completed"] += 1
        if gradient:
            out["integer_gradient_accumulation_complete"] = True
            out["integer_sum_multiplier"] = "128/(D*Q^3)"
            out["D"] = str(denominator)
        loss_den = R.mul(denominator, Q ** 4)
        loss = R.rational(loss_num, loss_den)
        out.update(loss=wire(loss), loss_evaluations=1,
                   affine_numerators=[[str(v) for v in row] for row in affine],
                   affine_denominator=str(Q * Q))
        if not gradient:
            out["complete"] = True
            return {"loss": loss, "affine": affine}
        gradient_den = R.mul(denominator, Q ** 3)
        numerators = [[R.mul(128, value) for value in column] for column in sums]
        values = [[] for _ in range(4)]
        out["full_gradient"] = [[] for _ in range(4)]
        out["common_gradient_denominator"] = str(gradient_den)
        for a, column in enumerate(numerators):
            for value in column:
                out["gradient_coefficient_attempts"] += 1
                actual = R.rational(value, gradient_den)
                out["gradient_coefficient_returns"] += 1
                values[a].append(actual)
                out["full_gradient"][a].append(wire(actual))
        out["gradient_evaluations"] = 1
        square = 0
        for column in numerators:
            for value in column:
                square = R.add(square, R.mul(value, value))
        action_sums = [0] * 801
        radial_gradient_num = 0
        for a in range(4):
            for j in range(801):
                action_sums[j] = R.add(action_sums[j], numerators[a][j])
                radial_gradient_num = R.add(radial_gradient_num,
                    R.mul(columns[a][j], numerators[a][j]))
        R.need(all(value == 0 for value in action_sums), "action_gradient_conservation")
        R.need(radial_gradient_num == R.mul(-128, radial_pair_num),
               "pairwise_vs_parameter_radial_derivative")
        moment = R.rational(square, R.mul(gradient_den, gradient_den))
        smoothness = R.rational(R.mul(16384, smooth_num),
                                 R.mul(denominator, Q * Q))
        out.update(gradient_evaluations=1, full_gradient=[
            [wire(value) for value in column] for column in values],
            common_gradient_denominator=str(gradient_den),
            moment=wire(moment), global_trace_smoothness=wire(smoothness),
            deterministic_second_moment_equals_squared_gradient=True,
            action_gradient_conservation=True, radial_identity_passed=True,
            radial_parameter_numerator=str(radial_gradient_num),
            radial_pair_numerator=str(radial_pair_num),
            random_draws=0, complete=True)
        return {"loss": loss, "affine": affine, "gradient": values,
                "moment": moment, "smoothness": smoothness,
                "gradient_numerators": numerators, "gradient_denominator": gradient_den}
    finally:
        out["partial_loss_numerator"] = str(loss_num)
        out["partial_smoothness_numerator"] = str(smooth_num)
        if sums is not None:
            out["partial_gradient_integer_sums"] = [
                list(map(str, column)) for column in sums]
