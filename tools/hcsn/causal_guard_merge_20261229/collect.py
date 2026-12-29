"""Parse a single in-memory GitHub page per public repository into immutable event traces."""
from pathlib import Path
import hashlib
import json
import re
import sys
import types

HERE = Path(__file__).resolve().parent
STEM = HERE.parent/"causal_stem_20261229"
REPOS = ("vuejs/core","sveltejs/svelte")
ENCODER = "b1d59c074dd570f3d6e44ec508c6c36259b91880c2df2db7d6e2faf740bcb1d8"
OLD = "90177c8a746ea3fc07b8201c9e3155d355d5a084a89d976e7e1c56c155964854"


def require(v,reason):
    if not v:
        raise ValueError(reason)


def read(name,pin):
    raw = (STEM/"commit_trial"/name).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==pin,"unexpected corpus or encoder")
    return raw


def collect(pages):
    require(set(pages)==set(REPOS),"fixed repositories")
    old = json.loads(read("commits.json",OLD))
    seen = {r["sha"] for r in old}
    old_events = {str(row["events"]) for row in old}
    encoder = types.ModuleType("encoder")
    exec(compile(read("encoder.py",ENCODER),"encoder.py","exec"),encoder.__dict__)
    report,rows = {},[]
    for repo in REPOS:
        page = pages[repo]
        require(0<=len(page)<=100,"one page only")
        stats = dict(returned=len(page),duplicate=0,no_encoding=0,too_long=0,kept=0,matching_old_events=0)
        for sha,subject in page:
            require(re.fullmatch("[a-f0-9]{40}",sha) and isinstance(subject,str),"record shape")
            if sha in seen:
                stats["duplicate"] += 1
                continue
            seen.add(sha)
            result = encoder.encode(subject.split("\n",1)[0])
            if not result:
                stats["no_encoding"] += 1
                continue
            events = result[1]
            if len(events)>32:
                stats["too_long"] += 1
                continue
            stats["matching_old_events"] += str(events) in old_events
            rows.append(dict(repo=repo,sha=sha,events=events))
            stats["kept"] += 1
        report[repo] = stats
    return dict(report=report,rows=rows)


if __name__=="__main__":
    output = collect(json.load(sys.stdin))
    with (HERE/"EVENTS.json").open("x") as f:
        f.write(json.dumps(output,sort_keys=True,separators=(",",":"))+"\n")
    print(output["report"])
