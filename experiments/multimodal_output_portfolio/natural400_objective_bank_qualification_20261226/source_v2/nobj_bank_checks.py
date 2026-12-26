"""All original sixteen observations; every target follows both full generations."""
from collections import Counter
import struct
import numpy as np
import natural400_bank as original_bank
import natural400_core as core
import natural400_terminal as terminal
import natural400_objective as objective
from nobj_matrix import C_CASES

def promotion_reference(m,batch):
    blocks=[];passed=True
    for row,index in enumerate(batch.indices):
        raw=m.embeddings[index]
        if len(raw)!=12288:raise ValueError("Retained original F32 embedding extent")
        promoted=[]
        for offset in range(0,12288,4):
            m.arithmetic("scalar_promotion_attempted")
            promoted.append(struct.pack("<d",struct.unpack_from("<f",raw,offset)[0]))
            m.arithmetic("scalar_promotion_returned")
        expected=b"".join(promoted)
        actual=batch.embedding[row].tobytes(order="C")
        ok=actual==expected
        blocks.append({"index":index,"source_f32le":raw,"expected_promoted_f64le":expected,
                       "actual_embedding":batch.embedding[row],"passed":ok})
        passed=passed and ok
    return blocks,passed

def run(m,patch,fixture,shared,adapter,bank_root):
    m.phase="C";m.case=C_CASES[0]
    holder={}
    def construct():
        value=original_bank.Bank(bank_root,retain=m.bank_retainer());holder["bank"]=value
        return {"root":str(value.root),"manifest":value.manifest,
            "target_reads":value.target_reads,"retained_manifest_identity":original_bank.BANK_SHA}
    created=m.call("bank_construct",construct)
    bank=holder["bank"];patch.bind_bank(bank)
    m.finish_case("C",C_CASES[0],created,
        created["target_reads"]==0 and bank.manifest["actual_forward_count"]==64
        and len(bank.manifest["packets"])==16 and bank.manifest["first12_synthetic_rows_used"]==0)
    batches={}
    for split,case in (("train",C_CASES[1]),("eval",C_CASES[2])):
        m.case=case;batch=bank.observations(split);batches[split]=batch
        m.keep(split+"_observations",batch)
        expected=tuple(range(8,16)) if split=="train" else tuple(range(8))
        rows,ok=promotion_reference(m,batch)
        m.finish_case("C",case,{"promotion_reference_returns":rows,
            "indices":batch.indices,"new_foundation_calls":0,"original_encoder_forward_returns_bound":32,
            "eval_is_already_exposed":True,"development_input_qualification_only":True},
            ok and batch.indices==expected and bank.target_reads==0)
    trees={}
    for split in ("train","eval"):
        batch=batches[split]
        trees[split]=core.forward(shared["owner"],batch.embedding,batch.packets,fixture["kernel"],static=True)
        m.keep(split+"_actual_static_tree",trees[split])
    m.refuse("C",C_CASES[3],lambda:bank.reward_targets(batches["train"],
        generation_tree=trees["train"],emissions={}),phrase="Complete target-free generation",
        after=lambda:{"actual_target_reads":bank.target_reads})
    emissions={}
    for split in ("train","eval"):
        emissions[split]=core.emit_all(trees[split]);m.keep(split+"_actual_complete_emissions",emissions[split])
    m.refuse("C",C_CASES[4],lambda:bank.reward_targets(batches["train"],
        generation_tree=trees["eval"],emissions=emissions["eval"]),
        phrase="Complete target-free generation",after=lambda:{"actual_target_reads":bank.target_reads})
    incomplete=dict(emissions["train"]);rows=list(incomplete[()])
    row=dict(rows[0]);row["payloads"]=row["payloads"][:3];rows[0]=row;incomplete[()]=tuple(rows)
    m.refuse("C",C_CASES[5],lambda:bank.reward_targets(batches["train"],
        generation_tree=trees["train"],emissions=incomplete),
        phrase="Actual target-free four-modality emission",after=lambda:{"actual_target_reads":bank.target_reads})
    pre_requests=[row for row in m.bank_events if row.get("kind")=="reward-target"]
    pre={"both_complete_generation_captures":True,"tree_identities":{k:v.identity for k,v in trees.items()},
         "target_reads":bank.target_reads,"reward_target_request_or_return_events":len(pre_requests)}
    m.keep("bank_before_first_target",pre)
    if bank.target_reads!=0 or pre_requests:raise AssertionError("Target was read before complete generation admission")
    m.target_read_enabled=True
    scored={};values={};target_rows={}
    for split in ("train","eval"):
        target_rows[split]=bank.reward_targets(batches[split],generation_tree=trees[split],emissions=emissions[split])
        m.keep(split+"_returned_original_targets",target_rows[split])
        scored[split]=terminal.score_tree(trees[split],emissions[split],target_rows[split])
        m.keep(split+"_actual_hard_scores",scored[split])
        values[split]=objective.evaluate_actual(trees[split],scored[split],adapter,retain_c0=m.c0_retainer())
        m.keep(split+"_actual_static_objective",values[split])
    read_events=[r for r in m.bank_events if r.get("operation")=="bank_read" and r.get("phase")=="returned"]
    kinds=Counter(r["kind"] for r in read_events)
    expected={"observation":64,"embedding":16,"encoder-record":64,"encoder-vectors":64,"reward-target":64}
    comparison={split:abs(value.recursive_ndu-value.external_ce) for split,value in values.items()}
    m.finish_case("C",C_CASES[6],{"before":pre,"actual_read_counts":dict(kinds),
        "static_ce_equality_errors":comparison,"development_only":True,"natural_success_claimed":False},
        dict(kinds)==expected and bank.target_reads==64
        and all(value<=2e-12 for value in comparison.values())
        and all(value.metrics["c0_forward_batch_calls"]==0 for value in values.values()))
    post=bank.postcheck();m.keep("complete_bank_postcheck",post)
    rereads=sum(r["operation"]=="bank_postcheck" and r["phase"]=="returned" for r in m.bank_events)
    m.finish_case("C",C_CASES[7],{"postcheck":post,"actual_postcheck_returned_reads":rereads,
        "source_read_formula":{"pre_postcheck_reads":273,"postcheck_reads":1+post["used_files"]}},
        post["target_reads"]==64 and post["new_foundation_forwards"]==0
        and post["observed16_previously_exposed"] is True and rereads==1+post["used_files"])
    return {"complete_splits":("train","eval"),"actual_bank_read_counts":dict(kinds),
        "actual_postcheck":post,"original_target_reads":bank.target_reads,
        "new_foundation_calls":0,"promotion_words":sum(b.embedding.size for b in batches.values()),
        "independent_promotion_word_checks":m.ops.get("scalar_promotion_returned",0),
        "static_values":{k:{"recursive_ndu":v.recursive_ndu,"external_ce":v.external_ce} for k,v in values.items()},
        "development_dataflow_only":True,"all_16_were_previously_exposed":True}
