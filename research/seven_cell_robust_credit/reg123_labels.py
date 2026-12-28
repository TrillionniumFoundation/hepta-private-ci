"""Regenerate the suffix truth on the question host only after all actions are committed."""
import sys
from lineage_source import check,wire,digest
from reg121_source import fetch,split
from reg123_source import split as suffix
from reg123_freeze import file,confirm


def reveal():
    raw=fetch()
    prior,_=split(raw)
    fresh,answers=suffix(raw)
    check(confirm(prior,fresh)==file("freeze"))
    route=file("route")
    controls=file("controls")
    check(digest(route)=="3acb9d53f9ed24b4d73ff8453a6706b187ad89cc0b9646b781e98f5f0a2cca3a" and digest(controls)=="efdaf467ccb88edc3111e3e047652b7bd74b149ea0f56274cafccc2177525ae1")
    keys=[r[1] for r in fresh["tasks"]]
    check(len(keys)==len(answers)==1064 and set(keys)==set(answers))
    return dict(frame=digest(fresh),route=digest(route),controls=digest(controls),
                orders=digest(keys),labels="".join(str(answers[k]) for k in keys))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(reveal()))
