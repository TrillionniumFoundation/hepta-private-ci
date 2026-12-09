"""Pinned native model, observations and four-media kernel integration for the GRID experiment."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def write(p, obj):
    with p.open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")


def load_model(prior_root):
    paths=json.loads((prior_root/"LOCAL_PATHS.json").read_bytes())
    p=prior_root/"NATIVE_ORDER_DELIVERY_PROTOCOL_V1.json"
    require(sha(p)=="d7ba29133c7164c5f461ad98b552a99699d5f6346435f1c5fbedb78230a03c7c","original model profile")
    prior=json.loads(p.read_bytes())
    cat=Path(paths["catalog_profile"])
    base=Path(paths["base"])
    sys.path[:0]=[str(cat/"source"),str(base)]
    import paired_global_objective_v1 as q
    import dynamic_pair_actor_root_v1 as source
    import finite_catalog_qualification_contract_v1 as contract
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import joint_kernel_v4 as kernel
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import observable_codec_v3 as codec
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import MODALITIES
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    protocol=contract.read_protocol(cat/"FINITE_CATALOG_PROTOCOL_V1.json",prior["catalog_protocol_sha256"])
    contract.verify_source(cat/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",protocol)
    contract.verify_inputs(cat/"inputs",protocol)
    q.verify_source(base/"TEMPORAL_SOURCE_MANIFEST_V2.json",prior["base_source_sha256"])
    require(q.runtime_identity()==prior["actual_local_environment"],"native numeric profile")
    entry=next(e for e in protocol["ancestor_inputs"] if e["label"]=="hepta-17-32")
    orig=Path(paths["data"])/"MODEL_BEFORE.pt"
    require(sha(orig)==prior["full_model_file_sha256"],"model file")
    pkt=torch.load(orig,map_location="cpu",weights_only=True)
    require(q.tensor_digest(pkt)==prior["full_model_payload_sha256"],"model tensor identity")
    m,_=load_sampled_ancestor(Path(paths["anc"]),entry)
    source.configure_last_layer_actor(m)
    m.load_state_dict(pkt["state_dict"],strict=True)
    with torch.no_grad():
        require(set(dict(m.named_buffers()))==set(pkt["all_named_buffers"]),"buffer set")
        for k,v in m.named_buffers(): v.copy_(pkt["all_named_buffers"][k])
    require(source.model_identity(m)==pkt["identity"],"model identity")
    m.eval().requires_grad_(False)
    return m,q,kernel,codec,MODALITIES


def owned(public_fingerprint, role, rep):
    # Independent roles across paths, common random numbers across alternative second actions.
    seed=int.from_bytes(hashlib.sha256(f"GRID-native-v1|{public_fingerprint}|{role}|{rep}".encode()).digest()[:8],"big")%2**63
    return torch.Generator().manual_seed(seed)


def packet(p, row, codec):
    require(sha(p)==row["sha256"],"packet digest")
    with np.load(p,allow_pickle=False) as z:
        public={"tokens":torch.as_tensor(z["public_tokens"][None],dtype=torch.long)}
        for m in ("image","audio","video"):
            v=z["public_"+m].astype(np.float64)/(1. if m=="audio" else 255.)
            public[m]=torch.from_numpy(v[None])
            public[m+"_mask"]=torch.ones_like(public[m])
        target=codec.validate_observation({m:z["target_"+m] for m in ("image","audio","video","text")})
        persisted=codec.validate_observation({"image":z["public_image"],"audio":z["persistence_audio"],
              "video":np.repeat(z["public_image"][None],4,axis=0),"text":np.array([0,0])})
    return public,target,persisted


def native_features(state):
    return torch.stack([torch.cat((state.shared,state.slots[:,i]),dim=-1)[0] for i in range(4)],dim=0)


def actor_features(state):
    return torch.cat((state.shared,state.slots.mean(1)),dim=-1)[0]


def integrated(kern, law, other):
    a,p=law
    b,r=other
    d=kern.continuous_squared_distance(a,b)
    x,y=(float(p[j]@r[j]) for j in (0,1))
    return float(np.mean([np.exp(-d/(2*h*h))*(x+(1-x)*np.exp(-1/(2*h*h)))*
                      (y+(1-y)*np.exp(-1/(2*h*h))) for h in kern.BANDWIDTHS]))


def delta(obs):
    return obs,[np.eye(n)[int(v)] for n,v in zip((63,17),obs["text"],strict=True)]


def probs(packet):
    vec=[v.detach().cpu().numpy() for v in packet["text_probabilities"]]
    return [v/v.sum() for v in vec]
