"""Local synthetic regression only. No parameters for external data or answers."""
from pathlib import Path
from fractions import Fraction
import sys,json,subprocess,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import packed,sha,lock,assess,run,ARMS,PRIMARY
from policy import decide,asked_object
sys.path[:0]=[str(D.parent/name) for name in ("quantity_entity","quantity_algebra")]
from entity_cases import probes
from synthetic import cases
from compose import mix as registered
PIN="62643070171dce9c57af58167d757909fd443d5c08d986939750c38a4b328beb"

def score(answers,targets):
    right=wrong=false=refused=miss=0
    for y,v in zip(targets,answers,strict=True):
        if v is None:
            if y is None:refused+=1
            else:miss+=1
        elif y is not None and Fraction(y)==Fraction(v):right+=1
        else:
            wrong+=1
            false+=int(y is None)
    return dict(n=len(answers),right=right,wrong=wrong,refused=refused,
                missed=miss,false_accept=false,net=right-4*wrong)

def invoke(w,q):
    raw=json.dumps(q,ensure_ascii=False,indent=1).encode()
    with tempfile.TemporaryDirectory(dir=D) as temp:
        d=Path(temp)
        source=d/"dev.json"
        dest=d/"out"
        source.write_bytes(raw)
        subprocess.run([sys.executable,"-IB",str(D/"batch.py"),str(w),str(source),str(dest)],check=True)
        assert sorted(p.name for p in dest.iterdir())==sorted(name+".json" for name in ARMS+("SEALED",))
        sealed=json.loads((dest/"SEALED.json").read_bytes())
        assert (sealed["primary"],sealed["model"],sealed["count"])==(PRIMARY,PIN,len(q))
        assert sealed["source"]==sha(raw) and sealed["canonical_source"]==sha(packed(q))
        assert all(n>=0 for n in sealed.pop("time_ns").values())
        z={}
        for arm in ARMS:
            data=(dest/(arm+".json")).read_bytes()
            values=json.loads(data)
            assert len(values)==len(q) and data==packed(values)
            assert sealed["runs"][arm]==dict(answer=sha(data),count=len(q),
                                             issued=sum(x is not None for x in values))
            z[arm]=values
        try:run(w,raw,dest)
        except FileExistsError:pass
        else:raise AssertionError("overwrote existing output")
        return z,sealed

def evaluate(w):
    assert lock()==PIN
    for bad in (None,1,{},["question",True],[{"text":"question"}],[["question"]]):
        try:assess(w,bad)
        except ValueError:continue
        raise AssertionError("non-text input")
    assert decide("owner","3/2","1.5")=="3/2"
    assert decide("owner","4","5") is None
    assert decide("unverified_object","8","8") is None
    assert decide("ordinary","4","5")=="5"
    assert decide("storage",None,"9") is None
    assert asked_object("how many stars does he have?")=="star"
    assert asked_object("有几张照片?")=="照片"
    data=probes()+[(tag,0,"",q,a) for tag,q,a in cases()]
    requests=[s for tag,n,lang,s,y in data]
    expected=[y for tag,n,lang,s,y in data]
    assert len(requests)==576
    out,summary=invoke(w,requests)
    rev,_=invoke(w,requests[::-1]+requests[:7]+requests[-7:])
    assert all(rev[k]==out[k][::-1]+out[k][:7]+out[k][-7:] for k in ARMS)
    assert out[PRIMARY]==out["direct"]
    prior=out["T10_previous"]
    assert out["protected_short"]==[registered(s,a,b)["protected_short"] for s,a,b in zip(requests,prior,out["algebra"])]
    scores={k:dict(entity_development=score(v[:300],expected[:300]),
                   algebra_development=score(v[300:],expected[300:]),
                   all=score(v,expected)) for k,v in out.items()}
    return dict(commitments=summary,regression=scores,order_replay=len(rev[PRIMARY]),
                canonical_conflict=True,object_gate=True,shape_rejects=6,
                original_short_exact=True,existing_destination_preserved=True)

if __name__=="__main__":
    if not __debug__:raise RuntimeError
    print(json.dumps(evaluate(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
