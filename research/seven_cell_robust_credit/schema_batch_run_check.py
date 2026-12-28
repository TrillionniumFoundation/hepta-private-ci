"""Check the batched schema validation tree, full Agentd pass set and timing regressions."""
import argparse
import json
from xml.etree import ElementTree
from hashlib import sha256
from pathlib import Path
import re
import subprocess

from admission_run_check import check,execution,read,test_set


def verify(report,commit,logs,cli):
    repo=Path(__file__).resolve().parents[2]
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=repo)
    def result(*args):
        return git(*args).decode().strip()
    check(re.fullmatch(r"[a-f0-9]{40}",commit))
    check(result("rev-parse",commit+"^:codex-rs")==report["before"]==read("serial_evidence_run.json")["candidate"])
    check(result("rev-parse",commit+":codex-rs")==report["candidate"]==report["style"]["origin"])
    changed=result("diff","--name-only",commit+"^",commit,"--","codex-rs").splitlines()
    check(changed==report["diff"]==sorted(report["changes"]) and len(changed)==6)
    check(not set(changed).intersection(report["style"]["unrelated"]))
    for f,item in report["style"]["scoped"].items():
        check(sha256(git("show",commit+":"+f)).hexdigest()==item["tested"])
        check(item["suggested"]!=item["tested"] and not item["applied_in_this_tree"])
    path="codex-rs/hepta-agentd/src/intelligence_cell_test_support.rs"
    item=report["style"]["scoped"][path]
    original=git("show",commit+":"+path)
    narrowed=original.replace(b"scorer: impl AgentdCellScoringPortV1 + Send + 'static",
                              b"scorer: impl AgentdCellScoringPortV1 + 'static")
    check(original!=narrowed and sha256(narrowed).hexdigest()==item["suggested"])
    check(item["tested"]==sha256(original).hexdigest() and not item["applied_in_this_tree"])
    for name in changed:
        check(sha256(git("show",commit+":"+name)).hexdigest()==report["changes"][name])
    items=git("ls-tree","-r","-z",commit,"--","codex-rs").split(b"\0")[:-1]
    check(len(items)==report["paths"])
    check(len({line.split(b"\t",1)[0].split()[-1] for line in items})==report["blobs"])
    execution(report,"evidence40",None,cli)
    old={"canonFullB":"committed_run.json","ready19Full":"readiness.json",
         "join19Full":"admission_run.json","bridge20Full":"bridge_run.json",
         "signed21Full":"signed_run.json","terminal22Full":"terminal_run.json",
         "support23Full":"support_run.json","forecast24Full":"forecast_run.json",
         "forecast25Full":"forecast_trial_run.json","forecast28Full":"forecast_use_run.json",
         "forecast30Full":"forecast_sample_run.json","serial33Full":"serial_evidence_run.json"}
    check(set(old)==set(report["earlier"]))
    union=set()
    for tag,name in old.items():
        raw=read(name)["logs"][tag]
        info=report["earlier"][tag]
        check(all(info[k]==raw[k] for k in ("count","sha256","test_sha256")))
        check(info["common"]==info["count"] and info["missing"]==[])
        if logs:
            saved=(logs/(tag+".txt")).read_bytes()
            check(sha256(saved).hexdigest()==info["sha256"])
            union.update(test_set(saved))
    data=report["logs"]
    check(report["removed"]==report["beyond_union"]==report["from_union"]==[])
    check(report["added"]==read("serial_evidence_run.json")["added"])
    check(report["union"]==report["junit"]["cases"]==475)
    full=data["evidence40Full"]
    check(full["test_sha256"]==report["earlier"]["serial33Full"]["test_sha256"])
    check(any("475 passed, 13 skipped" in s for s in full["summary"]))
    for a,b,n in (("account36FocusB","evidence40FocusB",26),
                  ("evidence40SuiteB","evidence40SuiteC",142)):
        check(data[a]["count"]==data[b]["count"]==n)
        check(data[a]["test_sha256"]==data[b]["test_sha256"])
    previous=data["evidence40BaselineA"]
    intermediate=data["evidence40SuiteA"]
    check(previous["count"]==136 and len(previous["failed"])==4)
    check(intermediate["count"]==138 and len(intermediate["failed"])==3)
    check(set(intermediate["failed"])<set(previous["failed"]))
    if not logs:
        return
    for key,item in data.items():
        raw=(logs/(key+".txt")).read_bytes()
        check(len(raw)==item["bytes"] and sha256(raw).hexdigest()==item["sha256"])
        rows=test_set(raw)
        packed=json.dumps(rows,ensure_ascii=True,separators=(",",":")).encode()
        check(len(rows)==len(set(rows))==item["count"])
        check(sha256(packed).hexdigest()==item["test_sha256"])
        lines=raw.decode(errors="replace")
        check(lines.count("warning:")==item["warning_lines"])
        check([l.strip() for l in lines.splitlines() if re.match(r"^ *Summary \[",l)]==item["summary"])
        lost={l.split()[-1] for l in lines.splitlines() if re.match(r"^ *FAIL +\[",l)}
        check(sorted(lost)==item.get("failed",[]))
    suite=set(test_set((logs/"evidence40Full.txt").read_bytes()))
    check(union==suite and len(suite)==475)
    check(set(test_set((logs/"evidence40FocusB.txt").read_bytes()))<=suite)
    fixed=set(test_set((logs/"evidence40SuiteC.txt").read_bytes()))
    for key in ("evidence40BaselineA","evidence40SuiteA"):
        core=set(test_set((logs/(key+".txt")).read_bytes()))
        check(core<=fixed)
        check(set(data[key]["failed"])<={case for _,case in fixed})
    blob=(logs/"account36/codex-rs/target/nextest/local/junit.xml").read_bytes()
    record=report["junit"]
    check(len(blob)==record["bytes"] and sha256(blob).hexdigest()==record["sha256"])
    xml=ElementTree.fromstring(blob)
    check(len(list(xml.iter("testcase")))==475)
    check(not list(xml.iter("error")) and not list(xml.iter("failure")))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    opt=p.parse_args()
    receipt=read("schema_batch_run.json")
    verify(receipt,opt.commit,opt.logs,opt.cli)
    print("verified",receipt["candidate"],receipt["junit"]["cases"])
