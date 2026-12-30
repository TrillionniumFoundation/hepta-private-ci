"""Score precomputed synthetic challenges and check safety at all certified thresholds."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import temporal_decode as h
import temporal_cases as ref
PIN='f0ab2427c5fb3a832a03c2b611a77f92054b27486ae84043a1c25e773b99506f'
MAX=(1571,1180,564)
need=h.need


def verify():
    blob=(ROOT/'temporal_protocol.json').read_bytes()
    need(sha256(blob).hexdigest()==PIN,'frozen protocol')
    spec=json.loads(blob)
    for name,digest in spec['files'].items():
        need(sha256((ROOT/name).read_bytes()).hexdigest()==digest,'code snapshot')
    need(spec['suites']==ref.manifest(),'waveform reference')
    return spec


def mark(tally,value,target):
    tally['total']+=1
    tally['abstain' if value is None else 'correct' if value==target else 'wrong']+=1


def suite(name,head):
    stats={x:Counter(total=0,abstain=0,wrong=0,correct=0) for x in
          ['raw','instant','certified','certified_and_raw','raw_risk_controlled','candidate_correct_by_assumption']}
    gaps=[]
    fixed=[]
    coverage=0
    for first,last,time,e,err,target,n in ref.generate(name):
        # Target and number of hidden frames remain outside the decoder.
        result=head.decide(first,last,time,e,err)
        for key in ('raw','instant','certified'):mark(stats[key],result[key],target)
        raw=result['raw']
        strict=raw if result['raw_gap']>2*e else None
        mark(stats['raw_risk_controlled'],strict,target)
        mark(stats['certified_and_raw'],result['certified'] if result['raw_agrees'] else None,target)
        need(result['decision']==result['certified'],'unknown-split policy')
        need(result['decision'] in (None,target),'unsafe certification')
        if name!='hidden':
            full=head.decide(first,last,time,e,err,complete=True)
            need(full['decision']==target,'complete or constant input')
            mark(stats['candidate_correct_by_assumption'],full['decision'],target)
            runner=max(v for i,v in enumerate(full['signed']) if i!=target)
            gaps.append(full['signed'][target]-runner)
            fixed.append(full['hia_scores'][target]-max(v for i,v in enumerate(full['hia_scores']) if i!=target))
            if n==1 and not err and time<=MAX[e]:
                need(result['certified']==target,'safety window')
                coverage+=1
    return dict(arms=stats,exact_time_single_within_guarantee=coverage,
                minimum_signed_gap=min(gaps) if gaps else None,
                minimum_hia_gap=min(fixed) if fixed else None)


def cutoff(head):
    results=[]
    for eps,limit in enumerate(MAX):
        # The minimum is uniform over all possible pre-states. No simulated truth enters this check.
        slack=[h.guarantee(d,eps) for d in range(1,limit+2)]
        need(min(slack[:-1])>=0>slack[-1],'uniform cutoff')
        # Even a fully constant input fragmented into many updates loses <D/2^37 extra units.
        need(all(val*ref.L>=d*h.DEN*(h.T+d) for d,val in enumerate(slack[:-1],1)),
             'constant-fragment floor slack')
        # Check every elapsed integer time in the window, using extremal readout errors.
        for d in range(1,limit+1):
            old=ref.start(0)
            new=ref.tick(old,d,1)
            x=(ref.Q,eps)+(0,)*6
            y=tuple(min(ref.Q,max(0,u+(-eps if i==1 else eps))) for i,u in enumerate(ref.read(new)))
            need(head.decide(x,y,d,eps)['decision']==1,'all certified times')
        results.append(dict(eps=eps,last=limit,first_uncovered=limit+1,verified_times=limit,
            minimum_scaled_slack=min(slack[:-1]),first_negative_scaled_slack=slack[-1],
            constant_fragmented_also=True))
    return results


def main():
    spec=verify()
    head=h.Head()
    report={name:suite(name,head) for name in spec['suites']}
    count=head.engine.calls
    bounds=cutoff(head)
    return dict(protocol=PIN,program=sha256(Path(__file__).read_bytes()).hexdigest(),
             suites=report,boundaries=bounds,challenge_hia_calls=count,total_hia_calls=head.engine.calls,
             backend=head.engine.backend,service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
