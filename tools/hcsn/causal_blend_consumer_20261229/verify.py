"""Independent standard-library cross-check of HCSNBM01 and the Rust fixture transcript."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import re
import struct

HERE = Path(__file__).resolve().parent
Q = 2**24
PIN = "fa59b52f17577b4b2897b94e4225098905eaf977e4962501c54ec07e2d40c2b5"
SRC = "4ae8ed68ba8aeae977038e2a3e2f4bc3a0092dc44d37a0c6cb952f89804b9041"
OP = "d9edc82d006eec77103d185ec55a47e0c3152e86e99d4fdbbd481c905163d866"
METHOD = ("four", "jeffreys")
WIDTH = {"0.1B":1024,"0.5B":2048,"1B":2560}


def check(x, what):
    if not x:
        raise ValueError(what)


def hash_bytes(data):
    return sha256(data).digest()


def display(data):
    return hash_bytes(data).hex()


def word(x):
    check(0 <= x <= 1, "probability domain")
    return math.floor(x*Q+0.5)


def f32(x):
    return struct.unpack(">f",struct.pack(">f",x))[0]


def alarm(p, cost):
    # A dyadic p has an exact comparison to the rational boundary.
    a,b=p.as_integer_ratio()
    return 2*a < b if cost == 1 else 6*a <= 5*b


def blend(parent, other, cost, mode):
    check(cost in (1,5), "alarm cost")
    if mode == "fp32":
        orig=parent
        new=f32((parent+f32(other))/2)
        j=struct.unpack(">I",struct.pack(">f",cost/(cost+1)))[0]
        val=lambda n: struct.unpack(">f",struct.pack(">I",n))[0]
        top=j-int(not alarm(val(j),cost))
        lower,upper=val(top),val(top+1)
        encode=lambda r,s: struct.pack("<ff",r,s)
    else:
        check(mode=="q24","encoding")
        orig=word(parent)/Q
        new=((word(parent)+word(other)+1)//2)/Q
        last=(cost*Q-int(cost==1))//(cost+1)
        lower,upper=last/Q,(last+1)/Q
        encode=lambda r,s: struct.pack("<qq",word(r),word(s))
    check(alarm(lower,cost) and not alarm(upper,cost),"threshold neighbors")
    final=new
    if alarm(orig,cost)!=alarm(new,cost):
        final=lower if alarm(orig,cost) else upper
    check(alarm(final,cost)==alarm(orig,cost),"changed alert")
    return orig,final,encode(new,final)


def forecast(seq):
    # Count adjacent successes by the previous observation. Separately update
    # each of four posterior states and normalize marginal evidence.
    seen=[[0,0],[0,0]]
    modes=[(550,2,450,10),(300,20,800,100),(100,150,850,500),(50,650,998,990)]
    w=[v[0]/1000 for v in modes]
    init=lambda v: F(3,8)+F(v,16000)
    states=[word(init(v[-1])) for v in modes]
    pulls=[word(init(v[-1])/4) for v in modes]
    result=[[],[]]
    for i,s in enumerate(seq):
        if i:
            seen[seq[i-1]][s]+=1
        n0,n1=seen[s]
        result[1].append((2*n1+1)/(2*(n0+n1+1)))
        hazard=[]
        for j,(_,low,hi,_) in enumerate(modes):
            low/=1000
            hi/=1000
            x=(states[j]-3*Q//8)*16/Q
            check(0<=x<=1,"four-mode state")
            hit=x*(1-hi if s else hi)
            likelihood=hit+(1-x)*(1-low if s else low)
            w[j]*=likelihood
            obs=word(3/8+(hit/likelihood)/16)
            states[j]=pulls[j]+(obs*3+2)//4
            x=(states[j]-3*Q//8)*16/Q
            hazard.append(low+(hi-low)*x)
        total=((w[0]+w[1])+w[2])+w[3]
        w=[v/total for v in w]
        p=0.
        for weight,risk in zip(w,hazard):
            p+=weight*risk
        result[0].append(1-p)
    return result


class Reader:
    def __init__(self,raw):
        self.data=raw
        self.i=0

    def take(self,n):
        check(0<=n<=len(self.data)-self.i,"short record")
        self.i+=n
        return self.data[self.i-n:self.i]

    def unpack(self,fmt):
        return struct.unpack(fmt,self.take(struct.calcsize(fmt)))


def panel(r,cost,flows,points):
    c,ng,n=r.unpack(">BBB")
    check((cost,flows)==(c,n),"panel header")
    warmup=4 if c==1 else 8
    rows=[]
    for _ in range(n):
        group,length=r.unpack(">BB")
        bits=int.from_bytes(r.take((length+7)//8),"little")
        check(group<ng and length>warmup and bits<2**length,"canonical bits")
        stream=[bits>>i & 1 for i in range(length)]
        preds=forecast(stream[:-1])
        rows.append((group,list(zip(stream[warmup:],preds[0][warmup-1:],
                                     preds[1][warmup-1:],strict=True))))
    check(sum(len(z) for _,z in rows)==points,"panel size")
    return ng,rows


def compare(rows,ng,scores,method,cost,mode):
    # Use exact rational loss for the rule. Accumulate a second copy in the
    # Rust binary64 loop order to compare canonical evaluation bytes.
    repo=[[F(),F()] for _ in range(ng)]
    rounded=[[0.,0.] for _ in range(ng)]
    count=[0]*ng
    fn=[0,0]
    fp=[0,0]
    trace=bytearray()
    index=0
    for group,stream in rows:
        count[group]+=1
        sq=[F(),F()]
        approx=[0.,0.]
        for sample in stream:
            y=sample[0]
            orig,new,packed=blend(scores[index],sample[method],cost,mode)
            index+=1
            trace+=packed
            for j,v in enumerate((orig,new)):
                sq[j]+=(F(v)-y)**2
                approx[j]+=(v-y)*(v-y)
                fn[j]+=int(y==0 and not alarm(v,cost))
                fp[j]+=int(y==1 and alarm(v,cost))
        for j in (0,1):
            repo[group][j]+=sq[j]/len(stream)
            rounded[group][j]+=approx[j]/len(stream)
    check(index==len(scores) and min(count)>0 and fn[0]==fn[1] and fp[0]==fp[1],"pairing")
    exact=[F(),F()]
    brier=[0.,0.]
    for g in range(ng):
        for j in (0,1):
            exact[j]+=repo[g][j]/(count[g]*ng)
            brier[j]+=rounded[g][j]/count[g]/ng
    delta=exact[0]-exact[1]
    check((delta>0)==(brier[0]>brier[1]),"history rule")
    check((delta>F(1,100))==(brier[0]>brier[1]+.01),"stress rule")
    return hash_bytes(trace),brier,fn[0],fp[0],exact


def output_digest(frame,seq,which,method):
    read=[row[8] for row in frame]
    if method:
        side=forecast(seq)[method-1]
        changed=[blend(p,q,1 if which==1 else 5,"q24")[1] for p,q in zip(read,side,strict=True)]
        check(word(changed[7])!=word(read[7]),"ineffective next request")
        read=changed
    return display(struct.pack(">9f",*read))


def replay(folder):
    data=b"".join(bytes.fromhex((folder/("blend_"+part+".hex")).read_text()) for part in "ab")
    meta=json.loads((folder/"PACKET.json").read_bytes())
    check(len(data)==meta["bytes"]==49688 and display(data)==PIN==meta["packet"],"packet pin")
    check(meta["frame_order"]==[0,3,6] and meta["new_target_labels_used"]==0,"probe identities")
    r=Reader(data)
    check(r.take(8)==b"HCSNBM01","wire version")
    archive=r.take(32)
    kernel=r.take(32)
    check(archive.hex()==SRC==meta["source"] and kernel.hex()==OP==meta["native"],"provenance")
    bits=[]
    for ref in meta["prefix_digests"]:
        check(r.take(32).hex()==ref,"workflow digest")
        bits.append(r.take(9))
    check(len({z[:8] for z in bits})==3 and all(set(x)<={0,1} for x in bits),"prefixes")
    tables=[panel(r,1,64,256),panel(r,5,40,2918)]
    reports=[]
    for name,width in WIDTH.items():
        check(r.unpack(">H")== (width,),"model width")
        pins=[r.take(32) for _ in range(4)]
        frames=[[r.unpack(">28f") for i in range(9)] for task in range(3)]
        check(all(abs(z)<=8 for stream in frames for row in stream for z in row),"frame bounds")
        check(all(0<=row[8]<=1 for stream in frames for row in stream),"PRED bounds")
        recipes=[hash_bytes(bytes([m])+b"BLEND-Q24-v1"+pins[2]+pins[3]+kernel+archive)
                 for m in range(3)]
        audits=[bytearray(b"BLENDEVAL1"+hash_bytes(data)+f) for f in recipes]
        records=[[],[],[]]
        for (ng,rows),cost,n,tag in zip(tables,[1,5],[256,2918],["short","long"],strict=True):
            p=r.unpack(f">{n}f")
            check(all(0<=v<=1 for v in p),"historical domain")
            for method,label in enumerate(METHOD,1):
                info,=[z for z in meta["results"] if (z["name"],z["tag"],z["method"])==(name,tag,label)]
                for kind in ("fp32","q24"):
                    h,b,fn,fp,exact=compare(rows,ng,p,method,cost,kind)
                    pair,b0,b1,count,alarms=r.unpack(">32sddHH")
                    check(pair==h,"ordered word pairs")
                    check(dict(pair=h.hex(),brier=[b0,b1],fn=fn,fp=fp)==info[kind],"report binding")
                    check(fn==count and fp==alarms,"alarm counts")
                    for expected,ratio,value in zip((b0,b1),exact,b,strict=True):
                        check(abs(expected-float(ratio))<1e-13 and abs(expected-value)<1e-13,"Brier proof")
                    delta=exact[0]-exact[1]
                    records[method].append(dict(panel=tag,precision=kind,brier=list(map(float,exact)),
                        fn=fn,fp=fp,delta=float(delta),qualified=delta>0,margin=delta>F(1,100)))
                    audits[method]+=h+struct.pack(">ddQQ",*b,fn,fp)
        for m,label in enumerate(METHOD,1):
            eligible=all(x["qualified"] for x in records[m])
            strict=all(x["margin"] for x in records[m])
            audits[m]+=bytes([eligible,strict])
            probes={str(j):[output_digest(frames[j],bits[j],j,method) for method in (0,m)]
                    for j in (1,2)}
            reports.append(dict(width=width,method=label,allow=eligible,strict=strict,
                        checks=records[m],readbacks=probes,evaluation=display(audits[m]),
                        artifact=[recipes[0].hex(),recipes[m].hex()]))
    check(r.i==len(data) and len(meta["results"])==12,"trailing data")
    return reports


def transcript(path,reports,require_trace):
    log=path.read_text()
    check(len(re.findall(r"test result: ok\. 1 passed; 0 failed;",log))==1,"test status")
    status=re.findall(r"BLEND width=(\d+) expert=(\w+) accepted=(\d+) margin_rejected=(\d+) tasks=(\d+) generation=(\d+)",log)
    want=[(str(z["width"]),z["method"],str(int(z["allow"])),str(int(not z["strict"])),"2","3")
          for z in reports]
    check(want==status,"per-model status")
    token=r"([a-f0-9]{64})"
    summary=re.findall(r"BLEND_COMPLETE processes=24 accepted=6 margin_rejected=6 reverted=6 authority=DENY_ALL head="+token,log)
    check(len(summary)==1,"execution summary")
    result=dict(log=display(path.read_bytes()),head=summary[0],head_recomputed=False,
                retained_and_updated_statuses_checked=6,matched_nextuse_digests=0)
    phases=re.findall(r"BLEND_PHASE width=(\d+) expert=(\d) phase=(\d) parts=([0-9a-f,]+) digest="+token,log)
    views=re.findall(r"BLEND_VIEW width=(\d+) expert=(\d) path=(\d) workflow=(\d) digest="+token,log)
    if not phases and not views and not require_trace:
        return result
    check(len(phases)==24 and len(views)==36,"incomplete trace (merge stderr with stdout)")
    roots=bytearray(b"summary")
    expected=[]
    for i,record in enumerate(reports):
        width=str(record["width"])
        method=str(1+METHOD.index(record["method"]))
        last=[]
        for j in range(4):
            w,m,s,words,digest=phases[4*i+j]
            check((w,m,s)==(width,method,str(j)),"phase order")
            parts=words.split(",")
            check(len(parts)==[1,5,7,9][j] and parts[:len(last)]==last,"phase ancestry")
            check(all(re.fullmatch(token,z) for z in parts),"stage digest shape")
            check(parts[0]==record["evaluation"],"signed observation inputs")
            if j:
                check(parts[1:3]==record["artifact"] and parts[-2]!=parts[-1],"readout identities")
            computed=hash_bytes(b"offline.controller"+bytes.fromhex("".join(parts)))
            check(computed.hex()==digest,"phase commitment")
            roots+=computed
            last=parts
        for j,updated in enumerate((record["allow"],record["strict"],False)):
            for k,line in record["readbacks"].items():
                expected.append((width,method,str(j),k,line[int(updated)]))
    check(sorted(views)==sorted(expected),"incorrect replay outputs")
    check(display(roots)==summary[0],"summary commitment")
    result.update(head_recomputed=True,matched_nextuse_digests=len(views))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--log",type=Path)
    parser.add_argument("--require-trace",action="store_true")
    parser.add_argument("--save",type=Path)
    parser.add_argument("--root",type=Path,default=HERE)
    args=parser.parse_args()
    check(args.log is not None or not args.require_trace,"--require-trace needs --log")
    reports=replay(args.root)
    doc=dict(packet=PIN,unique_targets=3174,paired_forecasts=3174*3*2*2,
          evaluations=reports,passed_history=sum(z["allow"] for z in reports),
          passed_margin=sum(z["strict"] for z in reports),execution=None)
    if args.log is not None:
        doc["execution"]=transcript(args.log,reports,args.require_trace)
    if args.save:
        with args.save.open("x") as f:
            json.dump(doc,f,indent=2,allow_nan=False)
            f.write("\n")
    del doc["evaluations"]
    print(json.dumps(doc))


if __name__=="__main__":
    main()
