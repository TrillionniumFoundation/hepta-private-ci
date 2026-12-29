"""Offline reconstruction of both native input packets, entirely in memory."""
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt
from pathlib import Path
from random import Random
import json, struct, sys

P=Path(__file__).resolve().parent
T=P if (P/"native428.json").exists() else P.parent/"bundle415/typed_trace"
M=1<<48
L=1<<64

def need(ok,label):
    if not ok:
        raise ValueError(label)

def sha(b):
    return sha256(b).hexdigest()

def fixed(path,pin):
    b=path.read_bytes()
    need(sha(b)==pin,path.name)
    return b

def numbers(hexadecimal):
    return [F(x) for x in struct.unpack(">151d",bytes.fromhex(hexadecimal))]

def compose(q):
    """Re-encode via rational residuals and a suffix DP minimizing total bytes."""
    pos=q[76:]
    delta=[a-b for a,b in zip(q[74::-1],pos)]
    a,b,c=pos[8:11]
    t=round(F(M*b,a))+round(F(M*b,c))
    need(t>2*M,"positive curvature")
    u=(t-isqrt(t*t-4*M*M))//2
    x=round(F(u*u,M))
    powers=[M]
    for _ in pos:
        powers.append(round(F(powers[-1]*x,M)))
    # Reverse coefficient order, constant term last.
    coeff=[M]
    for p in powers[1:5]:
        coeff=[r-round(F(p*l,M)) for l,r in zip(coeff+[0],[0]+coeff)]
    errors=[]
    for i,r in enumerate(pos):
        ratio=round(F(u*(M+powers[i]),M+powers[i+1]))
        errors.append(r-round(F((pos[i-1] if i else 0)*ratio,M)))
    history=[0]*4
    for d in delta:
        errors.append(d+round(F(sum(a*b for a,b in zip(coeff[:-1],history[-4:])),M)))
        history.append(d)
    codes=[abs(2*e)-(e<0) for e in errors]
    # On equal cost compare block lengths, last first, smaller preferred.
    best=[None]*151
    best[-1]=(0,(),())
    for i in range(149,-1,-1):
        width=0
        for j in range(i+1,151):
            width=max(width,codes[j-1].bit_length())
            cost,order,groups=best[j]
            option=(2+((j-i)*width+7)//8+cost,order+(j-i,),((i,j,width),)+groups)
            if best[i] is None or option<best[i]:
                best[i]=option
    size,_,groups=best[0]
    out=bytearray(b"HWQ1"+bytes([11,150])+u.to_bytes(6,"big"))
    for i,j,bits in groups:
        r=0
        for val in codes[i:j]:
            r=r*(1<<bits)+val
        out+=bytes([j-i-1,bits])+r.to_bytes(((j-i)*bits+7)//8,"big")
    need(len(out)==12+size==171 and len(groups)==11,"framing")
    return bytes(out),dict(header=12,group_headers=2*len(groups),groups=len(groups),
            packed_bytes=size-2*len(groups),residual_bits=sum((j-i)*k for i,j,k in groups))

def verify():
    plan=json.loads(fixed(P/"plan432.json","081956c3310686c1157b9132d084b04fd262582fb662e2ce4170b3a3478bcb4a"))
    old=json.loads(fixed(T/"plan428.json",plan["plan428"]))["numbers"]
    receipt=json.loads(fixed(T/"native428.json",plan["receipt428"]))
    source=json.loads(fixed(P.parent/"work427/inputs427.json",old["projection"]))
    hrq=fixed(T/"owner396.hrq",old["original_hrq"])
    w=numbers(source["final_bits"])
    scale=M/sum(w)
    entries=[a*scale for a in w]
    q=list(map(int,entries))
    for i in sorted(range(151),key=lambda i:q[i]-entries[i])[:M-sum(q)]:
        q[i]+=1
    raw=b"".join(a.to_bytes(6,"big") for a in q)
    need(sum(q)==M and min(q)>0 and sha(raw)==old["weights"]==source["q48_u48be_sha256"],"ordered mass")
    frame,blocks=compose(q)
    rates=b"".join(round(r*(1<<102)/10**6).to_bytes(16,"big") for r in numbers(source["rate_bits"]))+bytes(105*16)
    need(sha(rates)==old["rates"],"rates")
    domain=b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"
    def pin(head):
        return sha256(domain+head[6:110]+(256).to_bytes(8,"big")+rates).digest()
    need(hrq[70:102]==sha256(b"weights").digest() and hrq[110:142]==pin(hrq),"demo")
    head=hrq[:70]+sha256(raw).digest()+hrq[102:110]
    hrq2=head+pin(head)+hrq[142:]
    need(pin(head).hex()==old["config"]==receipt["config"] and sha(hrq2)==old["new_hrq"],"pin")
    need(receipt["complete"] and receipt["agreement"]==dict(accumulator_matches=183,q61_matches=183,
        result_sha256=old["expected"],tie_matches=12),"old native baseline")
    states=bytearray()
    outputs=bytearray()
    rng=Random(2026122903)
    ties=[0,0]
    peak=0
    for i in range(183):
        if i<3:row=[[0,L,-L][i]]*151
        elif i==3:row=[L*(-1)**j for j in range(151)]
        elif i<155:row=[L*int(i-4==j) for j in range(151)]
        elif i<171:row=[rng.randrange(-L,L+1) for _ in range(151)]
        else:row=[(2*(i-177)+1)*(M//2)]+[0]*150
        need(max(map(abs,row))<=L,"state")
        states+=b"".join(x.to_bytes(16,"big",signed=True) for x in row)
        acc=sum(x*a for x,a in zip(row,q))
        exact=F(acc,M)
        y=round(exact)
        peak=max(peak,abs(acc))
        if i>=171:
            need(exact.denominator==2 and y%2==0,"tie")
            ties[int(y>0)]+=1
        outputs+=acc.to_bytes(16,"big",signed=True)+y.to_bytes(16,"big",signed=True)
    need(ties==[6,6] and peak==M*L and len(outputs)==5856,"coverage")
    initial=hrq2+raw+states+outputs
    actual=dict(projection=old["projection"],original_hrq=sha(hrq),weights=sha(raw),rates=sha(rates),
        config=pin(head).hex(),new_hrq=sha(hrq2),states=sha(states),expected=sha(outputs),
        cases=len(outputs)//32,constructed_ties=sum(ties),packet=sha(initial),packet_bytes=len(initial),
        max_abs=peak)
    need(actual==old,"all baseline fields")
    packet=hrq2+frame+states+outputs
    actual.update(hwq=sha(frame),hwq_bytes=len(frame),packet=sha(packet),packet_bytes=len(packet))
    need(actual==plan["numbers"],"all compact fields")
    control=len(hrq2)+len(pin(head))
    return dict(numbers=actual,baseline=plan["receipt428"],blocks=blocks,old_bytes=len(initial),
        weights_raw=len(raw),weights_compact=len(frame),saved=len(initial)-len(packet),
        metadata_old=control+len(raw),metadata_compact=control+len(frame),
        checkpoint_separate=6973,with_checkpoint=control+len(frame)+6973,
        coverage=dict(negative_ties=ties[0],positive_ties=ties[1],reference_bytes=len(outputs)))
if __name__=="__main__":
    need(len(sys.argv)==1,"no arguments")
    print(json.dumps(verify(),sort_keys=True,indent=2))
