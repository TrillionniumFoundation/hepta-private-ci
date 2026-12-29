"""Recompute the numerical pins from the approved prior records without emitting test data."""
from hashlib import sha256
from pathlib import Path
from random import Random
import json
import sys

P = Path(__file__).resolve().parent
M, L, N = 2**48, 2**64, 151


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).digest()


def integers(block):
    # Exactly scale all positive normal binary64 values to a common binary exponent.
    data = bytes.fromhex(block)
    check(len(data) == 8*N, "normal count")
    words = [divmod(int.from_bytes(data[i:i+8],"big"),2**52) for i in range(0,len(data),8)]
    check(all(0<e<1075 for e,_ in words),"positive normal range")
    base = min(e for e,_ in words)
    return [(2**52+mantissa) << (e-base) for e,mantissa in words], 1 << (1075-base)


def rnd(n,den):
    q,r = divmod(abs(n),den)
    if r > den-r or (r == den-r and q&1):
        q += 1
    return -q if n<0 else q


def ref(input_file, rate_file):
    frozen = (P/"plan428.json").read_bytes()
    check(digest(frozen).hex()=="52959ea791885edf4dc7c8bd6d8a5f48b241c9800cd6ff2f544d984bf6d36ddc","plan")
    control = json.loads(frozen)["numbers"]
    source, original = input_file.read_bytes(), rate_file.read_bytes()
    check(digest(source).hex()==control["projection"] and digest(original).hex()==control["original_hrq"],"parents")
    dic = json.loads(source)
    numer,_ = integers(dic["final_bits"])
    floors,rem = zip(*(divmod(x*M,sum(numer)) for x in numer))
    increments = M-sum(floors)
    ranks = [sum(r>rem[i] or (r==rem[i] and j<i) for j,r in enumerate(rem)) for i in range(N)]
    q = [a+int(b<increments) for a,b in zip(floors,ranks)]
    weights = b"".join(x.to_bytes(6,"big") for x in q)
    check(min(q)>0 and sum(q)==M and q[0]%2 and len(weights)==906 and
          digest(weights).hex()==dic["q48_u48be_sha256"]==control["weights"],"weights")
    a,b = integers(dic["rate_bits"])
    rates = b"".join(rnd(x<<102,b*10**6).to_bytes(16,"big") for x in a) + bytes(105*16)
    check(digest(rates).hex()==control["rates"],"frozen rate table")
    domain = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"
    old = digest(domain + original[6:110] + (256).to_bytes(8,"big") + rates)
    check(old==original[110:142] and original[70:102]==digest(b"weights"),"demo context")
    blob = bytearray(original)
    blob[70:102] = digest(weights)
    pin = digest(domain + blob[6:110] + (256).to_bytes(8,"big") + rates)
    blob[110:142] = pin
    check(pin!=old and pin.hex()==control["config"] and digest(blob).hex()==control["new_hrq"],"updated context")
    rng = Random(2026122903)
    states = bytearray()
    expected = bytearray()
    ties = [0,0]
    peak = 0
    for i in range(183):
        if i<3:
            row = [[0,L,-L][i]]*N
        elif i==3:
            row = [(-1)**j * L for j in range(N)]
        elif i<155:
            row = [L*int(j+4==i) for j in range(N)]
        elif i<171:
            row = [rng.randint(-L,L) for _ in range(N)]
        else:
            row = [(2*(i-177)+1)*(M//2)]+[0]*(N-1)
        check(max(map(abs,row))<=L,"Q61 input limit")
        states.extend(b"".join(x.to_bytes(16,"big",signed=True) for x in row))
        acc = 0
        for x,w in zip(row,q):
            acc += x*w
            check(abs(acc)<=L*M, "prefix bound")
        peak = max(peak,abs(acc))
        y = rnd(acc,M)
        if i>=171:
            check(acc%M==M//2 and y%2==0, "nearest even")
            ties[int(acc>0)] += 1
        expected.extend(acc.to_bytes(16,"big",signed=True)+y.to_bytes(16,"big",signed=True))
    check(ties==[6,6] and peak==control["max_abs"]==L*M, "coverage")
    check(digest(states).hex()==control["states"] and digest(expected).hex()==control["expected"] and
          digest(blob+weights+states+expected).hex()==control["packet"], "exact packet and expected outputs")
    packet = blob + weights + states + expected
    actual = dict(projection=digest(source).hex(), original_hrq=digest(original).hex(),
                  rates=digest(rates).hex(),weights=digest(weights).hex(),config=pin.hex(),
                  new_hrq=digest(blob).hex(),states=digest(states).hex(),expected=digest(expected).hex(),
                  packet=digest(packet).hex(),packet_bytes=len(packet),max_abs=peak,
                  cases=len(expected)//32,constructed_ties=sum(ties))
    check(control == actual,"all planned numeric fields")
    return dict(checked_fields=sorted(actual),packet_bytes=len(packet),packet_sha256=digest(packet).hex(),
                vectors=183, q61_rows=171, ties_negative=ties[0],ties_positive=ties[1],terms=N,
                total_weight=sum(q),q48_bytes=len(weights),hrq_bytes=len(blob),bound=peak,
                result_bytes=len(expected),result_digest=digest(expected).hex(), replaced_demo=old.hex(),
                config=pin.hex(),hrq=digest(blob).hex(),weights=digest(weights).hex())


if __name__=="__main__":
    if len(sys.argv)==3:
        files = [Path(x) for x in sys.argv[1:]]
    else:
        check(len(sys.argv)==1,"usage: check428.py [inputs427.json owner396.hrq]")
        def first(*paths):
            return next(path for path in paths if path.is_file())
        files = [first(P.parent/"work427/inputs427.json",P/"inputs427.json"),
                 first(P/"owner396.hrq",P.parent/"typed_trace/owner396.hrq",
                       P.parent/"bundle415/typed_trace/owner396.hrq",P.parent/"prep398/owner396.hrq")]
    print(json.dumps(ref(*files),indent=2,sort_keys=True))
