"""Offline numerical and CI checks from projected results. No model or cloud operations."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from random import Random
import base64, json, struct, sys, zlib

P=Path(__file__).resolve().parent
M,L,N=1<<48,1<<64,151
def need(x,msg):
    if not x:raise ValueError(msg)
def sha(b):return sha256(b).hexdigest()
def dec(s,fmt):return struct.unpack('>'+fmt,zlib.decompress(base64.b64decode(s,validate=True)))
def tally_ci(x):
    inputs=x['workflow']['inputs']
    need(len(inputs)==26 and all(v['checkout'] for v in inputs.values()),'checkout coverage')
    missing=[k for k,v in inputs.items() if not v['push']]
    need(missing==['calibration_kernel','rollover_oracle'],'trigger set')
    stages=['torch_long_duration','hx_renewal','theta_memory','hx_readout','hx_opposed','analytic_target','renewal_risk','positive_weight_q48']
    quotas={'theta_memory':42,'analytic_target':41,'renewal_risk':1550,'positive_weight_q48':195}
    versions=[]
    for i,run in enumerate(x['ci']):
        expect=stages[:4+2*i]
        need(set(run['sections'])==set(expect) and run['members']==2+3*(len(expect)-1),'archive shape')
        passed=[]
        for n in expect:
            s=run['sections'][n]
            if n=='torch_long_duration':
                ok=s['tests']==4 and s['failures']==s['errors']==0
            else:
                ok=s['returncode']==0 and len(s['result_sha'])==64
                if n not in ('theta_memory','hx_readout'):ok=ok and s['flag'] is True
                if n in quotas:
                    need(s['row_truth']==s['passed_rows'],'independent row truth')
                    ok=ok and s['checked']==s['row_truth']==quotas[n]
            need(ok==s['passed'],'section')
            if ok:passed.append(n)
        need((len(passed)==len(expect))==run['passed'] and run['execution']=='CPU','all gates')
        versions.append(dict(run=run['run'],sections=len(expect),passed=len(passed),
                             failed=sorted(set(expect)-set(passed)),seconds=run['elapsed']))
    latest=x['ci'][2]
    need(latest['commit']=='67d1d8a964d60d55c5470eb892e291830b723748' and
         latest['sha']=='cdd597014bdb47855e67074d812c00deca55f6b679a3fcc3bb30d0b3e7b319e5','v3 artifact')
    need(all(latest['environment'][dep].split('+')[0]==ver for dep,ver in x['workflow']['deps'].items()),'declared dependencies')
    need(latest['sections']['hx_readout']['flag'] is True,'readout payload')
    need(all(c['state']=='COLLECTED' and c['provider']=='colab' and c['processor']=='cpu' and
             c['success']==all(row==[0,True] for row in c['stages'].values()) for c in x['cloud'].values()),'Colab')
    need([v['passed'] for v in versions]==[3,6,8],'three original runs')
    return dict(archives=versions,inputs=len(inputs),sparse=sum(v['checkout'] for v in inputs.values()),
        previous_original_counts=[sum(v[k] is not None for v in inputs.values()) for k in ('v1','v2')],
        changed_from_v2=[k for k,v in inputs.items() if v['v2'] and v['v2']!=v['sha']],
        absent_from_push=missing,manifest_source_matches=sum(v['snapshot'] for v in inputs.values()),
        workflow=x['sources']['workflow'][2],commit=latest['commit'],ci_limits=quotas)

def risk(r):
    labels=[r['series'][k] for k in dec(r['symbols'],'1550B')]
    a,b=[dec(r[k]['errors'],'1550d') for k in ('local','ci8')]
    need(r['local']['identity']==r['ci8']['identity'] and r['local']['sources']==r['ci8']['sources'],'matched rows')
    differences=Counter();bound=F(0);counts=Counter();equality=0
    for (label,tol),u,v in zip(labels,a,b,strict=True):
        need(0<=u<=tol and 0<=v<=tol,'numeric thresholds')
        counts[label]+=1
        if u!=v:differences[label]+=1
        if tol>0:bound=max(bound,F(max(u,v))/F(tol))
        else:equality+=1
    need(equality==23 and sum(differences.values())==105 and bound<1,'risk margins')
    need(r['first']==[1,False] and r['second']==[1550,1546,4],'previous runs')
    return dict(per_group=dict(counts),error_changes=dict(differences),equal=len(a)-sum(differences.values()),
                threshold_rows=len(a)-equality,zero_threshold_rows=equality,largest_error_fraction_of_limit=float(bound),
                frozen_local=r['local']['frozen'],frozen_ci=r['ci8']['frozen'])

def fields(d):
    delta={k:dec(v['ulps'],'6006b') for k,v in d.items()}
    need(len({r['sources'] for r in d.values()})==1,'analytic inputs')
    reports={}
    for k,s in delta.items():
        need(d[k]['checked']==d[k]['passed']==41,'analytic qualification')
        if k=='local':need(not any(s),'baseline')
        dates,closed,pred=s[:2002],s[2002:4004],s[4004:]
        same=Counter(abs(p) for t,p in zip(dates,pred) if not t)
        other=Counter(abs(p) for t,p in zip(dates,pred) if t)
        reports[k]=dict(identical_dates=sum(same.values()),prediction_ulp_same=dict(same),
             different_dates=sum(other.values()),prediction_ulp_different=dict(other),
             same_date_exact_target=sum(not a and not b for a,b in zip(dates,closed)))
    for a,b in [('local','ci6'),('colab','ci8')]:
        need(delta[a]==delta[b] and d[a]['grid_sha']==d[b]['grid_sha'],'cross archive')
    return reports

def vectors(x,doc):
    w=[F(y) for y in struct.unpack('>151d',bytes.fromhex(doc['final_bits']))]
    quotas=[v*M/sum(w) for v in w]
    q=[int(t) for t in quotas]
    for j in sorted(range(N),key=lambda i:(q[i]-quotas[i],i))[:M-sum(q)]:q[j]+=1
    h=sha(b''.join(v.to_bytes(6,'big') for v in q))
    need(sum(q)==M and min(q)>0 and h==doc['q48_u48be_sha256'],'ordered table')
    for grid in x['grids'].values():
        need(grid['rates']==sha(bytes.fromhex(doc['rate_bits'])) and grid['positive']==sha(bytes.fromhex(doc['final_bits'])),'same F64')
    for r in (x['q48']['local'],x['q48']['ci8']):
        need(r['input']==x['sources']['analytic_local'][2] and r['ordered']==h and r['rates']==x['grids']['local']['rates'],'chain')
        need(sum(r['groups'].values())==195 and r['canonical']==x['q48']['local']['canonical'],'Q48 results')
    # Reconstruct two prescribed sequences. Upstream archives have per-case outcomes only.
    def rows(seed,first):
        r=Random(seed)
        return [[0]*N,[L]*N,[-L]*N,[first*(-1)**j for j in range(N)]]+[
           [int(i==j)*L for j in range(N)] for i in range(N)]+[
           [r.randrange(-L,L+1) for j in range(N)] for i in range(16)]
    upstream=rows(x['q48']['seed'],-L)
    base=rows(2026122903,L)
    different=[i for i,(a,b) in enumerate(zip(upstream,base,strict=True)) if a!=b]
    need(different==[3] and upstream[3]==[-v for v in base[3]],'alternating sign')
    acc=lambda v:sum(a*b for a,b in zip(q,v))
    need(acc(upstream[3])==-acc(base[3])!=0,'signed difference')
    extra=[[(2*k+1)*(M//2)]+[0]*(N-1) for k in range(-6,6)]
    half=[s*(j*M//2+d) for s in (-1,1) for j in (1,3) for d in (-1,0,1)]
    wire=lambda nums:b''.join(v.to_bytes(16,'big',signed=True) for v in nums)
    def pair(row):
        a=acc(row)
        need(abs(a)<=L*M,'i128')
        return wire((a,round(F(a,M))))
    states=sha(b''.join(map(wire,base+extra)))
    result=b''.join(map(pair,base+extra))
    need(len(result)==5856,'numeric observations')
    for k in ('428','432'):
        row=x['native'][k]
        need(row['weights']==h and row['states']==states,'native fixture')
        need(row['agreement']==dict(accumulator_matches=183,q61_matches=183,tie_matches=12,
                                    result_sha256=sha(result)),'native reference')
    need(x['native']['428']['config']==x['native']['432']['config'] and
         sha(bytes.fromhex(x['native']['428']['config']))==x['native']['433']['config_pin_sha'],'reopened identity')
    return dict(weights=h,prescribed_same_rows=len(base)-len(different),different_zero_based=different,
            different_accumulators=[acc(upstream[3]),acc(base[3])],upstream_half_steps=sum(v%M==M//2 for v in half),
            native_half_steps=sum(acc(v)%M==M//2 for v in extra),native_result=sha(result),
            upstream_formula_digest=sha(b''.join(map(pair,upstream))),native_reopen_frames=x['native']['433']['frames'])

def main():
    raw=(P/'projection436.json').read_bytes()
    need(sha(raw)=='b1a9b24864b40bcde93d46999b9add5b66b4d6d52e03bdbe37305abcf6eaf7eb','projection')
    x=json.loads(raw)
    inp=(P.parent/'work427/inputs427.json').read_bytes()
    need(sha(inp)==x['projection427'],'Q48 projection')
    if sys.argv[1:]==['--cross']:
        for k,item in x['native'].items():
            name='receipt433.json' if k=='433' else f'native{k}.json'
            src=next(q for q in (P.parent/'typed_trace'/name,P.parent/f'recap{k}'/name) if q.exists())
            need(sha(src.read_bytes())==item['receipt'],'native receipt')
    else:need(not sys.argv[1:],'usage')
    print(json.dumps(dict(ci=tally_ci(x),risk=risk(x['risk']),grids=fields(x['grids']),
                          numerics=vectors(x,json.loads(inp))),indent=2,sort_keys=True))
if __name__=='__main__':main()
