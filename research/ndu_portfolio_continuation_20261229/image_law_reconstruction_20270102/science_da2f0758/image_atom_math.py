"""Exact reductions of saved binary64 words; no model, NumPy, root or fitting."""
from fractions import Fraction

UNIT = 1 << 1074
ROWS, PIXELS = 64, 784


def encoded(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def _scaled(word, work):
    work["binary64_word_decodes_attempted"] += 1
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError("one uint64 word required")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52)-1)
    if exponent == 2047:
        raise ValueError("finite binary64 word required")
    magnitude = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent-1)
    value = -magnitude if word >> 63 else magnitude
    work["binary64_word_decodes_completed"] += 1
    work["maximum_observed_scaled_word_bits"] = max(
        work["maximum_observed_scaled_word_bits"], abs(value).bit_length())
    return value


def _positive(word, work):
    value = _scaled(word, work)
    if not 0 <= value <= UNIT:
        raise ValueError("squared residual or MSE outside [0,1]")
    return value


def _row_sum(words, work):
    if type(words) is not tuple or len(words) != PIXELS:
        raise ValueError("one complete 784-pixel row")
    total = 0
    for word in words:
        value = _positive(word, work)
        total += value
        work["pixel_integer_additions"] += 1
        work["maximum_observed_row_accumulator_bits"] = max(
            work["maximum_observed_row_accumulator_bits"], total.bit_length())
    work["exact_pixel_row_sums_completed"] += 1
    return total


def fresh_work():
    return dict(binary64_word_decodes_attempted=0, binary64_word_decodes_completed=0,
        pixel_integer_additions=0, exact_pixel_row_sums_completed=0,
        exact_mean_row_comparisons_completed=0, historical_row_comparisons_completed=0,
        atom_integer_square_terms=0, atom_integer_additions=0,
        maximum_observed_scaled_word_bits=0, maximum_observed_row_accumulator_bits=0,
        maximum_observed_atom_accumulator_bits=0)


def analyze(torch_squares, numpy_squares, torch_losses, numpy_losses,
            numpy_atoms, historical_losses, work):
    """Consume exactly two full square arrays and four 64-word row vectors."""
    arrays = (torch_squares, numpy_squares, torch_losses, numpy_losses,
              numpy_atoms, historical_losses)
    if any(type(value) is not tuple for value in arrays):
        raise ValueError("immutable uint64 tuples required")
    if tuple(map(len, arrays)) != (ROWS*PIXELS, ROWS*PIXELS, ROWS, ROWS, ROWS, ROWS):
        raise ValueError("fixed complete image arithmetic arrays")
    rows, total_atoms, total_atom_squares = [], 0, 0
    maximum_reduction_error = dict(torch=Fraction(0), numpy=Fraction(0))
    maximum_historical_difference = Fraction(0)
    maximum_numpy_torch_difference = Fraction(0)
    for row in range(ROWS):
        lo, hi = row*PIXELS, (row+1)*PIXELS
        sums = dict(torch=_row_sum(torch_squares[lo:hi], work),
                    numpy=_row_sum(numpy_squares[lo:hi], work))
        loss_units = dict(torch=_positive(torch_losses[row], work),
                          numpy=_positive(numpy_losses[row], work))
        exact_rows = {}
        for name in ("torch", "numpy"):
            exact_mean = Fraction(sums[name], PIXELS*UNIT)
            actual_mean = Fraction(loss_units[name], UNIT)
            error = actual_mean-exact_mean
            maximum_reduction_error[name] = max(maximum_reduction_error[name], abs(error))
            exact_rows[name] = dict(sum_scaled_units=str(sums[name]),
                exact_mean_of_saved_squared_words=encoded(exact_mean),
                actual_binary64_mean=encoded(actual_mean),
                actual_minus_exact_mean=encoded(error))
            work["exact_mean_row_comparisons_completed"] += 1
        historical = _positive(historical_losses[row], work)
        old_difference = Fraction(loss_units["torch"]-historical, UNIT)
        new_difference = Fraction(loss_units["numpy"]-loss_units["torch"], UNIT)
        maximum_historical_difference = max(maximum_historical_difference, abs(old_difference))
        maximum_numpy_torch_difference = max(maximum_numpy_torch_difference, abs(new_difference))
        work["historical_row_comparisons_completed"] += 1
        atom = _scaled(numpy_atoms[row], work)
        if not -5*UNIT//4 <= atom <= -UNIT//4:
            raise ValueError("observed NumPy image atom outside [-1.25,-0.25]")
        total_atoms += atom
        total_atom_squares += atom*atom
        work["atom_integer_square_terms"] += 1
        work["atom_integer_additions"] += 2
        work["maximum_observed_atom_accumulator_bits"] = max(
            work["maximum_observed_atom_accumulator_bits"], abs(total_atoms).bit_length(),
            total_atom_squares.bit_length())
        rows.append(dict(row=row, torch=exact_rows["torch"], numpy=exact_rows["numpy"],
            torch_loss_word=f"{torch_losses[row]:016x}",
            numpy_loss_word=f"{numpy_losses[row]:016x}",
            numpy_atom_word=f"{numpy_atoms[row]:016x}",
            historical_torch_loss_word=f"{historical_losses[row]:016x}",
            numpy_minus_torch_loss=encoded(new_difference),
            new_torch_minus_historical_torch_loss=encoded(old_difference)))
    mean = Fraction(total_atoms, ROWS*UNIT)
    second = Fraction(total_atom_squares, ROWS*UNIT*UNIT)
    variance = second-mean*mean
    if variance < 0:
        raise ArithmeticError("negative exact atom variance")
    return dict(schema="hepta.image-saved-word-arithmetic.v1", rows=rows,
        scaling_denominator_power_of_two=1074,
        image_atom_mean=encoded(mean), image_atom_second_moment=encoded(second),
        image_atom_variance=encoded(variance),
        maximum_absolute_reduction_errors={k:encoded(v) for k,v in maximum_reduction_error.items()},
        maximum_absolute_numpy_torch_loss_difference=encoded(maximum_numpy_torch_difference),
        maximum_absolute_historical_torch_loss_difference=encoded(maximum_historical_difference),
        exact_statistics_scope="Real arithmetic on these saved binary64 arrays only.",
        gamma_bound_claimed=False, cross_environment_forward_identity_claimed=False,
        bit_bounds_scope="Observed decoder/row/atom integer accumulators; not all Fraction temporaries.")
