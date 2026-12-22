"""Deterministic sampling/statistics controls; no system entropy or policy call."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
import struct
import time

start=time.perf_counter()
def forbidden(*args,**kwargs):raise AssertionError('control must not read entropy')
os.urandom=forbidden
import qualified_sampler as sampler
import statistics as stats
import runner

root=Path(__file__).resolve().parent
protocol=json.loads((root/'inputs/protocol.json').read_bytes())
checks=0
for domain,n in [('iid',3*48**6),('ood',3*72**6)]:
    assert sampler.support_size(protocol,domain)==n;checks+=1
    cutoff=(1<<256)-((1<<256)%n)
    assert cutoff%n==0 and 0<(1<<256)-cutoff<n;checks+=1
    for rank in (0,1,n//3,n//2,n-2,n-1):
        public=sampler.decode_rank(rank,protocol,domain,0)
        digits=[]
        for name,options in sampler.menus(protocol,domain):
            if name=='prior_distance':value=public[name]
            else:
                i=sum(1 for oldname,oldvalue in digits if oldname==name);value=public[name][i]
            digits.append((name,options.index(value)))
        reconstructed=0
        for (_,digit),(_,options) in zip(digits,sampler.menus(protocol,domain)):reconstructed=reconstructed*len(options)+digit
        assert reconstructed==rank;checks+=1
        other=dict(public,id='distinct-id',packets=['x']*6,packet_sha256=['1'*64]*6)
        assert sampler.schedule_hash(public)==sampler.schedule_hash(other);checks+=1
        other=dict(public,latency_price=public['latency_price']+.001)
        assert sampler.schedule_hash(public)!=sampler.schedule_hash(other);checks+=1
    try:sampler.decode_rank(n,protocol,domain,0)
    except ValueError:checks+=1
    else:raise AssertionError('invalid rank accepted')
constants=stats.constants(17140);assert constants['simultaneous_intervals']==10;checks+=1
worlds=[]
for domain in stats.DOMAINS:
    for i in range(128):
        values={'safe_q79':F(2,100),'fista':F(1,100),'adam':-F(2,100)}
        worlds.append({'domain':domain,'ordinal':i,'models':{m:{'independent_gain':stats.band(v,v),
            'changed_actions':1,'negative_states':int(v<0),'unresolved_states':0,'all_state_retention':v>=0} for m,v in values.items()}})
summary=stats.summarize(worlds,17140)
for domain in stats.DOMAINS:
    contrasts=summary['domains'][domain]['contrasts']
    assert [F(c['finite_mean_gain']['lo']) for c in contrasts]==[F(2,100),F(1,100),-F(2,100),F(1,100),F(4,100)];checks+=1
    assert all(not c['positive_population_gain_certified'] for c in contrasts);checks+=1
    assert summary['domains'][domain]['models']['adam']['negative_states']==128;checks+=1
try:stats.summarize(worlds[:-1],17140)
except AssertionError:checks+=1
else:raise AssertionError('incomplete batch accepted')
assert struct.pack('<d',0.)!=struct.pack('<d',-0.);checks+=1
assert tuple(runner.MODELS)==stats.LABELS and all(len(x[1])==64 for x in runner.MODELS.values());checks+=1
result={'status':'PASS_DETERMINISTIC_CONTROLS','checks':checks,'entropy_calls':0,'model_calls':0,'optimizer_calls':0,
        'wall_seconds':time.perf_counter()-start,'constants':constants}
with (root/'CONTROL_RESULT.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(result,sort_keys=True))
