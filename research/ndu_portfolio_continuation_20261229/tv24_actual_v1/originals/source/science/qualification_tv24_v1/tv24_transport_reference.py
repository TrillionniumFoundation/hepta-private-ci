"""Independent large-support greedy mass transport; no production CDF formula."""
from fractions import Fraction

__all__ = ["transport_reference"]


def transport_reference(counts, values, radius, *, work, checkpoint):
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned reference work")
    work.update(schema="hepta.tv24.transport-reference.work.v1", entered=1,
        stage="entry", checkpoints_attempted=0, order=None, center=None,
        worst=None, best=None, remaining=None, direction=None, current_move=None,
        moves=[], completed_moves=0, completed=False)

    def check(stage):
        work["stage"] = stage
        work["checkpoints_attempted"] += 1
        checkpoint()

    try:
        if not callable(checkpoint):
            raise TypeError("reference checkpoint required")
        check("admission")
        if (type(counts) is not tuple or not 1 <= len(counts) <= 256
                or type(values) is not tuple or len(values) != len(counts)
                or any(type(count) is not int or not 0 <= count <= (1 << 40)
                       for count in counts)
                or not 0 < sum(counts) <= (1 << 40)
                or type(radius) is not Fraction or not 0 <= radius <= 1
                or max(radius.numerator.bit_length(), radius.denominator.bit_length()) > 64
                or any(type(value) is not Fraction
                       or max(abs(value.numerator).bit_length(),
                              value.denominator.bit_length()) > 4096 for value in values)):
            raise ValueError("bounded exact transport input")
        order = tuple(sorted(range(len(counts)), key=lambda index: (values[index], index)))
        center = tuple(Fraction(count, sum(counts)) for count in counts)
        work.update(order=order, center=center)
        for direction in ("worst", "best"):
            work["direction"] = direction
            check("direction")
            law, remaining = list(center), radius
            work[direction], work["remaining"] = law, remaining
            receiver = order[0] if direction == "worst" else order[-1]
            donors = tuple(reversed(order[1:])) if direction == "worst" else order[:-1]
            for donor in donors:
                move = dict(direction=direction, donor=donor, receiver=receiver,
                    source_before=law[donor], target_before=law[receiver],
                    remaining_before=remaining, amount=None, remaining_after=None,
                    source_after=None, target_after=None, complete=False)
                work["current_move"] = move
                check("move")
                amount = min(remaining, law[donor])
                move["amount"] = amount
                law[donor] -= amount
                move["source_after"] = law[donor]
                law[receiver] += amount
                move["target_after"] = law[receiver]
                remaining -= amount
                work["remaining"] = remaining
                move["remaining_after"], move["complete"] = remaining, True
                work["moves"].append(move)
                work["completed_moves"] += 1
            if (sum(law, Fraction(0)) != 1 or min(law) < 0
                    or sum((abs(x - p) for x, p in zip(law, center)),
                           Fraction(0)) / 2 > radius):
                raise AssertionError("independent transport feasibility")
        worst, best = tuple(work["worst"]), tuple(work["best"])
        result = dict(schema="hepta.tv24.transport-reference.v1", order=order,
            worst=worst, best=best,
            worst_cdf=tuple(sum((worst[index] for index in order[:prefix]), Fraction(0))
                            for prefix in range(1, len(order) + 1)),
            best_cdf=tuple(sum((best[index] for index in order[:prefix]), Fraction(0))
                           for prefix in range(1, len(order) + 1)),
            full_moves_in_caller_work=True, nonlinear_F_evaluated=False)
        check("return")
        work["completed"] = True
        return result
    except BaseException as error:
        try:
            error.ndu_tv_reference_work = work
        except BaseException:
            pass
        raise
