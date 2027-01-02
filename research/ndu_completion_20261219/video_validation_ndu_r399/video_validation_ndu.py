"""A fixed empirical 34-window validation objective; no model, test, or file IO."""
from fractions import Fraction as F
from math import isqrt

from output_mixture_optimizer import Arithmetic, BITS, sign

N = 34
BETA, D = F(1, 4), F(1)
LOW, HIGH = F(-5, 4), F(-1, 4)
PIXELS = 12288
COEFFICIENT_DENOMINATOR = PIXELS << 298
COEFFICIENT_BITS = 512
ROOT_INTEGER_BITS = BITS + 2 * 80 + 8


def maximize_video_validation(coefficients, journal, iterations=40, precision=64):
    """Each exact tuple is (A,B,c), MSE=A*w*w+B*w+c, in producer row order.

    The call is conditional arithmetic. The enclosing owner must bind the
    producer's COMPLETE validation RESULT, raw decimal fractions and row IDs.
    No actual RGB provenance, inference fee or deployment law is admitted here.
    """
    work = Arithmetic(journal)
    try:
        journal.update(schema="hepta.video.validation-ndu-search.v1", atoms=[],
                       values={}, tangents=[], selected_atoms=[], current_atom=None,
                       beta=BETA, d=D, selection_split="validation",
                       current_input_field=None, coefficient_convention="A*w^2+B*w+c",
                       producer_raw_binding_required=True, test_used=False,
                       calls_entered=1, calls_returned=0,
                       legacy_optimizer_calls=0, neural_forward_calls=0)
        if type(coefficients) is not tuple or len(coefficients) != N:
            raise ValueError("exact 34 coefficient tuples required")
        if type(iterations) is not int or not 1 <= iterations <= 48:
            raise ValueError("search iteration bound")
        if type(precision) is not int or not 8 <= precision <= 80:
            raise ValueError("root precision bound")
        mean_sums, second_sums = [F(0)] * 3, [F(0)] * 5
        accumulator = dict(mean_sums=mean_sums, second_sums=second_sums,
                           admitted_atoms=0, accumulated_atoms=0, current_term=None)
        journal["input_accumulator"] = accumulator
        for index, supplied in enumerate(coefficients):
            row = dict(index=index, status="STARTED", inputs={})
            journal["atoms"].append(row)
            journal["current_atom"] = row
            if type(supplied) is not tuple or len(supplied) != 3:
                raise ValueError("exact A B c tuple required")
            for name, value in zip(("A", "B", "c"), supplied):
                journal["current_input_field"] = name
                if type(value) is not F:
                    row["rejected_type"] = type(value).__name__
                    raise TypeError("exact Fraction coefficient required")
                bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
                row["current_fraction_bits"] = bits
                if bits > COEFFICIENT_BITS:
                    raise ValueError("coefficient bit bound")
                row["inputs"][name] = work.number(value)
                if COEFFICIENT_DENOMINATOR % value.denominator:
                    raise ValueError("saved binary32 window denominator")
            a, b, c = supplied
            if not 0 <= a <= 1 or not -2 <= b <= 2 or not 0 <= c <= 1:
                raise ValueError("RGB coefficient support")
            row["A_plus_B"] = work.op("+", a, b)
            endpoint = work.op("+", row["A_plus_B"], c)
            row["step100_mse"] = endpoint
            if not 0 <= endpoint <= 1:
                raise ValueError("STEP100 MSE support")
            row["B_squared"] = work.op("*", b, b)
            row["A_times_c"] = work.op("*", a, c)
            row["four_A_c"] = work.op("*", F(4), row["A_times_c"])
            if row["B_squared"] > row["four_A_c"]:
                raise ValueError("MSE Gram inequality")
            y0 = work.op("-", F(-1, 4), c)
            terms = (y0, -b, -a)
            row.update(payoff_coefficients=terms, status="ADMITTED")
            accumulator["admitted_atoms"] = index + 1
            for j in range(3):
                accumulator["current_term"] = dict(atom=index, mean=j, phase="mean")
                mean_sums[j] = work.op("+", mean_sums[j], terms[j])
                for k in range(3):
                    term = dict(atom=index, j=j, k=k, phase="product")
                    accumulator["current_term"] = term
                    product = work.op("*", terms[j], terms[k])
                    term.update(product=product, phase="sum")
                    second_sums[j + k] = work.op("+", second_sums[j + k], product)
                    term["phase"] = "COMPLETE"
            row["status"] = "COMPLETE"
            accumulator["accumulated_atoms"] = index + 1
        accumulator["current_term"] = None
        journal.update(current_atom=None, current_input_field=None, phase="moments")
        mean, second, variance, dm, dv = [], [], [], [], []
        journal["moments"] = dict(mean=mean, second=second, variance=variance, dm=dm, dv=dv)
        for value in mean_sums:
            mean.append(work.op("/", value, F(N)))
        for value in second_sums:
            second.append(work.op("/", value, F(N)))
        variance.extend(second)
        for j in range(3):
            for k in range(3):
                term = dict(j=j, k=k, phase="product")
                journal["current_moment_term"] = term
                product = work.op("*", mean[j], mean[k])
                term.update(product=product, phase="subtract")
                variance[j + k] = work.op("-", variance[j + k], product)
        for i in range(1, 3):
            dm.append(work.op("*", F(i), mean[i]))
        for i in range(1, 5):
            dv.append(work.op("*", F(i), variance[i]))
        journal["current_moment_term"] = None
        curvature = work.op("*", F(3, 2), -mean[2])
        journal.update(strong_concavity_lower=curvature, derivatives=[], phase="search")

        def jet(point, row):
            row["point"] = point
            row["mean"] = work.polynomial(mean, point)
            row["variance"] = work.polynomial(variance, point)
            if not 0 <= row["variance"] <= F(1, 4):
                raise ArithmeticError("variance outside common span support")
            row["mean_prime"] = work.polynomial(dm, point)
            row["variance_prime"] = work.polynomial(dv, point)
            row["weighted_variance_prime"] = work.op("*", BETA, row["variance_prime"])
            row["k"] = work.op("/", row["weighted_variance_prime"], F(2))
            row["s"] = work.op("+", D, row["variance"])

        def derivative(point, label):
            row = dict(label=label, status="STARTED")
            journal["derivatives"].append(row)
            journal["current_derivative"] = row
            jet(point, row)
            h, k, s = row["mean_prime"], row["k"], row["s"]
            if h == 0:
                direction = -sign(k)
            elif k == 0 or sign(h) != sign(k):
                direction = sign(h)
            else:
                row["h_squared"] = work.op("*", h, h)
                row["h_squared_s"] = work.op("*", row["h_squared"], s)
                row["k_squared"] = work.op("*", k, k)
                row["comparison"] = work.op("-", row["h_squared_s"], row["k_squared"])
                direction = sign(h) * sign(row["comparison"])
            row.update(direction=direction, status="COMPLETE")
            journal["current_derivative"] = None
            return direction

        left, right = F(0), F(1)
        journal["search_bracket"] = [left, right]
        d0 = derivative(left, "COPY")
        d1 = derivative(right, "STEP100")
        if d0 <= 0:
            right = left
        elif d1 >= 0:
            left = right
        else:
            for step in range(iterations):
                search = dict(step=step, left=left, right=right, status="STARTED")
                journal["search"].append(search)
                total = work.op("+", left, right)
                search["endpoint_sum"] = total
                middle = work.op("/", total, F(2))
                search["point"] = middle
                direction = derivative(middle, "bisect_" + str(step))
                search.update(direction=direction, status="COMPLETE")
                if direction == 0:
                    left = right = middle
                elif direction > 0:
                    left = middle
                else:
                    right = middle
                journal["search_bracket"] = [left, right]
                if left == right:
                    break
        journal["search_bracket"] = [left, right]
        midpoint = work.op("/", work.op("+", left, right), F(2))

        def root_integer(value, witness, field):
            witness["current_integer_field"] = field
            witness[field] = value
            if type(value) is not int or value < 0 or value.bit_length() > ROOT_INTEGER_BITS:
                raise ValueError("root integer bit bound")
            return value

        def value_interval(name, point):
            row = dict(status="STARTED", point=point)
            journal["values"][name] = row
            journal["current_value"] = row
            jet(point, row)
            target, scale = row["s"], 1 << precision
            witness = dict(target=target, precision=precision, scale=scale, root_returned=False)
            row["root_witness"] = witness
            scaled = root_integer(target.numerator * scale * scale, witness, "scaled_numerator")
            operand = root_integer(scaled // target.denominator, witness, "operand")
            journal["square_root_calls"] += 1
            floor = isqrt(operand)
            journal["square_root_returns"] += 1
            witness.update(root_returned=True, floor=floor)
            root_integer(floor, witness, "floor")
            lower_square = root_integer(floor * floor * target.denominator, witness, "lower_square")
            exact = lower_square == scaled
            upper_numerator = floor if exact else floor + 1
            upper_square = root_integer(upper_numerator * upper_numerator * target.denominator,
                                        witness, "upper_square")
            if not lower_square <= scaled <= upper_square or (not exact and not scaled < upper_square):
                raise ArithmeticError("root square enclosure")
            witness.update(exact_square=exact, upper_numerator=upper_numerator, current_integer_field=None)
            lo = work.number(F(floor, scale))
            row["root_lower"] = lo
            hi = work.number(F(upper_numerator, scale))
            row["root_upper"] = hi
            row["upper_penalty"] = work.op("*", BETA, work.op("-", hi, F(1)))
            row["lower"] = work.op("-", row["mean"], row["upper_penalty"])
            row["lower_penalty"] = work.op("*", BETA, work.op("-", lo, F(1)))
            row["upper"] = work.op("-", row["mean"], row["lower_penalty"])
            row["k_over_lower_root"] = work.op("/", row["k"], lo)
            row["k_over_upper_root"] = work.op("/", row["k"], hi)
            products = (row["k_over_lower_root"], row["k_over_upper_root"])
            row["derivative_lower"] = work.op("-", row["mean_prime"], max(products))
            row["derivative_upper"] = work.op("-", row["mean_prime"], min(products))
            row.update(status="COMPLETE", mean_MSE=work.op("-", F(-1, 4), row["mean"]))
            journal["current_value"] = None

        journal["phase"] = "outward_values"
        for name, point in (("copy", F(0)), ("step100", F(1)), ("bracket_midpoint", midpoint)):
            value_interval(name, point)
        journal["phase"] = "tangent_upper_bounds"
        for name, value in journal["values"].items():
            tangent = dict(name=name, corners=[], status="STARTED")
            journal["tangents"].append(tangent)
            tangent["left_displacement"] = work.op("-", left, value["point"])
            tangent["right_displacement"] = work.op("-", right, value["point"])
            for slope in (value["derivative_lower"], value["derivative_upper"]):
                for displacement in (tangent["left_displacement"], tangent["right_displacement"]):
                    tangent["corners"].append(work.op("*", slope, displacement))
            tangent["objective_upper"] = work.op("+", value["upper"], max(tangent["corners"]))
            tangent["status"] = "COMPLETE"
        upper = min(x["objective_upper"] for x in journal["tangents"])
        values = journal["values"]
        selected_name = max(values, key=lambda name: (values[name]["lower"], -values[name]["point"]))
        if d0 <= 0:
            selected_name = "copy"
        selected = values[selected_name]
        gain = work.op("-", selected["lower"], values["copy"]["upper"])
        gap = work.op("-", upper, selected["lower"])
        if gap < 0:
            raise ArithmeticError("tangent upper below feasible lower")
        if d0 <= 0:
            decision, accepted_weight, gap = "COPY_PROVEN_OPTIMAL", F(0), F(0)
        elif gain > 0:
            decision, accepted_weight = "POSITIVE_VALIDATION_NDU_IMPROVEMENT", selected["point"]
        else:
            decision, accepted_weight = "POSITIVE_DIRECTION_INTERVAL_INCONCLUSIVE", None
        diagnostic = dict(mean_A=-mean[2], mean_B=-mean[1])
        journal["MSE_diagnostic_NOT_selection"] = diagnostic
        diagnostic["mean_c"] = work.op("-", F(-1, 4), mean[0])
        if diagnostic["mean_A"] == 0:
            diagnostic["weight"] = F(0)
        else:
            denominator = work.op("*", F(2), diagnostic["mean_A"])
            diagnostic["unclipped_weight"] = work.op("/", -diagnostic["mean_B"], denominator)
            diagnostic["weight"] = min(F(1), max(F(0), diagnostic["unclipped_weight"]))
        for index, (a, b, c) in enumerate(coefficients):
            row = dict(index=index, weight=selected["point"], status="STARTED")
            journal["selected_atoms"].append(row)
            row["mse"] = work.polynomial((c, b, a), selected["point"])
            row["payoff"] = work.op("-", F(-1, 4), row["mse"])
            row["status"] = "COMPLETE"
        answer = dict(decision=decision, candidate_weight=selected["point"],
                      accepted_weight=accepted_weight, selected_name=selected_name,
                      optimizer_interval=(left, right), objective_upper=upper,
                      optimization_gap_upper_bound=gap, strict_gain_over_COPY_lower=gain,
                      COPY_optimal_proven=(d0 <= 0), positive_weight_exists=(d0 > 0),
                      unique_optimum_proven=(curvature > 0), strong_concavity_lower=curvature,
                      beta=BETA, d=D, atom_count=N, selection_split="validation",
                      source_provenance_admitted=False, fees_included=False,
                      machine_mixture_execution_admitted=False, deployment_claimed=False)
        journal.update(status="COMPLETE", phase="complete", calls_returned=1, result=answer)
        return answer
    except BaseException as error:
        if journal.get("first_error") is None:
            journal["first_error"] = dict(type=type(error).__name__, message=str(error))
        journal["status"] = "FAILED"
        raise
