"""Verify the selected forecast Agentd tree and its full pass-set union."""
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
    check(result("rev-parse",commit+"^:codex-rs")==report["before"]==read("support_run.json")["candidate"])
    check(result("rev-parse",commit+":codex-rs")==report["candidate"]==report["style"]["origin"])
    changed=result("diff","--name-only",commit+"^",commit,"--","codex-rs").splitlines()
    check(changed==report["diff"]==sorted(report["changes"]) and len(changed)==11)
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
    execution(report,"forecast24",logs,cli)
    old={"canonFullB":"committed_run.json","ready19Full":"readiness.json",
         "join19Full":"admission_run.json","bridge20Full":"bridge_run.json",
         "signed21Full":"signed_run.json","terminal22Full":"terminal_run.json","support23Full":"support_run.json"}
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
    expected_tests={"published_terminal_selected_forecast_survives_restart"}
    check(len(extra)==1 and {t[1].split("::")[-1] for t in extra}==expected_tests)
    previous=read("support_run.json")
    expected=set(map(tuple,previous["added"]))
    check(report["union"]==previous["junit"]["cases"])
    check(report["union"]==469)
    check(report["before_recovery_check"]=="0a481cccaf8517b23dc63c5198e8d5986f5d76c0")
    check(report["after_recovery_check"]=="05aecff08a8497044fed3fb44321ff6e94bd194e")
    check(report["logs"]["forecast24FocusB"]["count"]==20)
    check(report["logs"]["forecast24FocusC"]["count"]==21)
    check(report["logs"]["forecast24Bellman"]["count"]==67)
    if logs:
        first=set(test_set((logs/"forecast24FocusB.txt").read_bytes()))
        second=set(test_set((logs/"forecast24FocusC.txt").read_bytes()))
        check(first|extra==second and second<=set(test_set((logs/"forecast24Full.txt").read_bytes())))
        check(b'argument #7 of type `TerminalFitTarget` is missing' in (logs/"forecast24A.txt").read_bytes())
        check(b'assertion failed: !dir.join("candidate").try_exists().unwrap()'
              in (logs/"forecast24FocusB.txt").read_bytes())
        check("67 tests run: 67 passed, 0 skipped" in (logs/"forecast24Bellman.txt").read_text())
    check(report["union"]==report["earlier"]["canonFullB"]["count"]+len(expected))
    check(expected.isdisjoint(extra))
    check(sorted(expected|extra)==list(map(tuple,report["added"])))
    if logs:
        now=set(test_set((logs/"forecast24Full.txt").read_bytes()))
        check(len(union)==report["union"] and union<=now and now-union==extra)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    opt=p.parse_args()
    receipt=read("forecast_run.json")
    verify(receipt,opt.commit,opt.logs,opt.cli)
    print("verified",receipt["candidate"],receipt["junit"]["cases"])
