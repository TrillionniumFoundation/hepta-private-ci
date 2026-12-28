"""Second encoder for the controlled public trial, written without receiver dependencies."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock


def check(test):
    if not test:
        raise ValueError("input")


def encode(d):
    scope=bytes.fromhex(d["scope"])
    counts=d["counts"]
    node=d["node"]
    rows=d["events"]
    check(len(scope)==32 and 1<=len(counts)<=8 and type(node) is int and 0<=node<len(counts))
    check(all(type(i) is int and 0<i<2**32 for i in counts) and 0<len(rows)==counts[node])
    groups=Counter()
    for a,b,t in rows:
        check(all(type(x) is int and 0<=x<28 for x in (a,b,t)))
        groups[784*a+28*b+t]+=1
    def word(x,n=4):
        return x.to_bytes(n,"little")
    buf=bytearray(b"CH27"+word(1,2)+word(28,2)+scope+word(node,2)+word(len(counts),2))
    buf.extend(word(len(rows))+word(len(groups)))
    for k in sorted(groups):
        buf.extend(word(k)+word(groups[k]))
    return bytes(buf)


def main(path,dest):
    data=Path(path).read_bytes()
    doc=json.loads(data)
    begin=clock()
    out=encode(doc)
    elapsed=clock()-begin
    with Path(dest).open("xb") as f:
        f.write(out)
    record=dict(node=doc["node"],events=len(doc["events"]),scope=doc["scope"],
                bytes=len(out),unique=(len(out)-52)//8,elapsed_ns=elapsed,
                source=sha256(data).hexdigest(),packet=sha256(out).hexdigest(),
                implementation=sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(record,sort_keys=True),flush=True)


if __name__=="__main__":
    main(*sys.argv[1:])
