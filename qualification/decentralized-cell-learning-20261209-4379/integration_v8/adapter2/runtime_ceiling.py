"""Independent exact finite maximum by panel key, profile, teacher, trial and step."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import csv
import sys
import json

D=Path(__file__).resolve().parent
T=D.parent/'teacher'
sys.path.insert(0,str(T))
import traces


def collect():
    extension=json.loads((D/'ALIAS_EXTENSION.json').read_text())
    b=(D.parent/'runtime_tau'/'PANEL.json').read_bytes()
    assert sha256(b).hexdigest()==extension['panel_sha256']
    panel={tuple(x['projection']):x['id'] for x in json.loads(b)}
    assert len(panel)==168
    profiles=json.loads((T/'manifest.json').read_text())['ids']
    membership={p:k for v in profiles.values() for k,ps in v.items() for p in ps}
    grouped=defaultdict(list)
    counters=Counter()
    for dm,t,p,row in traces.raw():
        steps=[]
        for (back,v,l,seq,_,n),label in traces.parse(row,dm,counters):
            key=dm,back,v,l,min(n,2),min(len(seq),5)
            steps.append((panel[key],label))
        if not steps:continue
        group=membership[p]
        if group=='train':group='train_first4' if row['trial']<4 else 'train_later'
        for dataset in ('archive',group):
            for domain in ('joint',dm):
                grouped[dataset,domain,p,t].append(steps)
    return grouped


def solve(groups,scope,domain,source):
    grid=defaultdict(Counter)
    mass=defaultdict(Counter)
    prof=Counter(p for s,d,p,t in groups if (s,d)==(scope,domain))
    for (s,d,p,t),episodes in groups.items():
        if (s,d)!=(scope,domain):continue
        for ep in episodes:
            w=Fraction(1,len(prof)*prof[p]*len(episodes)*len(ep))
            for state,action in ep:
                k=state,t if source else None
                grid[k][action]+=1
                mass[k][action]+=w
    total=sum(sum(c.values()) for c in grid.values())
    correct=sum(max(c.values()) for c in grid.values())
    best=sum(max(c.values()) for c in mass.values())
    assert sum(sum(c.values()) for c in mass.values())==1
    return dict(rows=total,profiles=len(prof),keys=len(grid),correct=correct,
                micro=correct/total,balanced_ratio=[best.numerator,best.denominator],
                balanced=float(best))


def main():
    groups=collect()
    out={}
    for scope in ('archive','test','dev','train_first4','train_later'):
        out[scope]={}
        for dm in ('joint','airline','retail'):
            out[scope][dm]={name:solve(groups,scope,dm,name=='source') for name in ('hidden','source')}
    if '--compare' in sys.argv:
        seen=0
        for r in csv.DictReader((D/'CEILINGS.csv').open()):
            if r['projection']!='runtime_168':continue
            for k in ('hidden','source'):
                b=out[r['scope']][r['domain']][k]
                assert b['correct']==int(r[k+'_max_correct']) and b['rows']==int(r['rows'])
                assert b['keys']==int(r[k+'_keys'])
                assert Fraction(*b['balanced_ratio'])==Fraction(int(r[k+'_max_mass']),int(r['mass_denominator']))
                seen+=1
        assert seen==18
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=='__main__':main()
