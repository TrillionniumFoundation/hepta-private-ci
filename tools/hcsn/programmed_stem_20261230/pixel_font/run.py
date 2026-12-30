"""Freeze and run the standalone, in-memory font audit. No font file discovery."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"pixel_cell"
UP=[OLD/(c+".java") for c in ("Eye","Lab","Lens","Desktop")]
FILES=UP+[HERE/f for f in ("Glyphs.java","FontTrial.java","PROTOCOL_ZH.md","run.py")]
JAVA=["java","-Xmx192m","-Djava.awt.headless=true"]
ARMS="RAW PEN BANK BANK_ASSIGN DIRECT CAL EXACT".split()
CASES="normal first4 permanent bad restored wrong missing".split()
COLS=("n good wrong stores taps clears undo edits seen empty done reset "
      "falseDone missedUndo residual").split()
HARD=(4,6,8,11)


def hashes():
    return {p.relative_to(HERE.parent).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in FILES}


def build(root):
    source=UP[-1].read_text()
    for old,new in [
        ("    private Desktop() {","    static Desktop fontCanvas() {return new Desktop();}\n"
                                   "    private Desktop() {"),
        ("display(g,lab.glyph(cell+5),0,0)","FontTrial.display(g,lab.glyph(cell+5),0,0,true)"),
        ("display(g,lab.glyph(1+k),40*k,40)","FontTrial.display(g,lab.glyph(1+k),40*k,40,false)")
    ]:
        assert source.count(old)==1
        source=source.replace(old,new)
    temp=root/"Desktop.java"
    temp.write_text(source)
    subprocess.run(JAVA+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none",
                        "-source","8","-target","8","-Xlint:all,-options,-serial","-classpath",
                        str(root),"-d",str(root),*map(str,UP[:3]),str(temp),
                        str(HERE/"Glyphs.java"),str(HERE/"FontTrial.java")],
                   cwd=root, check=True)


def summarize(raw):
    observations,cal,individual,boards={},{},{},{}
    for line in raw.splitlines():
        fields=line.split("\t")
        kind=fields[0]
        f=int(fields[1])
        if kind=="B":
            boards[f]=dict(set_sha256=fields[2],digit_sha256=fields[3].split(","))
        elif kind=="R":
            _,_,a,c,initial,after=fields
            cal.setdefault(f,{}).setdefault(a,{}).update(initial=initial,**{c:after})
        elif kind=="C":
            _,_,a,local,global_=fields
            local=json.loads(local)
            global_=json.loads(global_)
            individual.setdefault(f,{})[a]={"single":local}
            if a in ("BANK_ASSIGN","DIRECT"):
                individual[f][a]["assigned"]=global_
        else:
            _,_,a,c,role,r,i,clicks,row=fields
            assert kind=="T"
            key=(f,a,c,int(role),int(r),int(i))
            assert key not in observations
            observations[key]=(clicks,json.loads(row))
    assert len(boards)==len(individual)==12 and len(observations)==8176
    assert len(cal)==4 and sum(len(v) for v in cal.values())==8
    for v in cal.values():
        for identity in v.values():
            assert identity["initial"]!=identity["bad"]
            assert identity["initial"]==identity["restored"]
    dev={x for f in range(4) for x in boards[f]["digit_sha256"]}
    for f,b in boards.items():
        b["in_dev"]=sum(x in dev for x in b["digit_sha256"])
        b["unique"]=len(set(b["digit_sha256"]))
        assert set(individual[f])==set(ARMS)
    classifications={}
    for split,fonts in [("dev",range(4)),("held",range(4,12))]:
        classifications[split]={}
        for a in ARMS:
            counts={}
            for mode in individual[0][a]:
                guesses=[(x,y) for f in fonts for x,y in enumerate(individual[f][a][mode])]
                counts[mode]={"n":len(guesses),"correct":sum(x==y for x,y in guesses),
                              "unknown":sum(y<0 for x,y in guesses)}
            classifications[split][a]=counts
    totals=defaultdict(lambda:defaultdict(dict))
    style=defaultdict(lambda:defaultdict(dict))
    pair=defaultdict(lambda:[0,0])
    restored=defaultdict(lambda:[0,0])
    for (f,a,c,role,r,i),(history,v) in observations.items():
        assert len(v)==12 and v[3]==len(history) and v[10]==1
        assert role in ([0] if f==-1 else [1,2,3])
        assert c in CASES and a in ARMS and 0<=i<8
        assert (c=="normal" and r in (0,1)) or (f in HARD and r==0)
        split=("legacy" if f<0 else "dev" if f<4 else "held") if c=="normal" else c
        values=[1,*v[:11],v[9]-v[0],int(v[2]>v[5]),1-v[8]]
        for bucket in (totals[split][role],style[f][role] if c=="normal" else None):
            if bucket is not None:
                t=bucket.setdefault(a,[0]*len(COLS))
                for j,k in enumerate(values):
                    t[j]+=k
        if a=="CAL":
            alternative=observations[(f,"EXACT",c,role,r,i)]
            pair[split][0]+=1
            pair[split][1]+=int((history,v)==alternative)
        if c=="restored":
            restored[a][0]+=1
            restored[a][1]+=int((history,v)==observations[(f,a,"normal",role,r,i)])
    for split,roles in totals.items():
        for allarms in roles.values():
            assert all(v[0]=={"dev":64,"held":128,"legacy":16}.get(split,32)
                       for v in allarms.values())
    return {"schema":COLS, "total_trials":len(observations), "font_digests":boards,
            "predictions":individual,"classification":classifications,
            "tasks":totals,"normal_by_style":style,"calibration":cal,
            "cal_exact_pairs_n_same":pair, "undo_pairs_n_same":restored,
            "trace_sha256":hashlib.sha256(raw.encode()).hexdigest()}


def main():
    lock=(HERE/"FROZEN.json").read_bytes()
    assert hashes()==json.loads(lock)
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        root=Path(tmp)
        build(root)
        raw=subprocess.check_output(JAVA+["-cp",str(root),"lab.hepta.eye.FontTrial"],
                                    text=True,cwd=root)
    assert hashes()==json.loads(lock)
    report=summarize(raw)
    report["lock_sha256"]=hashlib.sha256(lock).hexdigest()
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
