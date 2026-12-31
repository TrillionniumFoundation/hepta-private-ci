"""Public aggregate verification. No book text, numerical dependencies or device access."""
from pathlib import Path
import base64,json,math,struct,statistics,hashlib
D=Path(__file__).resolve().parent
def ensure(condition):
    if not condition:raise ValueError("audit mismatch")

def read(name):return json.loads((D/name).read_bytes())

def main():
    for row in (D/"REVIEW.sha256").read_text().splitlines():
        digest,name=row.split("  ")
        ensure(Path(name).name==name and hashlib.sha256((D/name).read_bytes()).hexdigest()==digest)
    data=read("RESULTS.json")
    state=read("STATE.json")
    t=read("TIMES.json")
    q=base64.b64decode((D/"QKV.f32.base64").read_bytes().strip(),validate=True)
    weights=struct.unpack("<385f",q)
    cfg=data["config"]
    sl=[weights[:264],weights[264:297],weights[297:]]
    ensure([sum(x!=0 for x in row) for row in sl]==cfg["nonzero"])
    ensure(cfg["inputs"]==196608 and cfg["valid_history_keys"]==1486848)
    ensure(len(data["books"])==6)
    for arm,panel in data["summary"].items():
        rows=data["books"].values()
        ensure([sum(row["wrong"][arm][i] for row in rows) for i in range(8)]==panel["changed_by_width"])
        ensure(sum(row["positions"][arm] for row in rows)==panel["affected_positions"])
        ensure(sum(row["distributions"][arm] for row in rows)==panel["unequal_prediction_hashes"])
        if arm in ("sty2","qkv","shift"):
            ensure(panel==data["summary"]["shift"] and not any(panel["changed_by_width"]))
            ensure(panel["unequal_prediction_hashes"]==0)
        for row in rows:
            ensure(row["full_state_match"] and set(row["timing_paths_checked"])==set(cfg["persistent_bytes"]))
            for dense in ("qkv","window"):
                ensure(row["dense"][dense]["min_signed_value"]>.066)
        for key,stats in panel["metrics"].items():
            for name,score in stats.items():
                seq=[]
                for row in rows:
                    readings=row["rows"].get(arm,row["rows"]["same"])
                    ensure(len(readings)==4)
                    for r in readings.values():
                        ensure(r[key]["count"]==32768)
                        seq.append(r[key][name])
                ensure(abs(statistics.mean(seq)-score)<1e-13)
    for length in (8,64):
        b=data["synthetic"]["bounds"][str(length)]
        s=max(math.fsum(math.exp(-(d-j)**2) for d in range(length) if d!=j) for j in range(8))
        ensure(abs(b["critical_content"]+.5*math.log(s))<1e-14)
        ensure(abs(b["mass_lower"]-1/(1+math.exp(.125)*s))<1e-14)
        ensure(data["synthetic"]["cases"]["0.25_"+str(length)]["wrong"]>0)
    for tag,row in t["native_repetitions"].items():
        for mode,r in row.items():
            ensure(len(r["raw_ns"])>=5 and min(r["raw_ns"])>0)
            ensure(r["median_ns"]==statistics.median(r["raw_ns"]))
            ensure(r["ns_per_input"]==r["median_ns"]/cfg["inputs"])
            print(tag,mode,round(r["ns_per_input"],3))
    exact=state["exact"]
    lo,hi=exact["adjacent_bits"]
    ensure(hi==lo+1)
    for i,key in enumerate(("last_safe","first_failure")):
        b=exact[key]
        ensure(b["certified"]==(i==0))
        ensure(struct.unpack("<I",struct.pack("<f",b["delta"]))[0]==lo+i)
    ensure(b["decoded"]!=b["example"]["suffix_code"])
    fast=read("LOOKUP.json")
    rom=base64.b64decode((D/"ROM.u8.base64").read_bytes().strip(),validate=True)
    ensure(len(rom)==4096 and hashlib.sha256(rom).hexdigest()==fast["rom"])
    ensure(fast["certificate"]["0.0"]["bins"]["12"]["sha"]==fast["rom"])
    for d,bits in (("0.0",12),("1e-05",13),("2e-05",15)):
        s=fast["certificate"][d]
        ensure(s["bins"][str(bits)]["bytes"]==1<<bits)
        a,b=s["conflict"]["paths"]
        ensure(a[2]!=b[2] and a[0]==b[0]==8)
        for row in (a,b):ensure(int((row[-1]-.3984375)*(4<<(bits-1)))==s["conflict"]["bin"])
    ensure(fast["inputs"]==cfg["inputs"])
    for tag,row in fast["raw_ns"].items():
        for mode,times in row.items():
            ensure(len(times)==9 and min(times)>0)
            print(tag,mode,round(statistics.median(times)/fast["inputs"],2))
    print("OK",cfg["inputs"],data["summary"]["sty2"]["metrics"],lo,hi)
if __name__=="__main__":main()
