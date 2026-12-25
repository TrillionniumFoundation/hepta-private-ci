"""Run from feature-only views. Decisions precede the matching light access."""
import json
from pathlib import Path
import subprocess
import sys

from room_data import ARCHIVE, HERE, PRICES, SIZES, TEST, check, digest, encode

ARMS = ("never","first","second","myopic","two","forget")
SELF = Path(__file__).resolve()


def load_policy():
    raw = (HERE/"room_policy.json").read_bytes()
    t = json.loads(raw)
    check(t["archive"]==ARCHIVE and t["protocol"]==digest((HERE/"ROOM_PROTOCOL.md").read_bytes()),
          "protocol")
    for k,pin in t["sources"].items():
        check(digest((HERE/k).read_bytes())==pin,"source "+k)
    return digest(raw),t


def forecast(xs,read,policy,price,arm):
    actions = policy["rules"][str(price)]
    probs = policy["probs"]
    for j in range(0,len(xs),2):
        a = xs[j]
        singleton = j+1==len(xs)
        observed = None
        buy = arm=="first"
        if arm in ("two","forget","myopic"):
            mode = "m" if singleton or arm=="myopic" else "f"
            buy = actions[f"{mode}{a}"]
        if buy:
            observed = read(j)
            key = f"b{a}{observed}"
        else:
            key = f"a{a}"
        yield (probs[key],int(buy),observed,key)
        if singleton:
            return
        b = xs[j+1]
        buy = False
        key = f"c{a}{b}"
        light = None
        if observed is not None:
            if arm!="forget":
                key = f"e{a}{observed}{b}"
        else:
            buy = arm=="second" or (arm in ("myopic","two","forget") and actions[f"s{a}{b}"])
            if buy:
                light = read(j+1)
                key = f"d{a}{b}{light}"
        yield (probs[key],int(buy),light,key)


def evaluate(features,policy,price,arm):
    xs,zs = zip(*features,strict=True)
    def predict(values):
        calls = []
        def read(j):
            calls.append(j)
            return values[j]
        stream = []
        for j,r in enumerate(forecast(xs,read,policy,price,arm)):
            check(len(calls)==len(stream)+r[1],"early or extra read")
            if r[1]:
                check(calls[-1]==j and r[2]==values[j],"read position")
                stream.append(j)
            else:
                check(r[2] is None,"unpaid read")
            yield r
    result = list(predict(zs))
    check(len(result)==len(xs),"prediction count")
    for j in range(0,len(xs),2):
        check(sum(t[1] for t in result[j:j+2])<=1,"pair budget")
    flipped = [v if r[1] else 1-v for v,r in zip(zs,result,strict=True)]
    check(result==list(predict(flipped)),"unbought bit dependence")
    return result


def streams(features,policy):
    return {str(p):{a:evaluate(features,policy,p,a) for a in ARMS} for p in PRICES}


def validate(input_path,name):
    raw = input_path.read_bytes()
    rows = json.loads(raw)
    check(len(rows)==SIZES[name] and all(len(row)==2 and row[0] in range(8)
          and row[1] in (0,1) for row in rows),"feature view")
    return digest(raw),rows


def freeze(features,store):
    pin,t = load_policy()
    store.mkdir(exist_ok=False)
    results = {}
    for name in TEST:
        source = features/(name+".json")
        data,rows = validate(source,name)
        full = streams(rows,t)
        split = (len(rows)//4)*2
        left = streams(rows[:split],t)
        future = subprocess.check_output([sys.executable,"-B",SELF,"resume",source,name,str(split)])
        right = json.loads(future)
        result = dict(features=data,split=split,records={})
        for f,arms in full.items():
            for arm,arr in arms.items():
                check(encode(arr)==encode(left[f][arm]+right[f][arm]),"restart")
                out = f"{name}-{f}-{arm}.json"
                buf = encode(arr)
                (store/out).write_bytes(buf)
                result["records"][out]=dict(pin=digest(buf),reads=sum(x[1] for x in arr),
                                            rows=len(arr))
            check([r[1:3] for r in arms["two"]]==[r[1:3] for r in arms["forget"]],"memory ablation")
        results[name] = result
    return dict(policy=pin,files=results)


if __name__=="__main__":
    if sys.argv[1]=="resume":
        _,t = load_policy()
        data,rows = validate(Path(sys.argv[2]),sys.argv[3])
        split = int(sys.argv[4])
        check(0<split<len(rows) and split%2==0,"split")
        sys.stdout.buffer.write(encode(streams(rows[split:],t)))
    else:
        print(json.dumps(freeze(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
