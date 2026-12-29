"""Post-freeze independent reconstruction from the issued feature arrays."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

TOOL = Path(__file__).resolve().parent
DOC = TOOL.parents[2]/"research/hcsn_spoken_graph_20261229"
DIGITS = ["george","jackson","lucas","nicolas","theo","yweweler"]
SIZE = ["0.1B","0.5B","1B"]
READOUTS = ["raw","smooth","original"] + SIZE
ISSUE = "eb7f74c4f18a6886d211a8fa6d14c9d11aaf07d636263f46629fa96ecf2ca4fb"
MANIFEST = "901136cc3ac32b1e10ad6b34a5dd55f561618fd16feaed936d620bb9550ff09f"
AGG = "eb73bbc4581351a36cf7dde73b6c4482443c02773c992ae75a281e5a04aaaad1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need(cond, why):
    if not cond:
        raise ValueError(why)


def index():
    p = DOC/"SHA256SUMS"
    need(sha(p.read_bytes())==MANIFEST,"frozen receipt")
    for line in p.read_text().splitlines():
        h,name = line.split("  ")
        need(sha((DOC.parents[1]/name).read_bytes())==h,"frozen source")
    rows = json.loads((DOC/"INDEX.json").read_bytes())["rows"]
    need(len(rows)==len({r[2] for r in rows})==720,"acquisition")
    ids = {(s,d):[] for s in range(6) for d in range(10)}
    truth = []
    for i,(name,_,_) in enumerate(rows):
        d,s,_ = name.split("_")
        ids[DIGITS.index(s),int(d)].append(i)
        truth.append((DIGITS.index(s),int(d)))
    layout = []
    for k in range(3):
        refs = [i for d in range(10) for s in range(6) if s//2!=k for i in ids[s,d][:6]]
        tests = [i for s in range(6) for d in range(10) for i in ids[s,d][6:]]
        need(len(set(refs))==240 and len(set(tests))==360 and not set(refs)&set(tests),"split")
        layout.append(struct.pack("<600i",*refs,*tests))
    return b"".join(layout),[truth[i] for i in tests]


def read(path, width):
    raw = path.read_bytes()
    need(raw[:8]==b"\x93NUMPY\x01\x00","cache version")
    start = 10+int.from_bytes(raw[8:10],"little")
    body = raw[start:]
    need(len(body)==720*32*width*4,"cache extent")
    return body


def source(data, report):
    meta = json.loads((data/"INPUT.json").read_bytes())
    arrays = [read(data/"front.npy",16)]
    need(sha(arrays[0])==report["bindings"]["front"]==meta["features"],"issued features")
    need(meta["index"]==sha((DOC/"INDEX.json").read_bytes()) and meta["issuance"]==ISSUE
         and meta["count"]==720 and meta["source_bytes"]==5120874,"inputs")
    streams = {}
    for tag in READOUTS[2:]:
        m = json.loads((data/tag/"MODEL.json").read_bytes())
        x = read(data/tag/"codes.npy",32)
        need(sha(x)==m["output"]==report["bindings"][tag] and m["front"]==sha(arrays[0]),"stream")
        rs = m["receipts"]
        need(len(rs)==8 and m["label"]==tag,"batches")
        width = 90*32*32*4
        for i,r in enumerate(rs):
            need(r["first"]==90*i and r["projection"]==sha(x[width*i:width*(i+1)])
                 and r["numeric_max"]<5e-5 and len(r["heads"])==7, "projection readback")
        streams[tag] = dict(actual=m["actual"], base=m["base"], projection_blocks=len(rs),
                            max_projection_error=max(v["numeric_max"] for v in rs),
                            parameters=m["parameters"], changed=m["changed"])
        arrays.append(x)
    return b"".join(arrays),streams


def audit(report, data, sealed):
    groups,truth = index()
    arrays,streams = source(data, report)
    with tempfile.TemporaryDirectory() as td:
        exe = Path(td)/"reader"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off","-Wall","-Wextra",
                        "-Werror",str(TOOL/"audit.cpp"),"-o",str(exe)],check=True)
        output = subprocess.check_output([str(exe)],input=groups+arrays)
    pointer = 0
    rows = [{} for _ in range(3)]

    def take(n):
        nonlocal pointer
        v = output[pointer:pointer+n]
        need(len(v)==n,"audit output")
        pointer += n
        return v

    def check(fold,tag,v):
        need(len(v)==360 and max(v)<10 and tag not in rows[fold],"audit digits")
        encoded = bytes(x+48 for x in v)
        frozen = report["folds"][fold]["accuracy"][tag]
        need(sha(encoded)==frozen["sha256"],"prediction digest "+tag)
        if sealed is not None:
            need(encoded.decode()==sealed["folds"][fold]["predictions"][tag],"sealed decisions")
        by = [sum(d==a for a,(person,d) in zip(v,truth) if person==s) for s in range(6)]
        held = sum(by[2*fold:2*fold+2])
        need(by==frozen["correct"] and held==frozen["cross"] and sum(by)-held==frozen["same"],
             "speaker totals")
        rows[fold][tag]=v

    for f in range(3):
        raw = take(720)
        check(f,"nearest",raw[::2])
        check(f,"dtw",raw[1::2])
    for tag in READOUTS:
        groups = [["flat","mean","aligned","dual"],["joint"]]
        if tag!="raw":
            groups += [["inverse"],["fast"],["slow"]]
        for group in groups:
            for f in range(3):
                for arm in group:
                    check(f,tag+"."+arm,take(360))
                if group==["joint"]:
                    h=sha(take(81920))
                    need(h==report["folds"][f]["edits"][tag+".joint"]["weights_sha256"],
                         "packed graph")
    need(pointer==len(output) and all(len(v)==47 for v in rows),"complete panel")
    # Paired score from the one truly cross-speaker decision per query.
    def held(key):
        return bytes(rows[s//2][key][i] for i,(s,_) in enumerate(truth))

    answers = [d for s,d in truth]
    outcomes = {}
    gate = {}
    for k,key in enumerate(SIZE):
        focus=key+".joint"
        candidate=held(focus)
        floors=[]
        outcome={}
        for control in report["controls"]+[s+".joint" for s in SIZE[:k]]+[key+".dual"]:
            other=held(control)
            deltas=[int(a==d)-int(b==d) for a,b,d in zip(candidate,other,answers)]
            outcomes_by=[sum(z for z,(_,d) in zip(deltas,truth) if d==i) for i in range(10)]
            outcome[control]=dict(wins=deltas.count(1),losses=deltas.count(-1),
                                  different=sum(a!=b for a,b in zip(candidate,other)),
                                  net_by_digit=outcomes_by)
        for f,preds in enumerate(rows):
            record=report["folds"][f]
            counted=record["tests"][key]
            minimum=min(record["accuracy"][focus]["correct"][2*f:2*f+2])>=30
            for control,comparison in list(counted["controls"].items())+[
                    (s+".joint",cmp) for s,cmp in counted["smaller"].items()]:
                changes=[int(a==d)-int(b==d) for a,b,d in zip(preds[focus],preds[control],answers)]
                by=[sum(changes[60*i:60*i+60]) for i in range(6)]
                held_pair=by[f*2:f*2+2]
                passes=sum(held_pair)>=3 and sum(by)-sum(held_pair)>=-2 and min(held_pair)>=0
                need(by==comparison["speakers"] and passes==comparison["passed"],"control gates")
            ok=minimum and all(v["passed"] for v in counted["controls"].values())
            need(ok==counted["controls_passed"],"joint gates")
            floors.append(ok)
        gate[key]=all(floors)
        outcomes[key]=outcome
    need(gate==report["gate"],"aggregate")
    return dict(manifest=MANIFEST,report=AGG,seal=report["seal"],streams=streams,
                independently_rebuilt_banks=18,decision_vectors=141,decisions=50760,
                gate=gate,paired_cross=outcomes)


def main():
    if len(sys.argv) not in (3,4):
        raise SystemExit("audit.py digit720 new_output.json [private_decisions.json]")
    data, out = map(Path,sys.argv[1:3])
    raw = (DOC/"fresh/AGGREGATE.json").read_bytes()
    need(sha(raw)==AGG,"frozen aggregate")
    report = json.loads(raw)
    sealed = None
    if len(sys.argv)==4:
        decision=Path(sys.argv[3]).read_bytes()
        need(sha(decision)==report["seal"],"private readback")
        sealed=json.loads(decision)
    result = audit(report,data,sealed)
    payload = (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with out.open("xb") as f:
        f.write(payload)
    need(out.read_bytes()==payload,"output")
    print(sha(payload))


if __name__=="__main__":
    main()
