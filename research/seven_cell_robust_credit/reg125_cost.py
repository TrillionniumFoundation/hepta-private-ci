"""Account CPU by invocation. Parent totals include their nested timers, never add them twice."""
from pathlib import Path
from reg124_freeze import data,GEN
from lineage_source import check,wire,digest
import sys


def cost(name):
    x=data("reg125_train_cpu_"+name)
    check(len(x)==8)
    out=[]
    for g,row in enumerate(x,1):
        check(row["observed_ns"]>=row["from_entry"][0]>=row["fit_all"][0]+row["update"][0])
        check(row["from_entry"][1]>=row["fit_all"][1]+row["update"][1])
        categories=[sum(row[f]["estimators"][1] for f in ("all_supervised","history","current")),
                    row["kernel"][1],row["update"][1]]
        check(sum(categories)<=row["from_entry"][1])
        bank=data("reg125_g"+str(g))
        check(bank["g"]==g)
        out.append([row["observed_ns"],row["from_entry"][1],*categories,row["rss_kib"],bank["bank"]["kernel_calls"]])
    cols=list(zip(*out,strict=True))
    return dict(process_wall_ns=sum(cols[0]),measured_cpu_ns=sum(cols[1]),
                supervised_cpu_ns=sum(cols[2]),kernel_cpu_ns=sum(cols[3]),update_cpu_ns=sum(cols[4]),
                peak_kib=max(cols[5]),kernel_calls=sum(cols[6]),steps=sum(data("reg125_g"+str(g))["steps"] for g in GEN))


if __name__=="__main__":
    sys.stdout.buffer.write(wire({k:cost(k) for k in ("p","r")}))
