"""Check recorded source and result bindings. Pass a local log folder for raw replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("panel build mismatch")


def git(*args):
    return subprocess.check_output(["git",*args],cwd=HERE).decode().strip()


def extract(log):
    b = log.read_bytes()
    x = b.decode()
    row = dict(sha256=sha256(b).hexdigest(),lines=len(x.splitlines()),warning_lines=x.count("\nwarning:"))
    if log.stem!="cleanE":
        row["result"] = re.search(r"^     Summary +(.+)$",x,re.M).group(1)
        row["start"] = re.search(r"^    Starting (.+)$",x,re.M).group(1)
        row["panel_pass"] = sorted(re.findall(r"^ +PASS .* learning_fit::panel::([a-z0-9_:]+)$",x,re.M))
    return row


def review(book,logs=None,source=None):
    ref = book["commit"]
    check(ref=="6971a885ff65152234fd492419d600695f6f89ec")
    check(git("rev-parse",ref+":codex-rs")==book["candidate_tree"]=="4f442e95d49178e2665d9fbc12c6b905f66bad31")
    check(git("rev-parse",ref+"^:codex-rs")==book["parent_tree"]=="e970d583f4996f1b8a08af4137708332a1a921be")
    changed = git("diff-tree","--no-commit-id","--name-only","-r",ref).splitlines()
    files = book["files"]
    check(len(files)==15 and sorted(changed)==sorted("codex-rs/hepta-agentd/"+k for k in files))
    ids = git("ls-tree","--full-tree","-r",ref+":codex-rs/hepta-agentd").splitlines()
    lookup = {r.split("\t")[1]:r.split("\t")[0].split()[-1] for r in ids}
    for name,(h,blob) in files.items():
        check(lookup[name]==blob and re.fullmatch("[a-f0-9]{64}",h))
        if source is not None:
            check(sha256((source/name).read_bytes()).hexdigest()==h)
    rows = book["logs"]
    counts = {"baseline":(24,24,0,1),"focusedA":(26,19,7,1),
              "focusedB":(26,26,0,1),"agentdA":(411,411,0,13)}
    check(set(rows)==set(counts)|{"cleanE"})
    for name,row in rows.items():
        check(row["exit"]==(100 if name=="focusedA" else 0) and row["seconds"]>0)
        if name in counts:
            got = re.fullmatch(r"\[ +[0-9.]+s\] (\d+) tests run: (\d+) passed, (?:(\d+) failed, )?(\d+) skipped",
                               row["result"])
            check(got and tuple(int(v or 0) for v in got.groups())==counts[name])
        if logs is not None:
            check({k:v for k,v in row.items() if k not in ("seconds","exit")}==extract(logs/(name+".txt")))
    check(len(rows["agentdA"]["panel_pass"])==8)
    check(rows["agentdA"]["panel_pass"]==rows["focusedB"]["panel_pass"])
    check([book[k] for k in ("production","real_external_B","automatically_enabled")]==[False]*3)
    return dict(files=len(files),raw_logs=logs is not None,source_bytes=source is not None,
                tree=book["candidate_tree"],summary=rows["agentdA"]["result"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--logs",type=Path)
    parser.add_argument("--source",type=Path)
    args = parser.parse_args()
    print(json.dumps(review(json.loads((HERE/"panel_host_result.json").read_bytes()),
                            args.logs,args.source),sort_keys=True))
