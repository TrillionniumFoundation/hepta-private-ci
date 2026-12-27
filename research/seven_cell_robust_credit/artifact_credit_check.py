"""Recheck the exact owner-credit source tree and optional original test logs."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output

HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("artifact credit mismatch")


def verify(commit, logs=None, cli=None):
    ref = json.loads((HERE/"artifact_credit_native.json").read_bytes())
    def git(*args):
        return check_output(["git", *args], cwd=HERE.parents[1])
    for rev, field in ((commit+"^","before"), (commit,"after")):
        require(git("rev-parse", rev+":codex-rs").decode().strip() == ref[field])
    seen = git("diff-tree","--no-commit-id","-r","--name-only",commit+"^",commit,
               "--","codex-rs").decode().splitlines()
    require(sorted(seen)==sorted(ref["source"]))
    for name, digest in ref["source"].items():
        require(sha256(git("show",commit+":"+name)).hexdigest()==digest)
    entries = ref["logs"]
    require(len(entries["attribBellD"]["tests"]) == 2)
    require(len(entries["attribFullD"]["tests"]) == 3)
    require(entries["attribFullD"]["tests"] == entries["attribAgentC"]["tests"])
    if cli:
        require(sha256(cli.read_bytes()).hexdigest()==ref["cli"])
    if logs:
        from xml.etree import ElementTree
        junit = (logs/"creditFitD/codex-rs/target/nextest/local/junit.xml").read_bytes()
        entry = ref["junit"]
        require(len(junit)==entry["bytes"] and sha256(junit).hexdigest()==entry["sha256"])
        root = ElementTree.fromstring(junit)
        require(len(root.findall(".//testcase"))==entry["cases"]==427)
        require(not root.findall(".//failure") and not root.findall(".//error"))
        require(sha256((logs/".cargo/config.toml").read_bytes()).hexdigest()==ref["profile"])
        for k, meta in entries.items():
            raw = (logs/(k+".txt")).read_bytes()
            require(len(raw)==meta["bytes"] and sha256(raw).hexdigest()==meta["sha256"])
            text = raw.decode()
            require(len(re.findall("^ *PASS ",text,re.M))==meta["passed"])
            require(len(re.findall("^warning:",text,re.M))==meta["warnings"])
            for test in meta["tests"]:
                require(sum(line.endswith(" "+test) and " PASS " in line for line in text.splitlines())==1)
            if k=="attribFullA":
                require("426 tests run: 405 passed, 21 failed, 13 skipped" in text)
                require(text.count("Cargo binary was not found")==21)
            if k=="attribBellD":
                require("67 tests run: 67 passed, 0 skipped" in text)
            if k=="attribFullD":
                require("427 tests run: 427 passed, 13 skipped" in text)
    print("artifact credit source checked", "with logs" if logs else "without private logs")


if __name__=="__main__":
    options = ArgumentParser()
    options.add_argument("commit")
    options.add_argument("--logs",type=Path)
    options.add_argument("--cli",type=Path)
    args = options.parse_args()
    verify(args.commit, args.logs, args.cli)
