"""Recreate the independent joint candidate using a private Git index."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

LAB=Path(__file__).resolve().parent


def check(test):
    if not test:
        raise ValueError("admission candidate evidence mismatch")


def read(name):
    return json.loads((LAB/name).read_bytes())


def index_check(report):
    cfg=read("admission_inputs.json")
    wanted=read("admission_result.json")
    repo=LAB.parents[1]
    with TemporaryDirectory() as temp:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(temp)/"index"))
        def git(*argv,data=None):
            return subprocess.check_output(["git",*argv],input=data,cwd=repo,env=env)
        def text(*argv):
            return git(*argv).decode().strip()
        def tree():
            return text("rev-parse",text("write-tree")+":codex-rs")
        def reviewed(name):
            prefix="research/cell_system_review_20261227/validation/"
            raw=git("show",cfg["review"]+":"+prefix+cfg["lookup"][name])
            check(sha256(raw).hexdigest()==cfg["pins"][name])
            return raw
        generated=subprocess.check_output(
            ["node","admission_replay.mjs","--after-v4"],cwd=LAB,env=env)
        check(sha256(generated).hexdigest()==wanted["basePatch"])
        git("read-tree","--prefix=codex-rs/",cfg["base"]+":codex-rs")
        check(tree()==report["stages"]["start"])
        for name in ("pre","v4","v5","base"):
            patch=generated if name=="base" else reviewed(name)
            git("apply","--cached","--check","-",data=patch)
            git("apply","--cached","-",data=patch)
            check(tree()==report["stages"][name])
        check(tree()==report["candidate"])
        paths=text("diff","--cached","--name-only",cfg["base"],"--","codex-rs").splitlines()
        check(len(paths)==32 and sorted(paths)==sorted(wanted["joint"]))
        for name,value in wanted["joint"].items():
            check(sha256(git("show",":"+name)).hexdigest()==value)
        entries=git("ls-files","--stage","-z","--","codex-rs").split(b"\0")[:-1]
        check(report["paths"]==len(entries))
        check(report["blobs"]==len({item.split(b" ")[1] for item in entries}))


def test_set(raw):
    return sorted(tuple(line.split()[-2:]) for line in raw.decode(errors="replace").splitlines()
                  if re.match(r"^ *PASS ",line))


def execution(report,tag,logs=None,cli=None):
    full=report["logs"][tag+"Full"]
    check(report["junit"]["cases"]==full["count"]>0)
    check(report["junit"]["failures"]==report["junit"]["errors"]==0)
    if cli:
        check(sha256(cli.read_bytes()).hexdigest()==report["cli"])
    if logs:
        for name,record in report["logs"].items():
            raw=(logs/(name+".txt")).read_bytes()
            check(sha256(raw).hexdigest()==record["sha256"] and len(raw)==record["bytes"])
            text=raw.decode(errors="replace")
            rows=test_set(raw)
            packed=json.dumps(rows,ensure_ascii=True,separators=(",",":")).encode()
            check(sha256(packed).hexdigest()==record["test_sha256"])
            check(len(set(rows))==len(rows)==record["count"])
            check(text.count("warning:")==record["warning_lines"])
            check([l.strip() for l in text.splitlines() if re.match(r"^ *Summary \[",l)]==record["summary"])
        file=logs/tag/"codex-rs/target/nextest/local/junit.xml"
        raw=file.read_bytes()
        check(len(raw)==report["junit"]["bytes"] and sha256(raw).hexdigest()==report["junit"]["sha256"])
        xml=ElementTree.fromstring(raw)
        check(len(list(xml.iter("testcase")))==full["count"])
        check(not list(xml.iter("error")) and not list(xml.iter("failure")))
        previous=set(test_set((logs/"canonFullB.txt").read_bytes()))
        now=set(test_set((logs/(tag+"Full.txt")).read_bytes()))
        check(len(previous)==432)
        if tag=="join19":
            check(len(previous-now)==report["not_covered_from_research"])
            check(len(previous&now)==report["shared_with_research"])
            check(sorted(now-previous)==[tuple(k) for k in report["new_relative_to_research"]])
        else:
            check(sorted(now-previous)==[tuple(k) for k in report["added"]])
            check(sorted(previous-now)==[tuple(k) for k in report["removed"]])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--logs",type=Path)
    p.add_argument("--cli",type=Path)
    args=p.parse_args()
    report=read("admission_run.json")
    index_check(report)
    execution(report,"join19",args.logs,args.cli)
    print("verified",report["candidate"],report["junit"]["cases"])
