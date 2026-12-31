"""Give the recurrent lane an explicit validity output. First event must abstain."""
from pathlib import Path
import numpy as np
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import meta_hybrid as q
from meta_hybrid import need,h,U,G,CARRIER

def add_ready(child):
    key='heads.PRED.'
    child.w[key+'weight'][1]=0.
    child.w[key+'weight'][1,CARRIER]=1/G
    child.w[key+'bias'][1]=-.25

def read(child,words):
    bits=(words[:,:,None]>>np.arange(U))&1
    x=np.zeros((*words.shape,32),'f4')
    x[:,:,:U]=(2*bits-1)/np.sqrt(U)
    out=[]
    valid=[]
    for j in range(0,len(words),max(1,384//words.shape[1])):
        z=h.m.dense_history(child.w,child.cfg,x[j:j+max(1,384//words.shape[1])])
        def head(name):
            return z@child.w['heads.'+name+'.weight'].T+child.w['heads.'+name+'.bias']
        pred=head('PRED')
        valid.append(pred[:,:,1].copy())
        out.append(np.concatenate([head('MEM'),pred[:,:,:1]],axis=2))
    y,v=np.concatenate(out),np.concatenate(valid)
    present=(v>0)&(abs(y)>.01).all(2)
    word=np.where(present,(y>0).astype(int)@(1<<np.arange(U)),-1)
    truth=np.c_[np.full(len(words),-1),words[:,:-1]]
    signed=y[:,1:]*(2*bits[:,:-1]-1)
    return word,dict(rows=len(words),frames=int(words.size),initial_false=int(present[:,0].sum()),
        first_valid_max=float(v[:,0].max()),later_valid_min=float(v[:,1:].min()),
        skipped=int((~present[:,1:]).sum()),wrong=int((word!=truth).sum()),
        unmasked_false=int(np.all(abs(y[:,0])>.01,1).sum()),signed_min=float(signed.min()),
        errors_by_age=[int((word[:,k]!=truth[:,k]).sum()) for k in range(1,min(9,words.shape[1]))])

def run(root,final,doc,full):
    np.seterr(over='raise',invalid='raise')
    original,trace,table,ref=q.base(root,final)
    child,_=q.program(original)
    template=child.digest()
    need(template==h.frozen('meta_hybrid.json')['pin'],'template')
    add_ready(child)
    pin=child.digest()
    got,err,x=h.read(child)
    need(q.bits(x,ref)==0 and np.array_equal(got,table) and child.actions()==trace['act'],'old')
    cold=x@child.w['heads.PRED.weight'][1]+child.w['heads.PRED.bias'][1]
    need((cold<0).all(),'cold')
    i,j=np.indices((32,32)).reshape(2,-1)
    trial=np.stack([i,j,(i+j)%32,(3*i+j)%32],1)
    rng=np.random.default_rng(318)
    stream=rng.integers(0,32,(12,101))
    area=['AF','AS','EU','NA','OC','SA']
    cards=np.array([[*map(lambda c:ord(c)-65,country+money),area.index(region),31]
                    for _,country,region,money in doc['rows']])
    tests={}
    for name,words in dict(pairs=trial,stream=stream,cards=cards).items():
        _,tests[name]=read(child,words)
        print(name,tests[name],file=sys.stderr,flush=True)
    if full:
        trip=np.indices((32,32,32)).reshape(3,-1).T
        _,tests['triples']=read(child,trip)
    need(child.digest()==pin,'immutable')
    k='heads.PRED.'
    child.w[k+'weight'][1]=original.w[k+'weight'][1]
    child.w[k+'bias'][1]=original.w[k+'bias'][1]
    need(child.digest()==template,'retract')
    return dict(parent=template,valid=pin,old_max=float(cold.max()),old_count=len(cold),error=err,
          tests=tests,retracted=True)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),json.load(sys.stdin),'--all' in sys.argv),sort_keys=True))
