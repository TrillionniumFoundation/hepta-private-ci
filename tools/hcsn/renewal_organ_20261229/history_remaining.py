"""Reconcile per-object history coverage, verify a bounded sample and recompute matched controls.
No remote access. Only immutable inputs, no training, no code from inspected objects.
"""
from collections import defaultdict, Counter
from hashlib import sha1,sha256
from pathlib import Path,PurePosixPath as P
from statistics import fmean
from itertools import product
from math import comb
import argparse, json, re, os, io, zipfile
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
PIN='3256317478341cae067d5f99d50f397c9572ff6e'
INDEX='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed'
ROOT={"branch_heads.json":"81def68989f4d2e5f5cb4dfc1dede58709649815","results/branch_direct_trees.json":"307aaa3168532b29d8c0752d68841c22be94e730","results/records_7937.json":"acea0bf3c4f713d891f6382aeb31ef4fec6da4e2","history_payloads.json":"3a4f86922eb50084d44f80bea87f2a688e597552","history_restore.json":"c304c717fdf4c7e8a28c0842fd6698a595d5d91a","index101.json":"33f42106acaff1b4ca249f765d9910bc0c9e8c9e","history_numeric_heads_101.json":"4f6c272ada92e0edefb1aee8fcbb7061c2cbac28","history_inventory.json":"20728db417832c19d2523f6eb63d9ec0371f3226"}
TAKE={"14754":"16302f33fe90482a907bbde3ce314fdfe317ade1","14790":"53cabff47f869f0b2038e1700f31b2e41eb2bbbd","14820":"0fa8a2f4eac1a37e1874c6ec519f89f7bd83dc1d","14839":"45ca7963a8692836eb99614f7587b47371769ee2","14934":"9fe62c6ba718dc6430677c0bc6f37d085162f20a","14949":"d5d8156514e9adf1cb49b4c5b6df9e81eef57cfd","15056":"a9498118eb0e8eb1397dbbd70f2c4e51f6fe65f2","15079":"bd6ec966aa2ddea8f972be76c39bce384662dbb5","15362":"d687b71dbb3484585693882ae764e1c4a0f2d756","15363":"278b60cd90e70dd1fa10799f3feeed0762056b61","15364":"9ed0e10a88aa841aa3352e37e19e7cca73df6249","15365":"79566bda4d431192f3605d4111a379eb24eaf1e9","15366":"0d70f836dc214bc36a71fafcf79c3b2f277a0ead","16710":"587b3b4c022b145c268a1975678c344101c5cd64","16853":"98388fbf3418b35022c41bbfd506c43e6ff1cccb","16857":"6a58056127ff31d1753c83276cd801cedc695591","16866":"5bb728439fe3040408580a13a4908da7b1b49ca1","16867":"7a7998d51827dee69bd3fba709c18ace47592177","16869":"51135f9ddbdc72e344a637986d55f276ddffbe0d","18102":"649cb02ada2be91484aae483ee8d25675de35ea0","18103":"e15bf1cd2fbd6998b6cbf3060fe88781760906a6","18104":"6cd45daab6692cfdaea473dbdc837fcf07e22197","18106":"2695c1f27fa0a3af6d3108f6fb519bc0f6388254","18110":"e286c77ce325194962554263e172ec425fd69bc2","18111":"378bb599b44defcc96a06ba29e19e5d6d064f560"}
SHD='e089ce9d8cc4d634ada88c59168c259a95da2f1f'
CLIP='9a2799cf57fb374f0cd295e1db0a5b398b687f58'
Q='4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'
BIN='1b30c7835338e3761e8ce4dc7cbaf238c32bb4f2a6da34d77a8edb66467c2054'
ARRAY='model_hint tensor_container archive_shard binary'.split()
RE=re.compile(r'the[t]a|parameter.?field|pft|weight.?edit|hepta.?cell|neuron|(?:^|[/._-])rsi|renewal|stem|hepta.?organ|recurrence|transfer|ablat|holdout|wide.?probe|elimination|prior.?failure|baseline',re.I)
BLOCK=re.compile(r'(?i)(?:^|[/_.-])(?:logs?|stdout|stderr|private|secrets?|passwords?|tokens?|devices?|personal|phone|android|crash|env|environment|credentials?|screenshots?)(?:[/_.-]|$)')
SKIP=re.compile(r'(?i)(?:^|[/_.-])(?:auth|oauth|cookies?|sessions?|owners?|keys?|personal|acct|private_key|api_key|private|accounts?|device|credentials?|suspect|backups?|raw|traces?|inputs?|safety|prompts?)(?:[/_.-]|$)')
def need(b,msg):
    if not b:raise ValueError(msg)
def sha(b):return sha256(b).hexdigest()
def git(b):return sha1(b'blob %d\0'%len(b)+b).hexdigest()
def pack(v):return json.dumps(v,separators=(',',':'),allow_nan=False).encode()
def out(path,b):
    with path.open('xb') as f:f.write(b)
def exact(path,oid):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size<1_000_000,'oversized or absent')
    b=path.read_bytes()
    need(git(b)==oid,'blob identity')
    return b
def role(p):
    if re.search(r'(?i)predictions?|features?|inputs?|batch[_-]indices|split[_-]sources|scores?|targets?|fisher|observations?|loss|logits|outputs?|trajectories|qualification|test[_-]data|probes?|metadata',P(p).name):return False
    return bool(re.search(r'(?i)safetensors|head[_-]?(?:edit|patch)|weights?|models?|checkpoint|parameters?|selected|(?:^|[_/.-])ckpt|(?:^|[_/.-])trained',p))
def index(path,system):
    sysidx=json.loads(system.read_bytes())
    wire=b'{\n'+b',\n'.join(pack(k)+b':'+pack(v) for k,v in sorted(sysidx.items()))+b'\n}\n'
    need(git(wire)=='394836f2a6312654cf2039329ea10393138d9d77','system index')
    entries={b:('system',[],[[p,[tip]] for p,tip,num in vals]) for b,vals in sysidx.items()}
    h=sha256()
    with path.open('rb') as f:
        for s in f:
            h.update(s)
            b,c,origin,tags,refs=json.loads(s)
            need(b not in entries,'duplicate')
            entries[b]=c,tags,[(p,[t[0]]) for p,t in refs]
    need(h.hexdigest()==INDEX and len(entries)==44762,'history index')
    return entries
def classify(entries):
    records=[]
    small=[]
    payloads=[]
    other=[]
    text=[]
    for b,(c,tag,refs) in entries.items():
        if c in ARRAY:
            p,t=refs[0]
            if c in ARRAY[:2] and re.search(r'/(?:causal_safetensors|causal_hia_route|causal_motion)_',p):
                small.append([p,b,0,t[0]])
            options=[(p,t) for p,t in refs if not BLOCK.search(p) and not P(p).is_absolute() and '..' not in P(p).parts and P(p).suffix.lower() not in ('.o','.so','.exe')]
            if options:
                p,t=min(options,key=lambda x:(not role(x[0]),len(x[0]),x[0]))
                payloads.append([p,b,0,t[0]])
            else:other.append(b)
        if c in ('machine_records','documents','aux_source','cython'):
            p,t=min(refs,key=lambda x:(not RE.search(x[0]),x[0]))
            if not p.lower().endswith('.pdf'):
                (records if c=='machine_records' else text).append([p,b,0,t[0]])
    for v,target in [(records,Q),(text,'5fa68770b794cbf223c8f1334ff0784feb6947d839bacd14c4256540997d129b')]:
        v.sort(key=lambda r:(not RE.search(r[0]),r[0],r[1]))
        need(sha(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()+b'\n')==target,'record/text order')
    small.sort(key=lambda r:(not r[0].endswith('.safetensors'),not r[0].endswith('.npz'),'/causal_hia_route_'not in r[0],r[0]))
    first={r[1]:i for i,r in enumerate(small)}
    payloads.sort(key=lambda r:(first.get(r[1],99),not role(r[0]),ARRAY.index(entries[r[1]][0]),r[0],r[1]))
    need(sha(pack(payloads))==BIN,'payload order')
    all_bins=[b for p,b,_,t in payloads]+sorted(other)
    need(sha(pack(all_bins))=='d6e098f07d9633b205e4f77970b35217bd4d78a92e3a26fe71e6e30396c8c727','extended payload order')
    return records,text,all_bins
def prior(entries,root):
    pinned={name:json.loads(exact(root/name,oid)) for name,oid in ROOT.items()}
    records,text,bins=classify(entries)
    snap=pinned['results/records_7937.json']
    ranks={n:g for g,seq in snap['priority_rank_groups'].items() for n in seq}
    bits=int(snap['presence_hex_least_significant_rank_one'],16)
    checked={i for i in ranks if (bits>>(i-1))&1}
    need(len(ranks)==18137 and len(checked)==7937 and bits.bit_count()==7937 and 7733 in checked,'bitmap')
    q=pinned['history_payloads.json']
    r=pinned['history_restore.json']
    manifests=q['transport']['manifest_rows']
    need({m[0] for m in manifests}=={g['machine_rank'] for g in r['groups']}<=checked,'manifest overlap')
    need(all(g['pieces']==len(next(m[5] for m in manifests if m[0]==g['machine_rank'])) for g in r['groups']),'pieces')
    parts={i for m in manifests for i in m[5]}
    singles=set(q['historical_payload_ranks'])-parts
    head=pinned['index101.json']['payloads']
    n101=pinned['history_numeric_heads_101.json']
    numerics={int(i) for i in head}
    need(len(parts)==545 and len(singles)==10 and len(numerics)==101 and not numerics&(parts|singles),'overlap')
    need(all(bins[int(k)-1]==b==n101['index'][k]['oid'] for k,b in head.items()),'numeric ids')
    need(n101['loaded']==101 and not n101['errors'],'numeric receipt')
    old={}
    ranks_by_id={}
    for b,(c,t,r) in entries.items():
        if c in ('system','python'):old[b]='prior_source'
    for p,b,z,t in text:old[b]='prior_text'
    for i,(p,b,z,t) in enumerate(records,1):
        ranks_by_id[b]=('R',i)
        if i in checked:old[b]='prior_record_malformed' if i==7733 else 'prior_record'
    for i,b in enumerate(bins,1):
        ranks_by_id[b]=('P',i)
        if i in parts:old[b]='prior_piece'
        if i in singles:old[b]='prior_tensor'
        if i in numerics:old[b]='prior_head'
    need(len(old)==22157,'old coverage')
    need(all(records[int(i)-1][1]==b and b not in old for i,b in TAKE.items()),'sample identity')
    need(SHD in bins and SHD not in old and CLIP in entries and CLIP not in old,'new nonoverlap')
    return old,ranks_by_id,ranks

def shd(a,raw):
    import numpy as np
    need(sha(raw)==a[16867]['source_artifact_sha256']==a[16869]['body']['source']['arrays_sha256']=='89b47c138ac3f744bc4acaf862a8015c538e51d7010ba35a548991ce1eabc0b9','SHD origin')
    shapes=dict(features=(20,960),weights_before=(960,20),weights_after=(960,20),delta=(960,20),lower=(20,20),upper=(20,20),protected_columns=(960,0))
    vals={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(sorted(z.namelist())==sorted(k+'.npy' for k in shapes),'array keys')
        for k,shape in shapes.items():
            item=z.getinfo(k+'.npy')
            n=shape[0]*shape[1]
            need(item.file_size==128+8*n and item.compress_type in (0,8),'size')
            arr=z.read(item)
            with io.BytesIO(arr) as stream:
                need(np.lib.format.read_magic(stream)==(1,0),'NPY')
                dims,col,dtype=np.lib.format.read_array_header_1_0(stream,max_header_size=128)
                need(tuple(dims)==shape and dtype.str=='<f8' and stream.tell()==128,'layout')
            x=np.frombuffer(arr,dtype='<f8',offset=128,count=n).reshape(shape,order='F' if col else 'C')
            need(np.isfinite(x).all(),'finite')
            vals[k]=x
    for k in a[16866]:
        need(k in vals and np.array_equal(vals[k],a[16866][k]),'JSON alignment')
    x=vals['features']
    w=vals['weights_after']
    dx=vals['delta']
    y=x@w
    err=float(np.abs(vals['weights_before']+dx-w).max())
    tol=1e-9
    total=y.sum(axis=1)
    mass_norm=float(np.linalg.norm(w.sum(axis=1)))
    err_sum=float(np.max(np.abs(total-1)))
    colsize=np.linalg.norm(w,axis=0)
    need(np.all(colsize>0) and mass_norm>0,'nondegenerate')
    lower=(y+tol)/colsize
    upper=(1+tol-y)/colsize
    radius_mass=(tol-err_sum)/mass_norm
    radius=min(float(lower.min()),float(upper.min()),float(radius_mass))
    need(radius>0 and err<1e-12,'support validity')
    i,j=6,4
    z=x[i]-1e-6*w[:,j]/colsize[j]
    witness=float(z@w[:,j])
    need(witness < -tol,'off-support synthetic counterexample')
    # Common powers of two represent every stored binary64 exactly.
    def lattice(a):
        v=[[float(t).as_integer_ratio() for t in row] for row in a]
        scale=max(d for row in v for n,d in row)
        return [[n*(scale//d) for n,d in row] for row in v],scale
    X,A=lattice(x)
    W,B=lattice(w)
    cols=list(zip(*W))
    sums=[sum(row) for row in W]
    def dot(u,v):return sum(a*b for a,b in zip(u,v))
    sizes=[dot(c,c) for c in cols]
    mass_sq=dot(sums,sums)
    # Squared margins at tolerance 10^-9. The common denominator includes ||w||².
    T=10**9
    y_num=[[dot(r,c) for c in cols] for r in X]
    C=A*B
    margins=[]
    for row in y_num:
        margins.append((C-T*abs(sum(row)-C),mass_sq))
        for v,den in zip(row,sizes):
            margins.extend([(C+T*v,den),(C+T*(C-v),den)])
    def feasible(n):
        # A displacement radius of n * 10^-18 in unconstrained feature space.
        return all(z>=0 and (10**18*z)**2 >= (n*T*A)**2*d for z,d in margins)
    lo,hi=0,10**18
    need(feasible(lo) and not feasible(hi),'radius bracket')
    while hi>lo+1:
        mid=(hi+lo)//2
        if feasible(mid):lo=mid
        else:hi=mid
    # Rational perturbation parallel to a negative class weight followed by
    # norm preservation. Bound the exact length and class score by squaring.
    L=4*10**6
    norm_sq=dot(X[i],X[i])
    Z=[L*B*x0-A*y0 for x0,y0 in zip(X[i],cols[j])]
    rz=dot(Z,Z)
    s=dot(Z,cols[j])
    need(s<0 and (10**6*s)**2*norm_sq>rz*C*C,'normalized score < -1e-6')
    # Displacement to a sphere-normalized point is at most twice the raw offset.
    need((10**6)**2*sizes[j] < (L*B)**2,'normalized displacement < 2e-6')
    probe=x[i]-w[:,j]/L
    q=probe*(np.linalg.norm(x[i])/np.linalg.norm(probe))
    cert=dict(radius_lower_e18=lo,radius_upper_exclusive_e18=hi,denominator=10**18,normalized_counterexample_l2_upper=2e-6,normalized_counterexample_score_upper=-1e-6,approx_distance=float(np.linalg.norm(q-x[i])),approx_score=float(q@w[:,j]),coefficient_denominator=L)
    rec=a[16867]['body']['record']
    loc={k:dict(query=row['query']['hits'],older=row['older']['hits'],bad_query=row['query']['violated_rows'],bad_older=row['older']['violated_rows']) for k,row in dict(initial=rec['before'],**rec['editors']).items()}
    return dict(exact=cert,shapes=shapes,archive_sha256=sha(raw),weight_relation_error=err,delta_norm=float(np.linalg.norm(dx)),support_rank=int(np.linalg.matrix_rank(x)),min_score=float(y.min()),max_score=float(y.max()),mass_error=err_sum,absolute_tolerance=tol,radius_nonnegative=float(lower.min()),radius_upper=float(upper.min()),radius_mass=radius_mass,radius_combined=radius,support_max_feature_norm=float(np.linalg.norm(x,axis=1).max()),support_i=i,column=j,synthetic_displacement=float(np.linalg.norm(z-x[i])),synthetic_score=witness,holdout_report_only=loc,query=rec['query_n'],older=rec['older_n'])

def summarize(d):
    n=len(d)
    better=sum(q<0 for q in d)
    worse=sum(q>0 for q in d)
    m=better+worse
    p=min(1,2*sum(comb(m,r) for r in range(min(better,worse)+1))/2**m)
    loo=[fmean(d[:i]+d[i+1:]) for i in range(n)]
    return dict(mean=fmean(d),neg=better,pos=worse,sign_two_sided=p,leave_one=[min(loo),max(loo)])
def width(a):
    runs={}
    for i in (15364,15365,15366):
        for u in a[i]['results']:
            label=a[i]['size']+'_'+u['arm']
            arm=runs.setdefault(label,{})
            need(u['book'] not in arm,'book duplicate')
            arm[u['book']]=u
    ref=runs['0.1B_fixed']
    need(len(ref)==21 and len(runs)==5,'book counts')
    out={}
    for name,r in runs.items():
        need(r.keys()==ref.keys(),'same book set')
        m=a[15363][name]
        if name.endswith('_fixed'):
            need(all(r[b]['inputs']==ref[b]['inputs'] and r[b]['losses']['rule']==ref[b]['losses']['rule'] for b in ref),'fixed rule')
        diff=[r[b]['losses']['readout']-r[b]['losses']['rule'] for b in ref]
        comp=summarize(diff)
        need(abs(comp['mean']-m['against_rule']['mean'])<1e-12 and comp['neg']==m['against_rule']['win'],'matched within run')
        h=dict(readout=fmean(t['losses']['readout'] for t in r.values()),rule=fmean(t['losses']['rule'] for t in r.values()),readout_minus_rule=comp,readout_hits=sum(t['top']['readout'] for t in r.values()),rule_hits=sum(t['top']['rule'] for t in r.values()))
        need(abs(h['readout']-m['nll'])<1e-12 and abs(h['rule']-m['rule'])<1e-12,'means')
        if name.endswith('_native'):
            fixed=runs[name.replace('_native','_fixed')]
            delta={k:[r[b]['losses'][k]-fixed[b]['losses'][k] for b in ref] for k in ('readout','rule')}
            h['readout_growth']=fmean(delta['readout'])
            h['rule_growth']=fmean(delta['rule'])
            h['readout_growth_minus_rule_growth']=summarize([v-w for v,w in zip(delta['readout'],delta['rule'])])
            h['fraction_reproduced_by_rule']=h['rule_growth']/h['readout_growth']
        out[name]=h
    return out
def signs(v):
    return sum(abs(sum(x*y for x,y in zip(v,s)))>=abs(sum(v))-1e-12 for s in product([-1,1],repeat=len(v)))/2**len(v)
def distill(a):
    fit=a[18103]
    need(set(fit)==set(a[18111]['direct_kkt_max_per_fit']) and len(fit)==5,'fits')
    need(a[18106]['original_protocol']==a[18102]['protocol_sha256'],'source protocol')
    losses={name:[q['arms'][name]['teacher_loss'] for q in fit.values()] for name in ('KEEP','DIRECT','PGD')}
    need(a[18110]['actual_worlds']==a[18104]['hard_replay_counts']['own_graphs']==a[18111]['worlds']==160,'worlds')
    result={'fits':5,'teacher_loss_mean':{k:fmean(v) for k,v in losses.items()},
            'teacher_strict_direct_best':sum(t<min(u,v) for t,u,v in zip(losses['DIRECT'],losses['KEEP'],losses['PGD']))}
    for domain,v in a[18110]['domains'].items():
        d=v['DIRECT']['fit_deltas']
        q=v['PGD']['fit_deltas']
        both=[s-t for s,t in zip(d,q)]
        sep=a[18110]['direct_vs_PGD'][domain]
        for x,cm,cp in [(d,v['DIRECT']['mean_delta'],v['DIRECT']['paired_2s_signflip']),(q,v['PGD']['mean_delta'],v['PGD']['paired_2s_signflip']),(both,sep['mean'],sep['paired_2s_signflip'])]:
            need(len(x)==5 and abs(fmean(x)-cm)<1e-12 and signs(x)==cp,'paired sign flips')
        result[domain]=dict(direct_minus_keep=fmean(d),direct_negative=sum(x<0 for x in d),direct_p=signs(d),pgd_minus_keep=fmean(q),direct_minus_pgd=fmean(both),direct_minus_pgd_p=signs(both),reported_direct_tail_failures=v['DIRECT']['tail_violations'])
    rows=a[18102]['rows']
    need(len(rows)==10 and len({(r['fit'],r['repeat']) for r in rows})==10,'paired sweeps')
    for row in rows:
        fast=row['results']['stop']
        full=row['results']['full']
        need(fast['canonical_model_sha256']==full['canonical_model_sha256'] and fast['objective']==full['objective'],'early stopping')
    result['separate_early_stop']={k:{v:sum(r['results'][k]['counters'][v] for r in rows) for v in ('objective_calls','complete_policy_DPs','gradient_calls')} for k in ('full','stop')}
    return result
def inherited(a):
    need(a[15079]['summary']['M1']['means']==a[15056]['M1']['means'],'summary alignment')
    report={}
    for i in (14754,14820,15079):
        m=a[i]['summary']['M1']
        z=m['means']
        report[i]={'local':z['local'],'vs_reset':z['local']-z['reset'],'vs_direct':z['local']-z['direct'],'reported_primary':m['primary']}
        for k in ['reset','direct']:
            need(abs(z['local']-z[k]-m['comparisons'][k]['mean'])<1e-12,'local contrasts')
    return dict(reported_M1_means_and_recomputed_differences=report,reported_blind_transfer_fails=sum(x['transfer']=='fail' for x in a[14790]['summaries'].values()),reported_same_sha_E2_pool_reset=len({a[14949]['edits'][k]['sha256'] for k in ('E2','pooled','reset')})==1)

def read_sample(cache):
    artifacts={**{v:int(k) for k,v in TAKE.items()},SHD:'SHD',CLIP:'CLIP'}
    digests={}
    rows={}
    for b,t in artifacts.items():
        raw=exact(cache/b,b)
        digests[b]=[len(raw),sha(raw)]
        if isinstance(t,int):
            rows[t]=json.loads(raw)
        elif t=='SHD':
            array=raw
        else:
            need(all(s in raw for s in [b'python3 -m unittest discover',b'python3 -O -m unittest discover',b'test_strict_validation.py']),'strict validation')
    return digests,dict(width=width(rows),teacher=distill(rows),local_history=inherited(rows),linear_support=shd(rows,array))
def execute(a):
    data=index(a.index,a.system)
    old,rank,groups=prior(data,a.root)
    seen,results=read_sample(a.cache)
    review={**old, **{b:'new_machine' for b in TAKE.values()}, SHD:'new_tensor',CLIP:'new_workflow'}
    need(len(review)==22184 and not set(old)&set(seen),'unique count')
    dest=a.out
    dest.mkdir(exist_ok=False,parents=True)
    byclass=defaultdict(Counter)
    bygroup=defaultdict(Counter)
    nextq=[]
    lines=[]
    new=[]
    for b,(c,tags,refs) in sorted(data.items()):
        state=review.get(b,'unverified')
        label,i=rank.get(b,('-',0))
        status=('prior' if b in old else 'new' if b in seen else 'unverified')
        byclass[c][status]+=1
        if label=='R':bygroup[groups[i]][status]+=1
        path,who=refs[0]
        row=[b,c,label,i,state,path,who[0]]
        # Full internal locator list remains private. Public outputs never include raw content.
        lines.append(pack(row)+b'\n')
        if b in seen:new.append([path,b,seen[b][0],who[0],label,i,seen[b][1]])
        if state!='unverified' or c not in ('machine_records','model_hint','tensor_container','documents','workflow_config'):continue
        if any(BLOCK.search(p) or SKIP.search(p) or '..' in P(p).parts or P(p).is_absolute() for p,t in refs):continue
        if label=='P' and (i>10415 or P(path).suffix.lower() not in ('.npz','.npy','.safetensors')):continue
        if c=='documents' or c=='workflow_config' or not path.endswith(('.json','.npz','.npy','.safetensors')):continue
        score=0
        if re.search('pretrain|distill|knowledge|causal|direct|stem|theta|edit|parameter.field|plasticity',path,re.I):score+=3
        if re.search('heldout|holdout|blind|adopt|evaluation|summary|score|report|ablat|transfer|counterfactual|residual|regress',P(path).name,re.I):score+=4
        if set(tags)&{'edit','cell','theta','pft'}:score+=1
        if re.search('manifest|sha|digest|hash|receipt|protocol|source|freeze|notes|warmup|fixture|sample|smoke',P(path).name,re.I):score-=2
        nextq.append([-score,label,i,path,b,who[0]])
    selected=[]
    limits=Counter()
    for score,label,i,p,b,t in sorted(nextq):
        family='/'.join(p.split('/')[:3 if p.startswith('tools/hcsn/') else 2])
        if limits[family,label]>=2:continue
        limits[family,label]+=1
        selected.append([p,b,0,t,label,i,-score])
        if len(selected)==80:break
    private={'ledger.jsonl':b''.join(lines),'priority.json':pack(selected)}
    report={'snapshot':PIN,'script_sha256':sha(Path(__file__).read_bytes()),'historical_index_sha256':INDEX,'counts':dict(total=len(data),prior=len(old),new=len(seen),remaining=len(data)-len(review),sample_bytes=sum(n for n,h in seen.values())),'by_category':dict(byclass),'machine_priority':dict(bygroup),'stages':dict(Counter(review.values())),'samples':sorted(new),'internal_queues':{k:sha(v) for k,v in private.items()},'results':results,
        'scope':'Path filter at 258 frozen tips, baseline-excluded, structural prior reviews and 27 selected rechecks. Not all historical commits. Rank zero means no queue identity. No downloaded code executed. Internal paths stay local.'}
    for k,v in private.items():out(dest/k,v)
    wire=json.dumps(report,indent=2,sort_keys=True,allow_nan=False).encode()+b'\n'
    out(dest/'history_remaining.json',wire)
    print('summary',sha(wire),len(wire),report['counts'],flush=True)
    print('categories',json.dumps(byclass,sort_keys=True))
    print('groups',json.dumps(bygroup,sort_keys=True))
    print(json.dumps({n:v for n,v in results.items() if n in ('linear_support','width','teacher','local_history')}))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('root','index','system','cache','out'):p.add_argument(k,type=Path)
    execute(p.parse_args())
