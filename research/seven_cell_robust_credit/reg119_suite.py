"""Reconcile fresh Linux logs with the published case fingerprint, then require exactly two extra tests and no new skips."""
from pathlib import Path
import re,sys
from xml.etree import ElementTree as ET
from reg83_suite import read,names
from blank_run_review import entry,sid
from lineage_source import check,wire


def cases(xml):
    items=list(ET.fromstring(xml.read_bytes()).iter("testcase"))
    tested={(e.get("classname"),e.get("name")) for e in items}
    check(len(tested)==len(items))
    check(all(e.find("error") is None and e.find("failure") is None and e.find("skipped") is None
              for e in items))
    return tested


def verify(root,target):
    past=read("reg83_suite.json")
    log=root/"pocket119Full.txt"
    xml=root/"pocket119Full.xml"
    tested=cases(xml)
    [added]=[x for x in tested if x[1].endswith("::fresh_owners_check_the_same_external_frontier_independently")]
    [lifetime]=[x for x in tested if x[1].endswith("::published_provider_keeps_its_workspace_until_the_last_handle_drops")]
    check(lifetime[0]=="codex-hepta-agentd")
    before=tested-{added,lifetime}
    check(sid(tested-{lifetime})==read("reg107_suite.json")["cases"])
    check(sid(before)==past["cases"] and len(before)==476)
    check(added[0]=="codex-hepta-agentd")
    check(added[1].endswith("::fresh_owners_check_the_same_external_frontier_independently"))
    text=log.read_text()
    rows=re.findall(r"^ *PASS +\[ *[0-9.]+s\] +\( *([0-9]+)/478\) +(\S+) +(\S+) *$",text,re.M)
    check(len(rows)==478 and {int(k) for k,label,name in rows}==set(range(1,479)))
    check({(label,name) for k,label,name in rows}==tested)
    [line]=[s.strip() for s in text.splitlines() if s.strip().startswith("Summary [")]
    check(re.search(r"478 tests run: 478 passed(?: \([1-9][0-9]* slow\))?, 13 skipped$",line))
    inventory={}
    skip=[]
    for label in sorted({k for k,_ in tested}):
        stem=label.split("::")[-1].replace("-","_")
        check(re.fullmatch("[a-z_0-9]+",stem))
        choices=list((target/"deps").glob(stem+"-????????????????"))
        check(len(choices)>0)
        good=[]
        for path in choices:
            check(re.fullmatch(stem+"-[a-f0-9]{16}",path.name))
            service=target/"codex-hepta-agentd"
            if service.is_file() and (path.samefile(service) or entry(path)==entry(service)):
                continue
            total=names(path,[])
            executed={v for k,v in tested if k==label}
            if not executed<=total:
                continue
            ignored=names(path,["--ignored"])
            if ignored|executed==total and ignored.isdisjoint(executed):
                good.append((path,ignored))
        [(path,ignored)]=good
        inventory[label]=[path.name,len(executed),len(ignored),sid(executed)]
        skip.extend([label,x] for x in sorted(ignored))
        if label==added[0]:
            binary=entry(path)
    check(skip==past["ignored"] and len(inventory)==25)
    check(binary["sha256"]!=read("reg72_build.json")["signedcheck"]["sha"])
    return dict(build=entry(root.parent/"pocket117Evidence/pocket117Cli.txt"),tests=entry(log),junit=entry(xml),cli=entry(target/"codex"),
                unit=binary,discovery=inventory,cases=sid(tested),added=[added,lifetime],ignored=skip,
                summary=line,warnings=text.count("warning:"))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify(Path(sys.argv[1]),Path(sys.argv[2]))))
