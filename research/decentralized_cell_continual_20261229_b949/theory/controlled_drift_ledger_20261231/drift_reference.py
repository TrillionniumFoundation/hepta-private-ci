"""Exact-integer research reference; statistical/semantic assumptions are external."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Row:
    row_id: int
    outcomes: int
    samples: int
    radius_bits: int
    drift_units: int

@dataclass(frozen=True)
class Update:
    row_id: int
    next_samples: int
    radius_bits: int
    drift_numerator: int

@dataclass(frozen=True)
class Comparison:
    row_id: int
    outcomes: int
    samples: int
    radius_bits: int
    statistical_numerator: int
    candidate_numerator: int
    proxy_numerator: int

def words(value):
    if any(type(v) is not int or not 0 <= v < 2**64 for v in vars(value).values()):
        raise ValueError("unsigned integer words")

def validate(row):
    words(row)
    if not 1 <= row.outcomes <= 16: raise ValueError("outcomes")
    if row.radius_bits > 20: raise ValueError("radius bits")
    if row.samples > 10**9: raise ValueError("sample count")
    q = 1 << row.radius_bits
    if row.drift_units > row.samples*q: raise ValueError("ledger bound")
    return q

def advance(rows, updates):
    if not 1 <= len(rows) <= 4096 or len(rows) != len(updates):
        raise ValueError("complete row width")
    seen = set()
    increases = 0
    for row, step in zip(rows, updates):
        q = validate(row); words(step)
        if row.row_id in seen: raise ValueError("duplicate row")
        seen.add(row.row_id)
        if step.row_id != row.row_id: raise ValueError("row identity")
        if step.radius_bits != row.radius_bits: raise ValueError("fixed precision")
        if step.next_samples > 10**9: raise ValueError("sample count")
        delta = step.next_samples-row.samples
        if delta not in (0,1): raise ValueError("single count step")
        if step.drift_numerator > q: raise ValueError("drift bound")
        increases += delta
    if increases > 1: raise ValueError("single global sample clock")
    return tuple(Row(row.row_id,row.outcomes,step.next_samples,row.radius_bits,
                     min(step.next_samples*(1<<row.radius_bits),
                         row.drift_units+step.next_samples*step.drift_numerator))
                 for row,step in zip(rows,updates))

def radius(row, comparison):
    q = validate(row); words(comparison)
    if (comparison.row_id,comparison.outcomes,comparison.samples,comparison.radius_bits) != (
            row.row_id,row.outcomes,row.samples,row.radius_bits):
        raise ValueError("statistical scope")
    bounds = (comparison.statistical_numerator,comparison.candidate_numerator,
              comparison.proxy_numerator)
    if any(v > q for v in bounds): raise ValueError("comparison bound")
    if row.outcomes == 1: return (0,q,True)
    if row.samples == 0: return (q,q,False)
    drift = row.drift_units//row.samples + int(row.drift_units%row.samples != 0)
    value = min(q,sum(bounds)+drift)
    return (value,q,value<q)

