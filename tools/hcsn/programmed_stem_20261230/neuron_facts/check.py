"""Independent dictionary oracle. All verdicts are produced after the Rust subprocess exits."""
from contract import *

def record(t,q,widths):
    state,answer,route=reference(t,q)
    calls=route[:-1] if state==0 else route
    macs=sum(33*widths[(a-1)//128] for a in calls)
    return pack('<BH5HBI',state,answer,*route,*([0]*(5-len(route))),len(calls),macs)

def scan(t,qs,widths):
    rows=[record(t,q,widths) for q in qs]
    states=Counter(OUTCOMES[r[0]] for r in rows)
    valid=Counter(q[1] for q,r in zip(qs,rows) if r[0]==0)
    return {'sha256':sha(b''.join(rows)),'counts':dict(states),'answered_by_depth':dict(sorted(valid.items())),
            'lookups':sum(r[13] for r in rows),'dense_macs_excl_bias':sum(unpack('<I',r[-4:])[0] for r in rows)}

def expected_votes(t,qs,widths):
    votes=[]
    rows=[record(t,(0,)*6,widths)]
    expected=[]
    prev=None
    def take(limb):
        nonlocal prev
        err=0 if limb==prev else 2<<24
        votes.append([28 if err or limb is None else limb,err])
        prev=limb
    take(None)
    for q in qs:
        status,y,_=reference(t,q)
        lo,hi=((y-1)%28,(y-1)//28) if y else (None,None)
        expected.append([status,y,28 if lo is None else lo,28 if hi is None else hi])
        rows.extend([record(t,q,widths)]*4)
        for part in (lo,lo,hi,hi):take(part)
    rows.append(rows[-1])
    votes.append([28,0])
    return expected,votes,sha(b''.join(rows))

def verify(run):
    need(run['authority']=='DENY_ALL' and run['external_actions']==0 and run['same_shards']==[6,7])
    need([run[k] for k in ('altered_artifacts_denied','rollback_denials','invalid_packet_denials')]==[2,2,3])
    blobs,meta=compile_all()
    a,b=priors()
    qs,small=panels()
    need(run['input_sha256']==sha(inputs()))
    widths=meta['hidden'][:7]
    need(len(qs)==31593 and len(small)==24)
    numeric=[scan(t,qs,widths) for t in (a,b,a)]
    need(run['numeric_sha256']==[x['sha256'] for x in numeric])
    compare=Counter()
    changed_routes=0
    edited=Counter()
    for q in qs:
        s,u,p=reference(a,q)
        w,v,r=reference(b,q)
        key='same' if (s,u)==(w,v) else ('replaced' if s==w==0 else OUTCOMES[s]+'->'+OUTCOMES[w])
        compare[key]+=1
        changed_routes+=p!=r
        if key!='same':edited[q[1]]+=1
    versions=run['bounded']
    need(len(versions)==3 and [v['generation'] for v in versions]==[1,2,3])
    for k in ('tuple','model','window'):
        need(len({x[k] for x in versions})==3)
    for k in ('weights','drives','formal','votes_error'):
        need(versions[0][k]==versions[2][k]!=versions[1][k])
    detail_results=[]
    for v,t in zip(versions,(a,b,a)):
        expected,votes,digest=expected_votes(t,small,widths)
        need((v['formal'],v['votes_error'],v['drives'])==(expected,votes,digest))
        accepted=sum(bool(y) for _,y,*_ in expected)
        need(v['steps']==v['generic_denials']==v['role_replays']==98 and v['authority']=='DENY_ALL')
        need(v['gate_negative']==6 and v['guard_cases']==8*accepted and v['resource_overruns']==0)
        need(v['nonabstained']==sum(k<28 for k,_ in votes)==2*accepted+v['first_pass_ignored'])
        need(v['neuron_reopens']==2)
        c=v['calibration']
        need((c['matched'],c['other'],c['ece_ppm'],c['far_ppm'])==(28,813,0,0))
        total=lambda key,measure:sum(f[measure] for f in v[key].values())
        initial=total('initial_files','bytes')
        final=total('final_files','bytes')
        allocated=total('final_files','allocated')
        detail_results.append({'answers':accepted,'no_answer':len(small)-accepted,'compared':len(small),
            'reason_counts':dict(Counter(OUTCOMES[s] for s,*_ in expected)),
            'file_start':initial,'file_end':final,'file_delta':final-initial,'allocated_end':allocated,
            'growth_per_query_ratio':[final-initial,len(small)]})
    return {'source':meta,'input_sha256':run['input_sha256'],'paths':len(qs),'numeric_by_generation':numeric,
        'readout_changes':dict(compare),'changed_route_count':changed_routes,'changed_by_depth':dict(sorted(edited.items())),
        'formal_queries':small,'formal_by_generation':detail_results,'native':run}


def finite_domain(t):
    # Every failing legal prefix persists for each legal continuation.
    per={d:Counter() for d in range(1,5)}
    cases=0
    for q in every(t):
        cases+=1
        status,_,_=reference(t,q)
        n=q[1]
        for d in range(n,5 if status else n+1):
            per[d][OUTCOMES[status]]+=8**(d-n)
    for d,c in per.items():
        need(sum(c.values())==775*8**d)
    return {'prefixes':cases,'legal_address_domain_by_depth':{d:dict(c) for d,c in per.items()}}
