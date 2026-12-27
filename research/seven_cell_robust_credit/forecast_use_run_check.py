"""Verify the selected forecast consumption Agentd tree and its full pass-set union."""
import argparse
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
    check(result("rev-parse",commit+"^:codex-rs")==report["before"]==read("forecast_trial_run.json")["candidate"])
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
    execution(report,"forecast28",logs,cli)
    old={"canonFullB":"committed_run.json","ready19Full":"readiness.json",
         "join19Full":"admission_run.json","bridge20Full":"bridge_run.json",
         "signed21Full":"signed_run.json","terminal22Full":"terminal_run.json",
         "support23Full":"support_run.json","forecast24Full":"forecast_run.json",
         "forecast25Full":"forecast_trial_run.json"}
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
    expected_tests={"published_terminal_uses_selected_forecast_after_selection",
                    "published_terminal_uses_original_confidence_after_no_update"}
    check(len(extra)==2 and {t[1].split("::")[-1] for t in extra}==expected_tests)
    previous=read("forecast_trial_run.json")
    expected=set(map(tuple,previous["added"]))
    check(report["union"]==previous["junit"]["cases"])
    check(report["union"]==472)
    focus=report["logs"]["forecast28FocusB"]
    check(focus["count"]==25)
    check(any("25 passed" in l for l in focus["summary"]))
    if logs:
        selected=set(test_set((logs/"forecast28FocusB.txt").read_bytes()))
        earlier=set(test_set((logs/"forecast25FocusD.txt").read_bytes()))
        prior=previous["logs"]["forecast25FocusD"]
        check(sha256((logs/"forecast25FocusD.txt").read_bytes()).hexdigest()==prior["sha256"])
        check(selected==earlier|extra and len(earlier)==23)
        check(selected<=set(test_set((logs/"forecast28Full.txt").read_bytes())))
    check(report["union"]==report["earlier"]["canonFullB"]["count"]+len(expected))
    check(expected.isdisjoint(extra))
    check(sorted(expected|extra)==list(map(tuple,report["added"])))
    if logs:
        now=set(test_set((logs/"forecast28Full.txt").read_bytes()))
        check(len(union)==report["union"] and union<=now and now-union==extra)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    opt=p.parse_args()
    receipt=read("forecast_use_run.json")
    verify(receipt,opt.commit,opt.logs,opt.cli)
    print("verified",receipt["candidate"],receipt["junit"]["cases"])
