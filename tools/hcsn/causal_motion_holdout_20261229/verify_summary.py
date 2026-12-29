"""Independent standard-library replay of the finite comparisons, no pictures."""
import itertools,json,math
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
root=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError("unexpected comparison")
raw=(root/'HOLDOUT.json').read_bytes()
check(sha256(raw).hexdigest()=='c26f4973b597d3247f27eb9be1f0e8092bb148587285bf9e144199bd65aefaa4')
row=json.loads(raw)
d=row['results']
f=d['model']['0.1B']['scores']
control={**d['baselines'],**{k:v for k,v in f.items() if k!='normal'}}
check(row['data']['frames']==312 and d['windows']==221 and len(control)==13)
check(all(t['utility'] and t['function'] and not t['advantage'] for t in d['model'].values()))
check(all(t['original_unchanged'] and t['forward_events']==1768 for t in row['physical'].values()))
m=f['normal']['capture_mse']
check(len(m)==13)
p={}
for name,t in control.items():
    c=row['comparisons'][name]
    a=[t['capture_mse'][k]-v for k,v in m.items()]
    w=sum(v>0 for v in a)
    l=sum(v<0 for v in a)
    check(w==c['wins'] and l==c['losses'] and c['ties']==13-w-l)
    p[name]=F(sum(sum(v)>=w for v in itertools.product((0,1),repeat=w+l)),2**(w+l))
    check(str(p[name])==c['p'])
    loo=[math.fsum(a[:j]+a[j+1:])/12 for j in range(13)]
    check([min(loo),max(loo)]==c['omit'])
bound=F()
for j,k in enumerate(sorted(p,key=p.get)):
    bound=max(bound,min(F(1),(13-j)*p[k]))
    check(str(bound)==row['comparisons'][k]['holm'])
for a,b,c in zip(control['latest']['horizon_mse'],f['normal']['horizon_mse'],control['persist']['horizon_mse'],strict=True):
    check(a<b<c)
print('13 comparisons, 3 stems, 4 horizons verified')
