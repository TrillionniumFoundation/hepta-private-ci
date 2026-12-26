"""Pinned local corpora. Never materialize a target file or export per-task data."""
from collections import Counter
from hashlib import sha256
import json
import os
from subprocess import check_output

import numpy as np

from prefix import root,task_root
from ..direct_stream.reference import split
from ..model import check
from ..teacher_transfer.streams import interleave,visible
from .freeze import read


REFERENCE = "9daa383b5fe51615248e320759c86a9e100ba5fa"
BLOBS = {"gpt":"9f1d32c27e551cdd601950990eb8f5d828489da8","o4":"491fe17d71a2dd511071d80f8c5dce74f2ed28ee"}
CAP = 32


def project(episodes):
    tasks = {}
    audit = Counter()
    for ep in episodes:
        key = task_root("telecom",ep["task_id"])
        events,digest = visible(ep,audit)
        tasks.setdefault(key,[]).append((ep["trial"],events,digest))
    ordered = {k:sorted(tasks[k],key=lambda v:v[0]) for k in sorted(tasks)}
    check(all(len(v)==len(set(t[0] for t in v))==4 for v in ordered.values()),"trial count")
    return ordered,dict(audit)


def archive(repo):
    pins = read("../../student_teacher_fresh/sources.json")
    audit = read("../../../recheck/exposure.json")
    previous = set(audit["telecom_tasks"])
    data,meta = {},{}
    def git(*command):
        return check_output(["git","-C",str(repo),*command],env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    for name,oid in BLOBS.items():
        path, = (p for p in pins if "_telecom_op_" in p and "/"+name+"-" in p)
        check(git("rev-parse",REFERENCE+":"+path).decode().strip()==oid,"object mismatch")
        raw = git("cat-file","blob",oid)
        check(sha256(raw).hexdigest()==pins[path],"digest")
        record = json.loads(raw)
        info,episodes = record["info"],record["simulations"]
        rows,counts = project(episodes)
        data[name] = rows
        meta[name] = dict(oid=oid,content=pins[path],agent=info["agent_info"]["implementation"],
                          user=info["user_info"]["implementation"],generator=info.get("git_commit"),
                          reused_content=pins[path] in audit["assets"]["tau_telecom"],
                          previous=len(previous),overlap=len(set(rows)&previous),tasks=len(rows),
                          task_digest=root(list(rows)),episodes=len(episodes),counts=counts)
        del raw,record,episodes
    return data,meta


def align(a,b):
    check(list(a)==list(b),"different teacher tasks")
    output = {"pair":[],"complement":[]}
    counts = []
    calls = Counter()
    for i,key in enumerate(a):
        check([q[0] for q in a[key]]==[q[0] for q in b[key]],"different teacher trials")
        u,v = interleave(a[key]),interleave(b[key])
        full = min(len(u),len(v))//2*2
        n = min(CAP,full)
        counts.append((len(u),len(v),full,n))
        for j in range(n):
            for method,record in (("pair",v[j] if j%2 else u[j]),("complement",u[j] if j%2 else v[j])):
                x,y = record
                output[method].append((x,y,i))
                calls[method] += y
    check(sum(calls.values())==sum(y for values in output.values() for x,y,i in values),"parity")
    s,t,m,n = map(sum,zip(*counts,strict=True))
    details = dict(tasks=len(counts),empty=sum(z==0 for *_,z in counts),capped=sum(q>z for _,_,q,z in counts),
                   available=[s,t],matched=m,used=n,owner_max=max(Counter(i for x,y,i in output["pair"]).values(),default=0),
                   allocation=root(counts),calls=dict(calls))
    return output,details


def waves(records):
    x,y,ids = zip(*records,strict=True)
    return split(np.stack(x),np.array(y,dtype=np.float32),np.array(ids))
