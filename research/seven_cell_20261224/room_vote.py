"""Frozen sensitivity vote. Forecast only from label-free feature views."""
import json
from pathlib import Path
import subprocess
import sys
from room_data import HERE, TEST, check, digest, encode
from room_forecast import evaluate,load_policy,validate

PRICE = 1<<17


def identity(x):
    return {k:v for k,v in x.items() if k not in {"hardware","version","seconds"}}


def frozen_model():
    original,t = load_policy()
    cpu = json.loads((HERE/"room_cpu.json").read_bytes())
    check(cpu["population"]==digest((HERE/"room_blocks.json").read_bytes()),"training input")
    check(cpu["control"]==dict(probs=t["probs"],rules={str(PRICE):t["rules"][str(PRICE)]}),
          "unresampled control")
    model = cpu["model"]
    check(cpu["sample"]==8192 and cpu["words"]==8193*424 and
          len(model["probs"])==344 and len(cpu["votes"])==80 and
          model["rules"][str(PRICE)]=={k:int(4*n>=3*8192) for k,n in cpu["votes"].items()},
          "resampling rule")
    return digest(encode(identity(cpu))),original,model


def predict(features,folder):
    resample,original,m = frozen_model()
    folder.mkdir(exist_ok=False)
    entries = {}
    for name in TEST:
        source = features/(name+".json")
        pin,rows = validate(source,name)
        split = len(rows)//4*2
        arr = evaluate(rows,m,PRICE,"two")
        before = evaluate(rows[:split],m,PRICE,"two")
        tail = subprocess.check_output([sys.executable,"-B",Path(__file__).resolve(),"resume",source,name])
        raw = encode(arr)
        check(raw==encode(before+json.loads(tail)),"cold predictions")
        (folder/(name+".json")).write_bytes(raw)
        entries[name] = dict(features=pin,forecast=digest(raw),reads=sum(r[1] for r in arr),
                             length=len(rows),split=split)
    return dict(policy=original,ensemble=resample,entries=entries,rule=digest(encode(m)),
                files={k:digest((HERE/k).read_bytes()) for k in
                       ("ROOM_BLOCKS_PROTOCOL.md","room_gpu.py","room_vote.py","room_vote_score.py")})


if __name__=="__main__":
    if sys.argv[1]=="resume":
        _,_,m = frozen_model()
        _,rows = validate(Path(sys.argv[2]),sys.argv[3])
        sys.stdout.buffer.write(encode(evaluate(rows[len(rows)//4*2:],m,PRICE,"two")))
    else:
        print(json.dumps(predict(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
