"""The new evaluator is calibrated on old training records only."""
from itertools import product
from math import comb

import numpy as np

from lombard_value import (LABELS, STRATA, CELLS, D, shift, sign, holm, paired_results, statistics)
from lombard_extract import script, SLOT
from lombard_source import check, GROUPS, LISTS, PEOPLE


def labels():
    assert len(GROUPS)==26 and len(PEOPLE)==27 and len(LISTS)==52
    assert set(PEOPLE).isdisjoint(set(i for group in LISTS if group not in GROUPS for i in group))
    numbers = [script("".join(v)) for v in product(*SLOT)]
    assert numbers == list(np.arange(16000).repeat(4))
    assert D.tolist() == [7,15,23]
    assert sign(26,13) == 1 and sign(26,0) == 2./2**26
    assert sign(0,0)==1.
    assert holm([.05,.001,.01]) == [.05,.003,.02]
    assert sign(5,4) == 2.*(1+comb(5,4))/32.
    rng = np.random.default_rng(84)
    a = rng.normal(size=(26,4,10,3))
    r = statistics(a)
    assert len(r["rows"]) == 10
    np.testing.assert_allclose([v["effect"] for v in r["rows"]],shift(a.mean((0,1,3))),atol=1.e-14)
    for j,v in enumerate(r["rows"]):
        assert len(v["by_seed"])==3 and len(v["by_view"])==4
        assert v["label"]==LABELS[j]
        assert abs(np.mean(v["by_seed"])-v["effect"])<1.e-14
    print("all 64,000 messages and exact cluster tests")


def exposure():
    from late_eval import initialize, arrays, values
    units = initialize()
    raw = units[1][:257]
    a = arrays(units,raw)
    err = 0.
    for ix in [np.arange(0,len(raw),4), np.arange(13,73),np.arange(2)]:
        prices,gap = paired_results(a,ix)
        w = np.zeros(len(raw))
        w[ix] = 1./len(ix)
        direct = values(a,w)
        err = max(err,gap,float(abs(prices[3]-direct["optional"][D]).max()))
    check(err < 2.e-12,"paired valuation")
    print("three independent pricing checks",err)


if __name__=="__main__":
    labels()
    exposure()
