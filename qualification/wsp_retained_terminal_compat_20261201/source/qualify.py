"""Independent terminal-only legacy compatibility qualification; DRAFT until frozen."""
import io
import struct
import numpy as np
import data_contract as dc
import value_graph as vg
import binary64_literal49 as O
from product_layout import ProductLayout

ARMS=("KEEP","EDIT","GD128_FULL","GD128_EIGHTH","FIXED48")
ORACLE_ARMS=ARMS[1:4]

def step(work,name,n=1): work[name]=work.get(name,0)+n

def f64(value,shape):
    if (type(value) is not np.ndarray or value.dtype!=np.dtype("<f8")
            or value.shape!=shape or not value.flags.c_contiguous
            or not np.isfinite(value).all()):
        raise ValueError("finite complete C float64 frame")
    return value

def same(actual,expected):
    if actual.shape!=expected.shape or actual.dtype!=expected.dtype or actual.tobytes()!=expected.tobytes():
        raise ArithmeticError("complete binary64 word mismatch")

def word_row(row):
    return tuple(struct.unpack("<49Q",np.ascontiguousarray(row,dtype="<f8").tobytes()))

def raw_head49(rows,H):
    # This is exactly the original strict_scores prefix through raw4. No
    # clipping, sigmoid, np.exp, or terminal arithmetic is executed in Python.
    rows,H=np.asarray(rows),np.asarray(H)
    logits=np.empty((len(H),4))
    for lo in range(0,len(H),256):
        logits[lo:lo+256]=(H[lo:lo+256,None,:]*rows[None,:,:]).sum(-1)
    return logits

def head_call(head,H,world,arm,store,work,terminal,cached_raw4=None):
    if cached_raw4 is None:
        step(work,"head_calls_attempted")
        with ProductLayout("head",len(H),work) as observed_layout:
            raw4=raw_head49(head,H)
        step(work,"head_calls_returned");step(work,"head_rows_returned",len(H))
        store.arrays("RAW4_"+str(world)+"_"+arm+".npz",logits=raw4)
        observed_layout.complete()
    else:
        if (world,arm)!=(48,"KEEP"):raise ValueError("only one frozen returned raw4 cache")
        raw4=cached_raw4
        store.arrays("RAW4_"+str(world)+"_"+arm+".npz",logits=raw4)
        step(work,"cached_raw4_calls",1);step(work,"cached_raw4_rows",len(H))
    f64(raw4,(len(H),4))
    observed=terminal(raw4,world,arm)
    scores,belief,raw4=observed
    saved=store.arrays("HEAD_"+str(world)+"_"+arm+".npz",scores=scores,belief=belief,logits=raw4)
    n=len(H)
    return (f64(scores,(n,6)),f64(belief,(n,)),f64(raw4,(n,4))),saved

def run(worlds,base,heads,ctx,store,work,budget,progress,cache,terminal):
    if tuple(heads)!=ARMS or len(worlds)!=32: raise ValueError("fixed five heads and original32 worlds")
    model=ctx.NumpyPolicy(base);step(work,"parent_model_objects_created")
    prepared=[]
    # All retained semantic->H and KEEP/FIXED48 old-word gates precede any new
    # readout of the other three heads or any integer-oracle dot.
    for world in worlds:
        budget();i=world["index"];g=world["graph"];n=len(g["states"])
        progress.update(phase="semantic",world=i,arm=None)
        if i==48:
            X,H=cache["X"],cache["H"]
            semantic=dict(complete_feature_rows=n,cached_from_original_closed_prefix=True)
            step(work,"cached_semantic_calls");step(work,"cached_semantic_rows",n)
            step(work,"cached_hidden_calls");step(work,"cached_hidden_rows",n)
            store.arrays("X_"+str(i)+".npz",X=X)
            store.arrays("H_"+str(i)+".npz",H=H)
            f64(X,(n,85));f64(H,(n,49));same(H,world["H"])
        else:
            step(work,"semantic_calls_attempted")
            X,semantic=vg.semantic_inputs(ctx,g["public"],model,g["states"],budget)
            step(work,"semantic_calls_returned");step(work,"semantic_rows_returned",n)
            store.arrays("X_"+str(i)+".npz",X=X)
            f64(X,(n,85));progress["semantic"]=semantic
            progress["phase"]="hidden";step(work,"hidden_calls_attempted")
            with ProductLayout("hidden",n,work) as observed_layout:H=vg.strict_hidden(base,X)
            step(work,"hidden_calls_returned");step(work,"hidden_rows_returned",n)
            store.arrays("H_"+str(i)+".npz",H=H)
            observed_layout.complete()
            f64(H,(n,49));same(H,world["H"])
        step(work,"old_H_worlds_word_equal")
        returned={}
        for arm in ("KEEP","FIXED48"):
            progress.update(phase="old_head_barrier",arm=arm)
            observed,_=head_call(heads[arm],H,i,arm,store,work,terminal,
                cache["raw4"] if (i,arm)==(48,"KEEP") else None)
            for actual,old in zip(observed,world["old_scores"][arm]): same(actual,old)
            returned[arm]=observed
            step(work,"old_head_worlds_word_equal")
        for column in (0,4,5): same(returned["FIXED48"][0][:,column],returned["KEEP"][0][:,column])
        same(returned["FIXED48"][2][:,3],returned["KEEP"][2][:,3])
        prepared.append(dict(index=i,H=H,keep=returned["KEEP"]))
        store.json("BASELINE_"+str(i)+".json",dict(world=i,rows=n,semantic=semantic,
            actual_H_words_equal=True,KEEP_raw4_belief_six_equal=True,
            FIXED48_raw4_belief_six_equal=True,mutable_heads_not_used_for_reference=True))
        budget()
    if (work.get("old_H_worlds_word_equal")!=32 or work.get("old_head_worlds_word_equal")!=64
            or work.get("hidden_rows_returned")!=14107 or work.get("cached_hidden_rows")!=306):
        raise ValueError("all32 original encoder/old-head barrier")
    store.json("ALL32_BASELINE_BARRIER.json",dict(complete=True,worlds=32,rows=14413,
        new_semantic_calls=31,new_hidden_calls=31,new_raw4_calls=63,
        cached_semantic_calls=1,cached_hidden_calls=1,cached_raw4_calls=1,new_native_terminal_frames=64,
        fresh_worlds=0,DP_calls=0,no_arbitrary_new_state_parity_proof=True))
    q={arm:tuple(O.prepare49(word_row(heads[arm][j])) for j in range(3)) for arm in ORACLE_ARMS}
    step(work,"oracle_Q49_preparations",9)
    for world in prepared:
        i,H,keep=world["index"],world["H"],world["keep"];n=len(H)
        hp=[O.prepare49(word_row(row)) for row in H]
        step(work,"oracle_H49_preparations",n)
        for arm in ORACLE_ARMS:
            budget();progress.update(phase="new_head_formula",world=i,arm=arm)
            observed,_=head_call(heads[arm],H,i,arm,store,work,terminal)
            scores,belief,raw4=observed
            same(raw4[:,3],keep[2][:,3]);same(belief,keep[1])
            for column in (0,4,5): same(scores[:,column],keep[0][:,column])
            for j in range(3): same(scores[:,j+1],raw4[:,j])
            for lo in range(0,n,32):
                returned=[]
                progress["oracle_chunk"]=dict(lo=lo,returned=returned)
                try:
                    for row in range(lo,min(lo+32,n)):
                        for channel in range(3):
                            step(work,"oracle_dot_attempts")
                            try: word=O.dot49_prepared(hp[row],q[arm][channel])
                            except O.OracleError as exc:
                                prefix=exc.prefix
                                for key in ("multiplications_attempted","multiplications_completed","additions_attempted","additions_completed"):
                                    step(work,"oracle_"+key,prefix.get(key,0))
                                progress["failed_oracle_primitive"]=dict(code=exc.code,details=exc.details,prefix=prefix,row=row,channel=channel)
                                raise
                            step(work,"oracle_dots_returned")
                            for key in ("multiplications_attempted","multiplications_completed","additions_attempted","additions_completed"):
                                step(work,"oracle_"+key,49)
                            actual=struct.unpack("<Q",struct.pack("<d",float(raw4[row,channel])))[0]
                            returned.append(dict(row=row,channel=channel,oracle=format(word,"016x"),actual=format(actual,"016x")))
                            if word!=actual:
                                raise ArithmeticError("literal49 formula differs from actual original reduction")
                except BaseException:
                    store.append("ORACLE_RETURNED.jsonl",dict(world=i,arm=arm,lo=lo,status="FAILED_PREFIX",returned=returned,
                        failed_primitive=progress.get("failed_oracle_primitive")))
                    raise
                store.append("ORACLE_RETURNED.jsonl",dict(world=i,arm=arm,lo=lo,status="COMPLETE_CHUNK",returned=returned))
                progress.pop("oracle_chunk",None)
                budget()
            step(work,"other_head_worlds_formula_equal")
    expected=dict(semantic_calls_returned=31,semantic_rows_returned=14107,
        hidden_calls_returned=31,hidden_rows_returned=14107,head_calls_returned=159,
        head_rows_returned=71759,cached_semantic_calls=1,cached_semantic_rows=306,
        cached_hidden_calls=1,cached_hidden_rows=306,cached_raw4_calls=1,cached_raw4_rows=306,
        native_cli_attempts=160,native_cli_records_returned=160,native_frames_word_checked=160,
        native_complete_response_frames_observed=160,native_complete_response_rows_observed=72065,
        native_exp_rows_returned=72065,native_source_RN_FMA_returned=648585,
        native_source_r_squared_products_returned=72065,
        native_downstream_RN_operations_returned=432390,native_trace_words_returned=1369235,old_H_worlds_word_equal=32,old_head_worlds_word_equal=64,
        other_head_worlds_formula_equal=96,oracle_Q49_preparations=9,
        oracle_H49_preparations=14413,oracle_dots_returned=129717,
        oracle_multiplications_completed=6356133,oracle_additions_completed=6356133)
    if any(work.get(k)!=v for k,v in expected.items()): raise ValueError("complete fixed qualification census")
    if any(vg.WORK[k] for k in ("own_graphs","complete_policy_DPs","own_optimal_DPs")):
        raise ValueError("forbidden graph/DP work")
    budget();progress.update(phase="COMPLETE")
    return dict(status="COMPLETE",worlds=32,rows=14413,arms=list(ARMS),
        reference_scope="Composed retained32: one authenticated prior X/H/raw4 cache,31 new NumPy semantic/H,159 new NumPy raw4 heads,160 existing Rust trace19 frames;64 old complete frame barriers and96 RN49 formula barriers.",
        all_original_retained_word_barriers=True,formula_oracle_dots=129717,
        arbitrary_new_state_exact_equivalence_proved=False,
        quality_or_adoption_authority=False,production_adoption=False,
        new_entropy_calls=0,new_graphs=0,policy_DP_calls=0,optimizer_calls=0)
