"""Independent geometry and accounting checks for the frozen candidate experiment."""
from collections import defaultdict
import json
from evaluate import locked,HERE,Stats
from basis import within,marked,center,collect,TRACKS
from partition import check
from policy import Model


def synthetic():
    row=[{"role":"instruction","content":"Create new note"},{"role":"screen_description","content":"""windows {
  bounds_in_screen {
    right: 100
    bottom: 200
  }
  is_active: true
  tree {
    nodes {
      bounds_in_screen {
        left: 80
        top: 160
        right: 96
        bottom: 176
      }
      class_name: "mock.ImageButton"
      is_clickable: true
    }
    nodes {
      bounds_in_screen {
        right: 100
        bottom: 199
      }
      is_clickable: true
    }
  }
}
"""},{"role":"assistant","content":"ignored"}]
    q,items,labels=collect(row)
    check(len(items)==1 and items[0][1]==1,"small unnamed clickable")
    b=items[0][0]
    check(center(b)==(87,167) and within(b,(80,160)) and not within(b,(96,176)),"half-open")
    check(marked(b,(87,167),q.bounds,5) and not marked(b,(80,160),q.bounds,2),"joint constraint")
    outputs=Model().predict(q,items,labels)
    check(outputs[0]==outputs[1]==0 and outputs[2]==-1,"role score")
    row[2]["content"]="other action"
    check(collect(row)==(q,items,labels),"no label")
    row[1]["content"]=row[1]["content"].replace(
        'class_name: "mock.ImageButton"', 'is_password: true')
    check(not collect(row)[1],"no password")
    stats=Stats()
    boxes=[((1,1,2,2),1)]*64+[((20,20,24,24),0)]
    stats.update(0,q.bounds,boxes,[-1]*len(outputs),"click",(21,21))
    check(stats.recall["cap64_5"]["lost"]==1,"budget loss")
    check(stats.recall["all_5"]["lost"]==0,"unlimited nested")


def verify(summary):
    check(summary["freeze"]==locked(),"freeze")
    for name,g in summary["groups"].items():
        den=g["counts"]
        n=den["n"]
        click=den.get("click",0)
        other=den.get("nonclick",0)
        check(click+other+den.get("invalid",0)==n,"denominator")
        for key,r in g["recall"].items():
            check(r["new"]-r["old"]==r["gained"]-r["lost"],"pairing")
            check(r["new"]<=click and r["old"]<=click,"coverage")
            if key.startswith("all"):
                check(not r["lost"],"unrestricted union")
        for limit in ("all","cap64"):
            for side in ("old","new"):
                a,b,c=(g["recall"][limit+"_"+k][side] for k in ("0","5","2"))
                check(a>=b>=c,"radius")
        check(g["arms"]["main"]==g["arms"]["direct"],"scores")
        for arm,r in g["arms"].items():
            check(r["hit"]+r["wrong"]+r["miss"]==click,"positive")
            check(r["stayed"]+r["false_click"]==other,"negative")
            check(r["utility4"]==r["hit"]-4*(r["wrong"]+r["false_click"]),"utility")
            check(r["near"]<=r["hit"] and r["refusals"]==r["miss"]+r["stayed"],"gates")
        check(den["old_used"]<=64*n and den["new_used"]<=64*n,"budget")
        p=g["recall"]["cap64_5"]
        check(g["near5_gain"]==p["new"]-p["old"],"primary comparison")
    if "strict" in summary["groups"]:
        m=summary["meta"]
        expected=m["holdout_tasks"]-m["duplicate_task_ids"]-m["tasks_sharing_exact_request"]+m["overlap_exclusions"]
        if m["invalid_tasks"]==0:
            check(expected==m["retained_tasks"]["strict"],"task exclusion")
        n={k:v["counts"]["n"] for k,v in summary["groups"].items()}
        check(n["strict_norm"]<=n["strict"]<=min(n["unseen_instruction"],n["unseen_episode"])<=n["all"],"nested groups")
    else:
        g=summary["groups"]["seen"]
        check(g["counts"]["n"]==8417,"seen")
        check(g["recall"]["all_0"]["old"]==2644,"original baseline")


if __name__=="__main__":
    synthetic()
    for source in ("SEEN.json","HELDOUT.json"):
        verify(json.loads((HERE/source).read_bytes()))
    print("verified")
