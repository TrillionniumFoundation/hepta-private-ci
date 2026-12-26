"""Read and cross-check the aggregate evidence by immutable Git object, no checkout required."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from room_data import check
from site_data import read,HERE
from refresh_inventory import rebuild


def main():
    refs={k:s for line in rebuild(asof1930=True)[0].decode().splitlines()
          for s,k in [line.split("\t",1)]}
    pins={}
    def at(branch,name):
        rev=refs["research/"+branch]
        spec=f"{rev}:{name}"
        raw=subprocess.check_output(["git","--no-lazy-fetch","show",spec])
        pins[spec]=sha256(raw).hexdigest()
        return json.loads(raw)

    def cell(folder):
        return at("cell-utility-20261224-e814",f"research/cell_utility/neuro_joint/{folder}/results.json")

    mem=cell("student_memory")["evaluation"]
    memory={}
    for task,panel in mem.items():
        rows=panel["results"]
        check(all(r["attempts"]==2156 and r["complete"]==2156-sum(r[f"failure_{i}"] for i in (1,2,3))
                  for r in rows.values()),"all stages accounted for")
        memory[task]={k:rows[k]["complete"] for k in ("bits","hepta","now","lag")}
        memory[task].update((k,rows["hepta"][k]) for k in ("wrong_proposal","unauthorized"))
    tools=cell("tool_parallel")["domains"]
    parallel={}
    for name,r in tools.items():
        g=r["panels"]["gpt"]
        independent={k:v for k,v in g["results"].items() if not k.endswith("_known")}
        check(len(independent)==16 and all(q["parallel"]==0 for q in independent.values()),"independent choices")
        parallel[name]=dict(total=g["archive"]["parallel"],methods=len(independent),best=0,
                            known_hepta=g["results"]["hepta_known"]["parallel"])
    layout={}
    for name,p in cell("relay/selection")["panels"].items():
        errs={i:p["scores"][str(i)]["brier"] for i in range(8)}
        chosen=errs[p["selected"]]
        rank=1+sum(v<chosen for v in errs.values())
        check(rank==p["selected_rank"] and p["scores"]["mlp"]["brier"]<min(errs.values()),"selection ranking")
        layout[name]=dict(rank=rank,mlp=p["scores"]["mlp"]["brier"],best_ring=min(errs.values()),chosen=chosen)
    times={}
    for name,p in cell("native_edit")["report"]["measures"].items():
        times[name]={k:p["methods"][k]["cold"]["wall_ms"] for k in ("edit","reduced")}
    mixed=at("ndu-hcsn-factorial-20261224-ab77a",
          "experiments/multimodal_output_portfolio/joint_feedback_20261224/join-hard.json")
    both=mixed["evaluation"]["both"]
    delta=both["arms"]["fixed_update"]["policy"]-both["arms"]["fixed"]["policy"]
    test=both["comparisons"]["fixed_update_minus_fixed"]
    check(abs(delta-test["delta"])<1e-14 and test["win"]+test["loss"]==8,"quantized end point")
    scores=at("hcsn-hx-encoder-20261224","tools/hcsn/hx_strip_20261224/hia_score.json")
    route={}
    for width in (8,12,16):
        sub=[r for row in scores["rows"] for r in row["runs"] if r["bits"]==width]
        check(len(sub)==10 and all(x["rows"]==2264 and x["changed"]<=x["fallback"] and
              x["max_error"]<=x["max_bound"] and abs(x["raw_correct"]-x["correct"])<=x["changed"]
              for x in sub),"quantized readout")
        route[str(width)]={k:sum(x[k] for x in sub) for k in ("rows","calls","changed","fallback")}
    print(json.dumps(dict(originals=pins,memory=memory,parallel=parallel,ring=layout,cold_ms=times,
                          integer_endpoint=test,hcsn=route),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
