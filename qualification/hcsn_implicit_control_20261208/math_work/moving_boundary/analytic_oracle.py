"""Independent exact Brownian hitting/renewal formulae; no finite volumes."""
import math

import numpy as np
from scipy.special import ndtr,log_ndtr


def hit_cdf(time,distance,drift,volatility):
    if distance<=0:return 1. if time>=0 else 0.
    if time<=0:return 0.
    scale=volatility*math.sqrt(time)
    first=ndtr((-distance-drift*time)/scale)
    second=math.exp(-2*drift*distance/volatility**2+log_ndtr((-distance+drift*time)/scale))
    return float(first+second)


def killed_cell_mass(time,edges,initial_margin,drift,volatility):
    """Integrate the image-method Dirichlet kernel over each spatial cell."""
    scale=volatility*math.sqrt(time)
    first=ndtr((edges-initial_margin-drift*time)/scale)
    second=ndtr((edges+initial_margin-drift*time)/scale)
    return np.diff(first)-math.exp(-2*drift*initial_margin/volatility**2)*np.diff(second)


def cumulative_events(time,first_gap,reset_gap,drift,volatility,delay):
    """Exact series for a constant wall, positive gaps and positive delay.

    T_n-(n-1)delay is a Brownian first hit from first_gap+(n-1)reset_gap.
    This follows from multiplication of first-hit Laplace transforms.
    """
    if time<=0:return 0.
    if min(first_gap,reset_gap,volatility,delay)<=0:
        raise ValueError('This renewal oracle requires strictly positive gaps/delay')
    return sum(hit_cdf(time-(n-1)*delay,first_gap+(n-1)*reset_gap,drift,volatility)
               for n in range(1,math.floor(time/delay)+2))


def refractory_probability(time,first_gap,reset_gap,drift,volatility,delay):
    return (cumulative_events(time,first_gap,reset_gap,drift,volatility,delay)
            -cumulative_events(time-delay,first_gap,reset_gap,drift,volatility,delay))
