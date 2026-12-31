"""Write and verify a sparse, sign-antisymmetric correction of the seventh-order Q12 field."""
import hashlib,runpy,tempfile,math,sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def pinned(name,target):
    f=HERE/name
    if hashlib.sha256(f.read_bytes()).hexdigest()!=target:raise ValueError(name)
    return f
test=runpy.run_path(str(pinned("history_av_clock_domain_check.py",
    "cc1b7f624e26fac9131c6e96ff36f9703841a3763c953416ac28faaeb19ca056")))
interval=runpy.run_path(str(pinned("history_av_clock_interval.py",
    "e9589528a0992c40ca88ae8a496e56cbb30720dc38b03352af2a629d6fec0536")))
np,sha,need,clock=test["np"],test["sha"],test["need"],test["clock"]
REFERENCE="021db9c582e50e14124920d2041e2a6730079eafe4118eeee8c3abd49b1431a9"
N=51
SIZE=(36*N+7)//8

def key(word):
    need(1<=len(word)<=21 and all(u in (-1,0,1) for u in word))
    orientation=next((int(u) for u in word if u),0)
    z=1
    for u in word:
        v=int(u)*orientation
        z=3*z+(2 if v<0 else v)
    return z,orientation

def inverse(k):
    x=[]
    while k>1:
        k,r=divmod(k,3)
        x.append(-1 if r==2 else r)
    need(k==1)
    x=x[::-1]
    need(key(x)[1]==1)
    return x

def pack(rows):
    need(len(rows)==N)
    value=0
    for i,(code,weight) in enumerate(sorted(rows.items())):
        need(type(code)==int and type(weight)==int and abs(weight)==1)
        need(code<2**35 and key(inverse(code))==(code,1))
        value|=(2*code+int(weight>0))<<(36*i)
    return value.to_bytes(SIZE,"little")

def read(raw,digest):
    need(len(raw)==SIZE and sha(raw)==digest)
    value=int.from_bytes(raw,"little")
    rows={}
    for _ in range(N):
        z=value&((1<<36)-1)
        code=z>>1
        need(not rows or code>next(reversed(rows)))
        rows[code]=2*(z&1)-1
        value>>=36
    need(not value and pack(rows)==raw)
    return rows

def seventh(word):
    return int(test["exact"](np.array([word],dtype=np.int8),7)[0])

def apply(word,rows):
    code,sign=key(word)
    return seventh(word)+sign*rows.get(code,0)

def independent(word,degree):
    v=interval["individual"](word,degree)[-1]
    return interval["rounded"](v)

def quality(rows,lib):
    native=test["ev"]["Native"](lib)
    cases=0
    for code in rows:
        word=inverse(code)
        for x in (word,[-v for v in word]):
            original=int(clock.quant(list(native.sequence(x))[-1][3]))
            parent=apply(x,{})
            patched=apply(x,rows)
            need(original==patched==independent(x,9))
            need(parent==independent(x,7) and parent!=patched)
            need(apply(x,{})==parent)
            cases+=1
    return dict(active_words_both_signs=cases,repaired=cases,reverted_to_previous=cases,
                all_hia_matched=True,lower_and_ninth_independent=True,receipt=native.receipt())

def build(work,meta,lib):
    raw=(work/"fringe.u64").read_bytes()
    info=meta["sweep"]
    need(sha(raw)==info["fringe"])
    codes=np.frombuffer(raw,"<u8")
    need(len(codes)==len(np.unique(codes))==sum(r["near"] for r in info["layers"]))
    depth=np.searchsorted(3**np.arange(1,22,dtype=np.uint64),codes,side="right")
    need(np.all((1<=depth)&(depth<=21)))
    rows={}
    with tempfile.TemporaryDirectory() as folder:
        check=test["Transport"](Path(folder),lib)
        for t in range(1,22):
            group=codes[depth==t]
            need(len(group)==info["layers"][t-1]["near"])
            h=hashlib.sha256()
            count=0
            for i in range(0,len(group),1536):
                batch=group[i:i+1536]
                x=test["decode"](batch,t)
                a=check.evaluate(x)
                h.update(a.astype("<f8").tobytes())
                old=test["exact"](x,7)
                now=clock.quant(a)
                residual=now-old
                for j in np.flatnonzero(residual):
                    c=int(batch[j])
                    need(key(x[j])==(c,1) and c not in rows)
                    rows[c]=int(residual[j])
                    count+=1
                restored=old+np.array([rows.get(int(k),0) for k in batch],dtype=np.int64)
                need(np.array_equal(restored,now))
            need(h.hexdigest()==meta["checks"][t-1]["hia_sha256"])
            need(count==meta["checks"][t-1]["mismatch"]["7"])
            if len(group):print("depth",t,len(group),count,flush=True)
    raw=pack(rows)
    digest=sha(raw)
    field=read(raw,digest)
    need(field==rows)
    tamper=0
    for i in range(8*SIZE):
        changed=bytearray(raw)
        changed[i//8]^=1<<(i%8)
        try:read(bytes(changed),digest)
        except ValueError:tamper+=1
        else:raise ValueError("changed field")
    quality_record=quality(field,lib)
    return dict(reference=REFERENCE,prefix_bytes=SIZE,coordinate_bits=36,
                field_sha256=digest,field_hex=raw.hex(),weight_count=len(field),
                positive=sum(w>0 for w in rows.values()),negative=sum(w<0 for w in rows.values()),
                all_fringe_verified=len(codes),bit_changes_rejected=tamper,checks=quality_record,
                scope="Additive correction of one frozen discrete readout. No media or sample labels.")

def reference():
    return json.loads(pinned("history_av_clock_domain.json",REFERENCE).read_bytes())

if __name__=="__main__":
    lib=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as folder:
        work=Path(folder)
        meta=reference()
        data=test["s"]["sweep"](work,21)
        need(data["fringe"]==meta["sweep"]["fringe"] and data["layers"]==meta["sweep"]["layers"])
        clock.emit(Path(sys.argv[2]),build(work,meta,lib))
