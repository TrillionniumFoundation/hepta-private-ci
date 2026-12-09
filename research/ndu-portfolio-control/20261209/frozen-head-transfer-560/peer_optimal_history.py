"""Independent repricing from physical media and the two sampled histories."""
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
import hashlib, io, json, math, re, sys, wave
import numpy as np
from PIL import Image
MODES=('image','audio','video','text')
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def kernel(a,b):
    d=Q()
    for m,s in [('audio',32767),('video',255),('image',255)]:
        x=np.subtract(a[m],b[m],dtype=np.int64).ravel()
        d+=Q(int(x@x),len(x)*s*s)
    return [math.fsum(math.exp(-float(c*(d+n))) for c in (Q(50),Q(50,9),Q(1,2)))/3 for n in range(3)]
def mix(k,p,q):
    return math.fsum((k[0]*p*q,k[1]*(1-p)*q,k[1]*p*(1-q),k[2]*(1-p)*(1-q)))
def G(v,n):return v/(1+n*v/16)
def W(h0,h1,z):
    d=len(h0);assert d==len(h1) and d in (0,3)
    k=next((j for j in range(d) if h0[j]!=h1[j]),d)
    if k==d:return G(math.fsum(z)/2,d)
    assert h0[k][0]==h1[k][0]
    return G(math.fsum(G(v,d-k-1) for v in z)/2,k+1)
def measure(rows,targets,weights,tt):
    (a,p,h0,c0),(b,q,h1,c1)=rows;assert c0==c1
    ab=kernel(a,b);s0=ab[int(np.count_nonzero(a['text']!=b['text']))]
    s1=mix(ab,*(math.fsum(float(u)*float(v) for u,v in zip(x,y,strict=True)) for x,y in zip(p,q,strict=True)))
    levels=[[],[],[],[]]
    for ob,ps,h,c in rows:
        terms=[[],[],[],[]]
        for t,w in zip(targets,weights,strict=True):
            ks=kernel(ob,t);a0,b0=map(int,t['text']);n=int(np.count_nonzero(ob['text']!=t['text']))
            pp=(float(ps[0][a0]),float(ps[1][b0]));inv=[1/(1+k+(190-c)/760) for k in ks]
            for arr,v in zip(terms,[ks[n],mix(ks,*pp),inv[n],mix(inv,*pp)]):arr.append(w*v)
        for l,ts in zip(levels,terms):l.append(math.fsum(ts))
    tr,tb=math.fsum(levels[0])/2,math.fsum(levels[1])/2
    return {'Kself_raw':s0,'Kself_RB':s1,'Ktarget_raw':tr,'Ktarget_RB':tb,'Ktt':tt,'R_U':tt+s0-2*tr,'R_RB':tt+s1-2*tb,'W_plugin':W(h0,h1,levels[2]),'W_RB_plugin':W(h0,h1,levels[3]),'credits':c0}
def audit(root,output):
    post=read(root/'POSTERIOR.json')['groups'];tarids=read(root/'TARGETS.json')
    assert len(post)==560 and len(tarids)==64 and sha((root/'PLAN.json').read_bytes())=='bb6b8ee6f2b0b19f35426ace7a0e54d558a1281925a00f75bbe5323a70fde870'
    @lru_cache(maxsize=1536)
    def decode(m,digest):
        blob=(root/'media'/digest).read_bytes();assert sha(blob)==digest
        data=io.BytesIO(blob)
        if m=='text':
            k=re.fullmatch(rb'action=(\d+);sound=(\d+)\n',blob);assert k
            return np.array([int(v) for v in k.groups()])
        if m=='audio':
            with wave.open(data,'rb') as w:
                assert (w.getnframes(),w.getsampwidth(),w.getnchannels(),w.getframerate())==(1024,2,1,2048)
                return np.frombuffer(w.readframes(1024),'<i2')
        with Image.open(data) as img:
            assert img.format=='PNG' and img.mode=='RGB' and img.size==(16,16)
            if m=='image':return np.asarray(img).transpose(2,0,1).copy()
            fs=[]
            for j in range(img.n_frames):
                img.seek(j);a=np.asarray(img.convert('RGB')).transpose(2,0,1).copy()
                n=img.info['duration']/120;assert int(n)==n and n>0
                fs.extend([a]*int(n))
            assert len(fs)==4
            return np.stack(fs)
    targets=[{m:decode(m,t[m]) for m in MODES} for t in tarids]
    with np.load(root/'targets.npz',allow_pickle=False) as a:
        for m in MODES:assert np.array_equal(a[m],np.stack([t[m] for t in targets]))
    @lru_cache(maxsize=None)
    def tk(i,j):
        a,b=targets[i],targets[j]
        return kernel(a,b)[int(np.count_nonzero(a['text']!=b['text']))]
    arms=('original','encoder');variants=('one','seven_eighths')
    aggregate={};rows=[];mass=Q();max_original=0.;npaths=0
    for i,g in enumerate(post):
        leaf=root/'groups'/f'group-{i:03d}';pin=read(leaf/'ORIGINS.json');cp=root/'original-index'/f'group-{i:03d}.json';rr=read(cp)
        assert pin['group']==i and sha(cp.read_bytes())==pin['old_result_sha256'] and len(pin['paths'])==8
        assert pin['archive_sha256']==rr['archive']['sha256'] and sha((leaf/'TERMINALS.npz').read_bytes())==pin['arrays_sha256']
        inp=Q(*map(int,g['input_mass']));mass+=inp;w=float(inp)
        ids=[v['representative_config_id'] for v in g['observable_law']]
        ws=[float(Q(*map(int,v['weight']))) for v in g['observable_law']]
        tt=math.fsum(x*y*tk(min(a,b),max(a,b)) for a,x in zip(ids,ws) for b,y in zip(ids,ws))
        cells={};paths={}
        with np.load(leaf/'TERMINALS.npz',allow_pickle=False) as z:
            for p in pin['paths']:
                arm=p['arm'];j=p['rep']
                if arm not in arms:continue
                ref=p['old_media'];new=p['new_media'];pref=arm+'_'+str(j)
                assert all(ref[m]==new[m] for m in ('image','video','text'))
                probs=[z[pref+'_p'+str(k)].reshape(-1) for k in (0,1)]
                assert all(abs(float(np.sum(v))-1)<2e-13 and float(v.min())>=0 for v in probs)
                for tag,hs in zip(variants,[ref,new]):
                    obs={m:decode(m,hs[m]) for m in MODES}
                    for m in MODES:
                        key=pref+('_'+tag if m=='audio' else '')+'_'+m
                        assert np.array_equal(obs[m],z[key])
                    paths[arm,tag,j]=(obs,probs,p['history'],p['credits'])
                npaths+=1
            for arm in arms:
                for tag in variants:
                    key=arm+'/'+tag
                    res=measure([paths[arm,tag,j] for j in (0,1)],[targets[j] for j in ids],ws,tt)
                    if tag=='one':
                        old=rr['scores'][arm]
                        max_original=max(max_original,abs(res['R_U']-old['R_U']),abs(res['R_RB']-old['R_RB']),abs(res['W_plugin']-1/old['U_plugin']),abs(res['W_RB_plugin']-1/old['U_RB_plugin']))
                    cells[key]=res
                    for k,v in res.items():aggregate.setdefault(key,{}).setdefault(k,[]).append(w*v)
        rows.append({'i':i,'prior':str(inp),'scores':cells})
    assert mass==1 and npaths==2240 and max_original<3e-13
    agg={key:{k:math.fsum(v) for k,v in m.items()} for key,m in aggregate.items()}
    for r in agg.values():r['U_plugin']=1/r['W_plugin'];r['U_RB_plugin']=1/r['W_RB_plugin']
    out={'source_sha256':sha(Path(__file__).read_bytes()),'native_receipt':sha((root/'RESULT.json').read_bytes()),'paths':npaths,'reconstructed_bundles':2*npaths,'max_original_deviation':max_original,'aggregates':agg}
    output.mkdir(exist_ok=False)
    (output/'GROUPS.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
    out['per_group_sha256']=sha((output/'GROUPS.json').read_bytes())
    (output/'RESULT.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out))
if __name__=='__main__':
    audit(Path(sys.argv[1]),Path(sys.argv[2]))
