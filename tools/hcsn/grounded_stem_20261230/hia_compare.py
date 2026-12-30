"""Direct multi-head attention and explicitly separated recurrent content/control baselines."""
import numpy as np
if __package__:
    from . import hia_compare_cases as c
else:
    import hia_compare_cases as c

WIDTH,HEAD,D=48,3,16
LIMIT=4096
PAST=8
FLOAT="<f4"
BIT=(1<<np.arange(11,dtype=np.int32))
ARM=("theta","single","recent","split_theta","replace","blend","kv","kv8")
WEIGHT_NAMES=("embed","bias","q","k","v","out","up","down","read")


def weights(dtype=FLOAT,ablation=""):
    # Input coordinate 22 is a constant. Coordinate 23 is the local position.
    eye=np.eye(WIDTH,dtype=dtype)
    embed=np.zeros((WIDTH,32),dtype=dtype)
    embed[:22,:22]=np.eye(22)
    bias=eye[22].copy()
    q,k,v,out=[np.zeros_like(eye) for _ in range(4)]
    for i in range(HEAD):
        q[i*D,22]=4
        if ablation!="unordered":
            k[i*D,23]=8
        if i!=2:
            keys=[c.BOS,c.ALARM,c.CALENDAR]+([c.REV] if i==1 else [])
            k[i*D,keys]=8*(LIMIT+2)
            k[i*D,22]=-8*(LIMIT+2)
    v[0:2]=eye[1:3]
    v[D:D+11]=eye[11:22]
    v[2*D]=eye[c.ECHO]
    out[24:26]=eye[0:2]
    out[26]=eye[2*D]
    out[27:38]=eye[D:D+11]
    if ablation=="no_owner":
        v[:D]=0
    if ablation=="no_minute":
        v[D:2*D]=0
    if ablation=="no_echo":
        v[2*D:]=0
    # ReLU positive deficits for owner, previous confirmation and user agreement.
    up=[eye[9]-eye[24],eye[10]-eye[25],eye[22]-eye[26],eye[22]-eye[c.YES]-eye[c.YES_AT]]
    for j in range(11):
        for sign in (1,-1):
            up.append(sign*(eye[27+j]-eye[11+j])+2*(eye[c.YES_AT]-eye[22]))
    up=np.stack(up)
    down=np.zeros((WIDTH,len(up)),dtype=dtype)
    down[38]=-1
    if ablation=="no_ffn":
        down.fill(0)
    read=np.vstack([eye[22]+eye[38],eye[27:38]])
    return dict(zip(WEIGHT_NAMES,(embed,bias,q,k,v,out,up,down,read),strict=True))


def encode(items,dtype=FLOAT):
    # Cache lexical token encodings only, no time index or history in any event.
    vocab={}
    def local(d,x):
        if (d,x) not in vocab:
            vocab[d,x]=c.code(d,x)
        return vocab[d,x]
    return np.asarray([[local(d,item) for item in seq] for _,_,d,seq,_ in items],dtype=dtype)


def minutes(bits):
    return np.sum((bits>0)*BIT,axis=1,dtype=np.int32)


def attention(events,w,window=None,trace=False):
    b,t,_=events.shape
    c.need(0<t<=LIMIT and (window is None or window>0),"context")
    cap=min(t,window or t)+1
    z=np.empty((b,HEAD,cap,D),dtype=events.dtype)
    vals=np.empty_like(z)
    start=w["embed"][:,c.BOS]+w["bias"]
    z[:,:,0]=(w["k"]@start).reshape(HEAD,D)
    vals[:,:,0]=(w["v"]@start).reshape(HEAD,D)
    result=np.empty((b,t),np.int32)
    raw=[]
    for s in range(1,t+1):
        x=events[:,s-1]@w["embed"].T+w["bias"]
        x[:,23]=s
        q=(x@w["q"].T).reshape(b,HEAD,1,D)
        n=min(s,cap)
        # All three heads attend strictly earlier keys, including the empty origin.
        logits=(q@z[:,:,:n].swapaxes(-1,-2))*.25
        logits-=np.max(logits,axis=-1,keepdims=True)
        prob=np.exp(logits,out=logits)
        prob/=np.sum(prob,axis=-1,keepdims=True)
        mix=(prob@vals[:,:,:n]).reshape(b,WIDTH)
        mid=x+mix@w["out"].T
        final=mid+np.maximum(mid@w["up"].T,0)@w["down"].T
        y=final@w["read"].T
        valid=(y[:,0]>.5)&(np.abs(y[:,1:])>.5).all(axis=1)
        result[:,s-1]=np.where(valid,minutes(y[:,1:]),-1)
        if trace:
            raw.append(y)
        slot=((s-1)%(cap-1))+1
        z[:,:,slot]=(x@w["k"].T).reshape(b,HEAD,D)
        vals[:,:,slot]=(x@w["v"].T).reshape(b,HEAD,D)
    return result,(z.nbytes+vals.nbytes)//b,np.stack(raw,axis=1) if trace else None


def recurrent(events,mode):
    b,t,_=events.shape
    distributed=mode in ("split_theta","replace","blend")
    decay=mode in ("theta","single","split_theta")
    c.need(mode in ARM[:6],"mode")
    # For state accounting these arrays are the carried data. Scratch and outputs excluded.
    pending=np.zeros(b,bool)
    registers=[pending]
    if decay:
        rate=np.array([11] if mode=="single" else [8,14],dtype=np.int32)
        memory=np.zeros((b,len(rate)),dtype=np.int32)
        registers.append(memory)
    if distributed:
        rails=np.zeros((b,2,11,2),dtype=np.int32)
        rates=np.array([8,14],np.int32)
        registers.append(rails)
        if not decay:
            live=np.zeros(b,bool)
            registers.append(live)
    else:
        slot=np.full(b,-1,dtype=np.int32)
        registers.append(slot)
    nbytes=sum(x.nbytes for x in registers)//b
    result=np.empty((b,t),np.int32)
    for i in range(t):
        row=events[:,i]
        select=row[:,1:3]>0
        direct=(select & (row[:,9:11]>0)).any(axis=1)
        foreign=select.any(axis=1)&~direct
        new=row[:,c.REV]>0
        echo=row[:,c.ECHO]>0
        accept=row[:,c.YES]>0
        said=row[:,c.YES_AT]>0
        if decay:
            attached=memory.sum(axis=1)>=(512 if mode=="single" else 1024)
        elif distributed:
            attached=live
        else:
            attached=slot>=0
        valid=(direct|attached)&~foreign
        if distributed:
            strength=rails.sum(axis=-1,dtype=np.int32)
            signed=strength[:,0]-strength[:,1]
            bound=np.where((signed!=0).all(axis=1),minutes(signed),-1)
        else:
            bound=slot
        explicit=minutes(row[:,11:22])
        vote=valid & pending & (bound>=0) & (accept | (said & (bound==explicit)))
        result[:,i]=np.where(vote,bound,-1)
        pending=valid & echo
        write=valid & (direct | new | said)
        if distributed:
            bits=row[:,11:22]>0
            inputs=(np.stack([bits,~bits],axis=1)&write[:,None,None]).astype(np.int32)*8192
            if mode!="blend":
                rails[write]=0
            rails=(rails*rates+inputs[:,:,:,None]*(16-rates)+8)//16
            rails[~valid]=0
            if not decay:
                live=valid
        else:
            slot=np.where(valid,np.where(write,explicit,slot),-1).astype(np.int32,copy=False)
        if decay:
            u=((write|pending|vote)*8192).astype(np.int32)
            memory=(memory*rate+u[:,None]*(16-rate)+8)//16
            memory[~valid]=0
    return result,nbytes,None


def run(events,mode,w):
    if mode in ("kv","kv8"):
        return attention(events,w,PAST if mode=="kv8" else None)
    return recurrent(events,mode)
