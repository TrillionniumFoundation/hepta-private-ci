#!/usr/bin/env python3
"""Integer/rational lower thresholds from pre-existing public upper bounds only."""
import argparse,hashlib,json
from fractions import Fraction as Q
from pathlib import Path

HEAD='4c8fa723be90f21e03e30f4b4538df6048e3f9b4'
BOUND=["research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/RESULT.public.json","504909d20b012188188623158f0fc5507ea1bddb",70912]
RECOVERY=["research/wsp_checkpoint_bridge_20261229_c072/controlled_fresh_process_recovery/RESULT.public.json","1c679cc1125ebb6b42aa7a9318a4005268abbd82",30405]
BOUND_SHA='2b1e1fa11b678c6045dff5a7d5ac3e416e82e1e98a91b9c20db20896bfe8624b'
K=10**12
def require(v):
    if not v:raise ValueError('unsupported or inconsistent input')
def bound(r):
    return Q(int(r['numerator']),int(r['denominator']))
def segment(f):
    # Left end is strictly excluded. Right end is undecided by this particular inequality.
    lo=K;hi=2*K
    require(f(Q(1)))
    while f(Q(hi,K)):
        hi*=2
        require(hi<=2**32*K)
    while hi-lo>1:
        j=(lo+hi)//2
        if f(Q(j,K)):lo=j
        else:hi=j
    require(f(Q(lo,K)) and not f(Q(hi,K)))
    return [lo,hi]
def compute(data,rec):
    w=data['exact_budget']
    L=Q(5764607523034235,1152921504606846976)
    G=L/2
    N1,N3,NA=[bound(w[k])for k in ('parent_W1','parent_head','parent_ACT')]
    T=G*G*(N1+N3+NA);a=bound(w['fixed_ACT_spend']);E=T-a
    C3=L*L*N3
    require(T==bound(w['global_limit_squared']) and E==bound(w['remaining_global_squared']))
    require(E==bound(w['R1_squared'])<=L*L*N1 and a<=L*L*NA)
    require(C3==bound(w['R3_squared']) and 0<2*C3<E<T)
    r=C3/E
    def g2(s):return (s*s*T-a)/E
    rows=[]
    for item in data['per_wrong_row']:
        def get(k,side='upper'):
            z=item[k]
            require(z['denominator_power_of_two']==128)
            return int(z[side+'_numerator'])
        A,B,C=[get(k) for k in ('W1_term','head_term','cross_term')]
        M=get('reference_margin','lower')
        require(min(A,B,C)>0 and M>get('change_upper_enclosure')==A+B+C)
        require(B*B*(1-r)>=A*A*r*r)
        # Standard common factor, then retain the shared radius constraint.
        def coarse(s):return (A+B+C)*g2(s)<M
        def ordered(s):
            gap=M-C*g2(s)
            return gap>0 and gap*gap>(A+B)**2*g2(s)
        def coupled(s):
            gap=M-B*s
            return gap>0 and gap*gap>(A+C*s)**2*(g2(s)-r*s*s)
        bands=[segment(rule)for rule in (coarse,ordered,coupled)]
        require(bands[0][0]<=bands[1][0]<=bands[2][0])
        rows.append([item['row_index'],*bands])
    require(len(rows)==len(set(row[0]for row in rows))==31)
    minima=[min((v[j][0],v[j][1],v[0])for v in rows)for j in (1,2,3)]
    maxima=[max((v[j][0],v[j][1],v[0])for v in rows)for j in (1,2,3)]
    c=rec['phase1'];d=rec['phase2']
    restore=dict(patch=c['native_patch_completed'],restore=d['native_restore_completed'],
      equal=d['all_9988_bytes_equal_original_child'],
      linked=c['native_patch_receipt']['source_sha256']==d['native_restore_receipt']['sha256'],
      calls=rec['native_tool_call_counts'],production_crash=rec['production_crash_recovery_qualified'],
      model_calls=rec['model_calls'],hia_calls=rec['HIA_calls'],production_activation=rec['production_activation'])
    return dict(head=HEAD,denominator=K,columns=['row','coarse','ordered','coupled'],
      bands=sorted(rows),minima=minima,maxima=maxima,restore=restore)
def load(cache,spec):
    _,b,n=spec
    p=cache/b
    require(p.is_file() and not p.is_symlink() and p.stat().st_size==n)
    raw=p.read_bytes()
    require(hashlib.sha1(b'blob %d\0'%n+raw).hexdigest()==b)
    if spec==BOUND:require(hashlib.sha256(raw).hexdigest()==BOUND_SHA)
    return json.loads(raw)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    o=p.parse_args()
    d=compute(load(o.cache,BOUND),load(o.cache,RECOVERY))
    with o.output.open('x') as f:json.dump(d,f,separators=(',',':'),sort_keys=True)
if __name__=='__main__':main()
