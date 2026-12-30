"""Post-score audit only. No new model, threshold or selection."""
import argparse
from bisect import bisect_left,bisect_right
import json
from pathlib import Path
from statistics import mean
import event_refractory as e


def verify(data):
    s=e.ROOT
    locked=json.loads((s/"event_refractory_sealed.json").read_text())
    report=json.loads((s/"event_refractory.json").read_text())
    e.check(all(locked[k]==report[k] for k in locked),"seal mismatch")
    e.check(e.sha(Path(e.__file__).read_bytes())==report["runner_sha256"],"runner changed")
    files=e.lock("sources",e.SOURCES)
    forecasts,stats=e.prediction_stage(data,files,False)
    e.check(stats==locked["prediction"],"prediction replay mismatch")
    actual={}
    for item in files["files"]:
        if "/beats/" in item["path"]:
            name=Path(item["path"]).name.removesuffix("_MIX.beats")
            actual[name]=[t for t,_ in e.records(e.raw(data,files,item,False))]
    total_checks=0
    diagnostics={}
    for section,tolerance in (("primary",70),("secondary",30)):
        radius=tolerance*e.MS
        for beats in actual.values():
            e.check(all(b-a>2*radius for a,b in zip(beats,beats[1:])),"overlapping beat windows")
        info={}
        for arm in e.ARMS:
            total=events=matched=missing=blocked=offbeat=0
            scores=[]
            for name,beats in actual.items():
                candidates=forecasts[name]["fixed_0"]
                times=forecasts[name][arm]
                e.check(set(times)<=set(candidates),"generated extra events")
                detected=0
                for t in beats:
                    start,end=t-radius,t+radius
                    i=bisect_left(times,start)
                    if i<len(times) and times[i]<=end:
                        detected+=1
                        continue
                    j=bisect_left(candidates,start)
                    if j==len(candidates) or candidates[j]>end:
                        missing+=1
                        continue
                    blocked+=1
                    e.check(i>0 and times[i-1]<start,"no preceding trigger")
                    prior=times[i-1]
                    if bisect_right(beats,prior+radius)==bisect_left(beats,prior-radius):
                        offbeat+=1
                f1=2*detected/(len(beats)+len(times))
                e.check(f1==report[section]["by_song_f1"][name][arm],"independent F1 mismatch")
                scores.append(f1)
                total_checks+=1
                total+=len(beats)
                events+=len(times)
                matched+=detected
            ref=report[section]["summary"][arm]
            e.check((matched,events-matched,missing+blocked)==tuple(ref["micro"][k] for k in ("tp","fp","fn")),
                    "independent count mismatch")
            e.check(total==matched+missing+blocked and mean(scores)==ref["macro_f1"],"macro mismatch")
            info[arm]=dict(no_candidate_in_window=missing,all_candidates_suppressed=blocked,
                           previous_accepted_outside_any_reference_window=offbeat)
        diagnostics[section]=info
    return dict(stage="post-score diagnostic, no tuning",verified_song_arm_tolerance_checks=total_checks,
                method="disjoint reference windows, binary search independent of chronological pairer",
                score_sha256=e.sha((s/"event_refractory.json").read_bytes()),
                runner_sha256=e.sha(Path(__file__).read_bytes()),diagnostics=diagnostics)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    report=verify(args.data)
    with args.out.open("x") as out:
        json.dump(report,out,indent=2,allow_nan=False)
        out.write("\n")
    print(report["verified_song_arm_tolerance_checks"],report["diagnostics"]["primary"]["renewal"])
