"""Re-render exactly the first 64 requests after changing sensor locations only."""
import hashlib,json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from sensors import TE,encoders,observation
from policy import lock
from sampling import prepare,live
from deliver import render,ROOT
from language import infer,parse


def revised():
    before=json.loads((ROOT/"cases.json").read_text())
    train,sites,_=prepare("fit")
    model=encoders(train[-1])
    ctl=lock(model,prepare("policy",sites)[0][-1],prepare("dev",sites)[0][-1])["ndu"]["ctl"]
    h=hashlib.sha256()
    for k,y in enumerate(TE):
        raw=observation(y,40000000+k)
        for v in raw:
            h.update(v.encode() if isinstance(v,str) else v.tobytes())
        assert h.hexdigest()==before[k]["input_sha_chain"]
        pred,_,seq=live(raw,sites,model,ctl)
        yield dict(case=k,input_sha_chain=h.hexdigest(),requested=y.tolist(),inferred=pred.tolist(),
                   reads=list(map(int,seq)))


def bank(extra=False):
    files=["captions.jsonl","expanded.jsonl"]+(["replies.jsonl"] if extra else [])
    return {tuple(row["scene"]):row["text"] for fn in files for row in
          map(json.loads,(ROOT/fn).read_text().splitlines()) if "scene" in row}


def rows():
    return json.loads((ROOT/"revised.json").read_text())


def captions():
    used={tuple(q["inferred"]) for q in rows()}
    for code in sorted(used-bank().keys()):
        out=infer(code)
        assert parse(out["text"])==list(code)
        print(json.dumps(dict(scene=code,**out)),flush=True)


def selected():
    texts=bank(True)
    for row in rows():
        key=tuple(row["inferred"])
        assert parse(texts[key])==list(key)
        yield row["case"],key,texts[key]


def deliver(directory):
    directory.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(lambda x:render(x,directory),selected()))


if __name__=="__main__":
    if sys.argv[1]=="choose":
        print(json.dumps(list(revised()),indent=2))
    elif sys.argv[1]=="captions":
        captions()
    elif sys.argv[1]=="render":
        deliver(Path(sys.argv[2]))
    elif sys.argv[1]=="audit":
        import verify
        result=verify.run(Path(sys.argv[2]))
        result["summary"]["inferred"]=sum(r["decoded"]==x["inferred"] for r,x in zip(result["checks"],rows(),strict=True))
        print(json.dumps(result,indent=2,allow_nan=False))
    elif sys.argv[1]=="asr":
        import listen
        listen.cases=selected
        print(json.dumps(listen.run(Path(sys.argv[2]),"slt",alternate=Path(sys.argv[3])),separators=(",",":")))
