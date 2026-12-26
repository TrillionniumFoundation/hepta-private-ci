"""Score the third frozen set of content decisions using the same two-stage delivery checks."""
import json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from replay import ROOT,bank,render,infer,parse


def requests():
    return json.loads((ROOT/"acoustic_results.json").read_text())["replay"]


def items():
    lookup=bank(True)
    for r in map(json.loads,(ROOT/"last.jsonl").read_text().splitlines()):
        if "scene" in r:
            lookup[tuple(r["scene"])]=r["text"]
    for entry in requests():
        key=tuple(entry["inferred"])
        text=lookup[key]
        assert parse(text)==list(key)
        yield entry["case"],key,text


if __name__=="__main__":
    if sys.argv[1]=="captions":
        needed=sorted({tuple(r["inferred"]) for r in requests()}-bank(True).keys())
        print(json.dumps(dict(count=len(needed))),flush=True)
        for scene in needed:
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
        check["summary"]["inferred"]=sum(r["decoded"]==s["inferred"] for r,s in zip(check["checks"],requests(),strict=True))
        print(json.dumps(check,indent=2))
    elif sys.argv[1]=="asr":
        import listen
        listen.cases=items
        print(json.dumps(listen.run(Path(sys.argv[2]),"slt",alternate=Path(sys.argv[3])),separators=(",",":")))
    elif sys.argv[1]=="combine":
        from end_to_end import score,load
        result=score(requests(),items(),load("last_checked"),load("last_asr"))
        print(json.dumps(result,indent=2))
