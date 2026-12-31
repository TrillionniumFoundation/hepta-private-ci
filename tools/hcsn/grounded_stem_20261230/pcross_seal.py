"""Replay the published 1,755 HIA comparisons without labels or recorded audio."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "gword_seal.json":"1a4f3c2801fa4b238dc19f27b74c63b391bc03ed96dd2475946c328301bd5041",
    "gword_score.py":"1a2955cc54b5fc595adbd9965bc34fca8386702e8e79272b97dac8058f681954",
    "gword_input.py":"8f556aed49cd2aa8b24f1e45bc2525129030664af07b8fd79826b3f88ab72fd1",
    "gword_eval.py":"7db1407983857d5df744492f1f024d89da0c43376037397785ca446fef6bd90f",
    "openmic_filter.py":"cd4c2b54d44e18d90fca2bd37c799064a561754a61f0a7f5a706d1ae081a6624",
    "hia_action.py":"89a39bb827b5b4c483d64ff25f4a1ef2849dc587cd33b543fb8e4a44dacffc0d",
    "meta_source.py":"76c27a05ef794358f248aa3327d57bfd529b98abaacc5fbd3534a7afe71b81d9"
}


def need(b):
    if not b:
        raise ValueError("identity or receipt")


def bound(pred,seal):
    need(sha256(seal).hexdigest()==PINS["gword_seal.json"])
    public=json.loads(seal)
    need(sha256(pred).hexdigest()==public["sha256"])
    return public


def run(root,prediction):
    for k,d in PINS.items():
        need(sha256((HERE/k).read_bytes()).hexdigest()==d)
    seal=(HERE/"gword_seal.json").read_bytes()
    data=prediction.read_bytes()
    expected=bound(data,seal)
    replacement=data+b" "
    fake=dict(expected,sha256=sha256(replacement).hexdigest())
    for a,b in ((replacement,seal),(data,seal+b" "),
                (replacement,(json.dumps(fake,sort_keys=True)+"\n").encode())):
        try:
            bound(a,b)
        except ValueError:
            continue
        raise AssertionError("unbound pair")
    sys.path.insert(0,str(HERE))
    from meta_source import SourceSet
    source=SourceSet(root)
    source.bind()
    from hia_action import choose_receipt
    cutoff=expected["cut"]
    vm=expected["vm"]
    rows=json.loads(data)["rows"]
    need(len(rows)==vm["calls"]==1755)
    stream=sha256()
    ticks=0
    for row in rows:
        q,keep=row[-2:]
        need(keep==[x<=t for x,t in zip(q,cutoff,strict=True)])
        a,b=q[0],cutoff[0]+1
        features=[[v//65536,v%65536] for v in (a,b)]
        r=choose_receipt(features,[-65536,-1],-(1<<32),1)
        need(r["program_sha256"]==vm["program"] and r["status"]=="returned" and r["word_bits"]==64)
        need(r["values"]==[0 if a<b else 1 if a>b else -1,-a,-b])
        need((r["values"][0]==0) is keep[0])
        stream.update(bytes.fromhex(r["input_sha256"]))
        ticks+=r["steps"]
    need(ticks==vm["ticks"] and stream.hexdigest()==vm["inputs"])
    return dict(schema="pcross.seal.v1",artifact=PINS["gword_seal.json"],predictions=expected["sha256"],
                calls=len(rows),ticks=ticks,loaded=len(source.check()),inputs=stream.hexdigest(),
                program=vm["program"],negative_controls=3)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
