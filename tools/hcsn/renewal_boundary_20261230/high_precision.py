"""Independent mpmath value reference, with no Torch/SciPy calls."""

import mpmath as mp


def values(parameters, digits):
    """Direct normal-tail evaluation at a declared decimal precision.

    Two precision levels are numerical stability evidence, not interval bounds.
    Binary64 inputs are lifted exactly at the declared precision levels.
    """
    with mp.workdps(digits):
        x, mu, sigma, refractory, time = map(mp.mpf, parameters)
        count, flux, first = mp.mpf(0), mp.mpf(0), None
        active = 0
        for n in range(1, 66):
            elapsed = time - (n - 1) * refractory
            if elapsed <= 0:
                continue
            active += 1
            distance = n * x
            denominator = sigma * mp.sqrt(2 * elapsed)
            probability = (mp.erfc((distance + mu * elapsed) / denominator)
                           + mp.exp(-2 * mu * distance / sigma ** 2)
                           * mp.erfc((distance - mu * elapsed) / denominator)) / 2
            density = (distance / (sigma * mp.sqrt(2 * mp.pi * elapsed ** 3))
                       * mp.exp(-(distance + mu * elapsed) ** 2 / (2 * sigma ** 2 * elapsed)))
            if n == 1:
                first = probability
            count += probability
            flux += density
        return {"expected_count": float(count), "event_rate": float(flux),
                "first_spike_probability": float(first), "digits": digits,
                "active_arrivals": active,
                "decimal_values": {"expected_count": mp.nstr(count, digits),
                                   "event_rate": mp.nstr(flux, digits),
                                   "first_spike_probability": mp.nstr(first, digits)}}
