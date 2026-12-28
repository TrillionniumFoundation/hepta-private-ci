"""Two checked native products, one frozen source and an independent integer oracle."""
from collections import Counter
import ctypes
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import struct
import sys

from artifact_set import sealed_load

CAP=1048576
MASK=(1<<64)-1
Q=1<<32
T=1<<24


def check(ok):
    if not ok:
        raise ValueError("joint arithmetic mismatch")


def word(*items):
    return struct.pack("<"+"Q"*len(items),*(k&MASK for k in items))


def unpack(raw):
    return struct.unpack("<"+"Q"*(len(raw)//8),raw)


def pack16(row):
    return struct.pack("<"+"h"*len(row),*row)


def bounded(x,lo,hi):
    return min(hi,max(lo,x))


def even(x,den):
    q,r=divmod(x,den)
    return q+int(2*r>den or (2*r==den and q%2==1))


def blob(source):
    return ctypes.create_string_buffer(source,max(len(source),1))


class Check:
    def __init__(self,root,receipt):
        self.stats=Counter()
        self.rolling=sha256()
        self.handles=[]
        self.fn={}
        self.last=None
        for name,item in receipt["artifacts"].items():
            pair=[]
            for key,tag in (("development",".seed"),("selfhost","")):
                info=item[key]
                (symbol,)=info["symbols"]
                f=sealed_load(root/(name+tag+".so"),info,self.handles,{symbol:6})[symbol]
                pair.append(f)
            self.fn[name]=pair

    def call(self,name,src,out,work=b"",expected=None,workspace=None):
        self.last=name,self.stats[name]
        if type(out)==int:
            out=bytes([165])*out
        if type(work)==int:
            work=bytes(work)
        check(max(map(len,(src,out,work)))<=CAP)
        copies=[]
        for fn in self.fn[name]:
            arrays=[blob(arr) for arr in (src,out,work)]
            args=[val for a,b in zip(arrays,(src,out,work)) for val in (ctypes.addressof(a),len(b))]
            size=fn(*args)
            check(arrays[0].raw[:len(src)]==src and size==len(out))
            copies.append((arrays[1].raw[:size],arrays[2].raw[:len(work)]))
        check(copies[0]==copies[1])
        got,wrote=copies[0]
        if expected is not None:
            check(got==expected)
        if workspace is not None:
            check(wrote==workspace)
        self.stats[name]+=1
        self.rolling.update(name.encode()+b"\0")
        for v in (src,out,work,got,wrote):
            self.rolling.update(word(len(v))+v)
        return got,wrote


def memory(test,rng):
    summary=Counter()
    probes=(-4096,-4095,-2049,-2048,-2047,-1,0,1,2047,2048,2049,4095,4096)
    weights=(-32768,-4097,-4096,-2048,-1,0,1,2048,4096,4097,32767)
    def entry(x,hidden,outputs,wi,bias,wo):
        costs=[sum(a*b for a,b in zip(x,wi[i::hidden],strict=True)) for i in range(hidden)]
        raw=word(*(n+(1<<40) for n in costs),0)
        test.call("memory_cell_q12_dot",pack16(wi),len(raw),pack16(x),raw,pack16(x))
        pre=[(v+2048)//4096+b for v,b in zip(costs,bias,strict=True)]
        h=[bounded(n,-4096,4096) for n in pre]+[4096]
        actual=word(*(v&65535 for v in h))
        test.call("memory_cell_q12_clip",pack16(bias),raw,expected=actual)
        logits=[sum(v*w for v,w in zip(h,wo[j::outputs],strict=True)) for j in range(outputs)]
        bits=sum((v>=0)<<i for i,v in enumerate(logits))
        test.call("memory_cell_q12_logits",pack16(wo),outputs*8,actual,
                  word(*logits),actual[:-8]+word(bits))
        summary.update(cases=1,hidden=hidden,logits=outputs,clipped=sum(abs(v)>4096 for v in pre),
                       ties=sum(v%4096==2048 for v in costs),zero=sum(x==0 for x in logits))
    for x in probes:
        for w in weights:
            entry([x],1,3,[w],[0],[1,-1,0,0,0,0])
    for n in range(385):
        a,h,b=(512,1024,32) if n==0 else (rng.randint(1,16),rng.randint(1,40),rng.randint(1,32))
        entry(rng.choices(probes,k=a),h,b,rng.choices(weights,k=a*h),
              rng.choices(weights,k=h),rng.choices(weights,k=(h+1)*b))
    return summary


def calibration(test,rng):
    ppm=1000000
    summary=Counter()
    def trial(seq,e,z,d,minimum,maximum,low,high,limit,activity,count):
        src=[1,seq,1,3,e,z,d,minimum,maximum,low,high,limit,activity,count,0,0]
        status=conf=ood=abstain=0
        if not 1<=seq<=3:
            ood=ppm
            abstain=1
            summary["expired"]+=1
        elif e<0:
            status=1
        elif not z or not d:
            status=2
        else:
            num=min(MASK,e*ppm)
            conf=max(0,ppm-num//z)
            ood=min(ppm,num//d)
            abstain=int(conf<minimum or ood>maximum or not low<=activity<=high or count>limit)
            summary["saturated"]+=int(e*ppm>MASK)
            summary["abstain" if abstain else "use"]+=1
        summary["status_"+str(status)]+=1
        test.call("neuron_calibration",word(*src),160,
                  expected=word(1,status,conf,ood,abstain,*src[1:14],0,0))
    for seq in (0,1,2,3,4):
        for e in (-1,0,1,2,T//2,T-1,T,T+1,MASK//ppm,MASK//ppm+1,MASK//2):
            for z,d in ((0,0),(0,T),(T,0),(T,T),(MASK//2,MASK//2)):
                for a in (0,249999,250000,750000,750001,ppm):
                    trial(seq,e,z,d,500000,500000,250000,750000,1,a,1)
    for _ in range(4096):
        r=lambda:rng.randrange(ppm+1)
        trial(2,rng.randrange(2*T),rng.randint(1,T),rng.randint(1,T),r(),r(),
              *sorted([r(),r()]),rng.randrange(8),r(),rng.randrange(8))
    return summary


def recursive(test,rng):
    summary=Counter()
    def trial(a,b,t,events):
        n=len(events)
        src=word(1,n,t,a,b,0,0,0)+b"".join(word(*e) for e in events)
        values=[0]*n+[t]
        hits=0
        for i in reversed(range(n)):
            x,g=events[i]
            v=g*values[i+1]
            summary["ties"]+=int(v%Q==Q//2)
            raw=x+even(v,Q)
            values[i]=bounded(raw,a,b)
            hits+=int(values[i]!=raw)
        expected=word(1,0,n,hits,8*(n+1),len(src))+src+word(*values,0,0)
        test.call("ndu_recursive",src,len(expected),8*(n+1)+24,expected)
        summary.update(paths=1,events=n,clamped=hits)
    for lo,hi in ((-5,7),(-2*Q,2*Q),(-(1<<63),(1<<63)-1)):
        for v in (lo,lo+1,-3,-1,0,1,3,hi-1,hi):
            for g in (0,1,Q//2,Q-1,Q):
                for x in (lo,0,hi):
                    trial(lo,hi,v,[(x,g)])
        for n in (2,3,7,16,31,96,512):
            for j in range(12):
                trial(lo,hi,rng.randint(lo,hi),
                      [(rng.randint(lo,hi),rng.randint(0,Q)) for i in range(n)])
    return summary
def trunc(a,b):
    return (-1 if a<0 else 1)*(abs(a)//b)


def sparse(rng,d,bound):
    left=bound
    a=[0]*d
    for _ in range(min(d,4)):
        j=rng.randrange(d)
        v=rng.randint(-left,left)
        a[j]+=v
        left-=abs(v)
    return a


def plasticity(test,rng):
    info=Counter()
    def step(frame,answer):
        test.call("neuron_plasticity",word(1,*frame),8*(len(answer)+1),expected=word(1,*answer))
        info["op"+str(frame[0])]+=1
    def trial(history,mod,rate,cap,limit,pairs):
        n=len(history)
        d=len(history[0])
        total=[0]*d
        for i,point in enumerate(history):
            next_total=[u+v for u,v in zip(total,point,strict=True)]
            step([1,d,n,i,d,0,0,0,0,0,i+1,*total,*point],[1,0,d,*next_total])
            total=next_total
        e=[trunc(x,n) for x in total]
        step([2,d,n,n,0,0,0,*total],[2,0,d,*e])
        def q(x):
            info["ties"]+=int(x%T==T//2)
            return even(x,T)
        def dot(x,y):
            return q(sum(a*b for a,b in zip(x,y,strict=True)))
        vals=[]
        for a,b in pairs:
            pe,pm=dot(a,e),dot(b,mod)
            v=q(q(rate*pm)*pe)
            val=bounded(v,-cap,cap)
            info["local_clamp"]+=int(v!=val)
            step([3,d,len(mod),rate,cap,0,0,*e,*mod,*a,*b],[3,0,0,pe,pm,val,int(v!=val)])
            vals.append(val)
        norm=sum(map(abs,vals))
        projected=vals if norm<=limit else [trunc(v*limit,norm) for v in vals]
        check(sum(map(abs,projected))<=limit)
        info["global_clamp"]+=int(norm>limit)
        step([4,len(vals),limit,*vals],[4,int(norm>limit),len(vals),*projected])
    for n,d,size,err,zero,v in (
        (0,0,0,1,1,[]),(1025,1,1,1,0,[0]),(1,0,0,2,0,[]),(1,257,257,2,0,[]),
        (1,2,1,3,1,[0,0]),(2,1,2,4,0,[0]),(1,1,1,5,0,[-(1<<63)]),(1,2,2,5,0,[4*T,1])):
        step([1,d,n,0,size,0,0,int(not zero),0,0,0,*([0]*len(v)),*v],[1,err,len(v),*([0]*len(v))])
        info["refusals"]+=1
    for x in (-4*T,-T-1,-3,-1,0,1,3,T+1,4*T):
        for r in (0,1,T//2,T-1,T):
            trial([[x]],[-T],r,T,3*T//2,[([u],[v]) for u in (T//2,-T,T) for v in (-T,T)])
    trial([[(-1)**i*(4*T-i)] for i in range(1024)],[T],T,T,T,[([T],[T])])
    trial([[4*T]+[0]*255],[-T]*8,T,4*T,4*T,[([T]+[0]*255,[T]+[0]*7)]*256)
    for _ in range(360):
        d=rng.randint(1,12)
        m=rng.randint(1,8)
        trial([sparse(rng,d,4*T) for _ in range(rng.randint(1,10))],
              [rng.randint(-T,T) for _ in range(m)],rng.randint(0,T),
              rng.randint(1,T//4),rng.randint(1,T//8),
              [(sparse(rng,d,T),sparse(rng,m,T)) for _ in range(rng.randint(1,12))])
    return info


def temporal(test,rng):
    info=Counter()
    def q(x):
        info["ties"]+=int(x%T==T//2)
        return even(x,T)
    def power(base,k):
        v=T
        while k:
            if k&1:
                v=q(v*base)
            k//=2
            if k:
                base=q(base*base)
        return v
    def dot(a,b):
        return q(sum(x*y for x,y in zip(a,b,strict=True)))
    def run(traces,groups,base,rate,cap,limit,mode):
        name="neuron_temporal_credit"
        g=len(groups)
        weights=[w for a,b in groups for w in a+b]
        totals=[0]*g
        for i,(e,m,lag) in enumerate(traces):
            src=word(1,1,g,len(e),len(m),i,lag,base,rate,cap,limit,mode,0,0,0,0,
                     *e,*m,*weights,*totals)
            decay=power(base,lag)
            proj=[dot(m,b) for a,b in groups]
            scalar=trunc(sum(proj),g) if mode==2 else 0
            mp=(proj,proj[1:]+proj[:1],[scalar]*g,[0]*g)[mode]
            for j,(a,b) in enumerate(groups):
                totals[j]+=q(q(rate*q(dot(e,a)*decay))*mp[j])
            ans=word(1,1,g,i+1,decay,scalar,0,0,*totals)
            test.call(name,src,len(ans),expected=ans)
            info["arm_"+str(mode)]+=1
            info["zero_decay"]+=int(not decay)
        n=len(traces)
        src=word(1,2,g,0,0,n,0,0,0,cap,limit,0,0,0,0,0,*totals)
        vals=[bounded(x,-cap,cap) for x in totals]
        hits=sum(abs(v)>cap for v in totals)
        norm=sum(map(abs,vals))
        full=int(norm>limit)
        if full:
            vals=[trunc(v*limit,norm) for v in vals]
        check(sum(map(abs,vals))<=limit and (mode!=3 or not any(vals)))
        ans=word(1,2,g,n,hits+full,norm,full,0,*vals)
        test.call(name,src,len(ans),expected=ans)
        info.update(local_clamp=hits,global_clamp=full,paths=1)
    for mode in range(4):
        for base in (0,1,T//2,T-1,T):
            run([([(-1)**i*(4*T-i)],[T,-T],k) for i,k in enumerate((0,1,2,3,33,4095,1<<32,MASK))],
                [([T],[T,0]),([-T],[0,T]),([T//2],[-T,0])],base,T,T,2*T,mode)
        run([([4*T]+[0]*255,[T]*8,1)],[([T]+[0]*255,[T]+[0]*7)]*256,T,T,T,4*T,mode)
        run([([4*T],[T],0)]*1024,[([T],[T]),([-T],[T])],T,T,T,T,mode)
    for _ in range(96):
        d,m,g=rng.randint(1,16),rng.randint(1,8),rng.randint(2,12)
        traces=[(sparse(rng,d,4*T),[rng.randint(-T,T) for _ in range(m)],rng.randrange(12))
                for _ in range(rng.randint(1,15))]
        groups=[(sparse(rng,d,T),sparse(rng,m,T)) for _ in range(g)]
        params=rng.randrange(T+1),rng.randrange(T+1),rng.randint(1,T//16),rng.randint(1,T//32)
        for mode in range(4):
            run(traces,groups,*params,mode)
    return info


def intuition(test,rng):
    info=Counter()
    minimum=maximum=Q//2

    def pool(rows):
        legal=[i for i,r in enumerate(rows) if r[0] and not r[1]]
        good=[i for i in legal if rows[i][3]>=minimum and rows[i][4]<=maximum]
        return legal,good

    def trial(rows,risk=0,route=0,assignment=(0,0,0,0)):
        mode,key,draw,reserve=assignment
        n=len(rows)
        legal,good=pool(rows)
        src=word(1,n,minimum,maximum,risk,route,*assignment)+b"".join(word(*r) for r in rows)
        probs=[r[-1] for r in rows]
        invalid=next((i for i,p in enumerate(probs) if p and i not in good),MASK)
        error=0
        if mode:
            if not key:
                error=1
            elif draw==Q:
                error=2
            elif invalid!=MASK:
                error=5
            elif sum(probs)+reserve!=Q:
                error=3
        which=MASK
        if error:
            typ,reason=3,0
            if error==5:
                which=invalid
        elif risk==2 or route:
            typ,reason=1,1
        elif not legal:
            typ,reason=2,1
        elif not good:
            typ,reason=1,2 if any(rows[i][4]>maximum for i in legal) else 3
        elif mode:
            typ,reason=2,2
            prefix=0
            for i,p in enumerate(probs):
                prefix+=p
                if draw<prefix:
                    typ,reason,which=0,0,i
                    break
        else:
            typ,reason=0,0
            which=max(good,key=lambda i:(rows[i][2],rows[i][3],-i))
        if error or typ==1:
            dist=[0,Q if typ==1 else 0]+[0]*n
        elif mode:
            dist=[reserve,0,*probs]
        else:
            dist=[Q*(typ==2),0]+[Q*(i==which) for i in range(n)]
        check(sum(dist)==(0 if error else Q))
        ans=word(1,error,typ,reason,which,n,*dist)
        test.call("intuition_calibrated",src,len(ans),expected=ans)
        info["error_"+str(error) if error else "route_"+str(typ)+"_"+str(reason)]+=1
    lo,hi=-(1<<63),(1<<63)-1
    for x in (lo,-1,0,1,hi):
        for y in (lo,-1,0,1,hi):
            for c in (Q//2-1,Q//2,Q//2+1):
                for d in (Q//2,Q//2+1):
                    trial([(1,0,x,c,d,0),(1,0,y,Q//2,0,0)])
    pair=[(1,0,hi,Q,0,Q//4),(1,0,lo,Q,0,Q//4)]
    for draw in (0,Q//4-1,Q//4,Q//2-1,Q//2,Q-1,Q):
        for risk in range(3):
            for route in range(2):
                trial(pair,risk,route,(1,1,draw,Q//2))
                trial(pair,risk,route,(1,0,draw,Q//2))
                trial(pair,risk,route,(1,1,draw,Q//2-1))
                trial([(1,1,*pair[0][2:]),pair[1]],risk,route,(1,1,draw,Q//2))
    for j in range(1024):
        n=128 if j%128==0 else rng.randint(1,14)
        r=lambda:rng.choice((0,Q//2-1,Q//2,Q//2+1,Q))
        rows=[[rng.randrange(2),rng.randrange(2),rng.choice((lo,hi,-1,0,1)),r(),r(),0] for _ in range(n)]
        legal,good=pool(rows)
        left=Q
        for i in good:
            rows[i][-1]=rng.randint(0,left)
            left-=rows[i][-1]
        risk,route=rng.randrange(3),int(j%9==0)
        trial(rows,risk,route)
        trial(rows,risk,route,(1,1,rng.randrange(Q),left))
    return info




def run(folder):
    data=Path(__file__).with_name("joint_build.json").read_bytes()
    check(sha256(data).hexdigest()=="38ed7e158ffa6044bc3cdc855633d060bf890c6a95fa3cf316435d482d2249d0")
    test=Check(folder,json.loads(data))
    rng=Random(33718)
    try:
        results={f.__name__:f(test,rng) for f in (memory,calibration,recursive,plasticity,temporal,intuition)}
    except Exception:
        print(test.last,file=sys.stderr)
        raise
    return dict(results=results,calls=dict(test.stats),sha=test.rolling.hexdigest(),
                program=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
