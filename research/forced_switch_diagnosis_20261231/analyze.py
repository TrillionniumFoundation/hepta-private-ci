"""Reaggregate retained posthoc joint states; no model forward calls."""
from pathlib import Path
import argparse
import gzip
import json
import math


def run(directory):
    root=Path(directory)
    witness=json.loads((root/"WITNESS_TRACE.json").read_text())
    with gzip.open(root/"FULL_FORCED_POSTERIORS.jsonl.gz","rt") as stream:
        rows=[json.loads(line) for line in stream]
    lost=[r for r in rows if r["category"]=="lost_to_fast"]
    statistics={}
    for model in ("base","dense64"):
        spec=witness["model_hypotheses"][model];hs,ps=spec["h"],spec["p"]
        values=dict(correct_in_116=0,nonstatic_aligned_positive=0,static_weight_over_half=0,
            p_given_static_mean=0.,p_given_nonstatic_mean=0.,h_nonstatic_mean=0.)
        for row in lost:
            state=row["actors"][model]["checkpoints"]["64"];label=row["input"]["label"]
            weights=state["hypothesis_weights"];static=state["static_weight"]
            values["correct_in_116"]+=int((row["actors"][model]["score"]>=0)==(label==1))
            values["nonstatic_aligned_positive"]+=int(label*state["nonstatic_latent_contribution"]>0)
            values["static_weight_over_half"]+=int(static>.5)
            values["p_given_static_mean"]+=sum(w*p for w,p,h in zip(weights,ps,hs) if h==0)/static/len(lost)
            values["p_given_nonstatic_mean"]+=sum(w*p for w,p,h in zip(weights,ps,hs) if h>0)/(1-static)/len(lost)
            values["h_nonstatic_mean"]+=state["mean_h"]/(1-static)/len(lost)
        statistics[model]=values
    one_flip={str(h):h*(1-h)**62 for h in (1/63,0.0200042724609375,1/16)}
    obs=witness["input"]["observations"]
    result=dict(schema="hepta.forced-switch-joint-decomposition.v1",posthoc=True,
        new_independent_samples=0,new_candidate_scores=0,model_forward_calls=0,
        lost_subset=statistics,witness_observation_counts=dict(prefix_plus=obs[:48].count("+"),
        suffix_minus=obs[48:].count("-"),total_plus=obs.count("+")),
        one_flip_path_weights=one_flip,
        one_flip_logratio_dense_to_base=math.log(one_flip[str(1/16)]/one_flip[str(0.0200042724609375)]),
        path_factor_scope="one specified latent path only; not the marginal observation likelihood",
        group_score_scope="conditional decomposition of existing posterior, not a new candidate or ablation")
    (root/"STRUCTURAL_DETAILS.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    ordered=[r for r in rows if r["category"]=="lost_to_fast" and r["input"]["mirror"]==1]
    secondary=next(r for r in ordered if r["input"]["label"]*r["actors"]["dense64"]["checkpoints"]["64"]["nonstatic_latent_contribution"]<=0)
    likelihood=next(r for r in ordered if r["input"]["prequential_log_loss"]["dense64"]<r["input"]["prequential_log_loss"]["hcsn_fast"])
    for name,value in (("SECONDARY_BRANCH_CASE.json",secondary),("NLL_TERMINAL_DISAGREEMENT.json",likelihood)):
        (root/name).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    result["secondary_branch_pair"]=secondary["input"]["pair"]
    result["nll_terminal_disagreement_pair"]=likelihood["input"]["pair"]
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("directory")
    run(parser.parse_args().directory)
