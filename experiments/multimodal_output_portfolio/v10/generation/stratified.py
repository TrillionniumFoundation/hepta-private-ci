"""Offline delivery replay of the five-character sampling change."""
from pathlib import Path
from replay import ROOT,json,sys,infer,parse,bank,ThreadPoolExecutor,render


def data():
    return json.loads((ROOT/"stratified_requests.json").read_text())


def lookup():
    q=bank(True)
    for x in map(json.loads,(ROOT/"last.jsonl").read_text().splitlines()):
        if "scene" in x:
            q[tuple(x["scene"])]=x["text"]
    return q


def items():
    q=lookup()
    for x in map(json.loads,(ROOT/"more.jsonl").read_text().splitlines()):
        if "scene" in x:
            q[tuple(x["scene"])]=x["text"]
    for row in data():
        key=tuple(row["inferred"])
        assert parse(q[key])==list(key)
        yield row["case"],key,q[key]


def validate(backend):
    from request import restore,TE,native,infer as predict,TemporaryDirectory,observation,np,hashlib
    model=restore(ROOT/"stratified.npz")
    results=[]
    digest={}
    expected=json.loads((ROOT/"spelling_results.json").read_text())
    before=json.loads((ROOT/"cases.json").read_text())
    with TemporaryDirectory() as directory:
        dot,pick=native(backend,Path(directory),digest)
        stats=dict(dots=0,near_tie=0,switches=0,max_abs=0.)
        for label,offset,n in (("example",40000000,1),("test",101000000,32),("shift",111000000,32)):
            h=hashlib.sha256()
            inp=hashlib.sha256()
            for i,y in enumerate(np.tile(TE,(n,1))):
                raw=observation(y,i+offset,label=="shift")
                res=predict(raw,model,(dot,pick,stats))
                del res["controller_ns"]
                h.update(bytes(res["reads"])+bytes(res["inferred"]))
                if label=="example":
                    for t in raw:
                        inp.update(t.encode() if isinstance(t,str) else t.tobytes())
                    assert inp.hexdigest()==before[i]["input_sha_chain"]
                    results.append(dict(case=i,requested=y.tolist(),input_sha_chain=inp.hexdigest(),**res))
            if label!="example":
                assert h.hexdigest()==expected[label]["stratified"]["sha"]
            digest[label]=h.hexdigest()
        digest["checks"]=stats
    return results,digest


if __name__=="__main__":
    if sys.argv[1]=="choose":
        results,digest=validate(Path(sys.argv[2]))
        (ROOT/"stratified_requests.json").write_text(json.dumps(results,indent=2)+"\n")
        print(json.dumps(digest,indent=2))
    elif sys.argv[1]=="captions":
        missing=sorted({tuple(r["inferred"]) for r in data()}-lookup().keys())
        print(json.dumps(dict(count=len(missing))),flush=True)
        for scene in missing:
            out=infer(scene)
            assert parse(out["text"])==list(scene)
            print(json.dumps(dict(scene=scene,**out)),flush=True)
    elif sys.argv[1]=="render":
        import verify
        d=Path(sys.argv[2])
        d.mkdir(parents=True,exist_ok=False)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda x:render(x,d),items()))
        check=verify.run(d)
        check["summary"]["inferred"]=sum(r["decoded"]==s["inferred"] for r,s in zip(check["checks"],data(),strict=True))
        print(json.dumps(check,indent=2))
    elif sys.argv[1]=="asr":
        import listen
        listen.cases=items
        print(json.dumps(listen.run(Path(sys.argv[2]),"slt",alternate=Path(sys.argv[3])),separators=(",",":")))
    elif sys.argv[1]=="combine":
        from end_to_end import score,load
        print(json.dumps(score(data(),items(),load("stratified_checked"),load("stratified_asr")),indent=2))
