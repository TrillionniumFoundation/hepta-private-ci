"""Audit owner policy transitions, resource accounting, and evidence on both storage paths."""
from copy import deepcopy
from verify_spoken import read,require,sha,sources
from verify_tower import close
from owner_overlay import PIN


def check(d,x):
    native=read("request-native.json")
    require(x["commit"]==native["commit"]==PIN and x["retrospective"] and d["used_dev"])
    require(x["storage"]==d["storage"]=="tmpfs" and x["reference"]=="owner-learn.json" and
            x["decode_outside_table"]and x["matched_events"]==10 and x["matched_fits"]==4 and
            x["inputs"]["trials.json"]==d["run"] and len(x["target"])==6 and
            x["target"]["coverage/panel_bridge.rs"]==sha("panel_bridge.rs"))
    require(len(d["initial_disk"])==2 and d["cases"][0]["binary"]!=x["cases"][0]["binary"])
    for i,q in enumerate(d["initial_disk"]):
        require(q["error"]=="elapsed" and q["code"]==101 and not q["success"]and q["schedule"]==i and
                all(d["cases"][i][k]==q[k] for k in ("binary","cli","thread_stack")))
    for alt,y,stage,how in ((False,d,"disk_base","original"),(True,x,"disk_cover","alternative")):
        require(y["reference_count"]==20 and y["ce_gap"]<1.e-6 and y["integer_gap"]<=1400)
        require(y["missed_B"]==y["missed_C"]==(0 if alt else 2))
        require(y["mean_B_regret"]>=0 and y["mean_C_regret"]>=0 and
                (y["mean_B_regret"]==y["mean_C_regret"]==0.)==alt)
        require(len(y["cases"])==2 and len({c["binary"]for c in y["cases"]})==1)
        totals=[0,0]
        for i,(c,cold)in enumerate(zip(y["cases"],x[stage],strict=True)):
            require(c.keys()==cold.keys() and all(cold[k]==c[k]for k in c if k not in ("seconds","log")))
            require(c["test"]=="learning_fit::portfolio"and c["schedule"]==i and c["thread_stack"]==1<<25
                and c["processes"]==2 and c["code"]==0 and c["cli"]==native["baseline"][0]["cli"]
                and c["events"]==8 and len(c["phases"])==2 and c["seconds"]>0 and cold["seconds"]>0)
            parent="abstain"
            count=96
            for j,phase in enumerate(c["phases"]):
                buy=phase["proposed"]
                require(buy in ("abstain","read") and phase["parent"]==parent and phase["use_equal"] and
                        phase["recovered"] and phase["n"]==(2,5)[j] and phase["fee"]==(j^i)*256)
                require(phase["fit"]==("read"if j==0 else parent))
                require((buy!=parent) == (not j or alt) and phase["adopted"]==((not i) if j==0 else alt))
                actual=buy if phase["adopted"]else parent
                require(actual==phase["selected"])
                n=96*(buy,parent,actual).count("read")
                totals[1]+=phase["fee"]*n
                count+=n
                parent=actual
            require(c["paid"]==count and 0<=c["forwarded"]<=count)
            totals[0]+=count
        require(totals==[x[how]["orders"],x[how]["debits"]])
    close(d["mean_C"]+d["mean_C_regret"],x["mean_C"]+x["mean_C_regret"])
    close(x["mean_C"]-d["mean_C"],x["C_gain_against_parent"]-d["C_gain_against_parent"])
    require(x["alternative"]["orders"]==x["original"]["orders"]==768)


def verify():
    d,x=map(read,("owner-learn.json","coverage-learn.json"))
    sources(d)
    sources(x)
    check(d,x)
    for key in ("selected","proposed","fit","fee","recovered"):
        altered=deepcopy(x)
        for lane in ("cases","disk_cover"):
            altered[lane][1]["phases"][1][key]=None
        try:
            check(d,altered)
        except ValueError:
            continue
        raise ValueError(key)
    print("Recovered actions and spending, five negative controls, retrospective C change",x["mean_C"]-d["mean_C"])


if __name__=="__main__":
    verify()
