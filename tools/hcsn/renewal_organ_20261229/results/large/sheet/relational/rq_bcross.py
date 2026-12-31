"""Supplemental arithmetic verification for rq_bound.py. Run in its own process."""
import rq_bound
from rq_reduce import verified_value
from sheet_split import check
def cross(*args):
    original=rq_bound.eliminate
    checks=[]
    def both(factors):
        a=original(factors);b=verified_value(factors)
        check(a['ceiling']==b['ceiling'],'integer disagreement')
        checks.append(b)
        return a
    rq_bound.eliminate=both
    try:z=rq_bound.diagnostic(*args)
    finally:rq_bound.eliminate=original
    return z,checks
