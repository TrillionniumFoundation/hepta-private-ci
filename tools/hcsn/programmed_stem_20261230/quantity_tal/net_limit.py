"""Score ceiling conditional on a fixed protected predecessor and text interpretation."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from upper import bounds
from fixed import MAIN,verified,sha,paths,fields,display,need
from quantity_chain import Chain

def limit(w,panel,seal,results):
    cap=bounds(w,panel,seal)
    groups=cap["attainable"]
    old=groups["all"]
    need(old["arbitrary_action_possible"]==old["same_input_new_value_possible"]==0)
    need(old["bound"]==old["hit_one_value_ceiling"]==old["actual"])
    folder,area=paths(w)
    h=json.loads(verified(area/"first/SEALED.json",seal))
    q=json.loads(verified(area/"heldout.json",h["questions"]))
    def array(arm):return json.loads(verified(area/"first"/(arm+".json"),h["runs"][arm]["digest"]))
    initial=Chain(*fields(w))
    values,prior=array(MAIN),array("symbolic")
    protected=0
    for text,v,p in zip(q,values,prior,strict=True):
        if p is None:continue
        need(initial.prove(text)[1]=="outside" and p==v)
        protected+=1
    summary=json.loads(verified(D/"RESULTS.json",results))
    need(summary["submission"]==seal and summary["panel"]==panel)
    figures={}
    for name in ("all","numeric"):
        rows=summary["groups"][name]["arms"]
        z=rows[MAIN]
        s=rows["symbolic"]
        if name=="all":need(s[0]==protected)
        # Each correctly answered location can contribute at most +1. A forced
        # predecessor answer cannot be changed by editing either of the two pages.
        ceiling=z[1]-4*s[2]
        need(ceiling==z[3])
        figures[name]=dict(correct_upper=z[1],forced_prior_errors=s[2],net_upper=ceiling,attained=True)
    return dict(post_hoc=True,results=results,predecessor_status_fixed=protected,groups=figures)

if __name__=="__main__":
    _,w,panel,seal,results=sys.argv
    sys.stdout.buffer.write(display(limit(Path(w).resolve(),panel,seal,results)))
