"""All inputs are current typed fields. No input bit carries state or a target decision."""
import numpy as np
from tools.hcsn.grounded_stem_20261230 import scale_replay as flow
if __package__:
    from . import typed_clock as c
else:
    import typed_clock as c

F32="<f4"
WIDTH=96
HEAD=16
HORIZON=4096
BITS=1<<np.arange(11)
ALL=1<<np.arange(13)
MODES=("direct","hcsn","single","dual","single_mix","dual_mix","dual_replace","kv","kv8","alias")


def table():
    weights=[]
    for op in range(10):
        for status in range(4):
            for relation in range(3):
                exists=status!=0
                flags=(op in (c.PUT,c.ECHO),op in (c.DROP,c.CLEAR,c.RESET),op in (c.YES,c.NO),
                       op==c.ASK and exists,op==c.GET and exists,op==c.YES and status==3 and relation!=2)
                weights.append([2*int(v)-1 for v in flags])
    return np.asarray(weights,dtype=F32)


def circuit():
    # Seven Boolean coefficients of degree <=2, as in the address code of the frozen Bank.
    x=(np.arange(32)[:,None]>>np.arange(5))&1
    basis=np.column_stack((np.ones(32,dtype=int),x,x[:,0]*x[:,1]))
    code=(1.-2.*((((np.arange(120)[:,None]>>np.arange(7))&1)@basis.T)&1))/np.sqrt(32.)
    p=np.eye(120,32,dtype=F32)
    driver=(code@p.T)*np.sqrt(1/120+1e-6)
    out=np.zeros((120,120),dtype=F32)
    out[:6]=table().T
    return dict(code=code.astype(F32),p=p,drive=(.55*driver).astype(F32),time=np.zeros_like(out),
                gate=(48*driver).astype(F32),bias=np.full(120,-36,dtype=F32),out=out)


def pulse(index,w):
    x=w["code"][index.ravel()]
    initial=x@w["p"].T
    z=initial/np.sqrt(np.mean(initial**2,axis=1,keepdims=True)+1e-6)
    b=flow.flow((z@w["drive"].T)[:,None],(z@w["time"].T)[:,None])[:,0]
    g=flow.sigmoid(z@w["gate"].T+w["bias"])
    hidden=initial+(g*(6*(b-.375)))@w["out"].T
    ref=flow.flow(np.array([[[.55]]]),np.zeros((1,1,1)))[0,0,0]
    score=(hidden[:,:6].astype(float)-initial[:,:6])/(6*(ref-.375)*flow.sigmoid(12.))
    return score.reshape(*index.shape,6)


def route(events):
    op,j,v,t=events.T[:,:,None]
    slot=np.arange(6)
    mask=np.where(op==c.CLEAR,j//3==slot//3,(j==slot)|(op==c.RESET))
    return np.where(mask,op,c.WAIT),v,t


def slot_transition(cell,op,v,t,w):
    # Host extracts address, presence and raw equality. Signed action flags require the neuron layer.
    have=cell>0
    old=(cell-1)//4+1
    pending=np.where(have,(cell-1)%4,0)
    status=np.where(~have,0,np.where(pending==0,1,np.where(pending==t,3,2)))
    relation=np.where(v==0,0,np.where(v==old,1,2))
    index=(4*op+status)*3+relation
    scores=pulse(index,w)
    replace,erase,close,ask,get,send=np.moveaxis(scores>0,2,0)
    plain=np.where(have,1+4*(old-1),0)
    new=np.where(replace,1+4*(v-1),np.where(erase,0,np.where(ask,plain+t,np.where(close,plain,cell))))
    return new,np.where(get,old,0),np.where(send,old,0)


def arithmetic(cell,op,v,t):
    # Exact integer control supplied to all theta baselines. They must store all slot bits themselves.
    have=cell>0
    old=(cell-1)//4+1
    pending=np.where(have,(cell-1)%4,0)
    show=np.where((op==c.GET)&have,old,0)
    emit=np.where((op==c.YES)&have&(pending==t)&((v==0)|(v==old)),old,0)
    new=np.where((op==c.PUT)|(op==c.ECHO),1+4*(v-1),cell)
    new=np.where((op==c.DROP)|(op==c.CLEAR)|(op==c.RESET),0,new)
    new=np.where((op==c.ASK)&have,cell-pending+t,new)
    new=np.where((op==c.YES)|(op==c.NO),cell-pending,new)
    return new,show,emit


def read_rails(rails,threshold):
    intensity=rails.sum(axis=-1,dtype=np.int32)
    signed=intensity[:,:,0]-intensity[:,:,1]
    val=((signed>0)*ALL).sum(axis=-1).astype(np.int32)
    valid=(abs(signed)>=threshold).all(axis=-1)&(val<np.asarray(c.BASE))
    return np.where(valid,val,0).astype(np.int32)


def recurrent(events,mode,w):
    b,n,_=events.shape
    hidden=np.zeros((b,6),dtype=np.int32)
    size=hidden.nbytes//b
    if mode not in ("hcsn","direct"):
        rates=np.array([11] if mode.startswith("single") else [8,14],np.int32)
        rails=np.zeros((b,6,2,13,len(rates)),np.int32)
        size=rails.nbytes//b
        threshold={"single":512,"dual":1024}.get(mode,1)
    results=np.zeros((b,n,2),np.int32)
    packed=np.empty((b,n),np.int64)
    for i in range(n):
        op,v,t=route(events[:,i])
        if mode=="direct":
            hidden,get,emit=arithmetic(hidden,op,v,t)
            hidden=hidden.astype(np.int32)
        elif mode=="hcsn":
            hidden,get,emit=slot_transition(hidden,op,v,t,w)
            hidden=hidden.astype(np.int32)
        else:
            current=read_rails(rails,threshold)
            new,get,emit=arithmetic(current,op,v,t)
            write=(op!=c.WAIT)&(op!=c.GET)
            erase=(op==c.DROP)|(op==c.CLEAR)|(op==c.RESET)
            rails[erase if mode.endswith("mix") else write]=0
            bits=(new[:,:,None]&ALL)!=0
            pulse_bits=np.stack([bits,~bits],axis=2)&(write&(new>0))[:,:,None,None]
            u=pulse_bits.astype(np.int32)[...,None]*8192
            rails=(rates*rails+(16-rates)*u+8)//16
            hidden=read_rails(rails,threshold)
        results[:,i,0]=get.sum(axis=1)
        results[:,i,1]=emit.sum(axis=1)
        packed[:,i]=hidden@np.asarray(c.STRIDE,dtype=np.int64)
    return results,packed,size


def attention_weights(horizon=HORIZON,alias=False,dtype=F32):
    q,k,v=[np.zeros((32,WIDTH),dtype=dtype) for _ in range(3)]
    out=np.zeros((WIDTH,32),dtype=dtype)
    eye=np.eye(WIDTH,dtype=dtype)
    # Inputs 0..59 are a literal (operation,address) token, 60..72 hold value and ticket bits.
    for h in range(2):
        base=h*HEAD
        for op in range(10):
            for j in range(6):
                token=op*6+j
                q[base+j,token]=4
                for target in range(6):
                    own=(j%3==target%3) if alias else (j==target)
                    wipe=op==c.RESET or (op==c.CLEAR and j//3==target//3)
                    update=own and (op in (c.PUT,c.ECHO,c.DROP) or h==1 and op in (c.ASK,c.YES,c.NO))
                    if not (wipe or update):
                        k[base+target,token]=-8*(horizon+2)
                if op in (c.PUT,c.ECHO):
                    v[11,token]=1
                if op==c.ASK:
                    v[HEAD+2,token]=1
        k[base:base+6,74]=8
    v[:11]=eye[60:71]
    v[HEAD:HEAD+2]=eye[71:73]
    out[76:88,:12]=np.eye(12)
    out[88:91,HEAD:HEAD+3]=np.eye(3)
    def opword(op):
        return eye[6*op:6*op+6].sum(axis=0)
    one=eye[75]
    up=[one-opword(c.GET),one-eye[87],one-opword(c.YES),one-eye[90]]
    for bit in range(2):
        up.extend(sign*(eye[88+bit]-eye[71+bit]) for sign in (1,-1))
    for bit in range(11):
        up.extend(sign*(eye[76+bit]-eye[60+bit])+2*(eye[73]-one) for sign in (1,-1))
    up=np.stack(up)
    down=np.zeros((WIDTH,len(up)),dtype=dtype)
    down[91,:2]=-1
    down[92,1:]=-1
    read=np.vstack((one+eye[91],one+eye[92],eye[76:87]))
    return dict(q=q,k=k,v=v,out=out,up=up,down=down,read=read)


def encode(event,step,dtype):
    b=len(event)
    x=np.zeros((b,WIDTH),dtype=dtype)
    op,j,v,t=event.T
    x[np.arange(b),6*op+j]=1
    for a,payload,bits in ((60,v,BITS),(71,t,BITS[:2])):
        x[:,a:a+len(bits)]=np.where(payload[:,None]==0,0,
            np.where(((payload[:,None]-1)&bits)!=0,1,-1))
    x[:,73]=(v!=0)
    x[:,74]=step
    x[:,75]=1
    return x


def attention(events,w,window=None,positions=None):
    b,n,_=events.shape
    dtype=w["q"].dtype
    cap=min(n,window or n)+1
    # BOS consists of zero key/value arrays. Each head attends strictly earlier positions.
    keys=np.zeros((b,2,cap,HEAD),dtype=dtype)
    values=np.zeros_like(keys)
    results=np.empty((b,n,2),dtype=np.int32)
    for i in range(n):
        x=encode(events[:,i],i+1 if positions is None else positions[i],dtype)
        q=(x@w["q"].T).reshape(b,2,1,HEAD)
        count=min(i+1,cap)
        y=(q@keys[:,:,:count].swapaxes(-1,-2))*.25
        y-=y.max(axis=-1,keepdims=True)
        np.exp(y,out=y)
        y/=y.sum(axis=-1,keepdims=True)
        mid=x+(y@values[:,:,:count]).reshape(b,32)@w["out"].T
        state=mid+np.maximum(mid@w["up"].T,0)@w["down"].T
        score=state@w["read"].T
        value=1+((score[:,2:]>0)*BITS).sum(axis=1)
        valid=(abs(score[:,2:])>.5).all(axis=1)
        results[:,i]=np.where((score[:,:2]>.5)&valid[:,None],value[:,None],0)
        slot=1+i%(cap-1)
        keys[:,:,slot]=(x@w["k"].T).reshape(b,2,HEAD)
        values[:,:,slot]=(x@w["v"].T).reshape(b,2,HEAD)
    return results,None,(keys.nbytes+values.nbytes)//b
