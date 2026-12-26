"""Exact precision search, then progressively refine valid lower bounds on first-time states."""
import json
from math import comb

from . import intervals as i

p,check,N = i.p,i.check,i.N


def solve(mode,codes,archive):
    gate = p.minimum(codes,archive)
    layer = p.s.create(gate["minimum"])
    weights = tuple(layer.down[k] for k in codes)
    first = layer.threshold//max(weights)+1
    check(first<=N and p.s.a.FACTORS[codes[0]]**(first-1)<p.s.a.BUDGET<=p.s.a.FACTORS[codes[0]]**first)
    slots = N-first+2
    upper = slots*comb(N+5,5)
    target = (upper-1).bit_length()
    rows = []
    for width in (32,16,8,4):
        result = i.count_lower(weights,layer.threshold,N,width)
        check(result["at_least"]<=upper)
        if rows:
            check(rows[-1]["at_least"]<=result["at_least"])
        rows.append(result)
        if result["lower_bits"]==target:
            break
    score_states = (max(layer.bias)*N+1)*(N+1)*slots
    return dict(gate=gate,mode=mode,possible_first=first,slots=slots,
                score_fixed_fields_bits=gate["score_bits"]+N.bit_length()+(slots-1).bit_length(),
                score_product_bits=(score_states-1).bit_length(),
                archive_upper=upper,archive_upper_bits=target,archive_lower=rows,
                matched=rows[-1]["lower_bits"]==target)


def run():
    files = p.identity()
    locked = json.loads((p.events.HERE/"coverage.json").read_bytes())
    check(locked["files"]==p.events.identity())
    archive = locked["coverage"]
    result = {mode:solve(mode,codes,archive["counts"][mode]) for mode,codes in p.r.SYMBOLS.items()}
    lo = sum(x["archive_lower"][-1]["at_least"] for x in result.values())
    hi = sum(x["archive_upper"] for x in result.values())
    check(files==p.identity())
    return dict(files=files,modes=result,mixed=dict(lower=lo,upper=hi,
                lower_bits=(lo-1).bit_length(),upper_bits=(hi-1).bit_length()))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
