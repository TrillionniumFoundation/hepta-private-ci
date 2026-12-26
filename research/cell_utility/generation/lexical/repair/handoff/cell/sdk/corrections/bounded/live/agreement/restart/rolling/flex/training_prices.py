"""Post hoc menu diagnostic restricted to the original within-group training cells."""
from collections import Counter
import json
from statistics import median_low
import sys

from .market import service, arguments, cases


def observed(root,side):
    helper = service(root)
    def lowest(q):
        rows = helper.search_direct_flight(**arguments(q))
        fares = [row.prices["economy"] for row in rows if row.available_seats["economy"] >= 1]
        return min(fares,default=None)
    observed = [tuple(lowest(q) for q in task) for task in cases(side)]
    eligible = sorted(v[0] for v in observed if v[0] is not None)
    return dict(nonempty=len(eligible),minimum=min(eligible),maximum=max(eligible),median=median_low(eligible),
                bins=Counter((value//20)*20 for value in eligible),
                changed_dates=sum(u is not None and v is not None and u != v for u,v,_ in observed))


if __name__=="__main__":
    print(json.dumps([observed(sys.argv[1],k) for k in (0,1)],sort_keys=True))
