"""Exact outward intervals for declared F64 formation and original RN32/clip."""
import math
import struct
from fractions import Fraction as F
import exact_domain
import f32_box_projection as lattice


def directed(value, upper, counts):
    """Finite adjacent F64 bound, with an independent exact neighbor check."""
    value = F(value)
    counts['directed_F64_started'] += 1
    result = exact_domain.up64(value) if upper else exact_domain.down64(value)
    if not math.isfinite(result):
        raise ValueError('finite directed endpoint required')
    exact = F.from_float(result)
    if (exact < value) if upper else (exact > value):
        raise ValueError('outward F64 inequality failed')
    neighbor = math.nextafter(result, -math.inf if upper else math.inf)
    if math.isfinite(neighbor):
        adjacent = F.from_float(neighbor)
        if (adjacent >= value) if upper else (adjacent <= value):
            raise ValueError('directed endpoint is not the adjacent F64 bound')
    counts['directed_F64_completed'] += 1
    return exact


def query_interval(q0, q1, parameter_interval, counts):
    """Include exact-real formation and RN64(t), RN64(d), RN64(*), RN64(+)."""
    q0, q1 = F(q0), F(q1)
    tlo, thi = parameter_interval
    if tlo > thi:
        raise ValueError('ordered parameter interval required')
    delta = q1 - q0
    dlo, dhi = directed(delta, False, counts), directed(delta, True, counts)
    products = []
    for t in (tlo, thi):
        for d in (dlo, dhi):
            products.append(t*d)
            counts['interval_endpoint_products'] += 1
    plo = directed(min(products), False, counts)
    phi = directed(max(products), True, counts)
    xlo = directed(q0 + plo, False, counts)
    xhi = directed(q0 + phi, True, counts)
    if xlo > xhi:
        raise ValueError('ordered outward query interval required')
    return (xlo, xhi), dict(delta_exact=str(delta), delta_F64=[str(dlo), str(dhi)],
                           product_F64=[str(plo), str(phi)], query_F64=[str(xlo), str(xhi)])


def validate_original_edge(word, original_endpoint, lower, counts):
    """Verify an original inward F32 endpoint without quantizing its F64 center."""
    if type(word) is not int:
        raise ValueError('non-boolean F32 word required')
    key = lattice.key_from_word(word)
    value, endpoint = lattice.exact_value(word), F(original_endpoint)
    if (value < endpoint) if lower else (value > endpoint):
        raise ValueError('original inward endpoint inequality failed')
    direction = -1 if lower else 1
    checked = []
    for step in (1, 2):
        other_key = key + direction*step
        if not lattice.MIN_KEY <= other_key <= lattice.MAX_KEY:
            break
        other_word = lattice.word_from_key(other_key)
        other = lattice.exact_value(other_word)
        counts['original_box_neighbor_probes'] += 1
        checked.append(dict(word=other_word, exact=str(other)))
        if other == value:
            if step != 1:
                raise ValueError('more than one duplicate signed zero')
            continue
        if (other >= endpoint) if lower else (other <= endpoint):
            raise ValueError('original endpoint is not the inward lattice edge')
        break
    else:
        raise ValueError('distinct finite neighbor not resolved')
    counts['original_box_endpoints_validated'] += 1
    return value, checked


def stored_endpoint(query, lower_word, upper_word, lower, upper, counts):
    """Exactly the original lower_once coordinate rule, without making a model."""
    query, lower, upper = F(query), F(lower), F(upper)
    q64 = float(query)
    if not math.isfinite(q64) or F.from_float(q64) != query:
        raise ValueError('query endpoint must itself be finite F64')
    if lower > upper:
        raise ValueError('nonempty original inward interval required')
    counts['RN32_endpoint_started'] += 1
    rounded = lattice.rn32_word(query)
    exact = lattice.exact_value(rounded)
    word = lower_word if exact < lower else upper_word if exact > upper else rounded
    value = lattice.exact_value(word)
    if not lower <= value <= upper:
        raise ValueError('stored endpoint escaped original inward box')
    counts['RN32_endpoint_completed'] += 1
    counts['stored_endpoint_clips'] += int(word != rounded)
    return value, dict(query_F64_hex=struct.pack('<d', q64).hex(), rn32_word=rounded,
                       stored_word=word, stored_exact=str(value), clipped=word != rounded)


def linear_upper(coefficients, intervals, counts):
    """Exact support of a Cartesian interval enclosure; no joint candidate."""
    if len(coefficients) != len(intervals):
        raise ValueError('coefficient and interval dimensions differ')
    total, terms = F(0), []
    for index, (coefficient, interval) in enumerate(zip(coefficients, intervals)):
        coefficient = F(coefficient)
        lo, hi = interval
        if lo > hi:
            raise ValueError('ordered stored interval required')
        endpoint = hi if coefficient >= 0 else lo
        product = coefficient*endpoint
        counts['score_bound_products'] += 1
        total += product
        terms.append(dict(coordinate=index, coefficient_exact=str(coefficient),
                          maximizing_side='upper' if coefficient >= 0 else 'lower',
                          endpoint_exact=str(endpoint), product_exact=str(product)))
    counts['linear_score_bounds_completed'] += 1
    return total, terms


def empty_counts():
    return {name: 0 for name in (
        'enclosure_analysis_started', 'enclosure_analysis_completed',
        'coordinate_analyses_started', 'coordinate_analyses_completed',
        'directed_F64_started', 'directed_F64_completed', 'interval_endpoint_products',
        'original_box_endpoints_validated', 'original_box_neighbor_probes',
        'RN32_endpoint_started', 'RN32_endpoint_completed', 'stored_endpoint_clips',
        'score_bound_products', 'linear_score_bounds_started', 'linear_score_bounds_completed',
        'source_F64_Fraction_decodes')}
