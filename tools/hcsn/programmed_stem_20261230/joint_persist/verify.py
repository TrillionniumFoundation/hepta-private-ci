"""Independent standard-library verification of released aggregate counts."""
from pathlib import Path
from hashlib import sha256
import base64,json,zlib
D=Path(__file__).resolve().parent
def require(test):
    if not test:raise ValueError("inconsistent public artifacts")
def file(name):
    return (D/name).read_bytes()
def data():
    for manifest in ("LOCK.sha256","REVIEW.sha256"):
        for line in file(manifest).decode().splitlines():
            expected,name=line.split()
            require(sha256(file(name)).hexdigest()==expected)
    proof=json.loads(file("AUDIT.json"))
    b=zlib.decompress(base64.b64decode(file("AGGREGATE.z.base64")))
    require(sha256(b).hexdigest()==proof["aggregate_sha"])
    obj=json.loads(b)
    for group in ("CALIBRATION","HELDOUT","MORE"):
        section=obj[group]
        for title,rows in section["results"].items():
            for name,r in rows.items():
                baseline=rows[r["ref"]]["correct"]
                n=2*r["pairs"]
                require(r["correct"]==baseline+r["repair"]-r["loss"])
                require(r["delta"]==(r["correct"]-baseline)/n)
                require(r["correct"]==r["both"]+r["repair"])
                require(n==r["both"]+r["neither"]+r["loss"]+r["repair"])
        if group=="CALIBRATION":continue
        scenes=["static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch"]
        for k,r in section["admission"].items():
            require(r["selected"]==obj["SELECTION"]["selection"][k]["selected"])
            delta=[section["results"][s][k+"_selected"]["delta"] for s in scenes]
            require(delta==r["changes"])
            ok=(r["selected"]!="prior" and all(d>=(.05 if s.startswith("static") else -.02) for d,s in zip(delta,scenes)))
            require(ok==r["pass_all"])
    return obj
if __name__=="__main__":
    for k,v in data().items():
        if "admission" in v:print(k,v["admission"])
