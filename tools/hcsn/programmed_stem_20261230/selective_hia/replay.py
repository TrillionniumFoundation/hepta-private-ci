"""Read actual parent and child scores, then compare two HIA Core programs to the matrix rule."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'selective_edit'),str(HERE.parent)]
import measure as M
from gate import agree,high,require


def encode(p,q,t):
    def votes(scores,limits):
        v=agree([high(row,tau) for row,tau in zip(scores,limits,strict=True)])
        return np.where(v>=0,1<<np.maximum(0,v),0)
    bits=1<<np.arange(10)
    d=[((u.max(1,keepdims=True)-u)>tau)@bits for u,tau in zip(p,t,strict=True)]
    return np.stack([votes(p,[0]*3),votes(q,t),*d],1).astype('<u4')


def cases(weights,data):
    heads,profile=M.build(weights)
    require(M.encoded(profile)==M.raw,'weights')
    original=M.fuse
    seen=[]
    def traced(p,q,t):
        result=original(p,q,t)
        if len(t)==3:
            x=encode(p,q,t)
            y=result['selective']
            seen.append(np.column_stack((x,np.where(y>=0,1<<np.maximum(y,0),0))).astype('<u4'))
        return result
    try:
        M.fuse=traced
        out=M.trial(heads,profile,data)
    finally:
        M.fuse=original
    require(out['summary']==json.loads((M.HERE/'RESULTS.json').read_bytes())['summary'],'replay')
    return np.vstack(seen)


def core(program,rows):
    fn=program['functions'][0]
    state=dict(zip((p['name'] for p in fn['params']),rows.T,strict=True))
    block=fn['blocks'][0]
    for row in block['ops']:
        args=[state[v] for v in row['args']]
        op=row['op']
        if op=='const':
            res=np.uint32(row['attrs']['value'])
        else:
            res={'bit.or':np.bitwise_or,'compare.eq':np.equal,'select':np.where}[op](*args)
        key=row['out'][0]['name']
        require(key not in state,'SSA')
        state[key]=res
    return state[block['term']['values'][0]]

def run(weights,data):
    table=cases(weights,data)
    require(table.shape==(10200,6),'all cases')
    x=table[:,:5]
    truth=table[:,5]
    require(np.all((x[:,:2] & (x[:,:2]-np.uint32(1)))==0) and x.max()<=1023,'masks')
    require(np.all((x[:,0]==0)|(x[:,0]==truth)),'old acceptance')
    reduced=np.column_stack([x[:,:2],np.bitwise_or.reduce(x[:,2:],1)])
    spec=json.loads((HERE/'workload.json').read_bytes())
    w=np.asarray([c['arguments']+[c['expected']['values'][0]] for c in spec['cases']],dtype='<u4')
    stats={}
    for stem in ('base','fast'):
        raw=(HERE/(stem+'.json')).read_bytes()
        code=json.loads(raw)
        for a in (table,w):
            require(np.array_equal(core(code,a[:,:5]),a[:,5]),stem)
        stats[stem]=hashlib.sha256(raw).hexdigest()
    return dict(authority='DENY_ALL',external_actions=0,engine='numpy_core_subset',pins=stats,
                workload=len(w),rows=len(table),agree=int(np.sum(truth!=0)),
                parent=int(np.sum(x[:,0]!=0)),unique=len(np.unique(x,axis=0)),
                reduced=len(np.unique(reduced,axis=0)),table_digest=hashlib.sha256(table.tobytes()).hexdigest(),
                votes_digest=hashlib.sha256(truth.tobytes()).hexdigest())


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
