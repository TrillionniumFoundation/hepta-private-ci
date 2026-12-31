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
CALIBRATOR = "c3f274bb0f809da4df33b17eaea849a6e53127a4baede62543a4654486ebb16f"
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
         src["source"]==CALIBRATOR and src["layout"]=="3x10x2-f64le-27","weight identity")
    bank = []
    for line in src["templates"]:
        matrix = np.frombuffer(base64.b64decode(line,validate=True),dtype="<f8").reshape(-1,27)
        need(1<=len(matrix)<=98 and np.isfinite(matrix).all(),"template")
        bank.append(matrix)
    tests = json.loads(signals)
    need(g.key(tests)+b"\n"==signals and len(tests)==164 and len(bank)==60,"sizes")
    call,log,runtime = g.compile_ops(root)
    need(log["program"]==HIA and g.A_MAX==11408507,"program")
    rows,evidence = [],[]
    for encoded in tests:
        pcm = base64.b64decode(encoded,validate=True)
        x = ear._features(pcm,ear.WARP)
        if x is None:
            anchor = None
            simple = [10,10,10]
            evidence.append(None)
        else:
            d,s = ear._distances(x,bank)
            need(d.shape==s.shape==(60,) and np.isfinite(d).all() and np.isfinite(s).all(),"distance")
            a,b = int(s.argmin()),int(d.argmin())
            simple = [0,(a%20)//2,(b%20)//2]
            anchor = np.rint((1<<24)*ear._pool(d)).astype("i8").tolist()
            evidence.append([a,b,anchor])
        rows.append(simple+[g.order(call,anchor,True,t) for t in (0,35)])
    need(log["rank"]==328 and log["bind"]==log["denied"]==0,"coverage")
    runtime.check()
    return g.key(dict(source=sha(Path(__file__).read_bytes()),weights=lock,signal=sha(signals),vm=log,
                      heads=["constant","static","nearest","balanced","gate"],rows=rows,evidence=evidence))+b"\n"


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==3,"use -IB VM_ROOT WEIGHT_SHA")
    if sys.argv[1]=="--project":
        raw = sys.stdin.buffer.read(100001)
        need(len(raw)<=100000 and sha(raw)==sys.argv[2],"anchor")
        x = json.loads(raw)
        item = dict(anchor=sys.argv[2],heads=x["heads"],rows=x["rows"])
        print(json.dumps(item,sort_keys=True,separators=(",",":")))
        sys.exit(0)
    weights = sys.stdin.buffer.readline(1800001)
    tests = sys.stdin.buffer.read(4000001)
    need(len(weights)<=1800000 and len(tests)<=4000000,"byte quota")
    sys.stdout.buffer.write(predict(Path(sys.argv[1]),sys.argv[2],weights,tests))
