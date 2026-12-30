"""Independent, non-feedback spatial ports on the full first clock layer."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dense_replay import *
def with_ports(p,scale,x,readout,prior=None):
    width,layers=c.SPECS[scale]
    n,l,m=x.shape
    check(x.dtype==np.float32 and m==32 and n*l>0,'features')
    def linear(k,u):
        return (u.reshape(-1,u.shape[-1])@p[k+'.weight'].T+p[k+'.bias']).reshape(n,l,-1)
    h=linear('input_projection',x)
    carry=[];rs=F(layers**-.5)
    for i in range(layers):
        k=f'blocks.{i}.'
        v=h*(1/np.sqrt((h*h).mean(-1,keepdims=True)+F(1e-6)))
        drive=linear(k+'drive',v);clock=linear(k+'time',v)
        gate=sigmoid(linear(k+'gate',v))
        b,r=(np.full((n,width),.5,'f4'),)*2 if prior is None else prior[i]
        for j in range(l):
            b,r=advance(b,r,drive[:,j],clock[:,j])
            gate[:,j]*=6*(b-.375)
        if i==0:
            view=gate[:,:,L:H].view()
            view.flags.writeable=False
            side=(view.reshape(-1,41)@readout.T*rs).reshape(n,l,-1)
            check(np.isfinite(side).all(),'side branch')
        carry.append((b,r))
        h+=rs*linear(k+'out',gate)
        check(h.dtype==np.float32 and np.isfinite(h).all()and np.isfinite(r).all(),'finite')
    heads={u.split('.')[1]:linear(u[:-7],h)for u in p if u.startswith('heads.')and u.endswith('.weight')}
    check(len(heads)==7 and all(np.isfinite(z).all()for z in heads.values()),'heads')
    return (h,heads,carry),side

def bank(scale):
    w,d=c.SPECS[scale]
    fields=[]
    for path in ('role_direct.json','bind_head.json'):
        vals=json.loads((HERE/path).read_bytes())
        fields.extend(vals[k]for k in sorted(vals))
    port=np.vstack([wc.recover(HERE/'world_coords.json',scale)]+[decode(v,d)for v in fields])
    check(port.shape==(21,41)and port.dtype==np.dtype('<f4'),'bank')
    return port,fields
def tensors(result):
    h,y,state=result
    return dict(hidden=h,heads=np.stack(list(y.values())),states=np.stack([np.stack(z)for z in state]))
def test(src,folder,release,train,scale):
    tic=time.monotonic()
    p,info,group,counts=retrieve(src,folder/scale,release,scale)
    edits=Edits(p)
    _,old,_,names=setup(p,edits,release,scale,info,group)
    start=seal(p)
    matrix,fields=bank(scale)
    for v in p.values():v.flags.writeable=False
    out=dict(name=scale,tensors=len(p),counts=counts,clock=start,parent=info['assigned'],ports=names,
       weights=snapshot(matrix),entries=matrix.size,trunk_writes_after_clock=0,source=digest(Path(__file__).read_bytes()),
       dense_source=digest((HERE/'dense_replay.py').read_bytes()),tests={},numpy=np.__version__,threads=os.environ['OPENBLAS_NUM_THREADS'])
    sample=np.arange(64)*65
    inp=lex.masks()[sample]
    q,ops,acts=first_words(train)
    # First instruction from every third world, in author group order, all three axes.
    rows=np.arange(len(q)).reshape(-1,3)[::3].ravel()
    paths=dict(word=seq(inp),move=seq(q[rows]),joint=c.stream(.16*np.cos(np.arange(11*184).reshape(11,-1)*.19),info['calibration']))
    for groupname,x in paths.items():
        natural=forward(p,scale,x)
        expected=tensors(natural)
        result,side=with_ports(p,scale,x,matrix)
        actual=tensors(result)
        measure={k:compare(a,actual[k])for k,a in expected.items()}
        check(all(v['old']==v['new'] for v in measure.values()),'anchor changed')
        if groupname=='word':
            target=lexical_expect(sample,old,fields)[:,-len(fields):]
            value=side[:,-1,9:]
            # Both components of every layer cross a two-clock boundary.
            part,front=with_ports(p,scale,x[:,:2],matrix)
            final,end=with_ports(p,scale,x[:,2:],matrix,part[2])
            out['carry']=compare(side,np.concatenate((front,end),axis=1))
            check(np.array_equal(np.rint(side),np.rint(np.concatenate((front,end),axis=1))),'carry')
        elif groupname=='move':
            value=side[:,-1,:9];target=wc.truth(q[rows])
        else:
            value=side;target=np.zeros_like(side)
        check(np.array_equal(np.rint(value),target),'new task')
        out['tests'][groupname]=dict(items=len(x),steps=x.shape[1],checks=measure,port_n=value.size,
             port_err=float(abs(value-target).max()),port_changed=int(np.count_nonzero(np.rint(value)!=target)),
             port_hash=snapshot(np.rint(value).astype('<i4')))
    check(start==seal(p),'mutation')
    for v in p.values():v.flags.writeable=True
    out['undo']=[edits.undo()for _ in range(len(edits.history))]
    check(out['undo'][-1]==info['assigned'],'official')
    out['seconds']=time.monotonic()-tic
    return out
if __name__=='__main__':
    args=[Path(u).resolve()for u in sys.argv[1:5]]
    print(json.dumps(test(*args,sys.argv[5]),sort_keys=True,indent=1))
