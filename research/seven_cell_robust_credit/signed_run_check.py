"""Verify the signed publication Agentd tree and its full pass-set union."""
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
    check(result("rev-parse",commit+"^:codex-rs")==report["before"]==read("bridge_run.json")["candidate"])
    check(result("rev-parse",commit+":codex-rs")==report["candidate"]==report["style"]["origin"])
    changed=result("diff","--name-only",commit+"^",commit,"--","codex-rs").splitlines()
    check(changed==report["diff"]==sorted(report["changes"]) and len(changed)==10)
    check(not set(changed).intersection(report["style"]["unrelated"]))
    path="codex-rs/hepta-agentd/src/intelligence_cell_test_support.rs"
    item=report["style"]["scoped"][path]
    original=git("show",commit+":"+path)
    narrowed=original.replace(b"scorer: impl AgentdCellScoringPortV1 + Send + 'static",
                              b"scorer: impl AgentdCellScoringPortV1 + 'static")
    check(original!=narrowed and sha256(narrowed).hexdigest()==item["suggested"])
    check(item["tested"]==report["changes"][path] and not item["applied_in_this_tree"])
    for name in changed:
        check(sha256(git("show",commit+":"+name)).hexdigest()==report["changes"][name])
    items=git("ls-tree","-r","-z",commit,"--","codex-rs").split(b"\0")[:-1]
    check(len(items)==report["paths"])
    check(len({line.split(b"\t",1)[0].split()[-1] for line in items})==report["blobs"])
    execution(report,"signed21",logs,cli)
    old={"canonFullB":"committed_run.json","ready19Full":"readiness.json",
         "join19Full":"admission_run.json","bridge20Full":"bridge_run.json"}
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
    expected_tests={
        "published_committed_owner_cannot_run_without_material_or_mix_sources",
        "published_cell_enters_signed_control_and_appends_one_decision",
        "published_cell_refuses_substituted_inputs_before_scoring",
        "published_cell_without_authenticated_decision_cannot_admit",
    }
    check(len(extra)==4 and {t[1].split("::")[-1] for t in extra}==expected_tests)
    previous=read("bridge_run.json")
    expected=set(map(tuple,previous["added"]))
    check(report["union"]==previous["junit"]["cases"])
    check(report["logs"]["signed21FocusB"]["count"]==3)
    check(report["logs"]["signed21FocusC"]["count"]==4)
    if logs:
        bad=(logs/"signed21FocusB.txt").read_bytes()
        check(b'left: "canonical_ready"' in bad and b'right: "compiled"' in bad)
        check(set(test_set((logs/"signed21FocusC.txt").read_bytes()))==extra)
    check(report["union"]==report["earlier"]["canonFullB"]["count"]+len(expected))
    check(expected.isdisjoint(extra))
    check(sorted(expected|extra)==list(map(tuple,report["added"])))
    if logs:
        now=set(test_set((logs/"signed21Full.txt").read_bytes()))
        check(len(union)==report["union"] and union<=now and now-union==extra)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("commit")
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    opt=p.parse_args()
    receipt=read("signed_run.json")
    verify(receipt,opt.commit,opt.logs,opt.cli)
    print("verified",receipt["candidate"],receipt["junit"]["cases"])
