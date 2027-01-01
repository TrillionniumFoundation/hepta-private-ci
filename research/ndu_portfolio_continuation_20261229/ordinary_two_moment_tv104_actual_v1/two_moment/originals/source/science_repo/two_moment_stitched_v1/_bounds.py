"""The single stitched two-moment scheme; no future drift or NDU evaluation."""
from math import isqrt
from ._types import D0, MomentBounds, made, ratio_record
from ._statistics import checked_state
from ._work import operation


def enclose_moments(epoch, state, *, work, checkpoint):
    with operation(work, checkpoint, "enclose_moments") as run:
        current = checked_state(epoch, state, run)
        if current._n == 0:
            run.work["intervals"] = dict(status="UNKNOWN_NO_OBSERVATIONS",
                empirical_mean=None, empirical_second=None, radius=None,
                mean_interval=None, second_interval=None)
            result = made(MomentBounds, _state=current,
                _status="UNKNOWN_NO_OBSERVATIONS", _mean=None, _second=None,
                _radius=None, _mean_interval=None, _second_interval=None,
                _tilt=None, _stitch=None)
            run.work["objects_created"] += 1
            return run.finish(result)
        n = current._n
        j = n.bit_length() - 1
        target = (4 * len(epoch._rows) * len(epoch._functions) *
                  (j + 1) * (j + 2) * epoch._alpha.denominator)
        left, ell = epoch._alpha.numerator, 0
        run.work["stitch"] = dict(j=j, ell=ell, ell_left=str(left),
            ell_target=str(target), ceil_radicand=None, floor_root=None, q=None,
            D_j=None, raw_radius_numerator=None, raw_radius_denominator=None)
        if target.bit_length() > 101 or not 0 <= j <= 40:
            raise ArithmeticError("declared stitched domain bound failed")
        while left < target:
            if ell == 101:
                raise ArithmeticError("ell doubling cap exhausted")
            run.tick("ell_doubling")
            left <<= 1
            ell += 1
            run.work["ell_doublings"] += 1
            run.work["stitch"].update(ell=ell, ell_left=str(left))
        if left.bit_length() > 102 or ell < 3:
            raise ArithmeticError("ell endpoint bound failed")
        divisor = 1 << (j & 1)
        radicand = (8 * ell * D0 * D0 + divisor - 1) // divisor
        run.work["stitch"]["ceil_radicand"] = str(radicand)
        run.tick("before_integer_sqrt")
        run.work["integer_sqrt_calls"] += 1
        floor_root = isqrt(radicand)
        run.work["stitch"]["floor_root"] = str(floor_root)
        q = floor_root + (1 if floor_root * floor_root < radicand else 0)
        dj = D0 << (j // 2)
        numerator = q * q * n + 8 * ell * dj * dj
        denominator = 8 * dj * q * n
        run.work["stitch"].update(q=str(q), D_j=str(dj),
            raw_radius_numerator=str(numerator), raw_radius_denominator=str(denominator))
        if (not 0 < q < (1 << 29) or dj > (1 << 44)
                or numerator.bit_length() > 99 or denominator.bit_length() > 116):
            raise ArithmeticError("radius integer bound failed")
        run.tick("before_exact_intervals")
        raw_radius = run.ratio(numerator, denominator)
        zero, one = run.ratio(0), run.ratio(1)
        radius = min(one, raw_radius)
        tilt = run.ratio(q, dj)
        mean = run.ratio(current._s1, n * D0)
        second = run.ratio(current._s2, n * D0 * D0)
        mean_interval = (max(zero, run.sub(mean, radius)),
                         min(one, run.add(mean, radius)))
        second_interval = (max(zero, run.sub(second, radius)),
                           min(one, run.add(second, radius)))
        run.work["intervals"] = dict(status="BOUNDED", empirical_mean=ratio_record(mean),
            empirical_second=ratio_record(second), radius=ratio_record(radius),
            mean_interval=[ratio_record(x) for x in mean_interval],
            second_interval=[ratio_record(x) for x in second_interval])
        result = made(MomentBounds, _state=current, _status="BOUNDED",
            _mean=mean, _second=second, _radius=radius,
            _mean_interval=mean_interval, _second_interval=second_interval,
            _tilt=tilt, _stitch=(j, ell, left, target, q, dj, radicand,
                               numerator, denominator))
        run.work["objects_created"] += 1
        return run.finish(result)
