"""Thin fixed-panel caller for the frozen actual Stateful generator.

This new module adds complete cross-target raw-codec records, not a model,
optimizer, normalization rule, or replacement for the independent reader.
"""
from fractions import Fraction as F
import hashlib
from stateful_actual import generate_actual_two_step,canonical
from stateful_actual_records import (write_generation,write_evaluation,score_actual_tree,
                                     pair)

CONTEXTS=tuple(range(8,16))
ACTUAL_SOURCE="6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3"
PRICE=(.125,.03125,(.015625,.03125,.03125,.0625),.00390625)


def need(ok,why):
    if not ok:
        raise ValueError(why)


def _mean(tree,values):
    return sum((leaf.probability*v for leaf,v in zip(tree.leaves,values)),F(0))


def _pair_record(tree,evaluation,source_context,target_context):
    return {"schema":"stateful-actual-original-codec-cross-target-v1",
        "source_context":source_context,"target_context":target_context,
        "generation_sha256":evaluation.generation_sha256,
        "targets":[{"mode_index":m,"bytes":n,"sha256":h}
                   for m,n,h in evaluation.target_identities],
        "leaves":[{"index":i,"probability":pair(leaf.probability),
             "modal_quality":[pair(q) for q in evaluation.modal_by_leaf[i]],
             "joint_quality":pair(evaluation.joint_by_leaf[i])}
             for i,leaf in enumerate(tree.leaves)],
        "expected":{"modal_quality":[pair(_mean(tree,[row[m] for row in evaluation.modal_by_leaf]))
                                      for m in range(4)],
                    "joint_quality":pair(_mean(tree,evaluation.joint_by_leaf))},
        "raw_original_codec_quality":True,"normalized_training_proxy":False,
        "fee_in_content_pairing":False,"new_model_calls_during_rescoring":0}


def _matrix(matrix):
    result={}
    for m,name in enumerate(("text","image","audio","video","joint")):
        values=[[matrix[i][j][m] for j in range(8)] for i in range(8)]
        diagonal=sum((values[i][i] for i in range(8)),F(0))/8
        off=sum((values[i][j] for i in range(8) for j in range(8) if i!=j),F(0))/56
        independent=sum((q for row in values for q in row),F(0))/64
        need(diagonal-independent==7*(diagonal-off)/8,"Fixed eight-context identity")
        result[name]={"matrix":[[pair(q) for q in row] for row in values],
            "D_correct":pair(diagonal),"B_off_diagonal":pair(off),
            "U_independent_including_diagonal":pair(independent),
            "D_minus_B":pair(diagonal-off),"D_minus_U":pair(diagonal-independent)}
    return result


def run_actual_panel(stage,model,body,projection,embeddings,masks,target_payloads,prices,store,
                     *,progress=None):
    """One frozen before/after panel; writer owns create-only durability and failures.

    All eight actual trees are generated before any target scoring in this call.
    No context ID, target, price, or other-context output is passed to generation.
    Caller admits original input/checkpoint/source identities and calls each
    stage exactly once. A failure propagates with all already-written prefixes.
    """
    need(stage in ("before","after") and type(stage) is str,"Fixed two stage labels")
    need(tuple(embeddings.shape)==(8,4,768) and tuple(masks.shape)==(8,4),"Fixed train panel")
    need(type(target_payloads) is tuple and len(target_payloads)==8
         and all(type(row) is tuple and len(row)==4
                 and all(type(raw) is bytes for raw in row) for row in target_payloads),
         "Eight separate raw-target tuples")
    need((prices.initial,prices.transition,prices.emission,prices.stop)==PRICE,
         "Frozen external terminal-equivalent research prices")
    prices.check()
    need(callable(store.write),"Explicit complete private writer")
    if progress is None:
        progress={}
    prefix="actual/"+stage
    inventory={};total=0
    def put(name,raw):
        nonlocal total
        need(type(name) is str and type(raw) is bytes and name not in inventory,"Unique complete bytes")
        need(len(inventory)<689 and total+len(raw)<=32*1048576,"Explicit per-stage retention bound")
        store.write(prefix+"/"+name,raw)
        inventory[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        total+=len(raw)
    registry={};trees=[]
    for position,context in enumerate(CONTEXTS):
        progress.update(stage="actual-"+stage+"-generate-all",context=context,trees_complete=len(trees))
        tree=generate_actual_two_step(model,embeddings[position],masks[position],body,projection,
                                    source_profile_sha256=ACTUAL_SOURCE,shared_public=registry)
        trees.append(tree)
        write_generation(tree,lambda name,raw,c=context:put("context_%02d/"%c+name,raw))
    need(len(trees)==8 and all(t.identity==trees[0].identity for t in trees),"All eight frozen-model trees")
    matrix=[];diagonal=[]
    for i,(context,tree) in enumerate(zip(CONTEXTS,trees)):
        row=[]
        for j,target in enumerate(CONTEXTS):
            progress.update(stage="actual-"+stage+"-score-fixed-all-targets",context=context,target=target)
            value=score_actual_tree(tree,target_payloads[j],prices)
            record=_pair_record(tree,value,context,target)
            raw=canonical(record)
            need(len(raw)<=131072,"Full73-leaf pairing record bound")
            put("pairing/context_%02d/target_%02d.json"%(context,target),raw)
            row.append(tuple(_mean(tree,[q[m] for q in value.modal_by_leaf]) for m in range(4))
                       +(_mean(tree,value.joint_by_leaf),))
            if i==j:
                write_evaluation(tree,value,lambda name,raw,c=context:put("context_%02d/"%c+name,raw))
                diagonal.append({"context":context,"generation_sha256":value.generation_sha256,
                    "joint_quality":pair(_mean(tree,value.joint_by_leaf)),
                    "fee":pair(_mean(tree,value.fee_by_leaf)),
                    "net_reward":pair(_mean(tree,value.reward_by_leaf))})
        matrix.append(row)
    need(len(inventory)==688,"Eight complete78-file generations/scores and64 pairing records")
    summary={"schema":"stateful-actual-fixed-train-panel-v1","stage":stage,"contexts":list(CONTEXTS),
        "model_identity_sha256":trees[0].identity.sha256,"diagonal":diagonal,
        "pairing":_matrix(matrix),"counts":{"trees":8,"policy_nodes":72,"payloads":608,"leaves":584,
            "physical_edges":648,"leaf_target_pairs":4672,"content_matrix_cells":320,
            "raw_codec_payload_quality_calls":4864,"joint_quality_calls":4672,"target_decode_calls":256,
            "generation_phase_calls":72,"head_calls":608,"actor_calls":72},
        "all_eight_trees_precede_target_scoring":True,"CE_computed_here":False,
        "codec_quality":"Original raw decoded-byte score; not normalized training q.",
        "fees_in_content_pairing":False,"model_selection_or_update":False,
        "raw_files_before_summary":len(inventory),"raw_bytes_before_summary":total,
        "files_before_summary":inventory.copy(),
        "scope":"Same eight reused train contexts and one fixed candidate; no held-out or semantic claim."}
    put("PANEL_SUMMARY.json",canonical(summary))
    need(len(inventory)==689,"Complete fixed panel namespace")
    progress.update(stage="actual-"+stage+"-retained",trees_complete=8,files_complete=689)
    return {"stage":stage,"files":len(inventory),"bytes":total,
            "summary":inventory["PANEL_SUMMARY.json"],"model_identity_sha256":trees[0].identity.sha256}
