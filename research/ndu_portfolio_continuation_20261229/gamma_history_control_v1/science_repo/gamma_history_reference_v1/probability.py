"""Direct integrated count expansion and cyclic closed form, not killed recurrence."""
from fractions import Fraction
from math import comb
from .guard import integer
from .problem import CAP, all_histories, ratio


def likelihood(emissions, sensor, sign):
    return emissions[sensor][int(sign > 0)]


def transition(duration, meter):
    meter.tick("closed_phase_transition", 128)
    p, q = Fraction(16, 16 + duration), Fraction(duration, 16 + duration)
    rows = tuple(p * p * q ** j * ((j + 1) + (3 - j) * q ** 4)
                 / (1 - q ** 4) ** 2 for j in range(4))
    if min(rows) < 0 or sum(rows) != 1:
        raise ArithmeticError("exact cyclic distribution")
    for x in rows:
        ratio(x)
    return rows


def full_phase(history, predicted_duration, emissions, transitions, meter):
    meter.tick("full_phase", 128)
    phase = (Fraction(1, 4),) * 4
    if history:
        sensor, _, sign = history[0]
        first = likelihood(emissions, sensor, sign)
        phase = tuple(phase[i] * first[i] for i in range(4))
    if len(history) == 2:
        sensor, duration, sign = history[1]
    elif predicted_duration is not None and history:
        sensor, duration, sign = None, predicted_duration, None
    else:
        return phase
    kernel = transitions[duration]
    moved = tuple(sum(kernel[(i - j) % 4] * phase[j] for j in range(4))
                  for i in range(4))
    if sensor is not None:
        second = likelihood(emissions, sensor, sign)
        moved = tuple(moved[i] * second[i] for i in range(4))
    return moved


def tail(ticks):
    if ticks == 0:
        return Fraction(0)
    p = Fraction(16, 16 + ticks)
    q = Fraction(ticks, 16 + ticks)
    return q ** 25 * (1 + 25 * p)


def count_state(history, predicted_duration, emissions, pascal, meter):
    segments = [(d, likelihood(emissions, s, y)) for s, d, y in history]
    if predicted_duration is not None:
        segments.append((predicted_duration, (Fraction(1),) * 4))
    if not segments:
        cells = [Fraction(0)] * 100
        for phase in range(4):
            with meter.block("count_term", 32):
                meter.tick("direct_initial_term", 1)
                cells[phase] = Fraction(1, 4)
        return tuple(cells), Fraction(0)
    if not 1 <= len(segments) <= 2:
        raise ValueError("at most two physical transitions")
    d1, ell1 = segments[0]
    d2, ell2 = segments[1] if len(segments) == 2 else (0, (Fraction(1),) * 4)
    t = d1 + d2
    base = 16 + t
    denominator = base ** 26 * (1 << 56)
    integer(denominator, 176)
    e1, e2 = [], []
    for first, second in zip(ell1, ell2):
        u, v = first * (1 << 27), second * (1 << 27)
        if u.denominator != 1 or v.denominator != 1:
            raise ArithmeticError("original dyadic emission grid")
        e1.append(u.numerator)
        e2.append(v.numerator)
    powers = tuple(base ** j for j in range(25))
    powers1, powers2 = tuple(d1 ** j for j in range(25)), tuple(d2 ** j for j in range(25))
    totals = [0] * 100
    meter.trace["partial"]["count_totals"] = totals
    meter.trace["partial"]["count_denominator"] = denominator
    for n in range(25):
        splits = range(n + 1) if len(segments) == 2 else (n,)
        for k1 in splits:
            k2 = n - k1
            choose = pascal[n][k1]
            for initial in range(4):
                with meter.block("count_term", 32):
                    meter.tick("direct_count_term", 16)
                    middle, end = (initial + k1) % 4, (initial + n) % 4
                    numerator = (256 * (n + 1) * choose * powers1[k1] * powers2[k2]
                                 * e1[middle] * e2[end] * powers[24 - n])
                    integer(numerator, 176)
                    totals[4 * n + end] += numerator
                    integer(totals[4 * n + end], 176)
    cells = tuple(Fraction(value, denominator) for value in totals)
    first_tail = tail(d1)
    cumulative = (first_tail if len(segments) == 1 else
                  (first_tail + tail(t)) / 2)
    return cells, cumulative


def exact_states(emissions, meter):
    histories = all_histories()
    meter.tick("bounded_pascal_setup", 65536)
    pascal = tuple(tuple(comb(n, k) for k in range(n + 1)) for n in range(25))
    transitions = {d: transition(d, meter) for d in (1, 4)}
    specs = [("H%03d" % i, h, None) for i, h in enumerate(histories)]
    specs += [("P%03d_%d" % (i, d), h, d)
              for i, h in enumerate(histories) if len(h) < 2 for d in (1, 4)]
    rows, phase_positive, evidence = {}, {}, {}
    for name, history, duration in specs:
        meter.tick("exact_state_entry", 2048)
        meter.trace["partial"]["state_name"] = name
        phase = full_phase(history, duration, emissions, transitions, meter)
        cells, cumulative = count_state(history, duration, emissions, pascal, meter)
        total, retained = sum(phase), sum(cells)
        lost = total - retained
        if not 0 <= lost <= cumulative <= 1 or total <= 0:
            raise ArithmeticError("exact full/count consistency")
        positive = sum(phase[:2]) / total
        row = dict(name=name, history=history, predicted_duration=duration,
                   phase=tuple(map(ratio, phase)), cells=tuple(map(ratio, cells)),
                   evidence=ratio(total), retained=ratio(retained), lost=ratio(lost),
                   cumulative=ratio(cumulative), conditional_tail=ratio(lost / total),
                   positive=ratio(positive), prior_tail=ratio(tail(sum(x[1] for x in history)
                                                                + (duration or 0))))
        rows[name] = row
        meter.trace.setdefault("exact_state_prefix", []).append(row)
        if duration is None:
            index = histories.index(history)
            phase_positive[index], evidence[index] = positive, total
        meter.work.check()
    return histories, rows, phase_positive, evidence
