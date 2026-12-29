"""Check conditional envelopes against all original formal trajectories.
The extra barriers here are mathematical witnesses only, never measured clocks.
"""
import json
from pathlib import Path
import sys
from analyze import MARKS, BARRIERS, CATEGORIES, TICK, TARGET, phase_envelope
from envelope import extrema
from capture import check


def witness(paths, flags):
    # Independent reconstruction of the perfbound proof, in nanoseconds.
    clocks = []
    for p in paths:
        exact = [x*TICK + 4_300_000 + 2000*(i+1)
                 - 2_000_000*int(i>18 and x>p[18])
                 - 2_000_000*int(i>24 and x>p[24]) for i,x in enumerate(p)]
        clocks.append(exact)
    live = [sum(z[j]+z[j+1] for z in clocks)//2 for j in BARRIERS]
    return live


def replay(root,previous,earlier):
    sys.path.insert(0,str(previous))
    from history import audit, raw, PREFIX
    actual = audit(root)
    bound = json.loads((earlier/"bounds.json").read_bytes())
    clocks = [row for suffix in ("a","b") for row in json.loads(
        raw(root,PREFIX+"reg96_clocks_"+suffix+".json"))]
    groups, checks = [],0
    for group,old,b in zip(clocks,actual["batches"],bound["batches"],strict=True):
        check(b["CPU_us"]==old["cpu_us"] and b["index"]==old["index"],"source")
        traj = [seq for _,_,seq in group["groups"]]
        check(all([x[0] for x in q]==MARKS for q in traj),"markers")
        ticks = [[[u,s,cu,cs] for _,u,s,cu,cs in q] for q in traj]
        pp = [list(zip(*r,strict=True))[:2] for r in ticks]
        prep = [m=="prepared" for m in MARKS]
        uncalibrated = [extrema(p,prep,(),(),10000) for p in pp]
        expected = b["prepared_if_no_waited_child"]
        check(sum(x[0] for x in uncalibrated)==expected["selected_min_us"],"min")
        check(min(sum(x[1] for x in uncalibrated),old["cpu_us"])==expected["selected_max_us"],"max")
        flags = [m in CATEGORIES["three"] for m in MARKS]
        barriers = list(zip(*(witness(p,flags) for p in pp),strict=True))
        envelope = phase_envelope(ticks,barriers,flags)
        lo = old["cpu_us"]*1000-envelope["parent_selected_max_ns"]
        hi = old["cpu_us"]*1000-envelope["parent_selected_min_ns"]
        pair = b["nonidentifiability"]
        vals = [pair["hypothetical_remaining_"+k+"_us"]*1000 for k in "AB"]
        check(lo <= min(vals) <= max(vals) <= hi,"joint envelope")
        if old["variant"]=="T":
            check(min(vals)<TARGET<max(vals),"boundary")
        for paths,lives in zip(pp,zip(*barriers,strict=True),strict=True):
            for names in CATEGORIES.values():
                mask = [m in names for m in MARKS]
                a,b1,c,d = extrema(paths,mask,(),())
                e,f,g,h = extrema(paths,mask,BARRIERS,lives)
                check(a<=e<=f<=b1 and c<=g<=h<=d,"monotonicity")
                checks += 1
        groups.append(dict(slot=old["index"], arm=old["variant"], conditional_min_ns=lo,
                           conditional_max_ns=hi, same_barrier_witnesses_ns=vals))
    return dict(commit=actual["source"], history_lanes=actual["formal_lanes"],
                model_refinements=checks, barrier_readings_observed=False, rows=groups)


if __name__=="__main__":
    d = Path(__file__).resolve()
    previous = Path(sys.argv[2]) if len(sys.argv)>2 else d.parent.parent/"perf130_20261229"
    earlier = Path(sys.argv[3]) if len(sys.argv)>3 else d.parents[3]/"research/hcsn_perfbound_20261229"
    print(json.dumps(replay(Path(sys.argv[1]),previous,earlier),indent=2,sort_keys=True))
