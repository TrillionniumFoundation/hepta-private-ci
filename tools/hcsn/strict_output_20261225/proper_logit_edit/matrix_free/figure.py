"""Observed process time and memory; capped runs are explicitly marked."""
import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


def draw(result, output):
    if not result["complete"]:
        raise ValueError("complete panel required")
    rows=result["records"]
    fig,(time_axis,memory_axis)=plt.subplots(1,2,figsize=(12.8,6.8),gridspec_kw={"width_ratios":[1.8,1]})
    dense_color,mf_color,large_color="#c46b31","#2166ac","#208a81"
    labels=[]
    points=[]
    for index,dense in enumerate([row for row in rows if row["case"]["method"]=="dense"]):
        case=dense["case"]
        other=next(row for row in rows if row["case"]==dict(case,method="matrix_free"))
        dt,mt=dense["process_wall_seconds"],other["process_wall_seconds"]
        capped=not dense["result"]["audit"]["converged"]
        time_axis.plot([dt,mt],[index,index],color="#aaaaaa",lw=1.3,zorder=1)
        time_axis.scatter(dt,index,c=dense_color,s=48,marker="^" if capped else "o",zorder=3)
        time_axis.scatter(mt,index,c=mf_color,s=45,marker="o",zorder=3)
        labels.append(f"Speaker {case['speaker']}  |  {'protected' if case['protected'] else 'unprotected'}  |  {case['level']}")
        points.append(dict(condition=case,dense_process_seconds=dt,mf_process_seconds=mt,dense_capped=capped))
    time_axis.set_yticks(range(len(labels)),labels,fontsize=8.5)
    time_axis.invert_yaxis()
    time_axis.set_xscale("log")
    time_axis.set_xlabel("Complete process wall time (seconds, log scale)")
    time_axis.set_title("Five-shot: matched conditions",fontweight="bold",loc="left")
    time_axis.grid(axis="x",alpha=.18)
    time_axis.legend(handles=[Line2D([],[],marker="o",color=dense_color,lw=0,label="Dense: converged"),
                             Line2D([],[],marker="^",color=dense_color,lw=0,label="Dense: solve cap"),
                             Line2D([],[],marker="o",color=mf_color,lw=0,label="Matrix free: converged")],
                     loc="lower right",fontsize=8)
    rng=np.random.default_rng(20261225)
    memory=[]
    for index,(shots,method,color,label) in enumerate([(5,"dense",dense_color,"Dense\n5-shot"),
        (5,"matrix_free",mf_color,"Matrix free\n5-shot"),(20,"matrix_free",large_color,"Matrix free\n20-shot")]):
        chosen=[row for row in rows if row["case"]["shots"]==shots and row["case"]["method"]==method]
        values=[]
        for row in chosen:
            value=row["result"]["memory"]["peak_process_rss_bytes"]/1048576
            values.append(value)
            capped=not row["result"]["audit"]["converged"]
            memory_axis.scatter(index+rng.uniform(-.1,.1),value,c=color,s=37,marker="^" if capped else "o",alpha=.8)
            memory.append(dict(condition=row["case"],peak_process_rss_mib=value,capped=capped))
        memory_axis.plot([index-.17,index+.17],[np.median(values)]*2,color="black",lw=2)
    memory_axis.set_xticks(range(3),["Dense\n5-shot","Matrix free\n5-shot","Matrix free\n20-shot"],fontsize=9)
    memory_axis.set_ylabel("Peak process RSS (MiB)")
    memory_axis.set_title("Fresh process memory",fontweight="bold",loc="left")
    memory_axis.grid(axis="y",alpha=.18)
    for axis in (time_axis,memory_axis):
        axis.spines[["top","right"]].set_visible(False)
    fig.suptitle("Protected robust-logit editing: measured scale behavior",fontsize=15,fontweight="bold",y=.98)
    fig.text(.025,.025,"Triangles mark exhausted solver budgets, not time to convergence. RSS includes imports, inputs, factors, solve and evaluation.\nDense 20-shot was outside its declared profile and was not run; all timings are CPU4 with one numerical thread.",fontsize=9,color="#444444")
    fig.tight_layout(rect=(0,.09,1,.94))
    output=Path(output)
    fig.savefig(output.with_suffix(".png"),dpi=170)
    fig.savefig(output.with_suffix(".svg"))
    output.with_suffix(".json").write_text(json.dumps(dict(time_pairs=points,memory=memory),indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--result",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args();path=Path(args.result);raw=path.read_bytes()
    if path.suffix==".gz":raw=gzip.decompress(raw)
    draw(json.loads(raw),args.output)
