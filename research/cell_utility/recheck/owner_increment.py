"""Check exact readout updates against clean fits on the fixed inventory rows."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import struct
from owner_integer import State,Row,dyadic,bits,S,need,dot


def data(case):
    doc = json.loads(Path(case+".json").read_bytes())
    task = case[:-1]
    xs = {e["key"]:e["features"] for e in doc["feature_rows"] if e["kind"]==task}
    rows = []
    def encode(x):
        return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    def digest(x):
        return sha256(encode(x)).hexdigest()
    owner = doc["owner_snapshot"]
    ids = sorted(e["source_id"] for e in owner["records"])
    need(owner["scope"]==owner["owner_agent_id"]=="offline-fixture-only"
         and len(ids)==len(set(ids))==16 and ids==owner["current_source_ids"]
         and digest(["research-only",ids])==owner["owner_cut_digest"])
    for e in owner["records"]:
        r = e["record"]
        need(digest(["research-only-owner-item-v1",r])==e["source_id"])
        if r["kind"]!=task:
            continue
        x = tuple(dyadic(v) for v in xs[r["key"]])
        value = r["value"]
        if task=="semantic":
            out = [(value[f]>>b)&1 for f in ("reserve","pack","limit") for b in range(4)]
        else:
            out = [int(v==i) for v in value["program"] for i in range(7)]
        need(len(x)==384 and len(out)==(12 if task=="semantic" else 28))
        rows.append(Row(int(r["key"].split(":")[-1]),e["source_id"],x,tuple(8*a-4 for a in out)))
    need(len(rows)==len(xs)==8)
    return tuple(sorted(rows))


def check_prediction(s):
    # Exact rational scores of rounded weights, before machine accumulation.
    flat = s.wire()
    f = struct.unpack("<%df"%(len(flat)//4),flat)
    d = 1 << 149
    m = tuple(int(v*d) for v in f)
    worst = max(abs(dot(m[j*384:j*384+384],r.x)-target*d*S)
                for r in s.rows for j,target in enumerate(r.y))
    need(worst*10000<d*S)
    return worst/(d*S)


def run(case):
    rows = data(case)
    other = data(case[:-1]+str(1-int(case[-1])))
    need(other[1:]==rows[1:])
    state = State.clean(rows)
    edit = state.correct(0,other[0])
    need(edit==State.clean(other) and edit.correct(0,rows[0])==state)
    need(edit.remove(0)==state.remove(0))
    max_error = check_prediction(state)
    changed = sum(u!=v for u,v in zip(rows[0].y,other[0].y,strict=True))
    need(changed==sum(x!=y for x,y in zip(state.w,edit.w,strict=True)))
    H = sha256()
    deleted = []
    def identity(s):
        H.update(s.wire())
        H.update(b"".join(bytes.fromhex(r.source) for r in s.rows))
    identity(state)
    for i,r in enumerate(rows):
        cur = state.remove(i)
        need(cur==State.clean(rows[:i]+rows[i+1:]))
        need(cur.add(r)==state)
        max_error = max(max_error,check_prediction(cur))
        deleted.append(cur)
        identity(cur)
    pairs = 0
    for i,j in combinations(range(8),2):
        cur = deleted[i].remove(j-1)
        need(cur==deleted[j].remove(i))
        need(cur==State.clean(tuple(r for k,r in enumerate(rows) if k not in (i,j))))
        max_error = max(max_error,check_prediction(cur))
        identity(cur)
        pairs += 1
    remaining = state
    while remaining is not None:
        remaining = remaining.remove(0)
    return dict(parameters=len(state.w)*384,numerators=sum(v.bit_length() for row in state.w for v in row),
                determinant_bits=state.det.bit_length(),edited_rows=changed,one=len(deleted),
                two=pairs,max_error=max_error,bytes_identity=H.hexdigest(),
                weight=sha256(state.wire()).hexdigest(),empty=True)


if __name__=="__main__":
    print(json.dumps({k:run(k) for k in ("semantic0","semantic1","skill0","skill1")},
                     sort_keys=True,indent=2))
