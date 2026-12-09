"""Outward reproduction of each new cluster from its physical arrays and raw decoder outputs."""
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
import csv,hashlib,io,json,math,os,sys,tarfile,time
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
from collections import Counter
from PIL import Image
import re,wave
NAMES={'audio':'audio.wav','image':'image.png','video':'video.apng','text':'text.txt'}
def decoded(k,blob):
    if k=='text':
        v=re.fullmatch(rb'action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n',blob);assert v
        return np.array([int(q) for q in v.groups()])
    if k=='audio':
        with wave.open(io.BytesIO(blob),'rb') as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,2048,1024)
            return np.frombuffer(w.readframes(1024),'<i2')
    with Image.open(io.BytesIO(blob)) as im:
        assert im.format=='PNG' and im.mode=='RGB'
        if k=='image':return np.asarray(im).copy().transpose(2,0,1)
        frames=[]
        for j in range(im.n_frames):
            im.seek(j);n=im.info['duration']/120;assert n==int(n)>0
            frames.extend([np.asarray(im.convert('RGB')).copy().transpose(2,0,1)]*int(n))
        assert len(frames)==4
        return np.stack(frames)
def read(p):return json.loads(p.read_bytes())
def await_json(p):
    for _ in range(2000):
        try:return read(p)
        except (FileNotFoundError,json.JSONDecodeError):time.sleep(5)
    raise TimeoutError(p)
def go(study,dataset,i,out):
    torch.set_num_threads(1)
    groups=read(dataset/'POSTERIOR.json')['groups']
    tab=[read_observation(dataset/f'templates/config-{k:03d}/media')[0] for k in range(64)]
    sem=read(study.parent/'encoder-trained-across-inputs-v1/trained/FROZEN-560-PREDICTIONS.json')
    counts=[math.ceil(4096*F(*map(int,g['input_mass']))) for g in groups]
    costs=[n*(16+len(g['observable_law'])) for n,g in zip(counts,groups)]
    loads=[0]*4;allocation={}
    for j in sorted(range(560),key=lambda j:(-costs[j],j)):
        light=loads.index(min(loads));allocation[j]=light;loads[light]+=costs[j]
    @lru_cache(maxsize=4096)
    def tt(k,l):return K(tab[k],tab[l])[int(np.count_nonzero(tab[k]['text']!=tab[l]['text']))]
    sp=Path(os.environ['STRICT_410_ROOT'])/'strict410-learned-codebook-evaluation-v1/ALL_3280_SCORES.csv'
    with sp.open() as f:keep={int(r['index']):F(r['prior']) for r in csv.DictReader(f) if (r['codebook'],r['arm'])==('train','learned_distribution')}
    assert len(keep)==410 and sum(keep.values())==F(2617,6000)
    records=[];results=[];media=0;clusters=0;err=F();folder=study/f'shard-{i}'
    for ix,group in enumerate(groups):
        if allocation[ix]!=i or ix in keep:continue
        row=await_json(folder/f'group-{ix:03d}.json');arc=folder/f'group-{ix:03d}.tar.gz'
        assert counts[ix]==row['n'] and row['prior']==group['input_mass'] and row['option']==sem[ix]['choices']['encoder']
        assert row['public_sha256']==group['public_sha256']
        assert digest(arc)==row['archive']['sha256']
        stored={};seen=set();members=0;bytes0=0
        with tarfile.open(arc,'r|gz') as tf:
            for m in tf:
                assert m.isfile() and m.name not in seen;seen.add(m.name);members+=1;bytes0+=m.size
                if m.name=='SCIENTIFIC.json':
                    assert json.load(tf.extractfile(m))=={k:v for k,v in row.items() if k!='archive'};continue
                a=m.name.split('/')
                if len(a)<3 or not a[0].startswith('cluster-'):continue
                key=(int(a[0].split('-')[1]),int(a[1].split('-')[1]));item='/'.join(a[2:])
                if item in ['RAW_DECODER.pt','PATH.json','OBSERVATION.npz',*['media/'+nm for nm in NAMES.values()]]:
                    stored.setdefault(key,{})[item]=tf.extractfile(m).read()
        assert (members,bytes0)==(row['archive']['members'],row['archive']['raw_bytes']) and len(stored)==2*row['n']
        ids=[g['representative_config_id'] for g in group['observable_law']];ws=[rat(F(*map(int,g['weight']))) for g in group['observable_law']]
        off=plus(prod(prod(wa,wb),tt(min(a,b),max(a,b))) for a,wa in zip(ids,ws) for b,wb in zip(ids,ws))
        data=[];max_error=F()
        for j,reported,_ in row['scores']:
            rec=[]
            for h in (0,1):
                r=stored[j,h];path=json.loads(r['PATH.json']);obs={}
                with np.load(io.BytesIO(r['OBSERVATION.npz']),allow_pickle=False) as zz:
                    for k,nm in NAMES.items():
                        bb=r['media/'+nm];assert hashlib.sha256(bb).hexdigest()==path['media_sha256'][k]
                        obs[k]=decoded(k,bb)
                        assert np.array_equal(zz[k],obs[k]);media+=1
                assert hashlib.sha256(r['RAW_DECODER.pt']).hexdigest()==path['decoder']['file_sha256']
                assert hashlib.sha256(r['OBSERVATION.npz']).hexdigest()==path['observation_npz_sha256']
                ps=torch.load(io.BytesIO(r['RAW_DECODER.pt']),map_location='cpu',weights_only=True)['text']
                rec.append((obs,[soft(t.numpy().ravel()) for t in ps],path['service_account']['spent_service_credits']))
            rpart,zpart=one_arm(rec,[tab[k] for k in ids],ws);val=add(rpart,off)
            data.append([j,[str(t) for t in val],[[str(t) for t in u] for u in zpart]])
            assert F(-1,2)<=F(val[0]) and F(val[1])<=2
            max_error=max(max_error,error(reported,val));clusters+=1
        old=read(study.parent/'encoder-trained-across-inputs-v1/fresh-deployed'/f'group-{ix:03d}.json')
        records.append({'i':ix,'public_sha256':row['public_sha256'],'option':row['option'],'mass':row['prior'],'risk_center':row['center'],'old_encoder_scores':old['scores']['encoder'],'archive_sha256':row['archive']['sha256'],'data':data})
        err=max(err,max_error);results.append([ix,row['n'],str(max_error)])
        if len(results)%35==0:print('verified groups',i,len(results),flush=True)
    end=await_json(folder/'RESULT.json');assert end['clusters']>=clusters and 8*clusters==media
    result={'shard':i,'clusters':clusters,'decoded_media':media,'maximum_absolute_error':str(err),'group_errors':results,'records':records}
    with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print('verified',i,clusters,media,float(err),flush=True)
if __name__=='__main__':go(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
