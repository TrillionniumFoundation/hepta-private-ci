"""Build distinct physical initial-state kernels without differentiating a hitting event."""
import hashlib
from pathlib import Path
import sys

import numpy as np
import torch

from speech_features import check, read, sha, write


def owned(row, role, phase="model"):
    # Fair public experiment randomization, shared across digits in one trial.
    text=f"hepta-fsdd-420-initial-codes-v2|{row['speaker']}|{row['rep']}|{phase}|{role}"
    seed=int.from_bytes(hashlib.sha256(text.encode()).digest()[:8],"big")%(2**63)
    return torch.Generator(device="cpu").manual_seed(seed)


def load_native(prior_root):
    prior_root=Path(prior_root)
    prior=prior_root/"NATIVE_ORDER_DELIVERY_PROTOCOL_V1.json"
    check(sha(prior)=="d7ba29133c7164c5f461ad98b552a99699d5f6346435f1c5fbedb78230a03c7c","Original model profile")
    protocol=read(prior);paths=read(prior_root/"LOCAL_PATHS.json")
    old=Path(paths["catalog_profile"]);base=Path(paths["base"])
    sys.path[:0]=[str(old/"source"),str(base)]
    import finite_catalog_qualification_contract_v1 as contract
    import paired_global_objective_v1 as q
    import dynamic_pair_actor_root_v1 as original
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    cp=contract.read_protocol(old/"FINITE_CATALOG_PROTOCOL_V1.json",protocol["catalog_protocol_sha256"])
    contract.verify_inputs(old/"inputs",cp)
    contract.verify_source(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",cp)
    q.verify_source(base/"TEMPORAL_SOURCE_MANIFEST_V2.json",protocol["base_source_sha256"])
    check(q.runtime_identity()==protocol["actual_local_environment"],"Exact original ROG environment")
    full=Path(paths["data"])/"MODEL_BEFORE.pt"
    check(sha(full)==protocol["full_model_file_sha256"],"Original full model file")
    raw=torch.load(full,map_location="cpu",weights_only=True)
    check(q.tensor_digest(raw)==protocol["full_model_payload_sha256"],"Original full model payload")
    entry=next(e for e in cp["ancestor_inputs"] if e["label"]=="hepta-17-32")
    m,_=load_sampled_ancestor(Path(paths["anc"]),entry)
    original.configure_last_layer_actor(m)
    m.load_state_dict(raw["state_dict"],strict=True)
    live=dict(m.named_buffers())
    check(set(live)==set(raw["all_named_buffers"]),"Frozen buffer population")
    with torch.no_grad():
        for n,b in live.items():
            b.copy_(raw["all_named_buffers"][n])
    check(original.model_identity(m)==raw["identity"],"Actual original weights")
    m.eval().requires_grad_(False)
    check(m.width==32 and m.emissions["text"].weight.shape==(80,64),"Physical state/head shape")
    return m,q


def public(spectrum):
    zero=torch.zeros
    return {"image":zero((1,3,16,16),dtype=torch.float64),"image_mask":zero((1,3,16,16),dtype=torch.float64),
            "video":zero((1,4,3,16,16),dtype=torch.float64),"video_mask":zero((1,4,3,16,16),dtype=torch.float64),
            "audio":torch.from_numpy(spectrum.copy()).reshape(1,1024),
            "audio_mask":torch.ones((1,1024),dtype=torch.float64),"tokens":zero((1,1),dtype=torch.long)}


def codebook():
    # Distinct orthogonal balanced rows of the 32-column Walsh matrix.
    rows=[[1 if ((j & i).bit_count()%2)==0 else -1 for i in range(32)] for j in range(1,11)]
    z=torch.tensor(rows,dtype=torch.float64)
    check(torch.equal(z@z.T,32*torch.eye(10,dtype=torch.float64)),"Codebook")
    return z*.75


def coded_initial(m, start, code, book):
    if code==-1:
        return start
    context=start.context+book[code:code+1]
    state=start.tensors()
    state.update(context=context,shared=context,slots=m.initial_slots(context).tanh().reshape(1,4,m.width),
                 core=m.core.initial_state(1,content=context))
    return m.state_from_tensors(state)


def transition(m, start, visible, row, rep):
    end,aux=m.advance(start,"shared",visible,core_generator=owned(row,f"physical-{rep}"))
    check(aux["kernel_log_mass"] is None,"Inference forward readout")
    feat=torch.cat((end.shared,end.slots[:,3]),dim=-1)[0]
    raw=m.outputs(end)
    head=m.emissions["text"](feat[None,:]).split((63,17),dim=-1)
    check(all(torch.equal(a,b) for a,b in zip(raw["text"],head,strict=True)),"Original two-head decoder boundary")
    return end,feat.detach(),aux["sampled_receipt"]


def extraction(args,out,protocol):
    template=args.workspace/"TEMPLATES"
    r=read(template/"COMPLETE.json")
    check(r["features_sha256"]==sha(template/"ACOUSTIC_TEMPLATES.npz") and r["case_rows_sha256"]==sha(template/"CASES.json")
          and r["input_sha256"]==protocol["data_manifest_sha256"],"Original acoustic inputs")
    with np.load(template/"ACOUSTIC_TEMPLATES.npz",allow_pickle=False) as f:
        spectra=f["features"]
    cases=read(template/"CASES.json")
    model,q=load_native(args.prior)
    book=codebook()
    feats=[];records=[]
    begin=args.shard*105;stop=begin+105
    with torch.no_grad():
        for index in range(begin,stop):
            row=cases[index];visible=public(spectra[index]);original=model.encode(visible)
            bank=[]
            for k in range(-1,10):
                start=coded_initial(model,original,k,book)
                pair=[]
                for rep in (0,1):
                    _,f,receipt=transition(model,start,visible,row,rep)
                    pair.append(f)
                    records.append({"index":index,"code":k,"core_replicate":rep,"native":receipt})
                bank.append(torch.stack(pair))
            feats.append(torch.stack(bank))
    values=torch.stack(feats)
    check(tuple(values.shape)==(105,11,2,64),"Complete cache")
    with (out/"FEATURES.pt").open("xb") as stream:
        torch.save(values,stream)
    write(out/"TRANSITIONS.json",records)
    summary={"phase":"cache","shard":args.shard,"begin":begin,"stop":stop,"actual_physical_transitions":len(records),
             "actual_origin_encodes":105,"actual_code_initial_reconstructions":1050,"original_head_identity_checked_at_each_transition":True,
             "cache_file_sha256":sha(out/"FEATURES.pt"),"transitions_sha256":sha(out/"TRANSITIONS.json"),
             "codebook_sha256":q.tensor_digest(book),"template_receipt_sha256":sha(template/"COMPLETE.json")}
    check(len(records)==2310,"Transition count")
    return summary
