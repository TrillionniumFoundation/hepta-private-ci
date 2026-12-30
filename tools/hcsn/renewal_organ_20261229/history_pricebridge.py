"""Two-price finite-horizon policy compiler. All inputs are read as numbers, never code."""
from pathlib import Path
from fractions import Fraction as F
from bisect import bisect_left,bisect_right
import json,hashlib,io,gzip,tarfile,math,random,argparse
Q=1<<24
def check(ok):
    if not ok:raise ValueError("price audit")
def sha(x):return hashlib.sha256(x).hexdigest()

def fetch(ids,cache,k):
    oid=ids[k];p=cache/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and p.is_file() and not p.is_symlink() and p.stat().st_size<=1000000)
    b=p.read_bytes();check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    return b
def inflate(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw))as f:data=f.read(5_000_001)
    check(len(data)<=5_000_000)
    return data

def audit_source(ids,cache):
    audit=json.loads(inflate(fetch(ids,cache,'P8843')))
    check(audit['semantic_content_audit'] is False and audit['source_blob_reads']==audit['scientific_experiment_reruns']==0)
    b=inflate(fetch(ids,cache,'P8856'))
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:')as t:
        files={}
        for e in t:
            name=Path(e.name).name
            check(name in ['EVIDENCE_MANIFEST.json','CONSUMER_REPORT.json','inconsistent_artifact.json','continued.sqlite'])
            check(e.isfile()and name not in files and e.size<3_000_000)
            files[name]=t.extractfile(e).read()
    manifest=json.loads(files.pop('EVIDENCE_MANIFEST.json'))
    check(len(manifest['files'])==len(files)==3)
    for v in manifest['files']:
        data=files[Path(v['path']).name]
        check(sha(data)==v['sha256']and len(data)==v['bytes'])
    # No SQLite parser. The inconsistent artifact is an intentionally rejected fixture.
    q=json.loads(files['CONSUMER_REPORT.json'])
    bad=json.loads(files['inconsistent_artifact.json'])
    check(q['passed']and not q['inconsistent_price_model_rejected']['ok'])
    check(not bad['interface']['dense_stem_integrated']and not bad['interface']['external_action_authority'])
    spec=bad['skill']['spec']
    old=q['proposal']['old_cost'];new=q['proposal']['candidate_cost']
    check(spec['cost']==old and spec['duration']==[0.4,0.8] and spec['rates']==[[.5,.1],[.5,1.]])
    check(spec['emission']==[[.85,.15],[.2,.8]] and spec['gross_utility']==[[.02,.35],[0.,1.25]])
    check(q['declared_price_edit']==[0.,.125,.03125,.0625])
    for i,p in enumerate(bad['interface']['action_profiles']):
        d,w,r=[F(round(p[k]*Q),Q)for k in ['duration','power','resource']]
        check(d/8+d*w/32+r/16==F(new[i]))
    vector=list(map(F,bad['skill']['event_weights']['values']))
    check(len(vector)==16)
    # Validate all four transition-observation matrices independently from declared rates.
    residual=0.
    for k,(a,b) in enumerate(spec['rates']):
        u=(1.-math.exp(-(a+b)*spec['duration'][k]))/(a+b)
        trans=[[1-a*u,a*u],[b*u,1-b*u]]
        for i in range(2):
            for j in range(2):
                for o in range(2):
                    v=trans[i][j]*spec['emission'][j][o]
                    residual=max(residual,abs(v-float(vector[8*k+4*o+2*i+j])))
    check(residual<1.e-14)
    w=[vector[i:i+4]for i in range(0,16,4)]
    check(all(min(a,b,c,d)>0 and a*d>b*c for a,b,c,d in w))
    return q,spec,w,old,new,audit

def forward(x,w):
    a,b,c,d=w
    return (b+(d-b)*x)/(a+b+(c+d-a-b)*x)

def policies(price,spec,ws):
    # Hold, emit, stop. A policy chooses one continuation tree for each observation.
    discounts=[.9607894391523232,.9231163463866358]
    check(all(abs(math.exp(-spec['discount_rate']*t)-z)<2.e-16 for t,z in zip(spec['duration'],discounts)))
    p=[(F(0),F(0),2)]
    for h in range(3):
        out=[(F(0),F(0),2)]
        for k in range(2):
            discount=F(discounts[k])
            r,s=[F(t)-F(price[k])for t in spec['gross_utility'][k]]
            a,b,c,d=ws[2*k];e,f,g,h1=ws[2*k+1]
            for u,v,_ in p:
                for j,l,_ in p:
                    out.append((r+discount*(a*u+b*v+e*j+f*l),s+discount*(c*u+d*v+g*j+h1*l),k))
        p=out
    check(len(p)==723)
    return p

def policy_gate(p):
    # Upper envelope with a declared lower-action tie rule.
    h=[]
    for m,u,k in sorted(((y-x,x,k)for x,y,k in p),key=lambda z:(z[0],-z[1],z[2])):
        if h and m==h[-1][0]:continue
        while h:
            M,U,K,X=h[-1]
            t=(U-u)/(m-M)
            if X is None or t>X:break
            h.pop()
        h.append((m,u,k,t if h else None))
    pts=[F(0)]+[t for m,u,k,t in h if t is not None and 0<t<1]+[F(1)]
    def best(x):return -max((u+(v-u)*x,-k)for u,v,k in p)[1]
    t=max(z for z in pts if best(z)==0)
    check(0<t<1 and all(best(z)==int(z>t)for z in pts+[(a+b)/2 for a,b in zip(pts,pts[1:])]))
    return t

def expand(old,thresholds,ws):
    c=set(thresholds)
    for k,w in enumerate(ws):
        # Union of action domains across prices, never a forced exogenous action.
        lo=forward(min(thresholds)if k>=2 else F(0),w)
        hi=forward(max(thresholds)if k<2 else F(1),w)
        check(lo not in old and hi not in old)
        a,b,_,d=w
        for t in old:
            if lo<t<hi:
                u=t*(a+b)-b
                x=u/(u+d-t*(w[2]+d))
                check(0<x<1 and forward(x,w)==t)
                c.add(x)
    check(c.issuperset(old))
    return sorted(c)

def compile_layers(ts,w,depth):
    cuts=sorted(ts);prev=None
    result=[]
    for n in range(depth+1):
        if n:cuts=expand(prev,ts,w)
        thresholds=[int(t*Q)+1 for t in cuts]
        check(len(thresholds)==len(set(thresholds))and 0<thresholds[0]<=thresholds[-1]<=Q)
        check(all((t*Q).denominator!=1 for t in cuts))
        rows=[]
        for i,(a,b)in enumerate(zip([F(0)]+cuts,cuts+[F(1)])):
            row=[int(b>t) for t in ts]
            if n:
                for act in row.copy():
                    for obs in range(2):
                        m=w[2*act+obs]
                        l,r=forward(a,m),forward(b,m)
                        j=bisect_left(prev,r)
                        L,U=(prev[j-1]if j else F(0)),(prev[j]if j<len(prev)else F(1))
                        check(L<=l<r<=U and(i or not j or l>L))
                        row.append(j)
            rows.append(row)
        # Distinct signatures inductively give pairwise distinguishability.
        check(len(rows)==len(set(map(tuple,rows))))
        result.append(dict(cuts_q24=thresholds,rows=rows))
        prev=cuts
    return result

def run(layers,p0,choices,obs):
    check(0<=p0<=Q and len(choices)==len(obs)+1 and len(choices)<=len(layers))
    check(all(p in (0,1)for p in choices+obs))
    d=len(obs)
    i=bisect_right(layers[d]['cuts_q24'],p0)
    result=[]
    for j,c in enumerate(choices):
        r=layers[d-j]['rows'][i]
        result.append(r[c])
        if j<d:i=r[2+2*c+obs[j]]
    return result

def study(q,spec,w,old,new,audit):
    p=[policies(v,spec,w)for v in [old,new]]
    ts=list(map(policy_gate,p))
    check(ts[0]<ts[1])
    before=q['proposal']['before'];after=q['proposal']['after']
    adopted=q['adopted'];changed=q['after_realized_mismatch'];rollback=q['rolled_back']
    def f(v):return F(int(v['numerator']),int(v['denominator']))
    for u,v in [(before,adopted),(changed,rollback)]:
        for k in ['event_count','posterior','spent_utility_exact','remaining_budget_exact','internal_time']:check(u[k]==v[k])
    check(adopted['root_values']==after['root_values']and before['parameter_identity']==rollback['parameter_identity'])
    check(before['parameter_identity']!=adopted['parameter_identity'])
    check(f(rollback['spent_utility_exact'])-f(adopted['spent_utility_exact'])==F(changed['observed_cost']))
    check(all(v['unchanged']and not v['result']['ok']for v in q['invalid_operations']))
    observations=[]
    for z,i in [(before,0),(after,1),(adopted,1),(changed,1),(rollback,0)]:
        check(z['advisory']and z['effect_authority']=='none'and z['budget_decision']['feasible_policy_count']==723)
        check(f(z['remaining_budget_exact'])+f(z['spent_utility_exact'])==8)
        x=F(z['posterior'][1])
        truth=[max(a+(b-a)*x for a,b,t in p[i]if t==k)for k in range(3)]
        delta=max(abs(float(truth[k])-z['root_values'][name])for k,name in enumerate(['hold','emit','stop']))
        check(delta<1.e-12 and truth[0]>max(truth[1:])and z['selected_action']=='hold')
        observations.append(dict(price=i,events=z['event_count'],recomputed_hold_minus_emit=round(float(truth[0]-truth[1]),12)))
    check(F(max(new+old))*19<=8)
    layers=compile_layers(ts,w,16)
    counts=[len(x['rows'])for x in layers]
    check(counts[-1]==109 and counts[12]==69)
    # Original single-price equivalence and an explicit collision after a price edit.
    one=[ts[0]]
    for h in range(24):one=expand(one,[ts[0]],w)
    check(len(one)==42 and expand(one,[ts[0]],w)==one)
    witness=[]
    for x in [F(7,8),F(29,32)]:
        old_state=bisect_left(one,x)
        check(old_state==42)
        witness.append([int(x*Q),old_state,*[int(x>t)for t in ts]])
    check(witness[0][-1]==0 and witness[1][-1]==1)
    rng=random.Random(77203)
    tracks=0
    for r in [0,Q]+[x for t in layers[-1]['cuts_q24']for x in [t-1,t]]:
        path=[rng.randrange(2)for _ in range(17)]
        obs=[rng.randrange(2)for _ in range(16)]
        actual=run(layers,r,path,obs)
        x=F(r,Q)
        for j,k in enumerate(path):
            check(actual[j]==int(x>ts[k]))
            if j<16:x=forward(x,w[2*actual[j]+obs[j]])
        tracks+=1
    return dict(thresholds=list(map(float,ts)),split_initial=layers[0]['cuts_q24'][1]-layers[0]['cuts_q24'][0],
        observations=observations,old_class_collision=witness,states=counts,tracks=tracks,
        parent_tree_audit=dict(changed=audit['changed_subtree_records'],objects=audit['verified_unique_tree_objects'],
            blobs=audit['source_blob_reads'],semantic=audit['semantic_content_audit']),layers=layers)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('map',type=Path);a.add_argument('cache',type=Path)
    cfg=a.parse_args()
    print(json.dumps(study(*audit_source(json.loads(cfg.map.read_text()),cfg.cache)),separators=(',',':'),sort_keys=True))
