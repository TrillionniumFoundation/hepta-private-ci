"""Fixed no-training dialogue tracking from plain text. Only aggregates leave RAM."""
import argparse
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
import json
import hia_q38 as h
import woz_cell as cell
import woz_pin as gate

ROOT=Path(__file__).resolve().parent
INDEX="a4964eb2f5d9242de76f022cca9cfaaed3b6396f805aa6d72c2b01dc6b510d1b"
need=cell.need


def chars(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()

def metadata():
    raw=(ROOT/"woz_meta.json").read_bytes()
    need(sha256(raw).hexdigest()==INDEX,"manifest")
    return json.loads(raw)


def messages(split,root):
    meta=metadata()
    for path,oid,size in meta["files"]:
        if f"/{split}/" not in path:
            continue
        raw=(root/path).read_bytes()
        need(len(raw)==size and sha1(b'blob %d\0'%size+raw).hexdigest()==oid,"source")
        for di,d in enumerate(json.loads(raw)):
            earlier=""
            first=True
            for ti,t in enumerate(d["turns"]):
                role,line=t["speaker"],t["utterance"]
                need(role in ("USER","SYSTEM") and type(line)==str,"type")
                if role=="USER":
                    u=sha256(f"{meta['commit']}/{path}/{di}/{ti}".encode()).hexdigest()
                    yield u,first,line,earlier
                    earlier=""
                    first=False
                elif role=="SYSTEM":
                    earlier=line
            need(not first,"no users")


def predict(split,root):
    e=h.CarryNative()
    ids=sha256()
    arms={k:[] for k in cell.ARMS+('explicit',)}
    switches=0
    n=0
    for u,first,line,earlier in messages(split,root):
        ids.update(u.encode())
        if first:
            agent=cell.Circuit(e)
            second=gate.paired(e)
            n+=1
        row=agent.turn(line,earlier)
        old=second.clock['coupled'].overrides
        witness=second.turn(line,earlier)
        need(all(row[k]==witness[k] for k in cell.ARMS if k!='coupled'),'unmodified arms')
        row['explicit']=witness['coupled']
        switches+=second.clock['coupled'].overrides-old
        for name,r in row.items():
            arms[name].append(r)
    need(n>0,"no dialogues")
    summary=dict(explicit_overrides=switches,dialogues=n,users=len(arms['latch']),uids_sha256=ids.hexdigest(),
                 engine=e.backend,h_steps=e.calls,service_actions=0,
                 arms={k:dict(hash=sha256(chars(r)).hexdigest(),nonempty=sum(map(bool,r)),
                       fields=sum(map(len,r))) for k,r in arms.items()})
    return summary,arms


def synthetic():
    result=[]
    steps=(("I want a table for two people on monday at 6pm",""),
           ("I need a room for the same number of people on the same day for 3 nights.",""),
           ("I need a train on the same day for the same group.",""),
           ("for five people please","How many passengers?"),
           ("a taxi at 4pm please",""),("Please cancel my train ticket for 6 people",""))
    for engine in (h.CarryNative(),h.CarryAssembly()):
        model=cell.Circuit(engine)
        rows=[model.turn(*x) for x in steps]
        want=dict(zip(cell.KEYS,("monday","2","18:00","monday","2","3","monday","2")))
        for name in ('system','echo','uncoupled','coupled'):
            need(rows[2][name]==want,"same-day and same-count")
        need(rows[2]['latch'].keys()==set(cell.KEYS[:3])|{cell.KEYS[5]},"no implicit carry")
        for r in rows[3:]:
            need(r["system"]==dict(want,**{"train-bookpeople":"5"}),"typed update")
        new=cell.Circuit(engine)
        need(not any(new.turn("for three people","").values()),"cold reset")
        result.append(dict(hash=sha256(chars(rows)).hexdigest(),n=len(rows),calls=engine.calls))
    need(result[0]==result[1],"HIA parity")
    need(gate.test(h.CarryAssembly())==gate.test(h.CarryNative())==1,'pin contrast')
    return result[0]

def main(a):
    if a.smoke:
        return synthetic()
    names=("woz_meta.json","woz_pin.py","woz_cell.py","woz_predict.py","woz_grade.py","argument_field.py",
           "hia_q38.py","hia_q38.hepta")
    report=dict(pins={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in names},synthetic=synthetic())
    outputs={}
    for split in ("test","dev"):
        report[split],outputs[split]=predict(split,a.root)
    if a.score is None:
        return report
    need(json.loads(a.score.read_bytes())==report,"prediction hash")
    import woz_grade as grade
    result=dict(seal=sha256(a.score.read_bytes()).hexdigest(),calls=0,production_admission=False)
    for split,arms in outputs.items():
        data=grade.grade(split,a.root,arms)
        need(data["users"]==report[split]["users"] and data["uids_sha256"]==report[split]["uids_sha256"],
             "prediction alignment")
        result[split]=data
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path,nargs="?")
    p.add_argument("--smoke",action="store_true")
    p.add_argument("--score",type=Path)
    print(json.dumps(main(p.parse_args()),sort_keys=True,indent=2,allow_nan=False))
