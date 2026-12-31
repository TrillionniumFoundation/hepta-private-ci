"""Offline consistency and branch-boundary checks on the published records."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reset_scope import D,check,S,SERIES_REVIEW,np
from reset_gate import vote

FREEZE = "e905d75ac62e4ee736181f5f5f2a51eb33a0556efe755a928ab8fcd24568b981"


def get(name):
    return json.loads((D/(name+".json")).read_text())


def verify():
    z = np.array([-.125,np.nextafter(-.125,0.),0.,np.nextafter(.125,0.),.125])
    check(vote(z,np.ones_like(z)).tolist()==[False,True,True,True,True])
    check(vote(z,-np.ones_like(z)).tolist()==[False,False,False,False,True])
    ctrl = get("CONTROL")
    signal = ctrl["control"]
    check(ctrl["interface_only"] and signal["injected"]==signal["unprotected"]>0)
    check(signal["protected"]==0 and signal["uncertain"]>=signal["injected"])
    summary = {}
    for name in "ABD":
        lock,r = get(name+"_LOCK"),get(name+"_REVIEW")
        check(lock["build"]==ctrl["build"] and lock["series"]==SERIES_REVIEW)
        check(lock["freeze"]==FREEZE and lock["seal"]==r["sealed"])
        s,f,c = r["original"],r["flags"],r["sealed"]
        check(s["steps"]==2048*256 and s["matched_words"]==82*s["steps"])
        check(s["trace"]==c["recursive"])
        check(s["units"]["max"]/S<=s["upper_tv"]["max"])
        for d in (s,f):
            check(all(value["count"]==0 for k,value in d.items()
                  if k.endswith("_violation") or k=="protected_changed"))
        check(s["raw_changed"]["count"]<=s["uncertain"]["count"])
        for key in ("score","post","use","selected"):
            check(f[key+"_changed"]["count"]<=f[key+"_uncertain"]["count"])
        check(c["replayed"]<=f["selected_uncertain"]["streams"]*255)
        check(s["prefix_updates"]<=s["uncertain"]["streams"]*255)
        check(r["signed_selected"]["safe"]==r["signed_selected"]["reference"])
        check(f["reference_use"]["count"]<=f["reference_cross"]["count"])
        for block in r["intervals"].values():
            check(block["error"]["count"]==block["radius"]["count"]==s["steps"])
            check(block["error"]["max"]<=block["radius"]["max"])
        check(r["passed"])
        summary[name] = dict(original_changes=s["raw_changed"]["count"],
             selected_changes=f["selected_changed"]["count"],replayed=c["replayed"])
    return summary


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
