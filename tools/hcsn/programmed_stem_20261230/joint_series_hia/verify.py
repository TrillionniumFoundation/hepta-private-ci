"""Check aggregate consistency, hashes and the fixed-point arithmetic controls."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import D,check,np,pinned
from series_oracle import C,S,oracle
from series_envelope import M,advance,tv
from checks import trials
from compare import FREEZE


def bounds():
    samples = [(w,l) for w,l in trials() if min(w)>=C]
    # Keep the edge constructions as well as a range of seeded trials.
    traces = np.array([oracle(w,l) for w,l in samples],"<u8")
    target = traces[:,:16].astype("<u4")
    bound = np.zeros(len(traces),"<i8")
    nxt,_,_ = advance(bound,traces,traces,target,True)
    check((nxt>=0).all())
    # Perturb the real output for an independent check of both directed residuals.
    donor = target.argmax(1)
    idx = np.arange(len(traces))
    target[idx,donor] -= 1
    target[idx,(donor+1)%16] += 1
    check((tv(traces[:,:16],target)==1).all())
    nxt,_,_ = advance(bound,traces,traces,target,True)
    check((nxt>=M).all())
    xs = np.array([.5,1.5,2.5,S-.5])/S
    check(np.rint(xs*S).astype("<u4").tolist()==[0,2,2,S])
    return len(samples)


def verify():
    receipt = json.loads((D/"CHECKS.json").read_text())
    check(receipt["valid"]==sum(1 for _ in trials())==8505)
    check(receipt["words_checked"]==receipt["valid"]*82 and receipt["invalid"]==16)
    check(receipt["max_numerator_bits"]==72 and receipt["max_total"]==S*S)
    check(receipt["one_unit_amplification"]==124 and min(receipt["histogram_left"])>0)
    pinned(D/"series_step.hia",receipt["build"]["source"])
    brief = {}
    for name in ("GRID","SHIFT"):
        report = json.loads((D/(name+".json")).read_text())
        check(report["build"]==receipt["build"] and report["freeze"]==FREEZE)
        c,m,t = report["counters"],report["metrics"],report["per_step"]
        check(c["profiles"]==2048 and c["steps"]==len(t)==256 and c["rows"]==2048*256)
        check(c["full_trace_checks"]==c["rows"]+c["extra_teacher"])
        check(c["integer_words_checked"]==82*c["full_trace_checks"] and c["bound_violations"]==0)
        check(sum(x[0] for x in t)==m["one_step_units"]["nonzero"])
        check(sum(x[1] for x in t)==m["recursive_units"]["nonzero"])
        check(sum(x[1] for x in t[:-1])==c["extra_teacher"])
        check(max(x[2] for x in t)==m["recursive_units"]["max"])
        check(max(x[3] for x in t)==m["bound_units"]["max"])
        check(all(x[2]<=x[3] for x in t) and m["bound_slack_units"]["min"]>=0)
        check(m["one_step_units"]["max"]<=256+m["real_dyadic_units"]["max"])
        check(m["recursive_units"]["max"]/S==m["recursive_tv"]["max"])
        check(m["bound_units"]["max"]/S==m["bound_tv"]["max"])
        for prefix in ("state","both"):
            for case in ("bare","final"):
                field = prefix+"_"+case
                check(m[field+"_changed"]["nonzero"]<=m[field+"_uncertified_observed"]["nonzero"]
                      <=m[field+"_uncertified_recurrence"]["nonzero"])
        brief[name] = dict(rows=c["rows"],moved=m["recursive_units"]["nonzero"],
             gate=m["state_fallback_changed"]["nonzero"],final=m["state_final_changed"]["nonzero"])
    timing = json.loads((D/"TIMES.json").read_text())
    check(timing["build"]==receipt["build"] and len(timing["entries"])==6)
    check(timing["start"]["threads"]==timing["finish"]["threads"]==1)
    return dict(panels=brief,bound_fixtures=bounds())


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
