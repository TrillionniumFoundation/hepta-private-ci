"""Check the published population and Agentd diff and optionally compare original private test logs."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output

HERE = Path(__file__).resolve().parent
COMMIT = "375a46bbd6332b49cc388a52b2f849fddd6d64f1"


def check(value):
    if not value:
        raise ValueError("cell role evidence")


def verify(repo,logs):
    info = json.loads((HERE/"decision_sources_result.json").read_bytes())
    def git(*args):
        return check_output(["git",*args],cwd=repo)
    def rev(s):
        return git("rev-parse",s).decode().strip()
    check(COMMIT==info["commit"] and rev(COMMIT+"^")==info["parent"])
    check(rev(COMMIT+"^:codex-rs")==info["parent_codex_rs"])
    check(rev(COMMIT+":codex-rs")==info["codex_rs"])
    check(rev(COMMIT+":codex-rs/hepta-neuron")==info["neuron"])
    check(rev(COMMIT+":codex-rs/hepta-agentd")==info["agentd"])
    names = git("diff-tree","--no-commit-id","-r","--name-only",COMMIT+"^",COMMIT).decode().splitlines()
    check(len(names)==6 and set(names)==set(info["files"]))
    for key,digest in info["files"].items():
        check(sha256(git("show",COMMIT+":"+key)).hexdigest()==digest)
    check(info["tests"]==dict(sourcesNeuron=[451,451,0],sourcesLinked=[2,2,340],sourcesAgent=[419,419,13]))
    check(len(info["tested_pre_fmt"])==6 and set(info["tested_pre_fmt"])==set(names))
    if logs is not None:
        for key,row in info["logs"].items():
            raw = (logs/(key+".txt")).read_bytes()
            check(sha256(raw).hexdigest()==row["sha256"] and len(raw)==row["bytes"])
            data = raw.decode(errors="replace")
            check(len(re.findall(r"^warning:",data,re.M))==row["warnings"])
            check(len(re.findall(r"^\s*PASS ",data,re.M))==row["passes"])
            if key in info["tests"]:
                n,p,s = info["tests"][key]
                check(row["passes"]==p and f"{n} tests run: {p} passed, {s} skipped" in data)
    return dict(commit=COMMIT,files=len(names),logs=0 if logs is None else len(info["logs"]))


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--repo",type=Path,default=HERE.parents[1])
    parser.add_argument("--logs",type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.repo,args.logs),sort_keys=True))
