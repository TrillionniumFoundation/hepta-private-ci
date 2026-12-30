"""Run a 0.1B four-event stem or edit a simulated controller locally.

No device interfaces, downloads, authorization, external records or actuation.
Use the bundled HIA source interpreter by default, pinned native ELF on request.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import terminal_cpu as tc
import hia_q38 as h
import numpy as np
from scipy.special import expit,logit

Q,S=h.Q,h.S
HERE=Path(__file__).resolve().parent
ZERO=(0,)*20
GROUPS=((8,0,1),(9,2,3),(10,4,5),(11,6,7),(12,13))
COUNTS=np.array([32**len(g) for g in GROUPS])
PINS={'0.1B.npz':'cbca057ef08bd326d774ffb4ae4f2eacf3de41f416507c5367076024e0323776',
      'stable_clock.npz':'8045ff4bc3b46cddff1df124a876bc9efd8117d3e5b8e493d9d3363196caa4cc',
      'intent.npz':'c8ce92e19a1186bd120e3df18256ae0e74756f88899f1c1a16d49ae443ca311b'}


def checked(engine,x,w,r):
    a,b=engine.step(x,w,r)
    if any(a[k]*S+b[k]!=u*x[i]+v*x[j]+p*Q+r[k]
           for k,(i,j,u,v,p) in enumerate(w)):
        raise ValueError('HIA arithmetic')
    return a,b


def load(root):
    for key,digest in PINS.items():
        tc.check(sha256((root/key).read_bytes()).hexdigest()==digest,key)
    with np.load(root/'0.1B.npz',allow_pickle=False) as z, np.load(
            root/'stable_clock.npz',allow_pickle=False) as w:
        tc.check(sha256(z['manifest'].tobytes()).hexdigest()==w['parent'].item(),'parent')
        return {k:w[k] for k in w.files}


def body(events,root):
    d=1024
    count=len(events)
    x=events.reshape(-1,32)
    k=np.arange(d)
    loc=((2*k[:,None]+1)*k)%(4*d)
    loc=np.minimum(loc,4*d-loc)
    loc[:,0]=2*d+1
    with np.load(root/'0.1B.npz',allow_pickle=False) as z:
        def unpack(key):
            value=z[key][loc]
            value.flat[z[key+'_idx']]=z[key+'_patch']
            return value
        base,out=unpack('basis'),unpack('output')
        x=x@z['input_projection.weight'].T+z['input_projection.bias']
        for layer in range(23):
            s=x/np.sqrt((x*x).mean(axis=1,keepdims=True)+1e-6)
            def project(row,col):
                return (s[:,np.argsort(col%d)]@base.T)[:,row%d]
            def bias(site):
                return z['blocks.'+str(layer)+'.'+site+'.bias']
            drive=project(k+17*layer+1,k+31*layer+3)+bias('drive')
            time=.5*project(k+29*layer+5,d-1-k+11*layer)+bias('time')
            gate=.5*project(k+37*layer+7,k+23*layer+9)+bias('gate')
            db,g,u,_,_=tc.coef(drive,time)
            b=db*.5+g*.5+u
            x=x+24**-.5*((6*(b-.375)*expit(gate))@out+bias('out'))
    tc.check(x.dtype==np.float32 and np.isfinite(x).all(),'body')
    return x.reshape(count,4,d)


def encode(lines,root,p):
    tc.check(len(lines)>0 and len(lines)%2==0,'two commands per pair')
    words,priority=tc.features(lines,root)
    raw=words[:,:,:14].reshape(-1,4,14)
    events=np.ones((len(raw),4,32),dtype='<f4')
    events[:,:,:14]=raw
    events[:,:,29:]=-1
    for i in range(3):
        events[:,i,29+i]=0
    states=body(events,root)
    s=states/np.sqrt((states*states).mean(axis=2,keepdims=True)+1e-6)
    matrix=np.zeros((1024,1024),dtype='<f4')
    matrix[:24]=p['time_rows']
    t=s@matrix.T
    times=(t[:,:,:21]+t[:,:,p['add_row']]).astype(float)
    co=np.rint(S*tc.coef(np.full_like(times,-64.),times)).astype('<i8')
    fix=S-co[3]-co[4]
    tc.check(np.abs(fix).max()<=1 and not co[1].any(),'ready term')
    co[4]+=fix
    return co,states[:,-1].astype(float),priority,raw


def advance(engine,c,previous=None):
    # Separate HIA state per temporal slot. Only these states cross events.
    b_next=[]
    for group in range(3):
        x,r=((Q//2,)*14,ZERO) if previous is None else previous[group]
        db,g,b,da,a=c[:,7*group:7*group+7].tolist()
        rows=tuple((i,i+7,db[i],g[i],b[i]) for i in range(7))
        rows+=tuple((i+7,i+7,da[i],0,a[i]) for i in range(7))+((0,)*5,)*6
        y,res=checked(engine,x+(0,)*18,rows,r)
        b_next.append((y[:14],res))
    return tuple(b_next)


def execute(engine,co,last,p,swap=False):
    prefixes=[]
    for row in range(len(last)):
        first=advance(engine,co[:,row,0])
        second=advance(engine,co[:,row,1],first)
        prefixes.append(second)
    result=[]
    for row in range(len(last)):
        first=prefixes[(row+int(swap))%len(last)]
        third=advance(engine,co[:,row,2],first)
        fourth=advance(engine,co[:,row,3],third)
        result.append([v for words,_ in fourth for v in words[:7]])
    b=np.asarray(result)/Q
    return last+24**-.5*((3*(b-.375))@p['out'].T+p['bias'])


def decode(y,p):
    # This API has neither text, pre-terminal states nor ground truth.
    b=.375+(y@p['V'])/1024
    dt=-4/3*np.log((b.reshape(-1,3,7)-.1875)/.3125)-.15
    prob=(dt-.05)/.95
    tc.check(prob.min()>0 and prob.max()<1,'time inverse')
    t=logit(prob)
    u=t[:,:,:6]-t[:,:,6:]
    tc.check(u[:,:,-1].min()>0,'reference')
    codes=np.rint((.5+u[:,:,:5]/(2*u[:,:,5:]))*COUNTS).astype('i8')
    tc.check((codes>=0).all() and (codes<COUNTS).all(),'code range')
    out=np.empty((len(y),4,14),dtype='i8')
    for j,g in enumerate(GROUPS):
        for i,k in enumerate(g):
            out[:,:3,k]=codes[:,:,j]//32**(len(g)-i-1)%32
    out[:,3]=np.rint((y@p['decoder'][:14].T)*32).astype('i8')
    tc.check(out.min()>=0 and out.max()<=31,'alphabet')
    return out


def route(engine,decoded,priority,root):
    ids=[]
    with np.load(root/'intent.npz',allow_pickle=False) as z:
        half=z['half'].tolist()
        combine=z['combine'].tolist()
    for row in decoded.reshape(-1,28).tolist():
        x=tuple(a*(Q//32) for a in row)+(0,)*4
        u,_=checked(engine,x,half,ZERO)
        v,_=checked(engine,u+(0,)*12,combine,ZERO)
        scores=np.asarray(v[:7])
        ids.append(priority[scores[priority].argmax()])
    return np.asarray(ids,dtype='u1').reshape(-1,2)


def two(engine,lines,root):
    p=load(root)
    co,last,order,_=encode(lines,root,p)
    y=execute(engine,co,last,p)
    words=decode(y,p)
    ids=route(engine,words,order,root)
    return dict(proposals=[tc.NAMES[k] for k in ids[0]],events=words[0].tolist(),
                hidden_width=y.shape[1],engine=engine.backend,hia_calls=engine.calls,
                authorized=False,device_actions=0)


def calibrate(engine,risk,save):
    import edit_budget as edits
    read,flag=edits.world(888173,46000,risk)
    row,bank=edits.adapt(engine,read,edits.w.old.episodes(888173),flag)
    if save and row['passed'] and bank is not None:
        with save.open('x') as f:
            json.dump(dict(calibration=row,weights=bank,action_scope='simulator-only'),f,indent=2)
            f.write('\n')
    return dict(simulated=True,profile_given_by_fixture=flag,engine=engine.backend,
                hia_calls=engine.calls,results=row,device_actions=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--native',action='store_true')
    parser.add_argument('--root',type=Path,default=HERE)
    modes=parser.add_subparsers(dest='task',required=True)
    modes.add_parser('pair').add_argument('commands',nargs=2)
    cal=modes.add_parser('calibrate')
    cal.add_argument('--risk',type=int,default=2,choices=range(9))
    cal.add_argument('--save',type=Path)
    args=parser.parse_args()
    engine=h.CarryNative() if args.native else h.CarryAssembly()
    output=two(engine,args.commands,args.root) if args.task=='pair' else calibrate(engine,args.risk,args.save)
    print(json.dumps(output,indent=2))
