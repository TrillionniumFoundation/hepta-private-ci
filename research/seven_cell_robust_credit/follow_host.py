"""Cold recovery -> D prefix -> process exit -> D suffix -> cold read. No retry after an indeterminate write."""
import json
from pathlib import Path
import subprocess
import sys
import zlib

import intent_host as bc
from sense_prepare import HERE, check, digest, dump, pin

OLD = "97630cb84bcb197bf7c95f2050d46fc168517fcf7f5adc422acdea5e183cfc39"
SCORE = "4a9e18462662f29c52023fa0892c80e2a386daaa3f4be2334525a83e92274fe0"
HOST = "7d74e2f9452b466d154398033c0fe0a1b7d068247ec0e5f5cf7163db2d43c6f4"
CUT = 26*bc.MAX_BATCH
N = (893,700)


def restore(stack, path, ledger):
    check(digest(HERE/"intent_live.json")==OLD,"anchor")
    check(digest(HERE/"intent_host.py")=="631d0098e62349ccdd62d68c32dbdfd28eee1f41f0ab8c50da107c204dcf6791","BC code")
    prior = json.loads((HERE/"intent_live.json").read_bytes())["result"]
    cold = bc.step("cold",stack,path,ledger,prior["witness"])
    check(prior==cold,"BC replay")
    return cold


def planned(path, book):
    check(digest(HERE/"follow_score.json")==SCORE,"score report")
    spec = json.loads((HERE/"follow_score.json").read_bytes())
    raw = zlib.decompress((path/"follow_d.z").read_bytes())
    check(pin(raw)==spec["cases"] and len(raw)==spec["size"]==sum(N)*bc.ROW.size,"frozen D")
    items = []
    for j,row in enumerate(bc.ROW.iter_unpack(raw)):
        d = int(j>=N[0])
        check(row[:5]==(d,2,book["selected"][d],1,j-d*N[0]),"domain, D, arm, format, order")
        items.append(bc.ROW.pack(*row))
    return items,spec


def run(where, stack, path, ledger, out, *live):
    prior = restore(stack,path,ledger)
    book = prior["validation"]
    items,spec = planned(path,book)
    if where in ("first","second"):
        binary,source = live
        check(digest(source)==HOST and binary.is_file(),"D host")
    else:
        check(where=="check" and not live,"cold only")
    manifest = dump(dict(c=prior["test_ledger"],selection=prior["witness"],cases=spec["cases"],cut=CUT,host=HOST))
    if where=="first":
        out.mkdir(mode=0o700)
        bc.persist(out,"intent",manifest)
        first,n = bc.dispatch(items[:CUT],out,binary)
        check(n==26,"first")
        bc.persist(out,"first",first)
        return dict(count=CUT,receipt=pin(first),manifest=pin(manifest))
    check((out/"intent").read_bytes()==manifest,"previous intent")
    first = (out/"first").read_bytes()
    prefix = list(bc.acknowledged(b"".join(items[:CUT]),first))
    check(len(prefix)==CUT,"first segment")
    start = dump(dict(parent=pin(manifest),receipt=pin(first),from_row=CUT))
    if where=="second":
        bc.persist(out,"continue",start)
        last,n = bc.dispatch(items[CUT:],out,binary)
        check(n==(sum(N)-CUT+bc.MAX_BATCH-1)//bc.MAX_BATCH,"second")
        bc.persist(out,"second",last)
    else:
        check((out/"continue").read_bytes()==start,"continuation")
        last = (out/"second").read_bytes()
    raw = b"".join(items)
    seen = first+last
    scores = bc.summary(bc.acknowledged(raw,seen),book)
    for d,k in enumerate(bc.SYSTEMS):
        a = spec["domains"][k]["groups"]["all"]
        z = a["counts"]
        expected = dict(n=a["n"],hits=z["issued"]["correct"],previous=z["base"]["correct"],
                        booking=z["issued"]["false_booking"],reads=a["changed"],
                        corrections=z["base"]["gained"],errors=z["base"]["lost"])
        check(scores[d]==expected,"D summaries")
    return dict(c=prior["test_ledger"],selection=prior["witness"],selected=book["selected"],
                prefix=pin(first),continuation=pin(start),last=pin(last),ledger=pin(seen),n=sum(N),
                cases=pin(raw),scores=scores,cut=CUT,batches=(sum(N)+bc.MAX_BATCH-1)//bc.MAX_BATCH,
                host=HOST,code=digest(Path(__file__)),score=SCORE)


def supervise(stack,path,ledger,out,binary,source):
    def stage(name):
        cmd = [sys.executable,"-B","-E","-s","-S",Path(__file__).resolve(),name,stack,path,ledger,out]
        if name!="check":
            cmd.extend([binary,source])
        return json.loads(subprocess.check_output(cmd))
    first = stage("first")
    end = stage("second")
    cold = stage("check")
    check(end==cold and first["receipt"]==cold["prefix"],"restart")
    return dict(result=cold,live_agentd=True,controlled_model=True,independent_confirmation=False,
                target_visible_to_host=True,production=False,prior=OLD)


if __name__=="__main__":
    args = [Path(k).resolve() for k in sys.argv[2:]]
    result = supervise(*args) if sys.argv[1]=="verify" else run(sys.argv[1],*args)
    print(json.dumps(result,sort_keys=True,indent=2))
