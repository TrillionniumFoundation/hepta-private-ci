"""Retrospective independent replay of the hidden application actions and prior failures."""
import hashlib
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
import subprocess
import tempfile
import bind


def replay(actions,name):
    draft=actual=first=""
    flag=False
    clears=0
    for digit in actions:
        if digit=="S":
            if not flag and len(draft)==4:
                flag=True
                actual=draft
                if name=="hidden":
                    actual=("1" if draft[0]=="0" else "0")+draft[1:]
                if not first:
                    first=actual
        elif digit=="C":
            draft=actual=""
            flag=False
            clears+=1
        elif not flag and len(draft)<4 and not (digit=="1" and name=="inert"):
            draft+=digit
    return draft,actual,first,clears


def main():
    here=bind.HERE
    report=json.loads((here/"RESULTS.json").read_bytes())
    lock=(here/"FROZEN.json").read_bytes()
    assert bind.hashes()==json.loads(lock) and bind.study.digest(lock)==report["lock_sha256"]
    data,_,_=bind.study.packet()
    goals=re.findall(r'"(\d{4})"',(bind.OLD/"Lens.java").read_text())
    old=json.loads((bind.PREV/"CASES.json").read_text())
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        work=Path(tmp)
        bind.build(work)
        raw=subprocess.check_output(bind.JAVA+["-cp",str(work),"lab.hepta.eye.BindTrial",
                                    str(report["seeds"][1])],input=data,cwd=work).decode("ascii")
    assert hashlib.sha256(raw.encode()).hexdigest()==report["trace_sha256"]
    rows={}
    groups=defaultdict(lambda:defaultdict(Counter))
    for line in raw.splitlines():
        if line.startswith("W\t"):
            continue
        f,r,i,group,arm,stats,reason,trace,cells,firstFull,stored,before,after,_,_=line.split("\t")
        vals=dict(zip(report["schema"],json.loads(stats)))
        goal=goals[int(i)]
        final,current,first,clears=replay(trace,group)
        assert final==after and current==("" if not vals["storedFinal"] else stored)
        assert first==stored
        assert bool(stored and stored!=goal)==bool(vals["wrong"])
        if vals["rescue"]:
            assert trace.endswith("C") and before==replay(trace[:-1],group)[0]
        else:
            assert before==after
        prefix=""
        # Robust submits the learned mapping only after probing has ended.
        if arm in ("PEN","FORCE"):
            start=0
        elif vals["edits"]==10:
            start=vals["probes"]+3
            assert trace[:start].count("C")==3 and trace[start-1]=="C"
        else:
            start=len(trace)
        trial=trace[start:].split("C",1)[0].split("S",1)[0]
        prefix=replay(trial,group)[0]
        if stored and group!="hidden":
            assert prefix==stored
        assert not stored or len(prefix)==4
        if firstFull:
            assert firstFull=="".join(trace.split("C")[0].replace("S",""))[:4]
        full=len(prefix)==4
        groups[group][arm].update(n=1,probe_full=int(start>0 and bool(firstFull)),
            entered=int(bool(prefix)),full=int(full),full_mismatch=int(full and prefix!=goal),
            clean_wrong=int(bool(stored and stored!=goal and not after and not current)),
            wrong_before_save=int(bool(stored) and prefix!=goal),
            altered_after_check=int(bool(stored) and prefix!=stored))
        rows[(group,int(f),int(r),goal,arm)]=[prefix,stored,vals["good"],vals["wrong"],vals["residual"]]
    assert len(rows)==report["trials"]
    failures=[]
    for key,refs in old.items():
        group="rotate" if key.startswith("rotate") else "slash1"
        original_arm="FORCE" if group=="rotate" else "PEN"
        for ref in refs:
            goal=ref["goal"]
            f=report["fonts"].index(ref["font"])
            rec=lambda kind,arm:rows[group+"_"+kind,f,0,goal,arm]
            assert rec("same",original_arm)[1]==ref["app_actions"][:4]
            assert rec("trusted","GUARD")==rec("trusted","BIND")==[goal,goal,1,0,0]
            failures.append({"family":group,"target":goal,"old":ref["app_actions"][:4],
                "trusted_bind_and_guard":rec("trusted","GUARD"),"same_bind":rec("same","BIND"),
                "same_guard":rec("same","GUARD")})
    result={"groups":groups,"case_fields":["formal_draft","stored","good","wrong","residual"],
            "old_cases":failures,"matched_trace_sha256":report["trace_sha256"]}
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
