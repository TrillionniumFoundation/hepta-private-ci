from fractions import Fraction
import bisect
import math


def require(condition, code):
    if not condition:
        raise ValueError(code)


def nominal(value):
    require(type(value) in (int, float) and math.isfinite(value), "NOMINAL_INPUT")
    return Fraction(str(value))


def repeated_sums(values, count):
    sums = {Fraction()}
    for unused in range(count):
        sums = {left + right for left in sums for right in values}
    return sums


def domain_alphabet(domain):
    prices = tuple(map(nominal, domain["prices"]))
    durations = tuple(map(nominal, domain["durations"]))
    latency, repair = nominal(domain["latency_price"]), nominal(domain["repair_price"])
    require(min(*prices, *durations, latency, repair) >= 0, "NONNEGATIVE_FEES")
    fees = set()
    count_fixtures = []
    for continuing in range(7):
        latency_sums = repeated_sums(tuple(latency * value for value in durations), continuing)
        for reads in range(min(3, continuing) + 1):
            read_sums = repeated_sums(prices, reads)
            for repairs in range(min(reads, continuing - reads) + 1):
                fees.update(left + right + repairs * repair for left in latency_sums for right in read_sums)
                count_fixtures.append((continuing, reads, repairs))
    read_error = max(abs(Fraction(value) - nominal(value)) for value in domain["prices"])
    repair_error = abs(Fraction(domain["repair_price"]) - repair)
    latency_error = max(abs(Fraction(domain["latency_price"]) * Fraction(value) - latency * nominal(value)) for value in domain["durations"])
    input_error = 3 * read_error + 3 * repair_error + 6 * latency_error
    operation_error = Fraction(24, 2 ** 52)
    envelope = Fraction(1, 2 ** 39)
    require(input_error + operation_error < envelope, "TOTAL_ERROR_ENVELOPE")
    losses = sorted({fee - terminal for fee in fees for terminal in (-1, 0, 1)})
    thresholds = [loss + envelope for loss in losses]
    require(len(losses) == len(thresholds) and len(set(thresholds)) == len(thresholds), "ALPHABET_IDENTITY")
    return dict(fees=sorted(fees), nominal_losses=losses, thresholds=thresholds,
                envelope=envelope, grid_penalty=2 * envelope,
                input_error=input_error, operation_error=operation_error,
                legal_count_fixtures=count_fixtures)


def covering_threshold(loss, alphabet):
    position = bisect.bisect_left(alphabet["thresholds"], loss)
    require(position < len(alphabet["thresholds"]), "LOSS_ABOVE_GRID")
    selected = alphabet["thresholds"][position]
    require(0 <= selected - loss <= alphabet["grid_penalty"], "LOSS_NOT_COVERED")
    return selected


def finite_checks(alphabets):
    endpoints, quantiles = 0, 0
    for alphabet in alphabets.values():
        envelope = alphabet["envelope"]
        for loss in alphabet["nominal_losses"]:
            for error in (-envelope, Fraction(), envelope):
                selected = covering_threshold(loss + error, alphabet)
                require(selected >= loss + error, "ONE_SIDED_COVER")
                endpoints += 1
        candidates = [alphabet["nominal_losses"][position] for position in (0, len(alphabet["nominal_losses"]) // 2, -1)]
        for first in candidates:
            for second in candidates:
                for numerator in (0, 1, 19, 20):
                    mass = Fraction(numerator, 20)
                    atoms = [(first - envelope, mass), (second + envelope, 1 - mass)]
                    support = sorted({value for value, probability in atoms if probability})
                    functional = lambda threshold: threshold + 20 * sum((probability * max(value - threshold, 0) for value, probability in atoms), Fraction())
                    optimum = min(functional(threshold) for threshold in support)
                    threshold_optimum = min(functional(covering_threshold(value, alphabet)) for value in support)
                    require(optimum <= threshold_optimum <= optimum + alphabet["grid_penalty"], "ATOM_CVAR_GRID")
                    quantiles += 1
    return dict(support_endpoint_cases=endpoints, finite_CVaR_mixture_cases=quantiles,
                grid_spacing_used_as_error=False, largest_gap_may_exceed_error=True)
