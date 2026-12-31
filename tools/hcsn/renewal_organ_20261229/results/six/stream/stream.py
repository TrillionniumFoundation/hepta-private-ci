"""Synthetic streaming verifier for the frozen hdiff0 and hdiff4 heads."""
import collections
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import time
import zlib
import numpy as np

ROOT=Path(__file__).resolve().parent
TEMP=.35
NSTATE=459
D=186
H=9
T=121
CUTS=(1,9,27,54,81,109,120)
SLOTS=(4,4,4,25,10,4)
BASE=np.cumsum((0,)+SLOTS[:-1])
SLOT=np.repeat(np.arange(6),SLOTS)
LOCAL=(np.arange(51)-BASE[SLOT]).astype('<i4')
TIMER={}
HEADS=('hdiff0','hdiff4')


def check(v,s='contract'):
    if not v:
        raise ValueError(s)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def timer(key,fn,*args):
    t=time.perf_counter_ns()
    v=fn(*args)
    TIMER.setdefault(key,[]).append(time.perf_counter_ns()-t)
    return v


def fingers(w):
    return {n:dict(dtype=a.dtype.str,shape=list(a.shape),sha256=sha(a.tobytes())) for n,a in w.items()}


def load(src):
    global curve, viterbi, field, wave
    spec=json.loads((ROOT/'pins.json').read_text('utf8'))
    content={}
    for name,oid in spec['modules'].items():
        n=Path(name).name
        b=(src/n).read_bytes()
        check(hashlib.sha1(('blob %d'%len(b)).encode()+bytes([0])+b).hexdigest()==oid,n)
        content[n]=b
    table=json.loads(content['readouts.json'])['heads']
    with tempfile.TemporaryDirectory(prefix='checked-code-', dir=ROOT) as d:
        for n,b in content.items():
            if n.endswith('.py'):
                (Path(d)/n).write_bytes(b)
        sys.path.insert(0,d)
        import six_curve as curve, six_viterbi as viterbi, six_field as field, six_wave as wave
        for n in content:
            if n.endswith('.py'):
                check(Path(sys.modules[n[:-3]].__file__)==Path(d)/n)
        sys.path.pop(0)
    heads=[]
    for name in HEADS:
        raw=(src/(name+'.npz')).read_bytes()
        rec=table[name]
        check(sha(raw)==spec['weights'][name]==rec['file'] and len(raw)==rec['length'])
        with np.load(io.BytesIO(raw),allow_pickle=False) as f:
            w={k:f[k] for k in f.files}
        check(fingers(w)==rec['arrays'] and all(np.isfinite(a).all() for a in w.values()))
        heads.append(w)
    parent,child=heads
    patch={}
    changed={}
    approx={}
    recovered={}
    pw={}
    for k,x in sorted(parent.items()):
        y=child[k]
        check(x.shape==y.shape and x.dtype==y.dtype)
        if x.tobytes()==y.tobytes():
            approx[k]=recovered[k]=pw[k]=x
            continue
        check(x.dtype.str=='<f4')
        patch[k]=np.bitwise_xor(x.view('<u4'),y.view('<u4'))
        changed[k]=int(np.count_nonzero(patch[k]))
        recovered[k]=np.bitwise_xor(x.view('<u4'),patch[k]).view('<f4')
        approx[k]=x+(y-x)
        pw[k]=np.bitwise_xor(recovered[k].view('<u4'),patch[k]).view('<f4')
    check(set(patch)=={'emit','curve','project'})
    check(fingers(recovered)==table[HEADS[1]]['arrays'] and fingers(pw)==table[HEADS[0]]['arrays'])
    errors={k:int(np.count_nonzero(approx[k].view('<u4')!=child[k].view('<u4'))) for k in patch}
    raw=b''.join(patch[k].tobytes() for k in sorted(patch))
    info=dict(changed_bits_as_words=changed,delta_bytes=len(raw),zlib9_bytes=len(zlib.compress(raw,9)),
              parent_tensor_bytes=sum(x.nbytes for x in parent.values()),patch_sha256=sha(raw),
              float32_diff_mismatch_words=errors,exact_forward=True,exact_inverse=True)
    return parent,recovered,approx,info


def rates(w):
    yes,stop=np.log(w['gaps'])
    no,keep=np.log1p(-w['gaps'])
    leave=np.log(w['leave'])[None,:]
    stay=np.log1p(-w['leave'])[None,:,None]
    return yes,stop,no,keep,leave,stay


def emissions(w,x):
    # One frame per official NumPy call. No dependence on batch shape or suffix.
    a=x.reshape(-1,D)
    raw=np.empty((len(a),NSTATE))
    for i in range(len(a)):
        z=a[i:i+1]
        raw[i]=(curve.calc(w['emit'],z)+curve.calc(w['curve'],curve.project(z,w)))[0]*TEMP
    check(np.isfinite(raw).all())
    return raw.reshape(*x.shape[:-1],51,H)


def batched(w,x):
    return ((curve.calc(w['emit'],x)+curve.calc(w['curve'],curve.project(x,w)))*TEMP).reshape(*x.shape[:-1],51,H)


def active_child():
    # Only active weights. Six_field.compare slices h[:31]. The elapsed-time channels
    # and inherited old readout are independent output-only leaves, removed here.
    shape={'input_projection.weight':(64,32),'input_projection.bias':(64,),
           'rates':(0,),'memory_weights':(0,),'readout':(0,)}
    for i in range(2):
        for op in ('time','drive','out','gate'):
            shape[f'blocks.{i}.{op}.weight']=(64,64)
            shape[f'blocks.{i}.{op}.bias']=(64,)
    return field.child({n:np.zeros(s) for n,s in shape.items()})


def synthesise():
    n=(T-1)*160
    k=np.arange(n)/16000.
    rng=np.random.default_rng(109)
    z=np.sin(2*np.pi*(210*k+405*k*k))
    return np.stack([np.zeros(n), np.sin(2*np.pi*220*k), z, z[::-1], rng.uniform(-.2,.2,n),
                     ((np.arange(n)%1701)==0).astype(float), z*(np.sin(2*np.pi*4*k)>0),
                     np.sin(2*np.pi*440*k)*(1+.9*np.cos(2*np.pi*2*k))])


def features(samples,core):
    f=np.stack([wave.analysis(row) for row in samples])
    lens=np.full(len(f),f.shape[1])
    return f,dict(field.compare(core,f,lens,['hdiff']))['hdiff']

def collision_pair(w,v):
    """Construct a prefix collision using unused coordinates as FP32 residual corrections."""
    a=np.vstack([w['project'].astype(float).T,w['emit'][::H,:-1][:4].astype(float)])
    y=np.zeros((1,D),dtype='<f4')
    gate=rates(w)[2][0]
    e0=gate+emissions(w,y)[0,:4,0]
    f0=gate+emissions(v,y)[0,:4,0]
    rng=np.random.default_rng(729)
    base=np.zeros((2,54,D),dtype='<f4')
    baseA=gate+batched(w,base)[:,:1,:4,0]
    best=None
    # Fixed search, all coordinates and accepted values are artificial head inputs.
    for r in range(16):
        order=rng.permutation(D)
        z=y.copy()
        z[0,order[0]]=1.
        for sub in np.array_split(order[1:],3):
            z[0,sub]=np.linalg.lstsq(a[:,sub],-a@z[0].astype(float),rcond=None)[0]
        for p in range(0,-21,-1):
            u=z*(2.**p)
            m=gate+emissions(w,u)[0,:4,0]
            if e0.tobytes()!=m.tobytes():
                continue
            base[1,0]=u[0]
            act=gate+batched(w,base)[:,:1,:4,0]
            if act.tobytes()!=baseA.tobytes():
                continue
            n=gate+emissions(v,u)[0,:4,0]
            mag=float(np.ptp(n-f0))
            if best is None or mag>best[0]:
                best=(mag,r,p,u[0],n)
            break
    check(best is not None and best[0]>1.e-8)
    mag,r,p,z,f1=best
    return np.stack([y[0],z]),dict(seed=729,trial=r,scale_power=p,linf=float(abs(z).max()),relative_shift=mag,
                                   first_old=[val.hex()for val in e0],first_new_A=[val.hex()for val in f0],
                                   first_new_B=[val.hex()for val in f1],prefix_sha256=sha(z.tobytes()))


def explicit_suffix(w,v,pair):
    # Exactly 54 ticks leave no spare transition. Each path uses each substate once.
    e=emissions(v,pair)
    z=np.zeros((1,D),dtype='<f4')
    e_base=emissions(v,z)[0,:4]
    offset=e[:,:4,0]+e_base[:,1:].sum(-1)+9*np.log(v['leave'][:4])
    probes=np.eye(D,dtype='<f4')
    pos=batched(v,probes)[:,:4]
    neg=batched(v,-probes)[:,:4]
    b=(pos-neg)/2
    c=(pos+neg)/2-e_base
    for s in range(1,H):
        for j in range(D):
            for a,b0 in itertools_pairs():
                am=(offset[:,a]-offset[:,b0]).mean()
                bm=b[j,a,s]-b[j,b0,s]
                cm=c[j,a,s]-c[j,b0,s]
                for root in np.roots([cm,bm,am]):
                    if not (np.isreal(root) and abs(root)<=1.):
                        continue
                    val=np.float32(root.real)
                    proxy=offset+b[j,:,s]*val+c[j,:,s]*val*val
                    if np.argmax(proxy[0])==np.argmax(proxy[1]):
                        continue
                    seq=np.zeros((2,54,D),dtype='<f4')
                    seq[:,0]=pair
                    seq[:,s,j]=val
                    e0,e4=emissions(w,seq),emissions(v,seq)
                    old,po=viterbi.search(e0,np.full(2,54),w['leave'],w['gaps'])
                    new,pn=viterbi.search(e4,np.full(2,54),v['leave'],v['gaps'])
                    if new[0,0]!=new[1,0]:
                        check(np.array_equal(old[0],old[1]) and po[0]==po[1] and np.array_equal(new[0,1:],new[1,1:]))
                        return seq,e0,e4,dict(suffix_tick=s,coord=j,value=float(val).hex(),
                            old_path_words=old.tolist(),new_path_words=new.tolist(),
                            prefix_frames=1,identical_suffix_frames=53)
    raise ValueError('no exact divergent path')


def itertools_pairs():
    return [(a,b) for a in range(4) for b in range(a+1,4)]


def initial(n):
    return (np.full((n,51,H),-np.inf),np.zeros((n,51,H),dtype='<i4'),
            np.full((n,7),-np.inf),np.zeros((n,7),dtype='<i4'))


def cut(st,t,r):
    f,h,_,_=st
    n=len(f);i=np.arange(n)
    leave=r[4]
    terminal=f[:,:,-1]+leave
    sel=np.stack([b+np.argmax(terminal[:,b:b+k],axis=1) for b,k in zip(BASE,SLOTS)],axis=1)
    c=np.column_stack([np.full(n,-np.inf if t else 0.),terminal[i[:,None],sel]])
    history=np.column_stack([np.zeros(n,dtype='<i4'),h[i[:,None],sel,-1]])
    return c,history,sel


def advance(st,t,e,r,trace=None):
    f,h,g,u=st
    yes,stop,no,keep,leave,stay=r
    c,k,sel=cut(st,t,r)
    enter=c+no
    resume=g+stop
    from_gap=resume>enter
    words=np.where(from_gap,u,k)
    ln=np.empty_like(f)
    ln[:,:,0]=np.maximum(enter,resume)[:,SLOT]
    ln[:,:,1:]=f[:,:,:-1]+leave[:,:,None]
    hist=np.empty_like(h)
    hist[:,:,0]=(words[:,SLOT]<<5)+LOCAL
    hist[:,:,1:]=h[:,:,:-1]
    hold=f+stay
    start=c+yes
    persist=g+keep
    move=ln>hold
    take=start>persist
    if trace is not None:
        trace.append((move.copy(),from_gap,take,sel))
    return (np.maximum(hold,ln)+e,np.where(move,hist,h),
            np.maximum(start,persist),np.where(take,k,u))


def run(e,r,st=None,t=0,trace=None):
    state=initial(len(e)) if st is None else st
    for j in range(e.shape[1]):
        state=advance(state,t+j,e[:,j],r,trace)
    return state


def done(st,t,r):
    c,k,sel=cut(st,t,r)
    a=c[:,-1]+r[2][-1]
    b=st[2][:,-1]+r[1][-1]
    score=np.maximum(a,b)
    word=np.where(b>a,st[3][:,-1],k[:,-1])
    out=(word[:,None]>>(5*np.arange(5,-1,-1)))&31
    out[~np.isfinite(score)]=-1
    last=np.where(b>a,NSTATE+6,sel[:,-1]*H+H-1)
    return out,score,last


def backtrack(st,r,trace):
    """Independent substate traceback, including optional silences and their exact indices."""
    n=len(st[0])
    y,s,node=done(st,len(trace),r)
    check(np.isfinite(s).all())
    path=np.zeros((n,len(trace)),dtype='<i2')
    for j in range(len(trace)-1,-1,-1):
        move,from_gap,take,sel=trace[j]
        for i in range(n):
            cur=node[i]
            path[i,j]=cur
            if cur>=NSTATE:
                slot=cur-NSTATE
                if not take[i,slot]:
                    continue
            else:
                w,h=divmod(cur,H)
                if not move[i,w,h]:
                    continue
                if h:
                    node[i]=cur-1
                    continue
                slot=SLOT[w]
                if from_gap[i,slot]:
                    node[i]=NSTATE+slot
                    continue
            node[i]=sel[i,slot-1]*H+H-1 if slot else -1
        check((node>=0).all() if j else (node==-1).all())
    for i in range(n):
        seq=path[i]
        wordpath=seq[seq<NSTATE]//H
        seqwords=wordpath[np.r_[True,np.diff(wordpath)!=0]]
        check(np.array_equal(LOCAL[seqwords],y[i]),'trace disagrees')
    return y,s,path


def row(st,i):
    return tuple(a[i:i+1] for a in st)


def merge(states):
    return tuple(np.concatenate([st[i] for st in states],axis=0) for i in range(4))


def same(a,b):
    return all(u.shape==v.shape and u.dtype==v.dtype and u.tobytes()==v.tobytes() for u,v in zip(a,b))


def reference(e,w,st,r,trace):
    y,s,path=backtrack(st,r,trace)
    z,ref=viterbi.search(e,np.full(len(e),e.shape[1]),w['leave'],w['gaps'])
    check(np.array_equal(y,z) and ref.tobytes()==s.tobytes(),'official search')
    return y,s,path


def active(t):
    return np.r_[(H*SLOT[:,None]+np.arange(1,H+1)<=t).ravel(),H*np.arange(7)+1<=t]


ORDER=np.r_[np.repeat(SLOT+1,H),np.arange(7)]
HEADER=struct.Struct('<4sI32s32s')
TAG=32


def identity(w):
    cfg=dict(algorithm='one-frame-v1',temp=TEMP,alpha=1.,coefficients=fingers(w),
             source_manifest=sha((ROOT/'pins.json').read_bytes()))
    return hashlib.sha256(json.dumps(cfg,sort_keys=True).encode('utf8')).digest()


def prefix(x):
    check(x.ndim==2 and x.shape[1]==D and x.dtype.str=='<f4' and np.isfinite(x).all())
    return hashlib.sha256(x.tobytes()).digest()


def rank(h,m):
    # Encode a partial six-slot word history in mixed radix, product 64000.
    out=np.zeros(len(h),dtype='<i4')
    check((h>=0).all() and ((h>>(5*m))==0).all())
    for j in range(6):
        used=m>j
        d=(h[used]>>(5*(m[used]-1-j)))&31
        check(np.all(d<SLOTS[j]))
        out[used]=out[used]*SLOTS[j]+d
    check(np.all(out<=63999))
    return out.astype('<u2')


def unrank(z,m):
    y=z.astype('<i4')
    out=np.zeros_like(y)
    for j in range(5,-1,-1):
        used=m>j
        out[used]|=(y[used]%SLOTS[j])<<(5*(m[used]-j-1))
        y[used]//=SLOTS[j]
    check((y==0).all())
    return out


def pack(st,ident,x):
    check(len(st[0])==1)
    a=active(len(x))
    f,h,g,u=st
    score=np.r_[f.ravel(),g.ravel()]
    words=np.r_[h.ravel(),u.ravel()]
    check(np.isfinite(score[a]).all() and np.isneginf(score[~a]).all() and (words[~a]==0).all())
    packet=(HEADER.pack(b'SV01',len(x),ident,prefix(x))+score[a].astype('<f8').tobytes()+
            rank(words[a],ORDER[a]).tobytes())
    return packet+hashlib.sha256(packet).digest()


def unpack(packet,ident,x):
    check(len(packet)>=HEADER.size+TAG and packet[-TAG:]==hashlib.sha256(packet[:-TAG]).digest(),'receipt')
    tag,t,mid,b=HEADER.unpack_from(packet)
    check(tag==b'SV01' and mid==ident and t==len(x) and b==prefix(x),'binding')
    a=active(t)
    n=int(a.sum())
    check(len(packet)==HEADER.size+TAG+10*n)
    score=np.full(len(a),-np.inf)
    score[a]=np.frombuffer(packet,'<f8',n,offset=HEADER.size)
    check(np.isfinite(score[a]).all())
    h=np.zeros(len(a),dtype='<i4')
    h[a]=unrank(np.frombuffer(packet,'<u2',n,offset=HEADER.size+8*n),ORDER[a])
    return score[:NSTATE].reshape(1,51,H),h[:NSTATE].reshape(1,51,H),score[None,NSTATE:],h[None,NSTATE:]


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise ValueError('bad input accepted')


def collision_report(w,v,r):
    pair,info=collision_pair(w,v)
    seq,e,e2,extra=explicit_suffix(w,v,pair)
    info.update(extra)
    for mode,ew,ev in [('stream',e,e2),('batched',batched(w,seq),batched(v,seq))]:
        a=run(ew[:,:1],r)
        b=run(ev[:,:1],r)
        check(same(row(a,0),row(a,1)) and not same(row(b,0),row(b,1)),mode)
        check(same(cut(row(a,0),1,r),cut(row(a,1),1,r)))
        official=[]
        for head,em in ((w,ew),(v,ev)):
            tr=[]
            st=run(em,r,trace=tr)
            y,s,path=reference(em,head,st,r,tr)
            official.append(y.tolist())
            if mode=='batched':
                yi=curve.decode(seq.reshape(-1,D),np.arange(3)*54,np.ones(2,dtype=bool),head,TEMP,1.)
                check(np.array_equal(yi,y))
        check(official==[info['old_path_words'],info['new_path_words']])
        check(np.array_equal(ew[0,1:],ew[1,1:]) and np.array_equal(ev[0,1:],ev[1,1:]))
        info[mode]=dict(parent_prefix_equal=True,new_prefix_equal=False,
                        parent_state_sha256=sha(b''.join(u.tobytes() for u in row(a,0))))
    return info


def disagreement(y,s,p,st,ref,st_ref):
    z,u,q=ref
    changed=np.any(y!=z,axis=1)
    path=np.any(p!=q,axis=1)
    sc=s.view('<u8')!=u.view('<u8')
    return dict(n=len(y),scores=int(sc.sum()),words=int(changed.sum()),slot_misses=[int(k) for k in (y!=z).sum(0)],
        paths=int(path.sum()),same_words_different_path=int((~changed & path).sum()),
        state=sum(not same(row(st,i),row(st_ref,i)) for i in range(len(y))))


def total(values):
    return {k:(np.sum([x[k] for x in values],axis=0).tolist() if k=='slot_misses' else sum(x[k] for x in values)) for k in values[0]}


def checkpoint_test(ee,ids,x,r):
    counters=collections.Counter()
    sizes={}
    states=[initial(len(x)),initial(len(x))]
    selected={}
    # Cheap online checkpoints need only current DP state, not full paths.
    for t in range(T+1):
        for i in (0,1):
            if t:
                states[i]=advance(states[i],t-1,ee[i][:,t-1],r)
            st=states[i]
            payload=[pack(row(st,k),ids[i],x[k,:t]) for k in range(len(x))]
            restored=merge([unpack(pkt,ids[i],x[k,:t]) for k,pkt in enumerate(payload)])
            check(same(restored,st) and same(cut(restored,t,r),cut(st,t,r)))
            counters['lossless_envelopes']+=len(x)
            sizes[str(t)]=len(payload[0])
            if t in CUTS:
                selected[i,t]=restored
                bad=payload[0]
                counters['bad_version']+=reject(unpack,bad,ids[1-i],x[0,:t])
                counters['bit_flip']+=reject(unpack,bad[:-3]+bytes([bad[-3]^1])+bad[-2:],ids[i],x[0,:t])
                counters['wrong_prefix']+=reject(unpack,bad,ids[i],x[1,:t])
                counters['wrong_position']+=reject(unpack,bad,ids[i],x[0,:t-1])
    a=initial(1)
    base=sum(ar.nbytes for ar in a)
    sl={k:sizes[k]for k in ['0','1','9','27','54','55','81','109','120','121']}
    for count in range(7):
        vals=np.arange(np.prod(SLOTS[:count],dtype=int),dtype='<i4')
        lengths=np.full(len(vals),count)
        check(np.array_equal(rank(unrank(vals,lengths),lengths),vals))
        counters['grammar_codes']+=len(vals)
    return dict(checks=dict(counters),packet_bytes=sl,full_state=base+84,without_cut=base,
                score_and_rank_bytes_full=4660,feature_bytes=T*D*4,q9_bytes=T*31*2,
                shadow_max_bytes=2*sizes[str(T)],extra_trace_per_tick_bytes=66),selected


def trials(w,v,approx,inputs,core):
    q,x=timer('feature_ns',features,inputs,core)
    n,t,_=x.shape
    check(n==8 and t==T)
    r=rates(w)
    check(same(r,rates(v)))
    ids=[identity(w),identity(v)]
    heads=[w,v]
    ee=[timer('emissions0_ns',emissions,w,x),timer('emissions4_ns',emissions,v,x)]
    ck,checkpoints=timer('pack_validate_all_ns',checkpoint_test,ee,ids,x,r)
    refs=[]
    finals=[]
    traces=[]
    mode=[]
    for j in (0,1):
        tr=[]
        st=timer('dp_ns',run,ee[j],r,None,0,tr)
        gt=reference(ee[j],heads[j],st,r,tr)
        refs.append(gt)
        finals.append(st)
        traces.append(tr)
        be=batched(heads[j],x)
        tt=[]
        bs=run(be,r,trace=tt)
        bgt=reference(be,heads[j],bs,r,tt)
        check(np.array_equal(curve.decode(x.reshape(-1,D),np.arange(n+1)*T,np.ones(n,bool),heads[j],TEMP,1.),bgt[0]))
        mode.append(disagreement(*bgt,bs,gt,st))
    tr=[]
    ae=emissions(approx,x)
    ap=run(ae,r,trace=tr)
    ap_result=disagreement(*reference(ae,approx,ap,r,tr),ap,refs[1],finals[1])
    base=disagreement(*refs[0],finals[0],refs[1],finals[1])
    records=[]
    full=collections.Counter()
    for a,b in ((0,1),(1,0)):
        for k in CUTS:
            # No hidden context altered to fit a desired output. Fixed input tensor and fixed switch.
            tr=traces[a][:k]
            mixed=run(ee[b][:,k:],r,checkpoints[a,k],k,tr)
            ref=reference(np.concatenate((ee[a][:,:k],ee[b][:,k:]),axis=1),w,mixed,r,tr)
            records.append(dict(direction=HEADS[a]+'->'+HEADS[b],cut=k,
                vs_replay=disagreement(*ref,mixed,refs[b],finals[b]),
                vs_pin=disagreement(*ref,mixed,refs[a],finals[a])))
            full['prefix_changed']+=sum(not same(row(checkpoints[a,k],i),row(checkpoints[b,k],i))for i in range(n))
            for j in [a,b]:
                # For both a pinned session and a pre-maintained shadow at the new version.
                resumed=run(ee[j][:,k:],r,checkpoints[j,k],k)
                check(same(resumed,finals[j]) and same(done(resumed,T,r),done(finals[j],T,r)))
                full['pin_continuations' if j==a else 'shadow_continuations']+=n
            rebuilt=timer('prefix_rescore_ns',emissions,heads[b],x[:,:k])
            check(same((rebuilt,),(ee[b][:,:k],)))
            prefix_state=timer('prefix_dp_ns',run,rebuilt,r)
            check(same(prefix_state,checkpoints[b,k]))
            final=run(ee[b][:,k:],r,prefix_state,k)
            check(same(final,finals[b]))
            full['full_replay']+=n
            full['extra_replay_frames']+=k*n
            full['pinned_frames']+=T*n
    total_replay=total([d['vs_replay'] for d in records])
    total_pin=total([d['vs_pin'] for d in records])
    return (dict(signal_count=n,frames=T,
                 all_zero_waveform_finite_six_words=[bool(np.all(yy[0][0]>=0))for yy in refs],
                 heads_difference=base,checkpoint=ck,stream_vs_official_batch=mode,
                 float32_delta_vs_exact=ap_result,
                 mixed_vs_replay=total_replay,mixed_vs_pin=total_pin,details=records,
                 certified_continuations=dict(full)),
            q,x,ee,ids,refs,checkpoints)


def lcp(a,b):
    d=np.flatnonzero(np.any(a.view('<u4')!=b.view('<u4'),axis=1))
    return int(d[0]) if len(d) else len(a)


def growing(w,v,inputs,core,q,x,ee,ids,refs,states):
    out=[]
    r=rates(v)
    for t in (54,81,109):
        # Only synthetic signals. Frontend statistics and time reversal depend on current clip end.
        partial,px=features(inputs[:,:160*(t-1)],core)
        shared=[lcp(px[i],x[i,:t]) for i in range(len(x))]
        # If the full clip Q9 values were already available, truncation alone still changes hdiff.
        forced=dict(field.compare(core,q[:,:t],np.full(len(q),t),['hdiff']))['hdiff']
        # Same-length context between 0 and t, then suffix from final release.
        pe=emissions(v,px)
        tr=[]
        st=run(pe,r,trace=tr)
        mixed=run(ee[1][:,t:],r,st,t,tr)
        ref=reference(np.concatenate((pe,ee[1][:,t:]),axis=1),v,mixed,r,tr)
        target=run(ee[1],r)
        rejected=0
        for i,k in enumerate(shared):
            pkt=pack(row(st,i),ids[1],px[i])
            if k<t:
                rejected+=reject(unpack,pkt,ids[1],x[i,:t])
            # At a certified common prefix, scores, recurrence and members are identical.
            prefix_state=run(pe[i:i+1,:k],r)
            save=pack(prefix_state,ids[1],px[i,:k])
            restored=unpack(save,ids[1],x[i,:k])
            fresh=run(ee[1][i:i+1,k:],r,restored,k)
            check(same(fresh,row(target,i)))
        out.append(dict(t=t,n=len(x),q9_mismatch=int(np.any(partial!=q[:,:t],axis=(1,2)).sum()),
             independent_reverse_or_context_mismatch=int(np.any(forced!=x[:,:t],axis=(1,2)).sum()),
             changed_prefix_count=rejected,lcp_min=min(shared),lcp_max=max(shared),lcp_sum=sum(shared),
             prefix_unchanged_count=shared.count(t),replayed_frames=sum(T-k for k in shared),
             only_new_frames=disagreement(*ref,mixed,refs[1],target),
             repaired_same_as_full=len(x)))
    return out


def trace_bytes(trace,i):
    rows=[]
    for move,from_gap,take,sel in trace:
        flags=np.r_[move[i].ravel(),from_gap[i],take[i]]
        rows.append(np.packbits(flags).tobytes()+sel[i].astype('u1').tobytes())
    return b''.join(rows)


def read_trace(data):
    check(len(data)%66==0)
    rows=np.frombuffer(data,dtype='u1').reshape(-1,66)
    out=[]
    for p in rows:
        bits=np.unpackbits(p[:60]).astype(bool)
        sel=p[60:].astype(int)
        check(not bits[473:].any() and np.all((sel>=BASE)&(sel<BASE+SLOTS)))
        out.append((bits[:459].reshape(1,51,H),bits[459:466][None],bits[466:473][None],sel[None]))
    return out


def verify_traces(ee,refs,r):
    n=0
    for e,ref in zip(ee,refs):
        tr=[]
        st=run(e,r,trace=tr)
        for i in range(len(e)):
            wire=trace_bytes(tr,i)
            restored=read_trace(wire)
            got=backtrack(row(st,i),r,restored)
            check(same(got,row(ref,i)))
            n+=1
    return dict(traces=n,bytes_each=66*T,bytes_per_tick=66)


def db_open(db):
    c=sqlite3.connect(db,isolation_level=None)
    c.execute('PRAGMA temp_store=MEMORY')
    c.execute('PRAGMA synchronous=FULL')
    return c


def db_read(db):
    c=db_open(db)
    try:
        c.execute('BEGIN')
        state=c.execute('SELECT gen,t,h,payload FROM active WHERE pk=1').fetchone()
        count=c.execute('SELECT count(*) FROM log').fetchone()[0]
        check(count==state[0])
        return state
    finally:
        c.close()


def publish(db,req,expected,t,head,token,fail=0):
    # Only the verified producer may call this local sink. Verify the input binding before use.
    c=db_open(db)
    event=struct.pack('<QIB',expected,t,head)+hashlib.sha256(token).digest()
    try:
        c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT gen,t,h,payload FROM active WHERE pk=1').fetchone()
        repeated=c.execute('SELECT event FROM log WHERE req=?',(req,)).fetchone()
        if repeated is not None:
            check(repeated[0]==event,'request alias')
            c.execute('COMMIT')
            return 'duplicate',old
        check(expected==old[0] and t>=old[1],'epoch')
        check(c.execute('UPDATE active SET gen=?,t=?,h=?,payload=? WHERE pk=1 AND gen=?',
                        (expected+1,t,head,token,expected)).rowcount==1)
        if fail==1:
            os._exit(71)
        c.execute('INSERT INTO log VALUES(?,?)',(req,event))
        if fail==2:
            os._exit(72)
        c.execute('COMMIT')
        if fail==3:
            os._exit(73)
        return 'committed',(expected+1,t,head,token)
    finally:
        c.close()


def storage_one(base,i,fail,x,ids,ee,states,r):
    import subprocess
    db=base/('stream-%d-%d.db'%(i,fail))
    source=x[i]
    start=pack(row(states[0,54],i),ids[0],source[:54])
    other=pack(row(states[1,54],i),ids[1],source[:54])
    c=db_open(db)
    try:
        check(c.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete')
        c.execute('CREATE TABLE active(pk INTEGER PRIMARY KEY,gen INTEGER,t INTEGER,h INTEGER,payload BLOB)')
        c.execute('CREATE TABLE log(req INTEGER PRIMARY KEY,event BLOB)')
        c.execute('INSERT INTO active VALUES(1,0,54,0,?)',(start,))
    finally:
        c.close()
    start_state=db_read(db)
    if fail:
        # The child receives only a synthetic candidate in the private directory.
        (base/'candidate').write_bytes(other)
        cmd=[sys.executable,'-I','-B','-c',
             'import runpy,sys;runpy.run_path(sys.argv.pop(1),run_name="__main__")',
             str(ROOT/'stream.py'),'--interrupt',str(db),str(fail)]
        proc=subprocess.run(cmd,cwd=ROOT,timeout=30,stdin=subprocess.DEVNULL,capture_output=True)
        check(proc.returncode==70+fail,'injection missed')
        check(db_read(db)==((1,54,1,other)if fail==3 else start_state))
    status,cur=publish(db,1,0,54,1,other)
    check(status==('duplicate' if fail==3 else 'committed') and db_read(db)==cur)
    check(reject(publish,db,1,0,54,0,start) and reject(publish,db,9,0,54,0,start))
    live=unpack(cur[3],ids[1],source[:54])
    y=run(ee[1][i:i+1,54:81],r,live,54)
    check(same(y,row(states[1,81],i)))
    publish(db,2,1,81,1,pack(y,ids[1],source[:81]))
    # Rewind the head only. Roll back to v0 at the CURRENT cursor, not at 54.
    check(reject(publish,db,8,2,54,0,start))
    p0=unpack(start,ids[0],source[:54])
    restored=run(ee[0][i:i+1,54:81],r,p0,54)
    check(same(restored,row(states[0,81],i)))
    marker=pack(restored,ids[0],source[:81])
    check(publish(db,3,2,81,0,marker)[0]=='committed')
    check(publish(db,1,0,54,1,other)==('duplicate',(3,81,0,marker)))
    live=db_read(db)
    old=unpack(live[3],ids[live[2]],source[:live[1]])
    end=run(ee[0][i:i+1,81:],r,old,81)
    publish(db,4,3,T,0,pack(end,ids[0],source))
    valid=db_read(db)
    again=unpack(valid[3],ids[valid[2]],source)
    check(valid[:3]==(4,T,0) and same(again,run(ee[0][i:i+1],r)))
    return status


def transaction(x,ids,ee,states,r):
    count=collections.Counter()
    with tempfile.TemporaryDirectory(prefix='stream-store-',dir=ROOT)as d:
        sub=Path(d)
        for i in range(len(x)):
            check(storage_one(sub,i,0,x,ids,ee,states,r)=='committed')
            count['normal']+=1
        for fail in (1,2,3):
            status=storage_one(sub,fail,fail,x,ids,ee,states,r)
            count['after_exit_'+status]+=1
    return dict(verified=dict(count),transition_order=['v0@54','v4@54','v4@81','v0@81','v0@121'],
                prior_version_replay_frames=27,requests_per_run=4,rejections_per_run=3,
                interruption_points=['after_state','after_log','after_commit'])




def internal(core,q):
    port=field.front(field.encoded(q),field.CENTER,field.SCALE)
    records=[]
    active=[]
    for reverse in (False,True):
        tr=[]
        p=port[:,::-1].copy() if reverse else port
        h=field.run(core,p,np.full(p.shape[:2],.01),trace=tr)
        ba=np.stack([np.stack(mark[:2],axis=1) for mark in tr],axis=1)
        channel=h[:,:,:31]-p[:,:,1:]
        check(np.isfinite(ba).all())
        records.append(ba[:,::-1] if reverse else ba)
        active.append(channel[:,::-1] if reverse else channel)
    return records,(active[0]-active[1]).astype('<f4')


def recurrent_audit(core,q,x):
    (f,b),visible=internal(core,q)
    check(visible.tobytes()==x[:,:,155:].tobytes())
    rows=[]
    for t in (54,81,109):
        (pf,pb),active_output=internal(core,q[:,:t])
        changes=lambda a,z:int(np.any(a.view('<u8')!=z[:,:t].view('<u8'),axis=(1,2,3,4)).sum())
        rows.append(dict(t=t,forward_changed=changes(pf,f),backward_changed=changes(pb,b),
                         hdiff_channels_changed=int(np.any(active_output!=visible[:,:t],axis=(1,2)).sum())))
        check(rows[-1]['forward_changed']==0)
    return dict(ba_shape=list(f.shape),matches_last_31_channels=True,frozen_q9_prefix=rows)


def main():
    os.umask(0o077)
    if sys.argv[1]=='--interrupt':
        db=Path(sys.argv[2]).resolve()
        check(db.parent.parent==ROOT and db.parent.name.startswith('stream-store-'))
        check(int(sys.argv[3])in (1,2,3))
        publish(db,1,0,54,1,(db.parent/'candidate').read_bytes(),int(sys.argv[3]))
        raise ValueError('injection')
    src=Path(sys.argv[1]).resolve()
    w,v,approx,patch=load(src)
    r=rates(w)
    example=collision_report(w,v,r)
    c=active_child()
    inputs=synthesise()
    results,q,x,ee,ids,refs,states=trials(w,v,approx,inputs,c)
    out=dict(heads=[uid.hex() for uid in ids],patch=patch,counterexample=example,
             synthesis=results,growing_clip=growing(w,v,inputs,c,q,x,ee,ids,refs,states),
             recurrent=recurrent_audit(c,q,x),trace_check=verify_traces(ee,refs,r),sqlite=transaction(x,ids,ee,states,r))
    TIMER.update(python=sys.version.split()[0],numpy=np.__version__,sqlite=sqlite3.sqlite_version)
    for name,values in [('stream_result.json',out),('stream_time.json',TIMER)]:
        payload=(json.dumps(values,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode('utf8')
        if len(sys.argv)>2 and sys.argv[2]=='--check':
            if name=='stream_result.json':
                check((ROOT/name).read_bytes()==payload,'backend or result mismatch')
        else:
            with (ROOT/name).open('xb') as f:
                f.write(payload)
        print(name,len(payload),sha(payload))


if __name__=='__main__':
    main()
