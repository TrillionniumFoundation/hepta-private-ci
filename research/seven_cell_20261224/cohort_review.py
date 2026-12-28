"""Re-evaluate each registered condition from integer station-month sums."""
from collections import Counter
import gzip
import json

from cohort_fit import ARMS,TARGETS
from cohort_score import PIN
from lag_native import P
from room_data import check,digest,encode
from site_data import HERE,read


def collect(rows):
    total=[0,0,0]+[[0]*10 for _ in range(4)]
    for r in rows:
        n,known,high=r[:3]
        check(0<=high<=known<=n and len(r)==7 and all(len(x)==10 for x in r[3:]),"record")
        for j in range(10):
            b,c,g,l=(x[j] for x in r[3:])
            check(all(type(v) is int for v in (b,c,g,l)) and
                  0<=b<=known*P*P and 2*n-known<=c<=2*n and 0<=l<=g+l<=known
                  and 0<=g<=2*n-r[4][0] and l<=2*n-c and g-l==c-r[4][0],
                  "integer score and paired gains")
            for h in range(3,7):
                total[h][j]+=r[h][j]
        for h in range(3):
            total[h]+=r[h]
        check(r[5][0]==r[6][0]==0,"self comparison")
    return total


def compare(rows,j):
    total=collect(rows)
    w=sum(r[3][0]<r[3][j] and r[4][0]<r[4][j] for r in rows)
    return dict(brier=total[3][j]/(P**2*total[1]),reads=total[4][j],corrected=total[5][j],
                lost=total[6][j],saved=total[4][j]-total[4][0],joint=w,
                brier_wins=sum(r[3][0]<r[3][j] for r in rows),
                read_wins=sum(r[4][0]<r[4][j] for r in rows),
                registered=bool(w>=9 and total[3][0]<total[3][j] and total[4][0]<total[4][j]))


def run():
    freeze=read(HERE/"cohort_freeze.json")
    check(digest(encode(freeze))==PIN and freeze["rows"]==48*10199 and
          set(freeze["records"])==set(TARGETS),"frozen forecasts")
    tasks={}
    passed=Counter()
    measurements=0
    families={"local_transfer":("local_parent","local"),
              "increment_over_same_donors":("direction","resolution","outside_parent")}
    for task in TARGETS:
        raw=gzip.decompress((HERE/("cohort_"+task+".json.gz")).read_bytes())
        data=json.loads(raw)
        check(data["arms"]==list(ARMS) and data["task"]==task and data["freeze"]==PIN and
              set(data["sites"])==set(freeze["records"][task]["records"]) and len(data["sites"])==12,
              "complete task")
        sites={}
        for station,d in data["sites"].items():
            record=collect(d.values())
            check(len(d)==14 and record[0]==10199,"complete months")
            sites[station]=record
        rows=list(sites.values())
        total=collect(rows)
        measurements+=sum(total[4])
        comparison={name:compare(rows,j) for j,name in enumerate(ARMS)}
        decision={family:all(comparison[c]["registered"] for c in controls)
                  for family,controls in families.items()}
        passed.update(decision)
        tasks[task]=dict(panel_sha256=digest(raw),starts=total[0],known=total[1],positive=total[2],
                         comparison=comparison,decision=decision,
                         delta_vs_local={k:r[4][4]-r[4][0] for k,r in sites.items()})
    return dict(actual_preads=measurements,forecasts=freeze["rows"]*len(ARMS),tasks=tasks,
                successful_tasks=dict(passed),criteria={k:v>=3 for k,v in passed.items()},
                native_calls=sum(freeze["native"]["calls"].values())+freeze["cohort"]["calls"],
                upload_bytes_per_partition=4*12*448,received_bytes_per_partition=4*12*896)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
