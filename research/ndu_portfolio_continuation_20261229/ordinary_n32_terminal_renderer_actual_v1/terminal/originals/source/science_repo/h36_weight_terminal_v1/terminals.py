"""Exact quadratic terminal and a single floor of its complete tick value."""
from dataclasses import replace

from finite_census_interval_v2 import interval_fixed as f
from .common import T, S, bounded_int, ceildiv, need


def terminal_masks(family, integers, denominator, m):
    totals = []
    m.p["quadratic_totals"] = totals
    for mode, gram in enumerate(family.grams):
        total = 0
        for i, wi in enumerate(integers):
            for j, wj in enumerate(integers):
                def term():
                    nonlocal total
                    value = wi * wj * gram[i][j]
                    bounded_int(value, 568, "QUADRATIC_PRODUCT")
                    total += value
                    bounded_int(total, 568, "SIGNED_QUADRATIC_PARTIAL")
                    m.p["quadratic_current"] = (mode, i, j, total)
                    return value
                m.step("quadratic", 16, term)
        need(0 <= total <= denominator**2 * family.denominators[mode],
             "GRAM_SIMPLEX_DOMAIN")
        totals.append(total)
    di, ds = family.denominators
    common = denominator**2 * di * ds
    bounded_int(common, 1024, "RAW_COMMON_DENOMINATOR")
    masks = []
    m.p["terminal_masks"] = masks
    for mask in range(4):
        def one():
            numerator = ((3_000_000_000 * totals[0] * ds) if mask & 1 else 0)
            numerator += ((4_000_000_000 * totals[1] * di) if mask & 2 else 0)
            bounded_int(numerator, 1024, "RAW_QUALITY_NUMERATOR")
            ticks = ceildiv(numerator, common)
            remainder = ticks * common - numerator
            need(0 <= remainder < common, "ONE_FLOOR_REMAINDER")
            row = (numerator, common, ticks, remainder, common*T)
            masks.append(row)
            return row
        m.step("mask", 256, one)
    return tuple(masks)


def compile_terminals(family, masks, m):
    out, ticks = [], []
    m.p["compiled_nodes"], m.p["compiled_tick_prefix"] = out, ticks
    for source in family.nodes:
        m.group("terminal_conversion")
        mask = int(source.progress[1] == 2) + 2*int(source.progress[2] == 2)
        def raw_terminal():
            extra, den, extra_ticks, remainder, error_den = masks[mask]
            raw_numerator = source.terminal_ticks * den - extra
            bounded_int(raw_numerator, 1024, "RAW_TERMINAL_NUMERATOR")
            tick = source.terminal_ticks - extra_ticks
            need(-4*den*T <= raw_numerator <= 0 and -4*T <= tick <= 0,
                 "RAW_AND_TICK_CLOSED_BOX")
            m.p["raw_terminal_current"] = (source.index, raw_numerator, den*T,
                                           tick, remainder, error_den)
            return tick
        tick = m.step("compiled_node", 32, raw_terminal)
        value = m.call("rational", tick, T)
        def commit():
            need(type(value) is f.Interval and -4*S <= value.lo <= value.hi <= 0,
                 "WHOLE_COMPILED_TERMINAL")
            node = replace(source, terminal_ticks=tick, terminal=value)
            out.append(node)
            ticks.append(tick)
            return node
        m.step("compiled_node", 8, commit)
    return tuple(out), tuple(ticks)
