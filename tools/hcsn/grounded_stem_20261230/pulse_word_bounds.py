"""Exact distance enumerator of the symbolic language. No PCM, perturbations or RNG."""
from collections import Counter
from itertools import product
from pathlib import Path
from math import comb
from hashlib import sha256
import json,sys

PIN="d04a513fe2f4d3d096410995808e4510387dd2a42f7f98762795e4c7468276fe"
WORDS=(24,20,18,17,12,10,9,6,5,3)  # Five-bit strings with 4 mapped to 1, 1 to 0.
D=tuple(tuple((x^y).bit_count() for y in WORDS) for x in WORDS)


def need(ok,why):
    if not ok:
        raise ValueError(why)


def enumerator(seq):
    # Count every possible received payload, grouped by distance and checksum residue.
    paths=Counter({(0,0):1})
    for old in seq:
        updated=Counter()
        for (r,d),n in paths.items():
            for new,cost in enumerate(D[old]):
                updated[(r+new)%10,d+cost]+=n
        paths=updated
    result=Counter()
    expected=sum(seq)%10
    for (r,d),n in paths.items():
        result[d+D[expected][r]]+=n
    need(sum(result.values())==10**len(seq) and result[0]==1 and min(k for k in result if k)==4,
         "distance or count")
    return result


def brute(seq):
    counts=Counter()
    for target in product(range(10),repeat=len(seq)):
        counts[sum(D[a][b] for a,b in zip(seq,target,strict=True))+D[sum(seq)%10][sum(target)%10]]+=1
    return counts


def run(path):
    raw=Path(path).read_bytes()
    need(sha256(raw).hexdigest()==PIN,"frozen numeric projection")
    rows=[list(map(int,"".join(row))) for row in json.loads(raw)["packets"]]
    need(len(rows)==10 and all(len(seq)==21 for seq in rows),"layout")
    count=0
    for n in (1,2,3):
        for seq in product(range(10),repeat=n):
            need(brute(seq)==enumerator(seq),"independent short-code enumeration")
            count+=1
    spectra=[enumerator(x) for x in rows]
    total=sum(spectra,Counter())
    return dict(schema="pulse.word.distance.v1",first=PIN,checked_words=10**21,
        short_source_strings=count,checked_distance=4,nearest_min=min(x[4] for x in spectra),
        nearest_max=max(x[4] for x in spectra),possible_binary_weight_4=comb(110,4),
        ten_spectra_sum={str(k):total[k] for k in sorted(total)},bare_distance=2,
        bare_nearest=21*6,possible_binary_weight_2=comb(105,2))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
