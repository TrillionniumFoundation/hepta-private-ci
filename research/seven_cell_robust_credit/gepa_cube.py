"""Account for the full discrete class, conditional on one fixed table applied to all C cases."""
from pathlib import Path
import json
import subprocess
import sys

from gepa_judge import book,read,trace,summary
from sense_prepare import HERE,check,digest,pin


def baseline(name,rows):
    previous = read("gepa_B.json")["groups"][name]
    control = read("gepa_C.json")["groups"][name]["used"]
    outputs = []
    for k in ("pareto","current_best","initial","nearest","empty"):
        choices = ([v["installed"] for v in previous["methods"][k]] if k in previous["methods"]
                   else [k]*16)
        values = [trace(rows,key) for key in choices]
        check(summary([r for s in values for r in s])==control[k],"C comparisons")
        outputs.append([sum(case[0] for case in group) for group in zip(*values,strict=True)])
    return list(zip(*outputs,strict=True))


def run(folder,exe):
    b,_ = book("B",folder/"B.json")
    c,_ = book("C",folder/"C.json")
    ref = read("gepa_boxes.json")["groups"]
    groups = {}
    for name,old in b.items():
        new = c[name]
        h = ref[name]
        controls = baseline(name,new)
        initial = summary(trace(old,"initial"))
        check(initial["exact"]==h["b_floor"],"B threshold")
        lines = [[len(old),len(new),h["width"],h["b_floor"],h["c_floor"],initial["sum"]+100*len(old)]]
        for j,(votes,goal,_) in enumerate(old+new):
            check(goal<2**32 and len(votes)==h["width"],"encoding")
            fields = [goal,*votes]
            if j>=len(old):
                fields.extend(controls[j-len(old)])
            lines.append(fields)
        packet = "".join(" ".join(map(str,row))+"\n" for row in lines).encode("ascii")
        result = json.loads(subprocess.check_output([exe],input=packet))
        check(result["volume"]==[h["distinct_actions"],h["all_tables"]],"space")
        check(result["hits"]==[h["allowed_patterns"],h["allowed_tables"]],"independent DP")
        for k in range(2):
            v = [result[field][k] for field in ("volume","hits","admitted","mean","all")]
            check(v==sorted(v,reverse=True),"filters")
        groups[name] = dict(result,packet=pin(packet))
    return dict(groups=groups,code={k:digest(HERE/k) for k in
             ("gepa_cube.cpp","gepa_cube.py","gepa_boxes.json","gepa_judge.py",
              "gepa_input_B.json","gepa_input_C.json","gepa_B.json","gepa_C.json")})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
