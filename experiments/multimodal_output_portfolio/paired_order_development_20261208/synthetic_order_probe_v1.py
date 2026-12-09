"""Synthetic two-token order test. One frozen native generator. No provider or natural-language claim."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import traceback


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sealed_json(path, obj):
    with Path(path).open("x", encoding="utf8") as file:
        json.dump(obj, file, sort_keys=True, indent=2, allow_nan=False)
        file.write("\n"); file.flush(); os.fsync(file.fileno())
    return sha(path)


def decode_public(blob, np, torch):
    prefix = b"HEPTA-CATALOG-TYPED-v1\x00"
    require(blob.startswith(prefix), "typed-public header")
    offset = len(prefix)
    def take(n):
        nonlocal offset
        require(0 <= n <= len(blob)-offset, "typed data overrun")
        piece = blob[offset:offset+n]; offset += n
        return piece
    def size():
        return struct.unpack(">Q", take(8))[0]
    result = {}
    for _ in range(size()):
        name, dtype, shape = json.loads(take(size()))
        raw = take(size())
        require(name not in result and dtype in ("<f8", "<i8") and len(raw) == 8*math.prod(shape), "typed fields")
        result[name] = torch.from_numpy(np.frombuffer(raw, dtype=dtype).copy().reshape(shape))
    require(offset == len(blob) and set(result) == {"tokens","image","image_mask","audio","audio_mask","video","video_mask"}, "public schema")
    return result


def main(reg, out, counts):
    import numpy as np
    import torch
    env = reg["paths"]; source = Path(env["base"]); native = Path(env["science"]); old = Path(env["oldinputs"])/"finite-catalog-qualification-v1"
    manifest = source/"TEMPORAL_SOURCE_MANIFEST_V2.json"
    require(sha(manifest)==reg["base_source_sha256"] and sha(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json")==reg["catalog_source_sha256"], "source pin")
    sys.path[:0] = [str(old/"source"),str(source)]
    import finite_catalog_qualification_contract_v1 as old_contract
    import paired_global_objective_v1 as frozen
    import dynamic_pair_actor_root_v1 as old_actor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    environment = frozen.runtime_identity()
    require(environment == reg["actual_local_environment"] and frozen.digest(environment)==reg["actual_local_environment_sha256"], "actual ROG environment pin")
    sealed_json(out/"ENVIRONMENT.json", environment)
    before_rng = torch.get_rng_state().clone()
    oldproto = old_contract.read_protocol(old/"FINITE_CATALOG_PROTOCOL_V1.json", reg["catalog_protocol_sha256"])
    old_contract.verify_source(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",oldproto)
    old_contract.verify_inputs(old/"inputs",oldproto);frozen.verify_source(manifest,reg["base_source_sha256"])
    pretrained = native/"MODEL_BEFORE.pt"
    require(sha(native/"QUALIFICATION.json")==reg["original_model_qualification_receipt_sha256"] and sha(pretrained)==reg["full_model_file_sha256"] and pretrained.stat().st_size==reg["full_model_bytes"], "full frozen-model file and original receipt")
    entry = next(x for x in oldproto["ancestor_inputs"] if x["label"]=="hepta-17-32")
    require(entry["file_sha256"]==reg["ancestor_file_sha256"] and entry["model_sha256"]==reg["ancestor_model_sha256"],"underlying ancestor pin")
    model, imported = load_sampled_ancestor(env["anc"],entry);counts["original_ancestor_loads"]+=1
    old_actor.configure_last_layer_actor(model)
    saved = torch.load(pretrained,map_location="cpu",weights_only=True)
    require(frozen.tensor_digest(saved)==reg["full_model_payload_sha256"] and saved["config"]==model.config,"full frozen-model payload")
    require(all(torch.equal(v,saved["state_dict"][k]) for k,v in model.state_dict().items() if not k.startswith(("actor.","critic.","delivery_critic."))),"base generator transfer")
    model.load_state_dict(saved["state_dict"],strict=True)
    with torch.no_grad():
        buffers = dict(model.named_buffers());require(set(buffers)==set(saved["all_named_buffers"]),"buffer names")
        for k,v in buffers.items(): v.copy_(saved["all_named_buffers"][k])
    before = old_actor.model_identity(model);require(before==saved["identity"] and before["parameters_sha256"]==reg["initial_parameter_payload_sha256"] and before["all_buffers_sha256"]==reg["initial_buffer_payload_sha256"],"complete model identity")
    require(model.width==32 and model.token_encoder.num_embeddings==128,"original width and input token vocabulary")
    require(all(p.grad is None for p in model.parameters()),"frozen gradients unexpectedly populated")
    sealed_json(out/"FROZEN_MODEL.json",{"identity":before,"import":imported})
    catdir=native/"CATALOG";catalogfile=catdir/"CATALOG.json"
    require(sha(catalogfile)==reg["original_catalog_sha256"],"original catalog identity")
    catalog=json.loads(catalogfile.read_bytes())
    require([(r["source_id"],r["subset"]) for r in catalog["cases"]]==[(s,m) for s in range(16) for m in range(1,16)],"entire original group population")
    decoded=[]
    for j,row in enumerate(catalog["cases"]):
        rel=f"CASE-{j:04d}/PUBLIC.typed.bin";raw=(catdir/rel).read_bytes();pin=digest(raw)
        require(pin==catalog["files"][rel]["sha256"]==row["public_id"] and len(raw)==catalog["files"][rel]["bytes"],"original public typed input differs")
        decoded.append(decode_public(raw,np,torch));counts["original_public_decodes"]+=1
    visible=[set(row["subset"] for row,p in zip(catalog["cases"],decoded,strict=True) if row["source_id"]==s and bool(p["tokens"].any())) for s in range(16)]
    require(len(visible[0])==8 and all(v==visible[0] for v in visible),"text-visible masks must be common across all groups")
    masks=sorted(visible[0]); groups={"train":[],"holdout":[]}; background={"train":set(),"holdout":set()}; blocked=0
    for row,p in zip(catalog["cases"],decoded,strict=True):
        sid,mask=row["source_id"],row["subset"]
        if mask not in masks:continue
        if sid<12 and mask in masks[:5]:name="train"
        elif sid>=12 and mask in masks[5:]:name="holdout"
        else:blocked+=1;continue
        bg=frozen.tensor_digest({k:v for k,v in p.items() if k!="tokens"})
        groups[name].append((sid,mask,row["case_index"],bg));background[name].add(bg)
    require([len(groups[k]) for k in ("train","holdout")]==[60,12] and blocked==56 and not(background["train"]&background["holdout"]),"split size or cross-split background alias")
    sealed_json(out/"SPLITS.json",{"masks":masks,"unique_nontext_backgrounds":{k:len(v) for k,v in background.items()},"groups":groups,"visible_embargo":blocked,"excluded_absent_text":112,"both_directions_kept_together":True})
    vectors={split:{arm:[] for arm in ("pooled","ordered")} for split in groups}
    y={split:[] for split in groups}; rows={split:[] for split in groups}
    summaries={split:[] for split in groups}; labels=((0,0),(0,1)); tokens=((1,2,6),(2,1,6))
    ownseeds=set(); (out/"PAIRS").mkdir()
    def bit_equal(x,v):
        return x.shape==v.shape and x.dtype==v.dtype and x.contiguous().numpy().tobytes()==v.contiguous().numpy().tobytes()
    def norm(x):
        return x/torch.linalg.vector_norm(x).clamp_min(1e-12)
    def save_packet(path, payload):
        with path.open("xb") as fp:
            torch.save(payload,fp);fp.flush();os.fsync(fp.fileno())
        return {"path":str(path.relative_to(out)),"bytes":path.stat().st_size,"sha256":sha(path)}
    with torch.no_grad():
        table = model.token_encoder.weight.detach()
        require(table.dtype==torch.float64 and table.device.type=="cpu" and not torch.equal(table[1],table[2]),"nondegenerate original token embeddings")
        for split, gs in groups.items():
            for sid,mask,j,bgid in gs:
                seed=int(digest(f"{reg['profile']}:core:{sid}:{mask}".encode())[:16],16)%2**63
                require(seed not in ownseeds,"cross-group RNG collision");ownseeds.add(seed)
                pair=[];cache=[]
                for orientation,seq in enumerate(tokens):
                    public={k:v for k,v in decoded[j].items() if k!="tokens"}
                    public["tokens"]=torch.tensor([seq],dtype=torch.long,device="cpu")
                    require(frozen.tensor_digest({k:v for k,v in public.items() if k!="tokens"})==bgid,"pair background changed")
                    rng=torch.Generator(device="cpu").manual_seed(seed);rb=rng.get_state().clone()
                    initial=model.encode(public);counts["native_encodes"]+=1
                    initial_digest=frozen.tensor_digest(initial.tensors());context=initial.context.detach().clone()
                    final,aux=model.advance(initial,"shared",public,core_generator=rng);counts["native_shared_transitions"]+=1
                    require(aux["kernel_log_mass"] is None and all(row["observed_global_hit_log_mass"] is None for row in aux["trace"]),"no gradient core expected")
                    outputs=model.outputs(final);counts["native_full_output_calls"]+=1
                    logits=tuple(z.detach().clone() for z in outputs["text"])
                    require([v.shape[-1] for v in logits]==[63,17],"original legal text label domain")
                    depth=torch.cat((final.shared[0],final.slots[0,3])).detach()
                    emb=tuple(norm(table[t]) for t in seq[:2]); pooled=(emb[0]+emb[1])/2
                    for arm,extra in (("pooled",(pooled,pooled)),("ordered",emb)):
                        vectors[split][arm].append(torch.cat((norm(depth),*extra)).clone())
                    full_output=[int(v[0].argmax()) for v in logits]
                    restricted=int(logits[1][0,1]>logits[1][0,0])
                    rows[split].append({"source_id":sid,"subset":mask,"orientation":orientation,"target_text":list(labels[orientation]),"native_unrestricted_text":full_output,"native_restricted_text":list(labels[restricted])})
                    y[split].append(orientation)
                    require(frozen.tensor_digest(initial.tensors())==initial_digest,"original fixed-schedule transition mutated parent")
                    pair.append({"public_tokens":public["tokens"],"native_initial_context":context,
                        "native_initial_state_sha256":initial_digest,"native_final_state_sha256":frozen.tensor_digest(final.tensors()),
                        "native_final_shared":final.shared,"native_final_slots":final.slots,"native_final_core":final.tensors()["core"],
                        "complete_native_trace":aux["trace"],"actual_raw_heads":outputs,"rng_before":rb,"rng_after":rng.get_state().clone()})
                    cache.append((context,depth,logits,rb,rng.get_state().clone()))
                a,b=cache;require(bit_equal(a[3],b[3]) and bit_equal(a[4],b[4]),"pair core innovations differ")
                pp=save_packet(out/"PAIRS"/f"source-{sid:02d}-mask-{mask:02d}.pt",{"schema":"synthetic-order-pair-v1","synthetic_token_identities":tokens,"group_original_case_index":j,"background_sha256":bgid,"core_seed":seed,"directions":pair})
                summaries[split].append({"source_id":sid,"subset":mask,"context_bit_equal":bit_equal(a[0],b[0]),
                    "context_max_absolute_difference":float((a[0]-b[0]).abs().max()),"final_content_bit_equal":bit_equal(a[1],b[1]),
                    "full_text_logits_bit_equal":all(bit_equal(x,z) for x,z in zip(a[2],b[2],strict=True)),"packet":pp})
    fit={}; metrics={};weights={}
    for arm in ("pooled","ordered"):
        X=torch.stack(vectors["train"][arm]); target=torch.tensor(y["train"],dtype=torch.float64)
        require(X.shape==(120,128) and X.dtype==torch.float64 and not X.requires_grad,"training feature shape")
        weight=torch.zeros(128,dtype=torch.float64,requires_grad=True);bias=torch.zeros((),dtype=torch.float64,requires_grad=True)
        losses=[]
        for step in range(24):
            loss=torch.nn.functional.binary_cross_entropy_with_logits(X@weight+bias,target)
            gw,gb=torch.autograd.grad(loss,(weight,bias))
            with torch.no_grad(): weight-=0.5*gw;bias-=0.5*gb
            losses.append(float(loss.detach()));counts[arm+"_probe_sgd_updates"]+=1
        fit[arm]={"losses_before_each_update":losses,"final_train_loss":float(torch.nn.functional.binary_cross_entropy_with_logits(X@weight+bias,target).detach()),"trainable_scalars":129,"steps":24,"base_neural_gradient_steps":0}
        weights[arm]=(weight.detach().clone(),bias.detach().clone());metrics[arm]={}
        with torch.no_grad():
            for split in ("train","holdout"):
                pred=(torch.stack(vectors[split][arm])@weight+bias>0).to(torch.int64).tolist()
                for row,orientation in zip(rows[split],pred,strict=True):row[arm+"_delivered_text"]=list(labels[orientation])
                metrics[arm][split]={"correct":sum(a==b for a,b in zip(pred,y[split],strict=True)),"total":len(pred),
                    "complete_pairs_both_correct":sum(pred[j:j+2]==[0,1] for j in range(0,len(pred),2))}
    for split in groups:
        for head in ("native_unrestricted_text","native_restricted_text"):
            metrics.setdefault(head,{})[split]={"correct":sum(r[head]==r["target_text"] for r in rows[split]),"total":len(rows[split])}
        require(all(r["ordered_delivered_text"] in ([0,0],[0,1]) and r["pooled_delivered_text"] in ([0,0],[0,1]) for r in rows[split]),"adapter emitted invalid text")
    require(all(p.grad is None for p in model.parameters()) and old_actor.model_identity(model)==before,"frozen ancestor changed")
    require(torch.equal(torch.get_rng_state(),before_rng) and frozen.runtime_identity()==environment,"global RNG or execution environment changed")
    require(counts==reg["expected_counts"],"native or fitting population changed")
    for key,v in rows.items(): sealed_json(out/f"{key.upper()}_DELIVERED_TEXT.json",v)
    sealed_json(out/"PAIRED_DIAGNOSTICS.json",summaries);sealed_json(out/"PROBE_FITS.json",fit)
    weightsfile=save_packet(out/"PROBE_WEIGHTS.pt",weights)
    return {"profile":reg["profile"],"status":"complete_even_if_negative","actual_counts":counts,"metrics":metrics,"pair_diagnostics":{
        k:{"pairs":len(v),"bit_equal_initial_contexts":sum(r["context_bit_equal"] for r in v),"max_context_diff":max(r["context_max_absolute_difference"] for r in v),
           "any_nonzero_context_difference_pairs":sum(r["context_max_absolute_difference"]>0 for r in v),
           "bit_equal_final_contents":sum(r["final_content_bit_equal"] for r in v),
           "bit_equal_full_text_logits":sum(r["full_text_logits_bit_equal"] for r in v)} for k,v in summaries.items()},
        "fit_weights":weightsfile,"split_manifest_sha256":sha(out/"SPLITS.json"),
        "constructed_no_training_rule":"Inspect the first token: 1 maps to [0,0], 2 maps to [0,1]; 100% by definition, not learned.",
        "direct_rule_checked_correct":sum(1 for gs in groups.values() for _ in gs for i,seq in enumerate(tokens) if (0 if seq[0]==1 else 1)==i),
        "source_model_and_buffers_unchanged":True,"original_generator_retrained":False,"old_native_text_head_replaced":False,
        "task_local_two_label_readout_writes_legal_text":True,"provider_submissions":0,"native_base_backward_or_optimizer_steps":0,
        "general_language_or_original_restoration_benefit_claimed":False}


if __name__=="__main__":
    sys.dont_write_bytecode=True
    protocol=Path(sys.argv[1]);pin=sys.argv[2];out=Path(sys.argv[3]);started=time.monotonic()
    require(sha(protocol)==pin,"protocol pin");reg=json.loads(protocol.read_bytes())
    require(sha(__file__)==reg["source_sha256"] and reg["status"]=="sealed_before_neural_run","sealed source")
    out.mkdir(exist_ok=False);counts={k:0 for k in reg["expected_counts"]}
    sealed_json(out/"CLAIM.json",{"protocol_sha256":pin,"source_sha256":sha(__file__),"exclusive_new_directory":True})
    try:
        result=main(reg,out,counts);result["elapsed_seconds_before_final_index"]=time.monotonic()-started
        result["protocol_sha256"]=pin;result["source_sha256"]=sha(__file__)
        resultpin=sealed_json(out/"RESULT.json",result)
        files=[{"path":str(p.relative_to(out)),"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(out.rglob("*")) if p.is_file()]
        indexpin=sealed_json(out/"ALL_FILES.json",{"files":files,"index_excludes_only_itself":True,"result_sha256":resultpin})
        print(json.dumps({"result_sha256":resultpin,"all_files_sha256":indexpin,"files_before_index":len(files),"role":"original native qualification; no provider","result":result},sort_keys=True))
    except BaseException as error:
        sealed_json(out/"FAILED.json",{"exception":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"completed_counts":counts,"original_failure_prefix_preserved":True})
        raise
