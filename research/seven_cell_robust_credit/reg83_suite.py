"""Match saved logs and JUnit with offline libtest discovery. Does not execute test cases."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from xml.etree import ElementTree as ET
from blank_run_review import one,entry,sid
from lineage_source import check,wire

ROOT=Path(__file__).resolve().parent


def read(file):
    return json.loads((ROOT/file).read_bytes())


def names(path,flags):
    result=subprocess.run([path,"--list","--format","terse",*flags],capture_output=True,check=True,timeout=30)
    content=result.stdout.decode().splitlines()
    check(all(s.endswith(": test") for s in content))
    values=[s[:-6] for s in content]
    check(len(values)==len(set(values)))
    return set(values)


def review(folder,target):
    parallel,first=one(folder/"blank41Full.txt",folder/"blank41SerialBBefore.xml")
    serial,second=one(folder/"blank41SerialB.txt",folder/"blank41SerialBAfter.xml")
    record=read("blank_full_run.json")
    check(wire(first)==wire(record["parallel"]) and wire(second)==wire(record["serial"]))
    signed=read("reg72_build.json")["signedcheck"]
    cli=target/"codex"
    log=folder/"relay72Full.txt"
    xml=folder/"relay72Full.xml"
    cases=list(ET.fromstring(xml.read_bytes()).iter("testcase"))
    tested={(e.get("classname"),e.get("name")) for e in cases}
    check(all(e.find("error") is None and e.find("failure") is None and e.find("skipped") is None for e in cases))
    check(len(tested)==len(cases)==476 and set(parallel)==set(serial)<tested)
    raw=log.read_text()
    pattern=r"^ *PASS +\[ *[0-9.]+s\] +\( *([0-9]+)/476\) +(\S+) +(\S+) *$"
    rows=re.findall(pattern,raw,re.M)
    check(len(rows)==476 and {int(i) for i,_,_ in rows}==set(range(1,477)))
    check({(label,name) for _,label,name in rows}==tested)
    summaries=[r.strip() for r in raw.splitlines() if r.strip().startswith("Summary [")]
    check(len(summaries)==1 and "476 tests run: 476 passed, 13 skipped" in summaries[0])
    binaries={}
    skip=[]
    for label in sorted({t[0] for t in tested}):
        if label=="codex-hepta-agentd":
            path=target/"deps"/signed["name"]
            check(entry(path)["sha256"]==signed["sha"])
        else:
            stem=label.split("::")[-1].replace("-","_")
            check(re.fullmatch("[a-z_0-9]+",stem))
            paths=list((target/"deps").glob(stem+"-????????????????"))
            check(len(paths)==1)
            path=paths[0]
        everything=names(path,[])
        ignored=names(path,["--ignored"])
        executed={nm for owner,nm in tested if owner==label}
        check(everything==ignored|executed and ignored.isdisjoint(executed))
        skip.extend((label,r) for r in sorted(ignored))
        binaries[label]=[path.name,len(executed),len(ignored),sid(executed)]
    check(len(skip)==13 and len(binaries)==25)
    return dict(cli=entry(cli),build=entry(folder/"relay72Cli.txt"),tests=entry(log),junit=entry(xml),
                warnings=raw.count("warning:"),summary=summaries[0],cases=sid(tested),
                extra=sorted(tested-set(serial)),ignored=skip,discovery=binaries,
                previous_failures=len({k for k in parallel if "FAIL" in (parallel[k],serial[k])}))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review(Path(sys.argv[1]),Path(sys.argv[2]))))
