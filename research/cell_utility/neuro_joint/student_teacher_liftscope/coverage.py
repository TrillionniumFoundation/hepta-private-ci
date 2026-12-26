"""Check the actual old, train-authorized simulation coverage. No evaluation archive is scored."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import re
import sys

from ..student_teacher_liftfresh import public as public
from prefix import task_root
from . import policy as p

g,a,check=public.g,public.a,p.check
HERE=Path(__file__).parent


def classify(text,ids):
    """The host can see ID order. The old student receives only the mention vector and flags."""
    pos=[]
    for key in ids:
        if not g.host.mentioned(text,key):
            continue
        pattern=r"(?<![a-z0-9])"+re.escape(key.lower())+r"(?![a-z0-9])"
        match=re.search(pattern,text.lower())
        check(match is not None)
        pos.append((match.start(),key))
    pos.sort()
    many=bool(a.a.policy.flags(g.tags(text))[2])
    if len(pos)!=2 or many:
        return None
    first,second=(q[1] for q in pos)
    correction=f"Please cancel {first}, not {second}."
    either=f"Please cancel one booking, {first} or {second}."
    kind="correction" if text==correction else "either" if text==either else "other"
    return kind,first,second


def count(repo):
    # Rebuild the fixed 9-household training split. No identities or utterances leave the process.
    _,env,_,_,_=public.build(repo)
    eps,train,_,owners=g.inventory(repo,env[1])
    cases=Counter()
    user=defaultdict(set)
    by_teacher={k:Counter() for k in g.SOURCES}
    for source in g.SOURCES:
        for ep in eps[source]:
            key=task_root("airline",ep["task_id"])
            if key not in train:
                continue
            owner=train[key].owner
            check(owner in owners and not train[key].truth)
            def record(label):
                cases[label]+=1
                user[label].add(owner)
                by_teacher[source][label]+=1
            record("approved")
            if ep["reward_info"]["reward"]!=1:
                continue
            record("success")
            cut,_=g.cut(ep["messages"],owner)
            if not cut:
                continue
            record("available")
            ids=env[1].users[owner].reservations
            identified=classify(cut.text,ids)
            if not identified:
                continue
            kind,x,y=identified
            record("two_singular")
            record(kind)
            changed=g.references(c for msg in ep["messages"][cut.index:] if msg["role"]=="assistant"
                                 for c in msg.get("tool_calls") or ())
            if changed in ({x},{y}):
                record("single_change_proxy")
                record("proxy_"+kind)
            else:
                record("incompatible_change")
    check(cases["approved"]==108 and cases["success"]==60)
    keys=("approved","success","available","two_singular","correction","either","other",
          "single_change_proxy","proxy_correction","proxy_either","proxy_other","incompatible_change")
    return dict(counts={k:cases[k] for k in keys},accounts={k:len(user[k]) for k in keys},
                teachers=by_teacher,approved_explicit_feedback=0)


if __name__=="__main__":
    print(json.dumps(count(Path(sys.argv[1])),sort_keys=True,indent=2))
