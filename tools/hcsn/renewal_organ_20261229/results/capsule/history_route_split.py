"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["F29327","a7938f6f4c42c3bc91f4e232f87e4ccfd89186c9",32784,"63243505ea14be61f4f3f1d8d3addf32fe40beb0ac6a5129c2ed19f6c994773c"],["F28441","a27c084a43cef3c7611165d6e7581dd2ded7aca5",32784,"d21f08c2449d806bead30914c6085cba740aa73a0595e0362115d991edc6b504"],["F38933","de65b2ccf407d6d1ffe2016860957369e01e58f4",65552,"05d4fb8b9bf2dd31a5f628073e6272f6a76f5ad9cbec5cfc21c3aa4d26159883"],["F14517","533b17b5dad8abd8f6c6ceca4785bc3b81c3f048",65552,"65c1a5e6575d1a8d4bbe021e3ebb24d02603a2b7ad8f0ed68386af02de43a6e2"],["F4358","18e59d144363de3fdc61075c835f3064f79948c3",81936,"4c24ce9f83ec22782be708a0d5635ec70684fb295d63030afdd9bfc3ff83f9e4"],["F35747","cc5bcc8b4bc033365e479669fc481f991cf825dc",81936,"19bb301f41dbf8d20a65ecc7a3b90bba449bdec1c69d35c5ec73f8a287a92417"],["F10409","3b6ef81652657c04a5a9bf37612b77c779875610",33810,"043edf6542c5532c946952560d7725ffaa7a36d62522c2594e46f18c748118ee"],["F29769","aa24baa2b4dffcd6477012b02c663ed3ed280881",33810,"e8495e32d1412aa7f7a333d98268e8aef0b8b018d537e618c8c77d25ba2b8417"]]
COUNT=0
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42322)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))




import subprocess,platform,statistics
from random import Random
import numpy as np
Q=1<<24
M=(Q+24)//25
HIGH=4*Q
def reference(raw,mask):
    if max(map(abs,raw))>HIGH:return (0,0,0,0,0)
    candidates=[(0,4),(0,4)]+[(v,j)for j,v in enumerate(raw)if mask>>j&1]
    candidates.sort(reverse=True)
    top,index=candidates[0]
    gap=top-candidates[1][0]
    v=min(Q,top)
    return (1,v,Q-v,gap,index if gap>=M else 4)
def unpack(b):
    n=(len(b)-16)//32
    check(n in (1024,2048,2560))
    t=np.frombuffer(b,dtype="<f4").astype(float)
    v=np.rint(t*Q)
    check(np.all(np.isfinite(v))and np.max(abs(v))<2**31)
    v=v.astype("<i8")
    return v[:4*n].reshape(4,n),v[4*n:].reshape(4,n+1)
def stress(W):
    # Fixed, unlabeled boundary probes. Integer products only.
    n=W.shape[1]-1
    out=[]
    for v in [0,1,-1,2047,2048,2049,-2048,-2049,8*Q-2049,8*Q-2048,-8*Q-2048,-8*Q-2049,-(2**31),2**31-1]:
        out.append(np.full(n,v,dtype=np.int64))
    for w in W:
        ids=sorted(range(n),key=lambda j:-abs(int(w[j])))[:64]
        total=sum(abs(int(w[j]))for j in ids)
        for target in [-HIGH-1,-HIGH,-HIGH+1,-1,0,1,M-1,M,M+1,Q-1,Q,Q+1,HIGH-1,HIGH,HIGH+1]:
            residual=(target-int(w[-1]))*Q+(Q//2 if target>0 else -Q//2 if target<0 else 0)
            step=residual//total
            x=np.zeros(n,dtype=np.int64)
            for j in ids:x[j]=step*(1 if w[j]>0 else -1)
            i=ids[0]
            x[i]+=(residual-total*step)//int(w[i])
            check(np.max(abs(x))<2**31)
            q=sum(int(a)*int(b)for a,b in zip(x,w[:-1]))+Q*int(w[-1])
            check(trunc(q)==target)
            out.append(x)
    rng=Random(19260719+n)
    for bits,count in ((23,48),(26,48),(28,24),(32,24)):
        for _ in range(count):
            out.append([rng.getrandbits(bits)-(1<<(bits-1))for _ in range(n)])
    return np.asarray(out,dtype=np.int64)
def trunc(x):
    return x//Q if x>=0 else -((-x)//Q)
def aggregate(binary,X,W,prior,loops):
    n=X.shape[1]
    check(X.shape==(8,n)and W.shape==(4,n+1))
    cases=np.concatenate((X,stress(W)),axis=0)
    check(0<len(cases)<=1024)
    packet=struct.pack("<3i",n,len(cases),loops)+W.astype("<i4").tobytes()+cases.astype("<i4").tobytes()
    p=subprocess.run([str(binary.resolve())],input=packet,capture_output=True,check=True,timeout=90)
    lines=[tuple(map(int,line.split()))for line in p.stdout.splitlines()]
    count=len(cases)*16
    check(len(lines)==count+(12 if loops else 0))
    C=W[:,:-1]
    H=(C+32)>>6
    R=C-64*H
    check(np.max(abs(H))<=24000 and R.min()>=-32 and R.max()<=31)
    check(np.std(R)>0 and np.max(np.sum(abs(C),axis=1))<=2**31)
    sums=cases@C.T+Q*W[:,-1]
    top=(cases+2048)>>12
    check(np.max(abs(top))<=524288)
    coarse=top@H.T*(1<<18)+Q*W[:,-1]
    margin=32*(np.sum(abs(top),axis=1)*4096+2048*n)[:,None]+64*2048*np.sum(abs(H),axis=1)
    check(np.all(abs(sums-coarse)<=margin))
    actual=sum(t[-1]for t in lines[:128])
    check(actual==32)
    bad=wrong=changed_gap=nominal=masked=naive_invalid=0
    spec=Counter()
    for i,s in enumerate(sums):
        raw=[trunc(int(t)) for t in s]
        high=[trunc(int(t))for t in coarse[i]]
        for mask in range(16):
            k=i*16+mask
            expected=reference(raw,mask)
            got=lines[k]
            check(len(got)==6 and got[:5]==expected and 0<=got[5]<=4)
            if i<8:
                row=prior[i,mask]
                check(raw==row["raw_q24"] and (expected[1],expected[2],expected[4])==(row["v_q24"],row["u_q24"],row["selected"]))
                nominal+=1
            if not expected[0]:
                bad+=1
                masked+=int(all(abs(raw[j])<=HIGH for j in range(4)if mask>>j&1))
            if np.max(top[i])<=32767 and np.min(top[i])>=-32768:
                alt=reference(high,mask)
                spec["eligible"]+=1
                wrong+=int(alt[0]!=expected[0] or alt[4]!=expected[4])
                changed_gap+=int(alt!=expected)
                naive_invalid+=int(alt[0]>expected[0])
            spec["fallback_full_range"]+=int(np.max(top[i])>32767 or np.min(top[i])< -32768)
    check(masked>0 and wrong>0 and spec["eligible"]+spec["fallback_full_range"]==count)
    check(all(len(z)==2 and min(z)>0 for z in lines[count:]))
    return (dict(frame_mask_cases=nominal,stress_mask_cases=count-nominal,
                tuple_mismatches=0,invalid_cases=bad,masked_invalid_cases=masked,
                coarse_control_changed_choice_or_status=wrong,coarse_control_changed_any=changed_gap,
                coarse_control_wrong_admission=naive_invalid,coarse_control_cases=spec["eligible"],
                hidden_overflow_fallback_cases=spec["fallback_full_range"],real_exact_row_evaluations=actual,
                real_total_rows=4*128,dense_coeff_bytes=W.size*4,split_coeff_bytes=4*n*3+16,
                width=n,pack_sha256=sha(packet[12:]),max_hi=int(np.max(abs(H)))),
                lines[count:])
def run():
    a=argparse.ArgumentParser()
    for k in ("data","ledger","previous","binary"):a.add_argument(k,type=Path)
    a.add_argument("--timing",type=Path)
    u=a.parse_args()
    cpp=Path(__file__).with_suffix(".cpp")
    check(sha(cpp.read_bytes())=="fa497f5b95e37d90966906f4b8bd5c6ba49de85f258721e34baa830f42ba4dd6")
    state=roll(parse(u.previous.read_bytes()),parse(u.ledger.read_bytes()))
    d={int(k[0][1:]):content(u.data,k)for k in REFS}
    loops=120 if u.timing else 0
    rows={};timings={}
    for name,left,right in [("0.1B",29327,28441),("0.5B",38933,14517),("1B",4358,35747)]:
        X,W=unpack(d[left]);Y,V=unpack(d[right])
        check(np.array_equal(W,V))
        prior={(r["frame"]+4*i,r["mask"]):r for i,j in enumerate([10409,29769])for r in parse(d[j])if r["size"]==name}
        result,t=aggregate(u.binary,np.concatenate((X,Y)),W,prior,loops)
        rows[name]=result
        if loops:
            med=statistics.median
            timings[name]=dict(replicates_ns=t,calls_per_replicate=128*loops,
                median_ns_per_call=[med(v)/(128*loops)for v in zip(*t)],
                median_paired_speedup=med(a/b for a,b in t),wins=sum(a>b for a,b in t))
    if loops:
        with u.timing.open("xb")as out:out.write(canonical(dict(runs=timings,cpp_sha256=sha(cpp.read_bytes())))+b"\n")
    state.update(refs=REFS,tests=rows,cpp_sha256=sha(cpp.read_bytes()))
    print(canonical(state).decode())
if __name__=="__main__":run()
