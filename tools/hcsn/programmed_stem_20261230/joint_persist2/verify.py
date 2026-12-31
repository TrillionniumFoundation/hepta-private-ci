"""Read only aggregate receipts. No model execution or external source access."""
from pathlib import Path
import json,hashlib,zlib,base64
D=Path(__file__).resolve().parent
def load(name):return (D/name).read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok):
    if not ok:raise ValueError("inconsistent evidence")
def verify():
    for name in ("LOCK.sha256","REVIEW.sha256"):
        for line in load(name).decode().splitlines():
            pin,file=line.split()
            need(sha(load(file))==pin)
    audit=json.loads(load("AUDIT.json"))
    b=zlib.decompress(base64.b64decode(load("PANELS.z.base64")))
    need(sha(b)==audit["digest"])
    groups=json.loads(b)
    for part,report in groups.items():
        need(report["lock"]==sha(load("LOCK.sha256")))
        for title,item in report["statement"].items():
            rep,key=title.split("_",1)
            delta=[]
            for scene in report["scenes"]:
                datum=scene["methods"][rep][key]
                delta.append(datum["vs_fast"]["delta"])
                for k,count in datum.items():
                    if k=="support":continue
                    need(count["changed"]==count["loss"]+count["repair"])
                    need(count["correct"]==count["repair"]+count["both"])
                    need(scene["n"]==count["neither"]+count["loss"]+count["correct"])
                    need(scene["n"]*count["delta"]==count["repair"]-count["loss"])
                if key=="packed":need(datum["vs_exact"]["changed"]==0)
                if key=="guard":need(datum["support"]["new"]==0)
            def passed(x):
                return len(x)==6 and all(y>=(.05 if j in (0,3) else -.02) for j,y in enumerate(x))
            need(delta==item["delta"] and passed(delta)==item["finite_pass"])
            if "bound" in item:
                need(key=="exact" and rep=="hcsn" and part=="main")
                need(passed(item["bound"])==item["statistical_pass"])
    return groups

if __name__=="__main__":
    for part,r in verify().items():
        print(part,r["statement"]["hcsn_exact"])
