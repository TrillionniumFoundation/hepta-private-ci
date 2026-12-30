"""Finite gate proof and retrospective development checks. No blind input here."""
from itertools import product
import json
from pathlib import Path
from mobile_next_nl_eval import parse_reference
from mobile_next_nl_test import DEV,REFUSE,mock
from mobile_next_nl_trial import SEED,stock,STATIONS
from mobile_next_nl_field import W as OLD
from mobile_next_nlx_field import W,MINIMUM,MARGIN,analytic
from mobile_next_nlx_text import analyze
from mobile_next_model import digest
from mobile_next_runtime import check

OLDSET='93d78e4213b0ae10648887fdcf1dd2ed341decdaaf83557942c09565350a4db3'


def score(row,f):
    return sum(a*b for a,b in zip(row,f,strict=True))


def proof():
    low=high=0
    hard=unsupported=-12289
    preserved=0
    for f in product((0,1),repeat=14):
        s=[score(r,f) for r in W]
        low=min(low,min(s))
        high=max(high,max(s))
        if not any(f[5:]):
            check(s==[score(r,f[:12]) for r in OLD],'unchanged familiar signature')
            preserved+=1
        if f[0] and f[4]:
            continue  # The endpoint bit explicitly excludes a set verb.
        if any(f[5:8]+f[9:12]):
            hard=max(hard,max(s))
        if f[8] and not all(f[12:]):
            unsupported=max(unsupported,max(s))
    check(-12288<=low<=high<=4096 and hard<MINIMUM and unsupported<MINIMUM,'scope of rejection')
    sample=(1,0,0,0,0,0,0,0,1,0,0,0,1,1)
    z=sorted((score(r,sample) for r in W),reverse=True)
    check(z[0]==864 and z[0]-z[1]>=MARGIN,'supported unknown signature')
    return dict(signatures=16384,bounds=[low,high],hard_upper=hard,single_support_upper=unsupported,
                familiar_patterns=preserved,supported=z[0])


def examples():
    screen=mock()
    for q,k,i,n in DEV:
        check(analytic(q,screen)==(k,STATIONS[i],n),'known positive changed')
    for q in REFUSE:
        check(analytic(q,screen)==('refuse',None,None),'known refusal changed')
    return proof()


def retrospective(raw):
    check(digest(raw)==OLDSET,'only the disclosed development set')
    specs=parse_reference(raw)
    n=changes=0
    for i,s in enumerate(specs):
        view=mock()
        for row,v in zip(stock(i,SEED),view):
            v.update(label=row[0],stock=row[1],reserve=row[2])
        query=s['q']
        p=analytic(query,view)
        n+=int(p==(s['intent'],s['station'],s['n']))
        if s['intent']=='refuse':
            continue
        for modified in ({'zh':'不要','en':'Do not ','es':'No '}[s['lang']]+query,
                         query+' 55',query+' '+next(t for t in STATIONS if t!=s['station'])):
            check(analytic(modified,view)[0]=='refuse','development mutation')
            changes+=1
    return dict(correct=n,total=len(specs),negative_mutations=changes)


if __name__=='__main__':
    import sys
    print(json.dumps(dict(bound=examples(),development=retrospective(Path(sys.argv[1]).read_bytes())),sort_keys=True))
