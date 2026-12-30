"""Offline experiment. Input is the directory containing the original three pinned Python files."""
import json
import math
import sys
from argparse import ArgumentParser
from dataclasses import asdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
from belief_mix import Budget, COMMIT, Meter, Rejected, combine, digest, pinned, require, wire

M = 2**63
FIXTURES = {
    'wide65': (2, (1, 1)),
    'rare': (2, (1, 3, M-4)),
    'joint': (12, (2, 0, 3)),
    'absent': (1, (1, 1)),
    'predict': (1, (1, 1)),
    'max': (1, (1,)*8),
}


def make(name, step, prior, history, visible):
    n = len(prior)
    A, Y, z, obs = 1, 2, 0, 0
    if name == 'joint':
        A, Y, z, obs = 2, 4, (step+1)%2, (1,2,0,3)[step%4]
    if name == 'max':
        A, Y, z, obs = 8, 16, 7, 15
    if name == 'absent':
        obs = 1
    if name == 'predict':
        obs = None

    def value(a, i, j, t):
        if name == 'joint':
            return 1+(17*(step+1)+13*(a+1)+7*(i+1)+5*(j+1)+3*(t+1)
                      + 11*(j+1)*(t+1)*(a+1)*(i+1))%23
        if name == 'max':
            return 1
        if i != j:
            return 0
        if name == 'wide65' and step == 0:
            return (1, M+i-1)[t]
        if name == 'rare' and step == 0 and i < 2:
            return (1, M-1)[t]
        if name == 'rare' and step == 1 and i == 2:
            return t
        return 1-t

    def row(a,i):
        raw = [[value(a,i,j,t) for t in range(Y)] for j in range(n)]
        d = sum(map(sum,raw))
        return tuple(tuple(F(v,d) for v in r) for r in raw)

    h = tuple('x'+str(i) for i in range(n))
    actions = tuple('a'+str(a) for a in range(A))
    outcomes = tuple(('s'+str(t//2), 'o'+str(t%2)) for t in range(Y))
    k = tuple(tuple(row(a,i) for i in range(n)) for a in range(A))
    observed = None if obs is None else outcomes[obs]
    return dict(schema='hepta.exact-finite-belief.request.v1', hidden_states=h,
        actions=actions, outcomes=outcomes, kernel=k, prior=prior,
        selected_action=actions[z], observed_outcome=observed,
        context=dict(task_sha256=digest(['cases',name]), model_generation_sha256=digest([name,k]),
                     history_sha256=history, visible_state=visible, step=step),
        origins=dict(prior_sha256=digest([h,prior]), kernel_sha256=digest(k),
                     action_sha256=digest([history,actions[z]]),
                     observation_sha256=None if obs is None else digest([history,observed])))


def oracle(x):
    # One integer denominator for all prior * selected-kernel coefficients, independent of the core.
    prior=x['prior']
    k=x['kernel'][x['actions'].index(x['selected_action'])]
    n, y=len(prior),len(x['outcomes'])
    denominator=math.lcm(*(p.denominator*v.denominator
        for p, row in zip(prior,k) for col in row for v in col))
    mass=[[0]*n for _ in range(y)]
    for p,row in zip(prior,k):
        for j,col in enumerate(row):
            for t,v in enumerate(col):
                u=denominator//(p.denominator*v.denominator)
                mass[t][j]+=u*p.numerator*v.numerator
    sums=tuple(map(sum,mass))
    require(sum(sums)==denominator,'DIRECT_SUM')
    q=tuple(F(s,denominator) for s in sums)
    branches=tuple(tuple(F(v,s) for v in r) if s else None for r,s in zip(mass,sums))
    obs=x['observed_outcome']
    if obs is None:
        status, observed, posterior='PREDICTED_ONLY', None, None
    else:
        idx=x['outcomes'].index(obs)
        observed, posterior=q[idx],branches[idx]
        status='UPDATED' if observed else 'SUPPORT_MISMATCH'
    return dict(status=status, q=q, branches=branches, observed_q=observed, posterior=posterior,
                visible=obs[0] if posterior else None,
                step=x['context']['step']+1 if posterior else None)


def base(name):
    counts=FIXTURES[name][1]
    return tuple(F(k,sum(counts)) for k in counts)


def exercise(core, vectors, counts):
    trace={}
    wide_inputs=[]
    for name,(length,_) in FIXTURES.items():
        prior,history,visible=base(name),digest(['start',name]),'start'
        trace[name]=[]
        require(len(vectors[name])==length,'VECTOR_SIZE')
        for t in range(length):
            x=make(name,t,prior,history,visible)
            if name in ('wide65','rare') and t==1:
                wide_inputs.append(x)
            meter=Meter()
            expected=oracle(x)
            actual=combine(core,x,meter)
            require(actual==expected,'PY_INTEGER_ORACLE')
            h=meter.host
            w=dict(calls=len(meter.calls),operations=h['reductions'],
                   peak=h['raw_bits'],widthReduced=h['fraction_bits'])
            projected=dict(status=actual['status'],q=actual['q'],branches=actual['branches'],work=w)
            require(wire(projected)==vectors[name][t], 'V8_DIFFERENCE')
            model=counts['counts'][name][t]
            original=meter.original
            compare=dict(J=len(meter.calls),hostAdd=h['add'],hostMul=h['mul'],hostDiv=h['div'],
                         O=sum(p>0 for p in actual['q']),
                         coreAdd=original['fraction_additions'],
                         coreMul=original['fraction_multiplications'],
                         coreDiv=original['fraction_divisions'],
                         coreChecks=original['coefficient_checks'],
                         coreNorm=original['normalization_checks'],coreZero=original['zero_constructions'])
            compare['P']=compare['coreDiv']//len(prior)
            require(compare==model,'CORE_WORK_COUNT')
            require(len(meter.calls)==sum(bool(v) for v in prior),'BRANCH_COUNT')
            before=max(p.denominator.bit_length() for p in prior)
            prior,visible=actual['posterior'],actual['visible']
            if t+1<length:
                require(prior is not None and actual['step']==t+1,'CARRY')
            if name=='rare' and t==1:
                require(prior==(F(1,4),F(3,4),F(0)),'RARE_POSTERIOR')
                require([r['status'] for r in meter.calls]==['UPDATED','UPDATED','SUPPORT_MISMATCH'],
                        'LOCAL_ZEROS')
            if name=='max':
                require(meter.original['fraction_additions']==9496*8,'MAX_WORK')
            history=digest([history,digest(x),digest(actual),meter.calls])
            trace[name].append(dict(index=t, prior_denominator_bits=before,
                status=actual['status'], result=digest(actual), history=history,
                posterior_denominator_bits=max((p.denominator.bit_length() for p in prior or ()),default=0),
                meter=asdict(meter)))
    return trace,wide_inputs


def controls(core,wide):
    events=[]
    def expect(x,reason,limit=Budget(),direct=False):
        m=Meter(limit)
        try:
            if direct:
                m.call(core,x,None)
            else:
                combine(core,x,m)
        except Rejected as exc:
            require(str(exc)==reason,'WRONG_REASON_'+str(exc))
            events.append(dict(direct=direct,error=reason,meter=asdict(m)))
            return
        raise RuntimeError('MISSING_REJECTION_'+reason)
    for x in wide:
        expect(x,'CORE_INPUT_BITS',direct=True)
    x=make('wide65',0,base('wide65'),digest('control'),'start')
    expect(x,'HOST_CALLS',Budget(calls=1))
    expect(x,'HOST_OPERATIONS',Budget(operations=3))
    expect(x,'RAW_BITS',Budget(bits=64))
    expect(wide[0],'HOST_BITS',Budget(bits=64))
    expect(dict(x,prior=(F(1,7),F(1,3))),'HOST_SUM')
    expect(dict(x,prior=(0.5,F(1,2))),'HOST_FRACTION')
    expect(dict(x,prior=(F(-1,2),F(3,2))),'HOST_FRACTION')
    expect(dict(x,origins=dict(x['origins'],prior_sha256=None)),'PARENT_PRIOR')
    expect(dict(x,origins=dict(x['origins'],kernel_sha256=None)),'CORE_EXACT_SOURCE_SHA_REQUIRED')
    expect(dict(x,observed_outcome=('s0','z')),'CORE_UNKNOWN_OBSERVABLE_OUTCOME')
    expect(dict(x,selected_action='absent'),'CORE_UNKNOWN_ACTION')
    expect(dict(x,context=dict(x['context'],step=2147483647)),'CORE_STEP')
    # An unselected action and a zero-prior state must still undergo original admission.
    y=make('joint',0,base('joint'),digest('negative'),'start')
    k=y['kernel']
    col=k[0][1][0]
    badrow=((F(1,2**64),)+col[1:],)+k[0][1][1:]
    k2=((k[0][0],badrow,k[0][2]),k[1])
    expect(dict(y,kernel=k2,origins=dict(y['origins'],kernel_sha256=digest(k2))),
           'CORE_INPUT_BITS')
    return events


def main():
    ap=ArgumentParser()
    ap.add_argument('original', type=Path)
    args=ap.parse_args()
    raw=(HERE/'belief_mix_vectors.json').read_bytes()
    vectors=json.loads(raw)
    require(list(vectors)==list(FIXTURES),'FIXTURE_NAMES')
    core=pinned(args.original)
    counts=json.loads((HERE/'belief_mix_counts.json').read_bytes())
    trace,wide=exercise(core,vectors,counts)
    failed=controls(core,wide)
    calls=sum(len(row['meter']['calls']) for rows in trace.values() for row in rows)
    negative_calls=sum(len(row['meter']['calls']) for row in failed)
    result=dict(core=COMMIT,vectors_sha256=sha256(raw).hexdigest(),trace=trace,controls=failed,
                steps=sum(map(len,trace.values())),calls=calls,negative_calls=negative_calls,
                controls_count=len(failed),formal_qualification=False)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()
