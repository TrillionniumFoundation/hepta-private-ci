"""Extract case identities and receipts from unchanged Linux logs. No prompt text is exported."""
from pathlib import Path
from hashlib import sha256
from xml.etree import ElementTree as ET
import json,re,sys
from cache_review import reconstruct
from lineage_source import check,wire

COG="codex-hepta-agentd::cognitive_product_e2e"
LOOP="real_agentd_loopback_provider_read_only_smoke"
CAL="learning_fit::cache::calendar_refresh_with_external_questions"
PARENT="forty_first_service_survives_faults_replacement_retirement_and_real_process_restart"
OP="codex-hepta-agentd::optional_module_restart"
CASES={"cognition":[(COG,"real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends"),
                    (COG,"two_real_agentd_app_servers_never_cross_recall")],
       "calendar118":[("codex-hepta-agentd::learning_runtime",CAL)],
       "loopbackA":[(COG,LOOP)],"loopbackB":[(COG,LOOP)]}


def pin(p):
    return dict(bytes=p.stat().st_size,sha256=sha256(p.read_bytes()).hexdigest())


def read(p):
    return json.loads(p.read_bytes())


def passed(p):
    trials=ET.parse(p).findall(".//testcase")
    for t in trials:
        check(not any(sub.tag in {"failure","error","skipped"} for sub in t))
    return {(e.get("classname"),e.get("name")):e.get("time") for e in trials}


def extract(cli,evidence,full,archive,src):
    suite=read(Path("reg107_suite.json"))
    check(pin(cli)==suite["cli"] and pin(full)==suite["junit"])
    before=passed(full)
    check(len(before)==477 and (OP,PARENT) in before)
    required={tuple(v) for v in suite["ignored"]}
    files={f:pin(src/f) for f in ["optional_module_restart.rs","support/learning_cache.rs","cognitive_product_e2e.rs"]}
    entry=(src/"optional_module_restart.rs").read_text()
    check('"optional_module_process_entrypoint"' in entry and '"--ignored"' in entry and '"--exact"' in entry)
    observed={}
    names=set()
    for tag,rows in CASES.items():
        log=evidence/(tag+".txt")
        xml=evidence/(tag+".xml")
        ids=passed(xml)
        check(len(ET.parse(xml).findall(".//testcase"))==len(rows))
        check(set(ids)==set(rows) and set(ids)<=required)
        names.update(ids)
        body=log.read_text()
        [line]=[s.strip() for s in body.splitlines() if s.strip().startswith("Summary [")]
        check(re.search(r"(?<!\d)"+str(len(ids))+r" passed(?: \(1 slow\))?, "+("11" if tag=="cognition" else "489")+" skipped$",line))
        done=re.findall(r"^ *PASS +\[ *[0-9.]+s\] +\( *\d+/\d+\) +(\S+) +(\S+) *$",body,re.M)
        check(sorted(done)==sorted(rows))
        observed[tag]=dict(log=pin(log),junit=pin(xml),summary=line,cases=[[a,b,ids[a,b]] for a,b in rows])
        if tag=="calendar118":
            check(body.count(CAL+" ... ok")==body.count("test result: ok")==25)
    check(len(names)==4)
    frozen=Path("cache_owner.json")
    check((evidence/"questions.json").read_bytes()==frozen.read_bytes())
    check(read(frozen)==reconstruct(archive))
    return dict(cases=observed,parent=[OP,PARENT,before[(OP,PARENT)]],source=files,
                cli=pin(cli),owner=pin(frozen),archive=pin(archive),calendar_process_pass_lines=25,
                extra_distinct=len(names),model=read(evidence/"observedB.json"))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(extract(*map(Path,sys.argv[1:]))))
