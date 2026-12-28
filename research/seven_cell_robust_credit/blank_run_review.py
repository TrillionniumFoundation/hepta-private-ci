"""Reconcile first-attempt parallel and serial Agentd results, preserving both failures."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

from lineage_source import check,wire


def sid(rows):
    return sha256(json.dumps(sorted(rows),separators=(",",":")).encode()).hexdigest()


def entry(path):
    return dict(bytes=path.stat().st_size,sha256=sha256(path.read_bytes()).hexdigest())


def one(log,xml):
    raw=log.read_bytes()
    lines=raw.decode(errors="replace").splitlines()
    summary=[x.strip() for x in lines if re.match(r"^ *Summary \[",x)]
    check(len(summary)==1)
    trial={}
    ranks=set()
    for line in lines:
        if line.strip()==summary[0]:
            break
        m=re.fullmatch(r" *(PASS|FAIL) +\[ *[0-9.]+s\] +\( *([0-9]+)/475\) +(\S+) +(\S+) *",line)
        if m:
            label,rank,package,name=m.groups()
            ranks.add(int(rank))
            check((package,name) not in trial)
            trial[package,name]=label
    check(len(trial)==475 and ranks==set(range(1,476)))
    data=ET.fromstring(xml.read_bytes())
    cases=list(data.iter("testcase"))
    check(len(cases)==len(trial))
    failed=sorted(k for k in trial if trial[k]=="FAIL")
    passed=sorted(k for k in trial if trial[k]=="PASS")
    findings=sorted(e.attrib["name"] for e in cases if e.find("failure") is not None or e.find("error") is not None)
    check(findings==sorted(x[1] for x in failed))
    check(sorted((e.attrib["classname"],e.attrib["name"]) for e in cases)==sorted(trial))
    check(f"{len(passed)} passed" in summary[0] and f"{len(failed)} failed" in summary[0])
    rep=dict(log=entry(log),junit=entry(xml),summary=summary[0],passed=len(passed),
             pass_set=sid(passed),failures=failed,all_tests=sid(trial),warnings=raw.count(b"warning:"))
    return trial,rep


def main(folder):
    a,first=one(folder/"blank41Full.txt",folder/"blank41SerialBBefore.xml")
    b,second=one(folder/"blank41SerialB.txt",folder/"blank41SerialBAfter.xml")
    check(entry(folder/"blank41SerialABefore.xml")==entry(folder/"blank41SerialAAfter.xml")==first["junit"])
    aborted=folder/"blank41SerialA.txt"
    check(b"cannot be used multiple times" in aborted.read_bytes() and b" PASS " not in aborted.read_bytes())
    check(a.keys()==b.keys() and first["passed"]==468 and second["passed"]==470)
    baseline="c342a6aba6904c80c5eb4f4fc0e3af62ba2d8e79f8f0268dadfe44c87f062d91"
    check(sid(a)==sid(b)==baseline)
    return dict(parallel=first,serial=second,argument_error=entry(aborted),clean_run=False,
                joint={left+"_"+right:sum(a[k]==left and b[k]==right for k in a)
                       for left in ("PASS","FAIL") for right in ("PASS","FAIL")})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(Path(sys.argv[1]))))
