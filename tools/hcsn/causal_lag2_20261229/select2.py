"""Second-stage deterministic windows based solely on registered byte boundaries."""
from develop import *
NEW=HERE.parent/'causal_newbooks_20261229'


def offsets(entry,third):
    lo=entry['body_start']+1024
    hi=entry['body_end']-1024
    if third:
        choices=range(lo,hi-WIDTH+1,WIDTH)
        order=sorted(choices,key=lambda k:sha(f"hepta-lag2/{entry['id']}/{k}".encode()))
        check(len(order)>=128,'third book too short')
        return order[:128]
    used=intervals(entry)
    pool=[k for k in range(lo,hi-WIDTH+1,WIDTH) if
          all(k+WIDTH<=s or s+4610<=k for s in used['excluded']) and k not in used['positions']]
    check(len(pool)>=48,'too few slots')
    return sorted(pool,key=lambda k:sha(f"hepta-lag1/{entry['id']}/{k}".encode()))[:48]


if __name__=='__main__':
    print(json.dumps({b['id']:offsets(b,False) for b in BOOKS},indent=2))
