"""Combine the six-generation checkpoint, its old field interfaces and a live 5-bit history lane."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import SOURCE,VM,h,need,event_checks,counter,bits
from tools.hcsn.grounded_stem_20261230 import scale_replay as r
from hashlib import sha256
import numpy as np
CARRIER=1016
WRITE=np.arange(1008,1013)
DSTAR=np.float32(-.012200742)
U=5
G=256.
AMP=32.

def base(weights,final):
    z=h.frozen('meta_physical.json')
    pin=z['rounds'][-1]['final']
    a=np.memmap(final,dtype='<f4',mode='r')
    need(len(a)==100824092 and sha256(a).hexdigest()==pin,'stream')
    tile=a[3182592:4231168].reshape(1024,1024)[:1017,7:].T
    need(np.all(tile==np.rint(tile)),'integer')
    bank=h.m.Bank(weights,h.SCALE,tile.astype(np.int64))
    need(bank.digest()==pin and bank.actions()==z['act'],'physical')
    reference,err,prior=h.read(bank)
    need(np.array_equal(reference,tile),'mother')
    return bank,z,reference,prior

def program(bank):
    cfg=bank.cfg
    child=h.fork(bank)
    S=cfg.effective_residual_scale
    p=child.w['input_projection.weight'].astype(np.float64)
    pp=p.copy()
    pp[np.r_[WRITE,CARRIER]]=0
    inv=np.linalg.solve(pp.T@pp,pp.T)
    need(np.max(abs(inv@p-np.eye(32)))<1e-10,'projection')
    def reset(k):
        tag=f'blocks.{k}.'
        for name,orig in list(child.w.items()):
            if name.startswith(tag):
                need('.out.' not in name or not np.any(orig),'residual')
                child.w[name]=np.zeros_like(orig)
        return {name[len(tag):]:v for name,v in child.w.items() if name.startswith(tag)}
    a,b=reset(1),reset(2)
    response=r.flow(np.full((1,64,1),DSTAR,dtype='f4'),np.full((1,64,1),10,dtype='f4'))
    f=6*(response[0,:,0]-.375)
    need(f[0]==0 and f[-1]<-.6,'cold')
    a['drive.bias'][0]=DSTAR
    a['time.bias'][0]=10
    a['out.weight'][CARRIER,0]=G/(.5*S*f[-1])
    norm=np.sqrt((G**2+16)/1024+cfg.rms_eps)
    for j,sign in enumerate([1,-1]):
        ids=np.arange(U)+j*U
        b['drive.weight'][ids]=sign*2*norm*np.sqrt(U)*inv[:U]
        b['time.bias'][ids]=10
        b['gate.weight'][ids,CARRIER]=2.5
        b['gate.bias'][ids]=-62
        b['out.weight'][WRITE,ids]=sign*AMP/(6*S)
    read=(np.eye(1024)[WRITE]-p[WRITE]@inv)/AMP-.26*np.sqrt(U)*inv[:U]
    # Only a separate MEM head and the first PRED coordinate are repurposed.
    for name,lo,hi in [('MEM',0,4),('PRED',4,5)]:
        for suffix in ['weight','bias']:
            key='heads.'+name+'.'+suffix
            child.w[key]=child.w[key].copy()
            child.w[key][:hi-lo]=read[lo:hi] if suffix=='weight' else 0.
    return child,f

def values(child,word):
    a=(np.array(word,dtype=np.int32)[:,:,None]>>np.arange(5))&1
    x=np.zeros((*a.shape[:2],32),dtype='f4')
    x[:,:,:5]=(2*a-1)/np.sqrt(U)
    y=np.concatenate([h.m.dense_history(child.w,child.cfg,x[i:i+4]) for i in range(0,len(x),4)])
    def head(name):
        k='heads.'+name+'.'
        return y@child.w[k+'weight'].T+child.w[k+'bias']
    out=np.concatenate([head('MEM'),head('PRED')[:,:,:1]],2)
    need(np.isfinite(out).all(),'finite')
    return out

def assess(child,x,warm):
    padded=np.c_[np.full((len(x),warm),31,np.int32),x]
    raw=values(child,padded)[:,warm+1:]
    expected=x[:,:-1]
    pred=(raw>0).astype(np.int32)@(1<<np.arange(U))
    target=2*((expected[:,:,None]>>np.arange(5))&1)-1
    return pred,dict(total=int(expected.size),wrong=int((expected!=pred).sum()),
        aliases=int((abs(raw)<=.01).any(2).sum()),min=float((target*raw).min()),
        changed=int((x[:,:-1]!=x[:,1:]).sum()),current=int(((x[:,:-1]!=x[:,1:])&(pred==x[:,1:])).sum()))

def run(root,final,doc):
    np.seterr(over='raise',invalid='raise')
    original,trace,table,ref=base(root,final)
    active,pulse=program(original)
    got,err,x=h.read(active)
    drift=bits(x,ref)
    need(np.array_equal(got,table) and active.actions()==trace['act'],'cold')
    need(event_checks(got)==trace['events'],'draft')
    slices={k:slice(lo,lo+96) for k,(lo,_) in trace['lanes'].items()}
    replay=counter({'meta':got},slices)
    for k in slices:
        record=trace['rounds'][3 if k.startswith('jp') else 5]['results'][k]['q']
        need(replay['q32']['meta_'+k]==record,'life')
    pin=active.digest()
    summary=dict(parent=original.digest(),pin=pin,act=active.actions(),cold_f32_drift=drift,
       cold_error=err,count=table.size,pulse=pulse[:24].tolist(),
       forecasts=len(slices)*32*2,graph=replay['graph'],draft=event_checks(got),old_integer_drift=0,
       changed=sum(int((v!=original.w[k]).sum()) for k,v in active.w.items()))
    print('cold',drift,err,pin,file=sys.stderr,flush=True)
    i=np.arange(32)
    pairs=np.stack([i,np.full_like(i,12)],1)
    stream=np.random.default_rng(740).integers(0,32,(12,99))
    seen=set()
    for j in range(32):
        for k in range(32):
            seen.add((j,k))
    coverage=np.array([[j,k] for j,k in sorted(seen)]).reshape(32,64)
    # The unmodified sequence and every adjacent pair at one or more positions.
    regions=['AF','AS','EU','NA','OC','SA']
    cards=np.array([[*map(lambda c:ord(c)-65,country+money),regions.index(area),31]
                    for _,country,area,money in doc['rows']])
    need(cards.shape==(23,7),'cards')
    trials={}
    for name,q in dict(pairs=pairs,stream=stream,transitions=coverage,cards=cards).items():
        y,t=assess(active,q,24)
        t['correct_sequences']=int((y==q[:,:-1]).all(1).sum())
        trials[name]=t
    summary.update(trials=trials,unprepared=assess(active,stream,0)[1])
    saved=active.w['blocks.1.out.weight'][CARRIER,0]
    active.w['blocks.1.out.weight'][CARRIER,0]=0
    summary['ablated']=assess(active,pairs,24)[1]
    active.w['blocks.1.out.weight'][CARRIER,0]=saved
    need(active.digest()==pin and original.digest()==trace['rounds'][-1]['final'],'undo')
    SOURCE.check()
    return summary

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),json.load(sys.stdin)),sort_keys=True))
