"""Independent high-precision masses and whole-history reference panels."""

import hashlib
import math

import mpmath as mp
import numpy as np

from .bounds import common_input_drift
from ..theta_memory_20261229.memory import from_tolerance


def probability_mass_reference(a, b, duration):
    """100-digit quadrature of positive signed density mass in fast-rate time."""
    a, b = sorted((mp.mpf(a), mp.mpf(b)))
    if a == b or duration == 0:
        return mp.mpf(0), mp.mpf(0)
    ratio = a / b
    cross = mp.log(1 / ratio) / (1 - ratio)
    end = cross if duration is None else min(b * mp.mpf(duration), cross)
    points = [mp.mpf(0)] + [mp.mpf(x) for x in (1, 4, 16, 64, 256, 1024) if x < end] + [end]
    mass = mp.quad(lambda x: mp.exp(-x) - ratio * mp.exp(-ratio*x), points)
    atom = mp.mpf(0) if duration is None else mp.exp(-b*duration) - mp.exp(-a*duration)
    return mass, atom


def high_precision_panel():
    mp.mp.dps = 100
    pairs = [(1., 1.), (1., 1.3), (1.3, 1.), (1., np.nextafter(1., 2.)),
             (1e-4, 1.3e-4), (1e6, 1.3e6), (.02, 3.), (3., .02),
             (1e-300, 2e-300), (1e-200, 1e200), (5e-324, 1e308)]
    records = []
    for pair_id, (a, b) in enumerate(pairs):
        scales = [0., 1., 1e6]
        for factor in (.2, 1., 5.):
            value = factor / min(a, b)
            if math.isfinite(value):
                scales.append(value)
        for duration in [None, *sorted(set(scales))]:
            positive, atom = probability_mass_reference(a, b, duration)
            negative = positive + atom
            for initial in (None, 0., .2, .5, .8, 1.):
                reference = positive if initial is None else max(
                    abs(positive + mp.mpf(initial)*atom),
                    abs(-negative + mp.mpf(initial)*atom))
                observed = common_input_drift(a, b, duration, initial=initial)
                error = float(abs(mp.mpf(observed)-reference))
                records.append(dict(pair=pair_id, rates=[float(a), float(b)], duration=duration,
                                    initial=initial, reference=str(reference), observed=observed,
                                    absolute_error=error, passed=error <= 2e-14))
    return records


def extremal_panel():
    records = []
    for scale in (1e-6, 1., 1e6):
        for ratio in (1.000001, 1.3, 2., 20.):
            a, b = scale, scale*ratio
            crossing = math.log(b/a)/(b-a)
            for multiple in (.25, 1., 4.):
                duration = multiple*crossing
                recent = min(duration, crossing)
                for initial in (0., .2, .5, .8, 1.):
                    early, late = (0., 1.) if initial <= .5 else (1., 0.)
                    outputs = []
                    for rate in (a, b):
                        q = initial
                        for elapsed, drive in ((duration-recent, early), (recent, late)):
                            q = math.exp(-rate*elapsed)*q - math.expm1(-rate*elapsed)*drive
                        outputs.append(q)
                    observed = abs(outputs[1]-outputs[0])
                    limit = common_input_drift(a, b, duration, initial=initial)
                    error = abs(observed-limit)
                    records.append(dict(rates=[a, b], duration=duration, initial=initial,
                                        segments=[[duration-recent, early], [recent, late]],
                                        observed=observed, bound=limit, error=error,
                                        passed=error <= 2e-13))
    return records


def random_panel():
    rates = from_tolerance(.05).rates
    records = []
    for seed in range(8):
        rng = np.random.default_rng(2026123000+seed)
        for family in range(4):
            ratio = (np.full(len(rates), [1.3, .7, 1.000001][family]) if family < 3
                     else np.exp(rng.uniform(-1., 1., len(rates))))
            new_rates = rates*ratio
            initial = float(rng.uniform())
            drives = rng.uniform(size=128)
            durations = rng.choice([0., .001, .2, 1., 1000.], size=128)
            old, new = np.full(len(rates), initial), np.full(len(rates), initial)
            excess, history_error = 0., 0.
            for n, (drive, elapsed) in enumerate(zip(drives, durations)):
                old = np.exp(-rates*elapsed)*old - np.expm1(-rates*elapsed)*drive
                new = np.exp(-new_rates*elapsed)*new - np.expm1(-new_rates*elapsed)*drive
                total = math.fsum(durations[:n+1])
                bound = np.array([common_input_drift(a, b, total, initial=initial)
                                  for a, b in zip(rates, new_rates)])
                excess = max(excess, float(np.max(abs(new-old)-bound)))
                for active_rates, observed in ((rates, old), (new_rates, new)):
                    ref = np.exp(-active_rates*total)*initial
                    for j in range(n+1):
                        age = math.fsum(durations[j+1:n+1])
                        ref += np.exp(-active_rates*age)*(-np.expm1(-active_rates*durations[j]))*drives[j]
                    history_error = max(history_error, float(np.max(abs(ref-observed))))
            data_hash = hashlib.sha256(drives.astype('<f8').tobytes()+durations.astype('<f8').tobytes()).hexdigest()
            records.append(dict(seed=seed, family=family, events=128, modes=len(rates),
                                initial=initial, rates=new_rates.tolist(), input_sha256=data_hash,
                                maximum_bound_excess=excess, maximum_history_error=history_error,
                                passed=excess <= 2e-12 and history_error <= 2e-12))
    return records
