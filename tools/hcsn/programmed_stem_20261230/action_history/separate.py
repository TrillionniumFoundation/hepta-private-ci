"""Post-hoc grouping only. No new policy, threshold, data or decision."""
import argparse
import json
from run import Online,Clock,ceilings,observe,Counter,defaultdict,digest,pack,HERE,episodes,verify_lock,check


def diagnostic(path):
    frozen=json.loads((HERE/"RESULTS.json").read_bytes())
    check(verify_lock()==frozen["lock"],"source changed")
    groups=defaultdict(lambda:defaultdict(list))
    clock=Online(Clock())
    eq=Counter()
    for rows in episodes(path):
        clock.restart()
        prev=None
        prior=[]
        for t,row in rows:
            x=observe(row)
            selection,_,keys=clock.commit(t,x)
            eq["clock_same_as_no_trace"]+=int(selection["clock"]==selection["no_trace"])
            eq["clock_same_as_new_only"]+=int(selection["clock"]==selection["new_only"])
            eq["clock_same_as_adjacent_only"]+=int(selection["clock"]==selection["adjacent_only"])
            immediate=prev is not None and prev[0]+1==t
            variants={
                "step_number":t,
                "gap":t-prev[0] if prev else None,
                "previous_kind_if_adjacent":prev[1] if immediate else None,
                "previous_kind":prev[1] if prev else None,
                "previous_screen":prev[3] if prev else None,
                "previous_action":(prev[1],prev[2]) if prev else None,
                "earlier_kinds":digest(pack(prior)),
                "step_and_kind":(t,prev[1] if prev else None),
                "visible_titles_only":digest(pack(sorted(clock.model.visible))),
                "trace_only":digest(pack(sorted(clock.model.state.items()))),
            }
            allowed,_=clock.release(row,Counter())
            for group,key in variants.items():
                groups[group][(keys["static"],key)].append(allowed)
            # Only released action type and click coordinates are kept for this diagnostic.
            # The immutable target of this step is never an input to clock.commit.
            from run import action,field
            typ,p,_=action(field(row,"assistant"))
            prev=(t,typ,p,keys["static"])
            prior.append(typ)
    check(clock.seal.hexdigest()==frozen["decision_sha256"],"different replay")
    return dict(posthoc=True,decisions_unchanged=True,agreement=dict(eq),
                bounds={k:ceilings(v) for k,v in groups.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path")
    print(json.dumps(diagnostic(p.parse_args().path),indent=2))
