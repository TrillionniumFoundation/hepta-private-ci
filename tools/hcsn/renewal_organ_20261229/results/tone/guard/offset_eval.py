"""Run the additional paired benchmark. frozen.json binds the two model variants and data."""
from collections import Counter
from hashlib import sha256
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import offset_kernel as k
import offset_cases as g
import numpy as np
m=k.stem
PIN='69600c9a9a21fc67728edae3c562f442ea8d4e40b5848d30f21b1f9b832e1059'
need=m.need


def project(w,bank):
    n=512
    dc=1/(n*np.sin(13*np.pi/n))
    far=1/(n*np.sin(np.pi/n))
    small=np.sqrt((1-dc)/2)
    noise=(.012+1/65536)/.26
    eps=2*np.pi*np.sqrt((n*n-1)/(12*n*n))/16
    residual=noise+eps
    minimum=small-noise
    ratio=1-(residual/minimum)**2
    top=np.sqrt(2*(minimum**2-residual**2))
    other=np.sqrt(2)*(noise+.5*(dc+far)/small)
    need(ratio>.55 and .26*top>.12 and .26*(top-other)>.04,'real arithmetic guard')
    # A finite endpoint check in addition to the analytic result.
    rng=np.random.default_rng(8633273)
    count=0
    errs=[0,0]
    t=np.arange(n)
    for p in range(8):
        freq=7+2*p+np.repeat(np.linspace(-.5,.5,129),4)
        angle=np.tile(np.arange(4)*(np.pi/4),129)
        rows=.26*np.sin(2*np.pi*freq[:,None]*t/n+angle[:,None])
        for noise_vector in (np.zeros_like(rows),rng.uniform(-.012,.012,rows.shape),
                             .012*np.cos(2*np.pi*(7+2*((p+1)%8))*t/n)):
            samples=np.rint(32768*(rows+noise_vector))/32768
            count+=len(samples)
            errs[0]+=sum(x!=p for x in m.detect(samples,w))
            errs[1]+=sum(x!=p for x in bank.detect(samples,w))
    need(errs[1]==0,'grid detection')
    return dict(real_min_ratio=float(ratio),real_min_top_at_amplitude_floor=float(top*.26),
        real_max_rival_over_A=float(other),real_min_margin_at_amplitude_floor=float((top-other)*.26),
        frames=count,base_missed=errs[0],offset_missed=errs[1])


def outcome(e):
    if not e or len(e)!=2:return None
    p,q=e[0][0],e[1][0]
    return 'same' if p==q else 'up' if p<q else 'down'


def metrics(data,pred):
    result={}
    original=None
    for key,opts in pred.items():
        right=[]
        wrong=missing=exact=0
        statuses=Counter()
        for answer,(_,reference) in zip(opts,data,strict=True):
            events=answer.get('events')
            value=outcome(events)
            if value is not None:
                need(answer['relations']==[value],'comparison')
            gold=outcome(reference)
            right.append(value==gold)
            missing+=value is None
            wrong+=value!=gold and value is not None
            exact+=reference==events
            statuses[answer.get('reason','emitted_'+str(len(events or [])))]+=1
        if original is None:original=right
        result[key]=dict(n=len(opts),correct=sum(right),wrong=wrong,abstained=missing,exact=exact,
            gains_over_base=sum(y and not x for x,y in zip(original,right,strict=True)),
            losses_from_base=sum(x and not y for x,y in zip(original,right,strict=True)),
            status=statuses,hia_calls=sum(ans['hia_calls'] for ans in opts))
    return result


def impossible(w,engine,bank):
    # Identical center frames can be a short note B, or a replacement error inside A.
    def note(p,n):return np.tile(.31*np.sin(2*np.pi*(7+2*p)*np.arange(512)/512),n)
    pieces=[note(2,3),note(5,2),note(2,3)]
    physical=g.wavefile(np.concatenate(pieces))
    damaged=note(2,8)
    damaged[512*3:512*5]=note(5,2)
    corrupt=g.wavefile(damaged)
    a=k.analyze(physical,w,engine,bank,0)
    b=k.analyze(corrupt,w,engine,bank,2)
    need(physical==corrupt and a['events']==[(2,8)] and
         b['events']==[(2,3),(5,2),(2,3)],'identical ambiguous input')
    return dict(wave_identical=True,sha256=sha256(physical).hexdigest(),
                offset=a['events'],switch2=b['events'])


def main():
    raw=(ROOT/'frozen.json').read_bytes()
    need(sha256(raw).hexdigest()==PIN,'protocol')
    spec=json.loads(raw)
    for file,identity in spec['artifacts'].items():
        need(sha256((ROOT/file).read_bytes()).hexdigest()==identity,'source freeze')
    need(g.manifest()==spec['suites'],'sample identity')
    w=m.Weights()
    bank=k.Bank()
    h=m.h.CarryAssembly()
    arms={'base':lambda x:m.analyze(x,w,h),
          'offset':lambda x:k.analyze(x,w,h,bank,0),
          'switch1':lambda x:k.analyze(x,w,h,bank,1),
          'switch2':lambda x:k.analyze(x,w,h,bank,2)}
    need(list(arms)==spec['arms'],'arms')
    data={name:list(g.suite(name)) for name in g.SEEDS}
    pred={name:{key:[f(row[0]) for row in cases] for key,f in arms.items()}
            for name,cases in data.items()}
    calls=h.calls
    results={name:metrics(cases,pred[name]) for name,cases in data.items()}
    need(sum(r['hia_calls'] for table in results.values() for r in table.values())==calls,'call total')
    for name in ['offset','aligned']:
        need(results[name]['switch2']['exact']==24,'aligned theorem')
    failure=impossible(w,h,bank)
    return dict(frozen=PIN,program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        backend=h.backend,challenge_calls=calls,extra_calls=h.calls-calls,service_actions=0,
        frames=project(w,bank),suites=results,ambiguity=failure)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
