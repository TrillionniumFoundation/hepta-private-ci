"""Proof constants, an independent full-range challenge, and explicit reused controls."""
from hashlib import sha256
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import offset_two as two
import two_cases as cases
import offset_eval as ev
import numpy as np
k=two.k
m=k.stem
PIN='5c084ebb53961d9ca0d7d0c6d9b89fe2ccf8ff3492c52ecd42b50db90b95cb4a'


def verify(bank):
    n=m.N
    # RMS normalization. All amplitude bounds below are relative to target amplitude.
    D=lambda x:1/(n*np.sin(np.pi*x/n))
    dc=D(13)
    noise=np.sqrt(2)*(.012+1/65536)/.26
    corr=np.sin(np.pi/4)/(np.pi/4)
    projected=(corr-dc)/np.sqrt(1+dc)
    residual=np.sqrt(1+dc-projected**2)+noise
    top=projected-noise
    rival=(dc+D(1))/np.sqrt(1-dc)+noise
    ratio=top**2/(top**2+residual**2)
    m.need(.26*top>.12 and ratio>.55 and .26*(top-rival)>.04,'gain bounds')
    # Opposite extremal frequencies have four orthonormal quadratures after normalization.
    t=np.arange(n)
    grams=[]
    single=[]
    for p in range(8):
        f=7+2*p
        matrix=lambda q:np.sqrt(2/n)*np.stack([np.cos(2*np.pi*q*t/n),np.sin(2*np.pi*q*t/n)])
        endpoints=np.vstack([matrix(f-.5),matrix(f+.5)])
        grams.append(float(np.max(np.abs(endpoints@endpoints.T-np.eye(4)))))
        single.append(float(((endpoints@matrix(f).T)**2).sum(axis=1).min()))
    m.need(max(grams)<1e-12 and max(single)<=.5,'orthonormal endpoints')
    return dict(min_pair_count_by_trace=2,largest_endpoint_gram_error=max(grams),
       lower_at_amplitude_min=float(.26*top),lower_ratio=float(ratio),
       min_margin_at_amplitude_min=float(.26*(top-rival)),basis_doubles=bank.rows.size,
       aperture_count=int(bank.rows.shape[0]),minimum_signal_projection=float(projected),
       maximum_residual=float(residual),upper_rival=float(rival))


def main():
    specs=[]
    for file,pin in [('two_frozen.json',PIN),('frozen.json',ev.PIN)]:
        raw=(ROOT/file).read_bytes()
        m.need(sha256(raw).hexdigest()==pin,'freeze')
        spec=json.loads(raw)
        for path,d in spec['artifacts'].items():m.need(sha256((ROOT/path).read_bytes()).hexdigest()==d,'pin')
        specs.append(spec)
    m.need(cases.manifest()==specs[0]['samples'] and ev.g.manifest()==specs[1]['suites'],'input drift')
    w=m.Weights()
    small=two.Bank()
    wide=k.Bank()
    h=m.h.CarryAssembly()
    proof=verify(small)
    arms=dict(base=lambda raw:m.analyze(raw,w,h),
        two=lambda raw:two.analyze(raw,w,h,small,0),
        two_hold2=lambda raw:two.analyze(raw,w,h,small,2),
        nine_hold2=lambda raw:two.analyze(raw,w,h,wide,2))
    m.need(list(arms)==specs[0]['arms'],'arms')
    data=list(cases.cases())
    all_out={name:[f(item[0]) for item in data] for name,f in arms.items()}
    calls=h.calls
    out={}
    for gap in [0,2]:
        ids=[n for n,x in enumerate(data) if x[2]==gap]
        subset={name:[v[i] for i in ids] for name,v in all_out.items()}
        out[str(gap)]=ev.metrics([(data[i][0],data[i][1]) for i in ids],subset)
    m.need(out['2']['two']['exact']==64 and out['0']['two_hold2']['exact']==56,'expected grid')
    # Revisit the earlier development challenge. These are paired ablations, not new trials.
    recheck={}
    for name in ev.g.SEEDS:
        obs=list(ev.g.suite(name))
        pred={key:[arms[key](item[0]) for item in obs] for key in ['two','two_hold2']}
        table=ev.metrics(obs,pred)
        for row in table.values():
            row.pop('gains_over_base')
            row.pop('losses_from_base')
        recheck[name]=table
    # Reuse the frame grid; keep its scores apart from the fresh pairs.
    frame=ev.project(w,small)
    return dict(protocol=PIN,backend=h.backend,program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
       service_actions=0,proof=proof,pairs_by_gap=out,new_calls=calls,reused_calls=h.calls-calls,
       reused_pairs=recheck,reused_grid=dict(n=frame['frames'],base_missed=frame['base_missed'],
                                            two_missed=frame['offset_missed']))


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
