"""Bind the one-run owner path to its Git tree and optional execution evidence."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output
from xml.etree import ElementTree

LAB = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("committed run evidence mismatch")


def verify(commit,logs=None,cli=None):
    ref=json.loads((LAB/"committed_run.json").read_bytes())
    def git(*args):
        return check_output(["git",*args],cwd=LAB.parents[1])
    check(re.fullmatch("[0-9a-f]{40}",commit))
    for rev,field in [(commit+"^","before"),(commit,"after")]:
        check(git("rev-parse",rev+":codex-rs").decode().strip()==ref[field])
    paths=git("diff-tree","--no-commit-id","-r","--name-only",commit+"^",commit,
              "--","codex-rs").decode().splitlines()
    check(sorted(paths)==sorted(ref["source"]) and len(paths)==10)
    for p,h in ref["source"].items():
        check(sha256(git("show",commit+":"+p)).hexdigest()==h)
    inventory=git("ls-tree","-r","-z",commit,"--","codex-rs").split(b"\0")[:-1]
    check(len(inventory)==ref["paths"])
    check(len({row.split(b"\t")[0].split()[-1] for row in inventory})==ref["blobs"])
    summary=ref["logs"]
    check(ref["junit"]["cases"]==summary["canonFullB"]["count"]==432)
    check(len(ref["added"])==5)
    for name in ("attribBell","attribFull"):
        check(summary[name+"D"]["test_sha256"]==summary[name+"G"]["test_sha256"])
    check(ref["prior_junit"]["cases"]==summary["attribFullG"]["count"]==427)
    if cli:
        check(sha256(cli.read_bytes()).hexdigest()==ref["cli"])
    if logs:
        tests={}
        for n,v in summary.items():
            raw=(logs/(n+".txt")).read_bytes()
            check(len(raw)==v["bytes"] and sha256(raw).hexdigest()==v["sha256"])
            s=raw.decode(errors="replace")
            rows=sorted(tuple(line.split()[-2:]) for line in s.splitlines()
                        if re.match(r"^ *PASS ",line))
            check(len(rows)==v["count"]==len(set(rows)))
            packed=json.dumps(rows,ensure_ascii=True,separators=(",",":")).encode()
            check(sha256(packed).hexdigest()==v["test_sha256"])
            check([l.strip() for l in s.splitlines() if re.match(r"^ *Summary \[",l)]==v["summary"])
            check(v["warning_lines"]==s.count("warning:"))
            tests[n]=set(rows)
        a,b=tests["attribFullG"],tests["canonFullB"]
        check(a<b and sorted(b-a)==[tuple(x) for x in ref["added"]])
        for folder,field in (("creditRebuild01","prior_junit"),("canonicalFormatB","junit")):
            raw=(logs/folder/"codex-rs/target/nextest/local/junit.xml").read_bytes()
            v=ref[field]
            check(sha256(raw).hexdigest()==v["sha256"] and len(raw)==v["bytes"])
            root=ElementTree.fromstring(raw)
            check(len(list(root.iter("testcase")))==v["cases"])
            for k in ("failure","error"):
                check(len(list(root.iter(k)))==v[k+"s"]==0)
        check(sha256((logs/"credit_cli_verified").read_bytes()).hexdigest()==ref["old_cli"])
    print("verified",ref["after"],len(paths),bool(logs),bool(cli))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("commit")
    parser.add_argument("--logs",type=Path)
    parser.add_argument("--cli",type=Path)
    opts=parser.parse_args()
    verify(opts.commit,opts.logs,opts.cli)
