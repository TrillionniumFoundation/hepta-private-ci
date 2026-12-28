"""Read process accounting and verify log membership against each signed run transcript."""
from pathlib import Path
from hashlib import sha256
import json,os,re,sys
from lineage_source import check,wire,digest


def item(root,label):
    d=root/label
    raw=(d/"rows.jsonl").read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()]
    check(raw==b"".join(wire(r) for r in rows))
    check(rows[0][2][:3]==["ready","actor",8] and rows[-1][2][:3]==["end","actor",8])
    check(rows[1][2][0]=="batch")
    tickets=[k for k,value in rows[1][2][1]]
    check(len(set(tickets))==len(tickets)==16)
    check(sorted(p.stem for p in d.glob("*.log"))==sorted(tickets))
    groups=[]
    for ticket in tickets:
        check(re.fullmatch("[0-9a-f]{64}",ticket))
        body=(d/(ticket+".log")).read_bytes()
        lines=body.splitlines()
        check(any(b"1 passed; 0 failed" in ln for ln in lines))
        marks=[]
        for ln in lines:
            if ln.startswith(b"ACCOUNT "):
                _,tag,*values=ln.decode().split()
                check(len(values)==4 and all(s.isdecimal() for s in values))
                marks.append([tag,*map(int,values)])
        check(marks and any(x[0]=="B" for x in marks))
        groups.append([ticket,sha256(body).hexdigest(),marks])
    profiles={k:json.loads((d/("profile."+k)).read_bytes()) for k in ("B","B2","C","end")}
    return dict(label=label,hz=os.sysconf("SC_CLK_TCK"),actor=digest(rows),raw=sha256(raw).hexdigest(),
                groups=groups,profiles=profiles)


if __name__=="__main__":
    v=[item(Path(sys.argv[1]),"Sk96Batch"+str(i)) for i in range(int(sys.argv[2]),int(sys.argv[3]))]
    print([(r["label"],len(r["groups"]),len(wire(r)),[z[0] for z in r["groups"][0][2]]) for r in v],file=sys.stderr)
    sys.stdout.buffer.write(wire(v))
