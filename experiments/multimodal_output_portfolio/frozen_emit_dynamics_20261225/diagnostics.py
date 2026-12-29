"""Physical expectations and an additive moment-space causal decomposition."""
import math
import numpy as np
from settings import ETA,PRICE


def quality_metrics(tree,objective):
    correct=np.zeros(len(tree.observed)); image=np.zeros_like(correct); work=np.zeros_like(correct)
    for path,node in tree.nodes.items():
        mass=np.exp(node.log_reach+node.log_policy[:,0])
        leaf=objective.leaves[path]
        correct+=mass*np.sum(leaf.law.probabilities*leaf.target_probability,axis=1)
        image+=mass*np.sum(leaf.law.probabilities*(1-leaf.mse),axis=1)
        work+=mass*(4+18*len(path))
    return {"mean_token_accuracy":float(correct.mean()),"mean_image_quality":float(image.mean()),
            "mean_gross_reward":float((.5*correct+.5*image).mean()),
            "mean_net_reward":float((.5*correct+.5*image-PRICE*work).mean())}


def decomposition(anchor_paths,candidate_paths):
    key=lambda row:(row["context"],tuple(tuple(x) for x in row["path"]))
    before={key(row):row for row in anchor_paths};after={key(row):row for row in candidate_paths}
    if len(before)!=len(anchor_paths) or set(before)!=set(after):
        raise ValueError("Identical complete context/path keys are required")
    n=len({key[0] for key in before})
    if not n:
        raise ValueError("A complete nonempty context cohort is required")
    original=[];updated=[];generation=[];law=[]
    for identity,old in before.items():
        new=after[identity]
        if old["work_units"]!=new["work_units"] or old["cost"]!=new["cost"]:
            raise ValueError("The causal comparison cannot silently change path tariffs")
        a0=math.exp(-ETA*old["external_net_terminal_ce"])
        a1=math.exp(-ETA*new["external_net_terminal_ce"])
        p0,p1=old["mass"],new["mass"]
        original.append(p0*a0);updated.append(p1*a1)
        generation.append(p0*(a1-a0));law.append((p1-p0)*a1)
    z0,z1=math.fsum(original)/n,math.fsum(updated)/n
    first,second=math.fsum(generation)/n,math.fsum(law)/n
    return {"anchor_moment":z0,"candidate_moment":z1,
            "moment_difference":z1-z0,"fixed_anchor_path_mass_output_term":first,
            "path_mass_change_term":second,"algebra_residual":(z1-z0)-(first+second),
            "scope":"finite stored-law diagnostic; terms are exponential moments, not CE gains",
            "deployed_oracle_policy":False}
