"""Verify the published terminal Agentd tree and its full pass-set union."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

from admission_run_check import check,execution,read,test_set


def verify(report,commit,logs,cli):
    repo=Path(__file__).resolve().parents[2]
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=repo)
    def result(*args):
        return git(*args).decode().strip()
    check(re.fullmatch(r"[a-f0-9]{40}",commit))
    check(result("rev-parse",commit+"^:codex-rs")==report["before"]==read("signed_run.json")["candidate"])
    check(result("rev-parse",commit+":codex-rs")==report["candidate"]==report["style"]["origin"])
    changed=result("diff","--name-only",commit+"^",commit,"--","codex-rs").splitlines()
    check(changed==report["diff"]==sorted(report["changes"]) and len(changed)==7)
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
    execution(report,"terminal22",logs,cli)
    old={"canonFullB":"committed_run.json","ready19Full":"readiness.json",
         "join19Full":"admission_run.json","bridge20Full":"bridge_run.json",
         "signed21Full":"signed_run.json"}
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
    extra=set(map(tuple,report["beyond_union"]))
    check(report["from_union"]==report["removed"]==[])
    check(report["junit"]["cases"]==report["union"]+len(extra))
    expected_tests={"published_terminal_value_survives_restart",
                    "published_terminal_missing_label_survives_restart",
                    "signed_objective_client_timeout_preserves_publication_and_refuses_late_work",
                    "signed_objective_equal_timeouts_preserve_publication_and_refuse_late_work"}
    check(len(extra)==4 and {t[1].split("::")[-1] for t in extra}==expected_tests)
    previous=read("signed_run.json")
    expected=set(map(tuple,previous["added"]))
    check(report["union"]==previous["junit"]["cases"])
    focus={v for v in extra if "published_terminal_" in v[1]}|set(map(tuple,previous["beyond_union"]))
    check(len(focus)==6)
    for k,n in zip("BDEFGH",[6,4,5,5,5,6],strict=True):
        check(report["logs"]["terminal22Focus"+k]["count"]==n)
    timeout="signed_objective_provider_timeout_retains_publication_without_admitting_late_work"
    check(report["logs"]["terminal22FocusI"]["count"]==9)
    check(report["before_timing_tests"]=="be17cf440c907b8e53e0d5003460c4132ecf1af2")
    if logs:
        check(set(test_set((logs/"terminal22FocusH.txt").read_bytes()))==focus)
        last=set(test_set((logs/"terminal22FocusI.txt").read_bytes()))
        check(focus|extra<=last and len(last-(focus|extra))==1)
        check(next(iter(last-(focus|extra)))[1].endswith(timeout))
    for tag in ("terminal22First","terminal22Second"):
        info=report["negative"][tag]
        check(len(info["failed"])==1 and info["failed"][0].endswith(timeout))
        check(len(info["missing_from_final"])==3 and not info["missing_from_first"])
        check({t[1].split("::")[-1] for t in info["missing_from_final"]}==
              {timeout}|{n for n in expected_tests if n.startswith("signed_objective")})
        check(report["logs"][tag]["count"]==463)
        if logs:
            raw=(logs/(tag+".xml")).read_bytes()
            check(len(raw)==info["bytes"] and sha256(raw).hexdigest()==info["sha256"])
            cases=list(ElementTree.fromstring(raw).iter("testcase"))
            check(len(cases)==464 and [c.attrib["name"] for c in cases if c.find("failure") is not None]==info["failed"])
            log=(logs/(tag+".txt")).read_bytes()
            check(b"agentd protocol error: agentd control read timed out" in log)
            check(set(test_set(log))|set(map(tuple,info["missing_from_final"]))==
                  set(test_set((logs/"terminal22Full.txt").read_bytes())))
    check(report["union"]==report["earlier"]["canonFullB"]["count"]+len(expected))
    check(expected.isdisjoint(extra))
    check(sorted(expected|extra)==list(map(tuple,report["added"])))
    if logs:
        now=set(test_set((logs/"terminal22Full.txt").read_bytes()))
        check(len(union)==report["union"] and union<=now and now-union==extra)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    opt=p.parse_args()
    receipt=read("terminal_run.json")
    verify(receipt,opt.commit,opt.logs,opt.cli)
    print("verified",receipt["candidate"],receipt["junit"]["cases"])
