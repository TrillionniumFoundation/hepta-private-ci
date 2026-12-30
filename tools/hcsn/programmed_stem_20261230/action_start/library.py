"""Rebuild a development-only registry. No raw titles or package names exported."""
from start import *
from empty import canonical
from mask import history,with_dev,current as task,ident
def build(root,labels):
    lib=Library()
    old=history(root)
    for path,meta in prefixes(root,"dev"):
        for rec in records(path,meta):
            goal,_=frame0(rec)
            for entry in many(one(memoryview(rec),1),1):
                if bytes(one(entry,1))==b"accessibility_trees":
                    lib.observe(goal,(current(b) for b in many(one(one(entry,2),1),1)))
            if labels:
                ep=canonical(rec,True)
                for x in ep[b"actions"]:
                    a=json.loads(bytes(x))
                    if a.get("action_type")=="open_app":
                        lib.supervised(goal,a["app_name"])
    return lib,with_dev(root,old)


def extend_seen(root,seen):
    for path,meta in prefixes(root,"hold"):
        for rec in records(path,meta):
            seen.add(task(canonical(rec)))
    return seen
