"""Blind. No corpus manifest, labels, participant identities, grants, or original calibration audio."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "human_digit.py": "55f431caab7d0fb0a0602609fa184d813d933097214558381b9e0f0bc5ebbd93",
    "audcard_gate.py": "c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb",
    "meta_source.py": "76c27a05ef794358f248aa3327d57bfd529b98abaacc5fbd3534a7afe71b81d9",
    "hia_draft.py": "630da7566b5152bb6a2060014c3080529556114f4147d33c49974344fd80e3bf"
}
CALIBRATOR = "816ea55260a4514c20637244ae2e35e935f9734b1dcf341cccbb7073bcfc4477"
HIA = "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e"


def need(ok,k):
    if not ok:
        raise ValueError(k)


def sha(b):
    return sha256(b).hexdigest()


def predict(root,lock,weights,signals):
    for k,v in PINS.items():
        need(sha((HERE/k).read_bytes())==v,k)
    sys.path.insert(0,str(HERE))
    import human_digit as ear
    import audcard_gate as g
    src = json.loads(weights)
    need(sha(weights)==lock and g.key(src)+b"\n"==weights and src["sensor"]==PINS["human_digit.py"] and
         src["source"]==CALIBRATOR and src["layout"]=="6x10x2+6x4x2-f64le-27","weight identity")
    bank = []
    for line in src["templates"]:
        matrix = np.frombuffer(base64.b64decode(line,validate=True),dtype="<f8").reshape(-1,27)
        need(1<=len(matrix)<=98 and np.isfinite(matrix).all(),"template")
        bank.append(matrix)
    tests = json.loads(signals)
    need(g.key(tests)+b"\n"==signals and len(tests)==108 and len(bank)==168,"sizes")
    call,log,runtime = g.compile_ops(root)
    need(log["program"]==HIA and g.A_MAX==11408507,"program")
    heads = ["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"]
    rows, evidence, valid = [], [], 0
    def pool(d,people):
        votes = d[:people].min(axis=2)
        best = np.sort(votes,axis=0)
        return np.rint((2*best[0]+best[1])/3*(1<<24)).astype("i8").tolist()
    def decide(scores):
        positive = scores[:10] if scores is not None else None
        pair = [min(scores[:10]),min(scores[10:])]+[g.MAX]*8 if scores is not None else None
        winner = g.order(call,positive,True,0)
        main = g.order(call,positive,True,35)
        allowed = g.order(call,pair,True,35)==0
        return winner,main,main if allowed else 10
    for encoded in tests:
        pcm = base64.b64decode(encoded,validate=True)
        need(len(pcm)==16000,"frames")
        x = ear._features(pcm,ear.WARP)
        if x is None:
            s3 = s6 = None
            simple = [10,10]
            evidence.append(None)
        else:
            d,s = ear._distances(x,bank)
            need(d.shape==s.shape==(168,) and np.isfinite(d).all() and np.isfinite(s).all(),"distance")
            a,b = int(s[:60].argmin()),int(d[:60].argmin())
            simple = [(a%20)//2,(b%20)//2]
            by_group = np.concatenate((d[:120].reshape(6,10,2),d[120:].reshape(6,4,2)),axis=1)
            s3,s6 = [pool(by_group,j) for j in (3,6)]
            need(s3[:10]==np.rint(ear._pool(d[:60])*(1<<24)).astype("i8").tolist(),"old vote")
            evidence.append([a,b,s3,s6])
            valid += 1
        b3,p3,v3 = decide(s3)
        b6,p6,v6 = decide(s6)
        rows.append(simple+[b3,b6,p3,v3,p6,v6])
    need(log["rank"]==648 and log["bind"]==log["denied"]==0,"coverage")
    runtime.check()
    return g.key(dict(source=sha(Path(__file__).read_bytes()),weights=lock,signal=sha(signals),vm=log,
                      heads=heads,rows=rows,evidence=evidence,valid=valid,comparisons=valid*168,
                      per_head=dict(static=60,nearest=60,balanced3=60,balanced6=120,
                                    pos3=60,veto3=84,pos6=120,veto6=168),
                      prior=src["prior"]))+b"\n"


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==3,"use -IB VM_ROOT WEIGHT_SHA")
    if sys.argv[1]=="--project":
        raw = sys.stdin.buffer.read(100001)
        need(len(raw)<=100000 and sha(raw)==sys.argv[2],"anchor")
        x = json.loads(raw)
        item = dict(anchor=sys.argv[2],heads=x["heads"],rows=x["rows"])
        print(json.dumps(item,sort_keys=True,separators=(",",":")))
        sys.exit(0)
    weights = sys.stdin.buffer.readline(5000001)
    tests = sys.stdin.buffer.read(4000001)
    need(len(weights)<=5000000 and len(tests)<=4000000,"byte quota")
    sys.stdout.buffer.write(predict(Path(sys.argv[1]),sys.argv[2],weights,tests))
