"""Question owner. Use one phase per call. No invocation exports all reference labels."""
from hashlib import sha256
from pathlib import Path
import sys
from lineage_source import wire,digest,check
from reg121_source import PIN as OLD
from reg124_source import prepare,fetch,archive
from reg124_freeze import ids,GEN,rows,data,confirm,PANEL


def reveal(phase,f,answers):
    check(confirm(f)==data("reg124_freeze"))
    v=rows()
    source=digest(v)
    rules=data("reg124_rules")
    stats=data("reg124_stats")
    check(rules["input"]==stats["input"]==source)
    key=digest([rules,stats])
    def truth(positions):
        return "".join(str(answers[f["tasks"][i][0]]) for i in positions)
    if phase=="t":
        return dict(input=source,frozen=key,labels=truth(range(PANEL)))
    if phase=="a":
        out=[]
        for g in GEN:
            order=ids(g,"f")+ids(g,"l")
            out.append(dict(input=source,g=g,positions=digest(order),labels=truth(order)))
        return out
    check(phase in ("b","c"))
    pins=[digest(data(f"reg125_g{g}")) for g in GEN]
    anchor=digest(pins)
    if phase=="c":
        sel=data("reg125_selection")
        use=data("reg125_cold")
        check(sel["training"]==pins and sel["source"]==use["source"]==source)
        check(use["selection"]==digest(sel))
        anchor=digest([pins,sel,use])
    order=[ids(g,phase) for g in GEN]
    return dict(input=source,frozen=anchor,positions=digest(order),labels=[truth(x) for x in order])


if __name__=="__main__":
    if len(sys.argv)==3:
        root=Path(sys.argv[2])
        raw=(root/"raw.gz").read_bytes()
        uci=(root/"old.zip").read_bytes()
        check(sha256(uci).hexdigest()==OLD)
    else:
        raw,uci=archive(),fetch()
    sys.stdout.buffer.write(wire(reveal(sys.argv[1],*prepare(raw,uci))))
