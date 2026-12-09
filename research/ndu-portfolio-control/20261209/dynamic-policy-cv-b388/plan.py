"""Fresh fixed-parameter stopped-policy qualification population, no optimizer."""

import hashlib
import json
from pathlib import Path


def protocol():
    return json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())


def identity(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def seed(mask,replicate,purpose,particle=0,step=0):
    # Budget is absent for common innovations across budget strata; separate
    # particles and independent replicate addresses are never pooled as one.
    return int(identity([protocol()["schema"],mask,replicate,purpose,particle,step])[:16],16)%2**63


def particle(mask,replicate,index):
    return {"index":index,"actor_seeds":[seed(mask,replicate,"actor",index,t) for t in range(3)],
            "core_seeds":[seed(mask,replicate,"core",index,t) for t in range(3)],
            "emission_seed":seed(mask,replicate,"emission",index)}


def cases():
    p=protocol()
    result=[]
    for budget in p["initial_service_budgets"]:
        for mask in p["masks"]:
            for rep in range(p["replicates_per_fixed_input_and_budget"]):
                row={"initial_credits":budget,"mask":mask,"replicate":rep,"input_seed":seed(mask,-1,"input"),
                     "particles":[particle(mask,rep,i) for i in range(4)],
                     "target_seeds":[seed(mask,rep,"target",j) for j in range(2)]}
                result.append({**row,"case_id":identity(row)})
    return result


def controls():
    return [{"kind":"same_profile_three_shared_parity_pair","mask":mask,"initial_credits":190,
             "actions":["shared","shared","shared","stop"],"particle":particle(mask,0,0),
             "input_seed":seed(mask,-1,"input"),"actual_paths":2} for mask in protocol()["masks"]]+[
        {"kind":"paid_live_public_verification","mask":15,"initial_credits":190,
         "actions":actions,"particle":particle(15,100+index,0),"input_seed":seed(15,-1,"input"),"actual_paths":1}
        for index,actions in enumerate((["shared","verify","shared","stop"],["verify","shared","verify","stop"]))]
