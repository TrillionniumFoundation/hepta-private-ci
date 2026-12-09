"""Outward reproduction of each new cluster from its physical arrays and raw decoder outputs."""
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
import hashlib,io,json,math,sys,tarfile,time
import torch
import numpy as np
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation

lo=Context(prec=45,rounding=ROUND_FLOOR);hi=Context(prec=45,rounding=ROUND_CEILING)
zero=(D(0),D(0));one=(D(1),D(1))
def rat(f):
    f=F(f);a,b=D(f.numerator),D(f.denominator)
    return (lo.divide(a,b),hi.divide(a,b))
def add(x,y):return lo.add(x[0],y[0]),hi.add(x[1],y[1])
def sub(x,y):return lo.subtract(x[0],y[1]),hi.subtract(x[1],y[0])
def prod(x,y):
    assert min(x[0],y[0])>=0
    return lo.multiply(x[0],y[0]),hi.multiply(x[1],y[1])
def div(x,y):
    assert x[0]>=0 and y[0]>0
    return lo.divide(x[0],y[1]),hi.divide(x[1],y[0])
def plus(seq):
    v=zero
    for x in seq:v=add(v,x)
    return v
def exp(x):
    # Decimal.exp is correctly nearest-rounded; adjacent endpoints cover each input and its rounding.
    return lo.next_minus(lo.exp(x[0])),hi.next_plus(hi.exp(x[1]))
def unit(x):return max(D(0),x[0]),min(D(1),x[1])
def scalar(x):
    v=D.from_float(float(x));return v,v
def soft(z):
    vals=[scalar(x) for x in z];m=max(v[0] for v in vals);ex=[exp(sub(v,(m,m))) for v in vals];den=plus(ex)
    return [unit(div(y,den)) for y in ex]
rates=(F(50),F(50,9),F(1,2))
factors=[[exp(rat(-r*j)) for r in rates] for j in range(3)]
@lru_cache(maxsize=35000)
def kernels(d):
    base=[exp(rat(-r*d)) for r in rates]
    return [div(plus(prod(v,y) for v,y in zip(base,row)),rat(3)) for row in factors]
def K(a,b):
    d=F()
    for k,s in [('image',255),('video',255),('audio',32767)]:
        assert a[k].shape==b[k].shape and a[k].size*(2*s)**2 < 2**63
        v=a[k].astype(np.int64)-b[k].astype(np.int64)
        d+=F(int(np.vdot(v.ravel(),v.ravel())),a[k].size*s*s)
    return kernels(d)
def weighted(x,y,k):
    x,y=unit(x),unit(y);u,v=unit(sub(one,x)),unit(sub(one,y))
    return plus(prod(prod(a,b),c) for a,b,c in [(x,y,k[0]),(x,v,k[1]),(u,y,k[1]),(u,v,k[2])])
def terminal(row,templates,weights):
    a,ps,c=row;cross=[];stopped=[];fee=rat(F(190-c,760))
    for t,w in zip(templates,weights):
        ks=K(a,t);pro=[p[int(j)] for p,j in zip(ps,t['text'])]
        cross.append(prod(w,weighted(*pro,ks)))
        zs=[div(one,add(add(one,v),fee)) for v in ks]
        stopped.append(prod(w,weighted(*pro,zs)))
    return plus(cross),plus(stopped)
def one_arm(samples,target,weights):
    a,p,c=samples[0];b,q,_=samples[1]
    matches=[plus(prod(u,v) for u,v in zip(x,y)) for x,y in zip(p,q)]
    pp=weighted(*matches,K(a,b))
    terms=[terminal(z,target,weights) for z in samples]
    # two independent samples: -2 E pair-to-target is minus the sum
    return sub(pp,add(terms[0][0],terms[1][0])),[v[1] for v in terms]
def G(z,b):return z/(1+b*z)
def T(z,u,b):return G(u,b)+(z-u)/(1+b*u)**2
def anchored(z,anchor,q):
    d,c=[(0,65),(3,140),(3,155)][q//3];b=F(d,16);u=F(anchor)
    lower=div(plus((rat(G(F(v[0]),b))[0],rat(G(F(v[1]),b))[1]) for v in z),rat(2))
    upper=div(plus((rat(T(F(v[0]),u,b))[0],rat(T(F(v[1]),u,b))[1]) for v in z),rat(2))
    return lower,upper
def ranges(q,anchor):
    d,c=[(0,65),(3,140),(3,155)][q//3];b=F(d,16);u=F(anchor);f=F(190-c,760)
    a,a1=1/(2+f),1/(1+f)
    return [G(a,b),G(a1,b),T(a,u,b),T(a1,u,b)]
def error(x,pair):
    f=F(x)
    return max(abs(f-F(v)) for v in pair)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(s,targets,shard,dest):
    torch.set_num_threads(1)
    folder=s/f'shard-{shard}';result=s/f'interval-shard-{shard}.json'
    frozen=read(s.parent/'encoder-trained-across-inputs-v1/trained/FROZEN-560-PREDICTIONS.json')
    eligible=[i for i,r in enumerate(frozen) if i%4==shard and r['choices']['encoder']!=4]
    posterior=read(targets/'POSTERIOR.json')['groups']
    templates=[read_observation(targets/f'templates/config-{i:03d}/media')[0] for i in range(64)]
    errs=[F()]*4;count=0;media=0;group_rows=[]
    names={'audio':'audio.wav','image':'image.png','video':'video.apng','text':'text.txt'}
    for i in eligible:
        gp=folder/f'group-{i:03d}.json';g=await_json(gp);n=g['allocation'];meta=g['archive']
        arc=gp.with_suffix('.tar.gz');assert digest(arc)==meta['sha256']
        packets={};keys=set();members=0;size=0
        with tarfile.open(arc,'r|gz') as tf:
            for m in tf:
                assert m.isfile() and m.name not in keys;keys.add(m.name);members+=1;size+=m.size
                if m.name=='SCIENTIFIC.json':
                    assert json.load(tf.extractfile(m))=={k:v for k,v in g.items() if k!='archive'};continue
                v=m.name.split('/')
                if len(v)<4 or not v[0].startswith('cluster-'):continue
                prefix=tuple(v[:3]);leaf='/'.join(v[3:])
                rec=packets.setdefault(prefix,{})
                if leaf in ('RAW_DECODER.pt','OBSERVATION.npz','PATH.json'):
                    rec[leaf]=tf.extractfile(m).read()
                elif leaf in ['media/'+nm for nm in names.values()]:
                    rec[leaf]=hashlib.sha256(tf.extractfile(m).read()).hexdigest()
        assert members==meta['members'] and size==meta['raw_bytes'] and len(packets)==n*4
        group=posterior[i];assert group['input_mass']==g['weight'] and n==g['allocation']==len(g['clusters'])
        ts=[templates[z['representative_config_id']] for z in group['observable_law']]
        ws=[rat(F(*map(int,z['weight']))) for z in group['observable_law']]
        a,b=[ranges(q,u) for q,u in zip(g['options'],g['anchors'])]
        true_ranges=[(F(-3),F(3)),(b[0]-a[3],b[1]-a[2]),(b[2]-a[1],b[3]-a[0])]
        for (l,u),(a0,b0) in zip(g['ranges'],true_ranges):
            assert F(l)-F(1,10**10)<=a0<=b0<=F(u)+F(1,10**10)
        gr=[F()]*4
        for j,item in enumerate(g['clusters']):
            arms=[];seeds=[None,None]
            for ai,arm in enumerate(['original','encoder']):
                samples=[]
                for k in range(2):
                    x=packets[f'cluster-{j:04d}',f'rep-{k}',arm];r=json.loads(x['PATH.json'])
                    if ai:assert r['owned_streams']==seeds[k]
                    else:seeds[k]=r['owned_streams']
                    for key,nm in names.items():assert x['media/'+nm]==r['media_sha256'][key];media+=1
                    assert hashlib.sha256(x['OBSERVATION.npz']).hexdigest()==r['observation_npz_sha256']
                    assert hashlib.sha256(x['RAW_DECODER.pt']).hexdigest()==r['decoder']['file_sha256']
                    with np.load(io.BytesIO(x['OBSERVATION.npz']),allow_pickle=False) as ds:obs={name:ds[name] for name in ds.files}
                    logits=torch.load(io.BytesIO(x['RAW_DECODER.pt']),map_location='cpu',weights_only=True)['text']
                    pp=[soft(z.numpy().ravel()) for z in logits]
                    samples.append((obs,pp,r['service_account']['spent_service_credits']))
                risk,z=one_arm(samples,ts,ws);l,u=anchored(z,g['anchors'][ai],g['options'][ai])
                gr[3]=max(gr[3],*(error(k0,v) for k0,v in zip(item['z'][ai],z)))
                arms.append((risk,l,u))
            assert seeds[0]!=seeds[1]
            lower=sub(arms[1][1],arms[0][2]);upper=sub(arms[1][2],arms[0][1]);rd=sub(arms[1][0],arms[0][0])
            for k,(name,bnd) in enumerate(zip(('R','inverse_lower','inverse_upper'),(rd,lower,upper))):
                gr[k]=max(gr[k],error(item[name],bnd))
        count+=n;errs=[max(x,y) for x,y in zip(errs,gr)]
        group_rows.append([i,n,[str(v) for v in gr]])
        if len(group_rows)%12==0:print('interval original groups/clusters',shard,len(group_rows),count,flush=True)
    original=await_json(folder/'RESULT.json')
    assert original['clusters']==count and original['paths']==4*count and len(original['groups'])==len(group_rows)
    record={'shard':shard,'clusters':count,'physical_media_verified':media,'maximum_absolute_errors_as_exact_fractions':[str(v) for v in errs],
        'maximum_absolute_errors':[float(v) for v in errs],'certified_ranges_all_groups':True,'groupwise_errors':group_rows}
    with dest.open('x') as f:json.dump(record,f,indent=2);f.write('\n')
    print(shard,count,media,record['maximum_absolute_errors'],flush=True)
def read(p):return json.loads(p.read_bytes())
def await_json(p):
    for wait in range(1440):
        try:return read(p)
        except (FileNotFoundError,json.JSONDecodeError):time.sleep(5)
    raise TimeoutError(p)
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
