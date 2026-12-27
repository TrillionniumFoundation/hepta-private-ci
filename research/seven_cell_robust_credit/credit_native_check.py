"""Verify the isolated credit trees. Optionally require retained native logs."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output

HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("credit native evidence")


def main(repo, commit, logs):
    ref = json.loads((HERE/"credit_native.json").read_bytes())
    def git(*args):
        return check_output(["git",*args], cwd=repo)
    def tree(rev):
        return git("rev-parse",rev+":codex-rs").decode().strip()
    require(tree(ref["input"])==ref["before"])
    require(tree(commit)==ref["after"] and tree(commit+"^")==ref["before"])
    changed = git("diff-tree","--no-commit-id","-r","--name-only",ref["input"],commit,
                  "--","codex-rs").decode().splitlines()
    require(sorted(changed)==sorted(ref["files"]))
    for key, pair in ref["files"].items():
        for rev, digest in zip((ref["input"],commit),pair,strict=True):
            require(sha256(git("show",rev+":"+key)).hexdigest()==digest)
    if logs:
        require(sha256((logs/".cargo/config.toml").read_bytes()).hexdigest()==ref["profile"])
        for key, spec in ref["logs"].items():
            raw = (logs/(key+".txt")).read_bytes()
            require(len(raw)==spec["bytes"] and sha256(raw).hexdigest()==spec["sha256"])
            text = raw.decode()
            require(len(re.findall(r"^ *PASS ",text,re.M))==spec["passes"])
            require(len(re.findall(r"^warning:",text,re.M))==spec["warnings"])
            if spec["passes"]:
                pkg = "codex-hepta-agentd" if key.startswith("agent") else "codex-hepta-learning-ledger"
                count, skip = ref["packages"][pkg]
                spelling = "test" if count==1 else "tests"
                require(f"{count} {spelling} run: {count} passed, {skip} skipped" in text)
                for test in ref["tests"]:
                    if (pkg=="codex-hepta-agentd") == test.startswith("intuition_policy::"):
                        require(sum(line.endswith(" "+test) and " PASS " in line for line in text.splitlines())==1)
    print("credit source verified", "with test logs" if logs else "without private logs")


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("commit",help="commit introducing this file")
    parser.add_argument("--logs",type=Path)
    args = parser.parse_args()
    main(HERE.parents[1],args.commit,args.logs)
