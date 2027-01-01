"""Private P256 table query; public entries never accept a caller-built table."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.selection import need
from .contract import Grid, MAX_QUERIES


def divide129(z, shift):
    need(type(z) is int and 0 <= z < 1 << 517
         and type(shift) is int and 246 <= shift <= 251,
         "BOUNDED_SHIFT129_INPUT")
    quotient, high_remainder = divmod(z >> shift, 129)
    remainder = high_remainder != 0 or (z & ((1 << shift)-1)) != 0
    return quotient, remainder


def _endpoint(x, grid, upper, pending):
    offset = x+129*f.SCALE//32
    index, unused = divide129(offset, grid.shift)
    if index == grid.n:
        index, r = grid.n-1, grid.step
    else:
        r = offset-index*grid.step
    need(0 <= index < grid.n and 0 <= r <= grid.step, "EXACT_QUERY_CELL")
    rows = grid.upper if upper else grid.lower
    left, right = rows[index:index+2]
    need(type(left) is int and type(right) is int
         and left.bit_length() <= 4096 and right.bit_length() <= 4096
         and -4*f.SCALE <= left <= right <= 0, "MONOTONE_CELL_ENDPOINTS")
    difference = right-left
    need(r < 8*f.SCALE and difference <= 4*f.SCALE, "BEFORE_QUERY_PRODUCT")
    product = r*difference
    need(product < 1 << 517, "QUERY_PRODUCT_BITS")
    quotient, remainder = divide129(product, grid.shift)
    out = left+quotient+(int(remainder)+grid.error if upper else 0)
    pending["endpoints"].append(dict(upper=upper, cell=index, offset=r,
        product=product, quotient=quotient, discarded_nonzero=remainder,
        raw_result=out))
    return out


def enclose(rhs, grid, m):
    """One conditional interval request; all local returns survive a late check."""
    p = m.p
    need(len(p["query_values"]) < MAX_QUERIES, "FINITE_QUERY_PREFIX")
    pending = dict(rhs=rhs, table=grid, endpoints=[], value=None,
        local_returned=False, outer_completed=False, ordinal=len(p["query_values"]))
    p["query_pending"] = pending
    p["query_attempts"] += 1
    m.group("shared_inverse_query")

    def compute():
        need(type(grid) is Grid and type(grid.n) is int
             and grid.n in (1, 2, 4, 8, 16, 32)
             and type(grid.shift) is int and grid.shift == 251-(grid.n.bit_length()-1)
             and type(grid.step) is int and grid.step == 129 << grid.shift
             and type(grid.lower) is tuple and type(grid.upper) is tuple
             and len(grid.lower) == len(grid.upper) == grid.n+1,
             "INTERNAL_FROZEN_GRID_SHAPE")
        need(type(grid.error) is int and 0 <= grid.error < f.SCALE,
             "FINITE_QUERY_CURVATURE")
        need(type(rhs) is f.Interval
             and type(rhs.lo) is int and type(rhs.hi) is int
             and rhs.lo.bit_length() <= 4096 and rhs.hi.bit_length() <= 4096
             and -(129*f.SCALE//32) <= rhs.lo <= rhs.hi <= 0,
             "UNCROPPED_COMPLETE_QUERY_RHS")
        lower = _endpoint(rhs.lo, grid, False, pending)
        upper = _endpoint(rhs.hi, grid, True, pending)
        value = f.Interval(max(-4*f.SCALE, lower), min(0, upper))
        pending["value"], pending["local_returned"] = value, True
        p["query_values"].append(value)
        p["query_returns"] += 1
        return value
    try:
        value = m.step("table_query", 128, compute, (rhs, grid.digest if type(grid) is Grid else None))
        pending["outer_completed"] = True
        return value
    except BaseException as error:
        m.failed(error)
        raise
