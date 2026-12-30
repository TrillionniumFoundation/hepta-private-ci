"""Check pinned sources and measure real Swing clicks in a temporary JVM."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PREV=ROOT/"pixel_reject"
sys.path.insert(0,str(PREV))
import study

ARMS="PEN FORCE BIND DICT NO_EDIT GUARD GUARD_DICT".split()
FIELDS=("n good done falseDone stores undo wrong validWrong residual draftBeforeCleanup draftFinal "
        "storedFinal wrongFullDraft nonemptyViews taps probes edits readbacks corrections refreshes "
        "learnedActions inferredEchoes verifiedPairs foreignTrials foreignPresses inertPresses "
        "noAppend rescue observations scrubbed").split()
FILES=[PREV/f for f in ("study.py","FROZEN.json","RESULTS.json","Reject.java")]
FILES+=[ROOT/"pixel_robust"/"Robust.java"]
FILES+=[HERE/f for f in ("PROTOCOL_ZH.md","Binder.java","BindTrial.java","bind.py")]
OLD=ROOT/"pixel_cell"
JAVA=study.old.JAVA
PAIRS=(("BIND","DICT"),("GUARD","GUARD_DICT"))


def hashes():
    assert study.hashes()==json.loads((PREV/"FROZEN.json").read_bytes())
    return {p.relative_to(ROOT).as_posix():study.digest(p.read_bytes()) for p in FILES}


def build(work):
    desktop=(OLD/"Desktop.java").read_text()
    for old,new in [
        ("    private Desktop() {","    static Desktop fontCanvas() {return new Desktop();}\n"
                                   "    private Desktop() {"),
        ("display(g,lab.glyph(cell+5),0,0)","BindTrial.display(g,lab.glyph(cell+5),0,0,true)"),
        ("display(g,lab.glyph(1+k),40*k,40)","BindTrial.display(g,lab.glyph(1+k),40*k,40,false)")
    ]:
        assert desktop.count(old)==1
        desktop=desktop.replace(old,new)
    (work/"Desktop.java").write_text(desktop)
    lab=(OLD/"Lab.java").read_text()
    before="} else if (saved==null && shown.length()<4) shown+="
    assert lab.count(before)==1
    lab=lab.replace(before,"} else if (!(inertOne && c==1) && saved==null && shown.length()<4) shown+=")
    hooks="""    boolean inertOne;
    String draft() {return shown;}
    String first() {return firstSaved==null?"":firstSaved;}
    boolean saved() {return saved!=null;}
    void auditHit(Surface surface,int cell) {
        need(cell>=0 && cell<12);
        outstanding=cell;
        int before=taps;
        surface.press(40*(cell%4)+20,40*(cell/4)+100);
        need(outstanding==-1 && taps==before+1);
    }
    int[] auditTruth(String goal) {
        boolean wrong=stores>0 && (!goal.equals(firstSaved) || stores>1);
        return new int[]{stores,undo,wrong?1:0,(shown.isEmpty() && saved==null)?0:1};
    }
"""
    anchor="    static int[] trial("
    assert lab.count(anchor)==1
    (work/"Lab.java").write_text(lab.replace(anchor,hooks+anchor))
    files=[OLD/"Eye.java",OLD/"Lens.java",work/"Desktop.java",work/"Lab.java",
           ROOT/"pixel_font"/"Glyphs.java",ROOT/"pixel_transfer"/"Transfer.java",
           ROOT/"pixel_sparse"/"Sparse.java",PREV/"Reject.java",ROOT/"pixel_robust"/"Robust.java",
           HERE/"Binder.java", HERE/"BindTrial.java"]
    subprocess.run(JAVA+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none","-source","8",
                         "-target","8","-Xlint:all,-options,-serial","-d",str(work),
                         "-classpath",str(work),*map(str,files)],cwd=work,check=True)


def parse(output):
    totals=defaultdict(dict)
    layout=defaultdict(dict)
    reasons=defaultdict(lambda:defaultdict(Counter))
    matching=defaultdict(lambda:[0,0,0])
    fired=defaultdict(lambda:[0,0])
    raw={}
    cases={}
    for line in output.splitlines():
        fields=line.split("\t")
        if fields[0]=="W":
            words=json.loads(fields[2])
            separation=int(fields[1])
            continue
        f,r,i,group,arm,row,reason,trace,cells,full,first,before,after,w,t=fields
        stats=json.loads(row)
        assert len(stats)==len(FIELDS)
        assert arm in ARMS
        d=dict(zip(FIELDS,stats))
        assert d["taps"]==len(trace)==len(cells) and d["scrubbed"]==1
        assert d["learnedActions"]==int(w)+int(t)
        assert d["draftBeforeCleanup"]==int(bool(before)) and d["draftFinal"]==int(bool(after))
        assert d["stores"]==int(bool(first))
        fired[arm][0]+=int(w)
        fired[arm][1]+=int(t)
        key=(group,f,r,i)
        assert arm not in raw.setdefault(key,{})
        raw[key][arm]=fields[5:13]
        study.old.bump(totals[group],arm,stats)
        study.old.bump(layout[group],r+"_"+arm,
                       [d["good"],d["wrong"],d["residual"],d["taps"]])
        reasons[group][arm][reason]+=1
        if r=="0" and arm in ("BIND","GUARD","FORCE") and (
                (group in ("slash1_trusted","slash1_same","rotate_trusted","rotate_same",
                           "hybrid_same","hybrid_trusted") and f in ("9","10") and i=="1") or
                (group in ("inert","swapCanonical","wrongCanonical","oneError",
                           "hidden","near","drift","duplicate") and f=="7" and i=="0")):
            cases["/".join([group,arm,f,i])]=[reason,trace,cells,full,first,before,after]
    assert len(raw)==1632 and len(totals)==27
    for key,by_arm in raw.items():
        assert set(by_arm)==set(ARMS)
        m=matching[key[0]]
        m[0]+=1
        for k,(a,b) in enumerate(PAIRS,1):
            m[k]+=int(by_arm[a]==by_arm[b])
    return {"schema":FIELDS,"cases_schema":"reason actualActions buttonPositions firstFull firstStored draftBeforeCleanup draftAfter",
            "cases":cases,"groups":totals,"layout":layout,"layout_schema":"good wrong residual taps",
            "terminations":reasons,"learned_actions_weights_dict":fired,
            "matching_schema":"pairs BIND=DICT GUARD=GUARD_DICT","matching":matching,
            "identity_words":words,"min_word_separation":separation,
            "trials":len(raw)*len(ARMS),"trace_sha256":study.digest(output.encode())}


def main():
    lock=(HERE/"FROZEN.json").read_bytes()
    assert json.loads(lock)==hashes()
    digest=study.digest(lock)
    seed=int(digest[:8],16)&0x7fffffff
    assert all(abs(seed-358107763)>31*idx for idx in range(8))
    data,fonts,_=study.packet()
    assert study.digest(data)==json.loads((PREV/"RESULTS.json").read_bytes())["packet_sha256"]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work=Path(tmp)
        build(work)
        result=subprocess.check_output(JAVA+["-cp",str(work),"lab.hepta.eye.BindTrial",str(seed)],
                                       cwd=work,input=data).decode("ascii")
    report=parse(result)
    report.update(fonts=fonts,lock_sha256=digest,seeds=[358107763,seed])
    assert json.loads(lock)==hashes()
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
