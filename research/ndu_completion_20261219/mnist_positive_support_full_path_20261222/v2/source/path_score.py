"""Persist independent Pstar per batch; the first qplus failure latches all later attempts."""
from fractions import Fraction
import io
import traceback
from pathlib import Path
import numpy as np
from path_law import (ARMS,NAMES,SHAPES,pstar_input,pstar_reconstruct,compile_input,
                      qplus_reconstruct,need,exact)
from score_math import COLUMNS,terminal_quality,metrics
from profile_tables import build

SEEDS=(7103,8207,9301)
EDITS={7103:-10,8207:-8,9301:-8}
COUNT=10000


def failure(ledger,phase,error,**context):
    row=dict(phase=phase,type=type(error).__name__,message=str(error),
             traceback=traceback.format_exc(),**context)
    ledger.failures.append(row)
    return row


def q_failure(ledger,error,seed,start,local_input,input_id):
    need(ledger.qplus_failure is None,"no_second_qplus_attempt")
    ledger.qplus_failure=failure(ledger,"first_qplus_failure",error,seed=seed,start=start,
        local_input=local_input,input_id=input_id,node=ledger.q_active_node)
    ledger.count("qplus_failure_events")


def decode(path,pin,names,ledger,kind):
    with ledger.phase("saved_npz_read"):
        raw=path.read_bytes()
        import hashlib
        need({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==pin,"decode_input_identity")
        ledger.count("saved_npz_read_bytes",len(raw))
    with ledger.phase("saved_npz_decode"):
        with np.load(io.BytesIO(raw),allow_pickle=False) as source:
            need(set(names)<=set(source.files),"required_saved_fields")
            data={k:source[k] for k in names}
        ledger.count(kind+"_npz_decodes");ledger.count("decoded_array_members",len(data))
        ledger.count("decoded_array_payload_bytes",sum(a.nbytes for a in data.values()))
    return data


def saved_batch(data,ids,ledger):
    n=len(ids)
    with ledger.phase("saved_array_schema"):
        need(data["id"].dtype==np.int64 and np.array_equal(data["id"],ids),"saved_input_ids")
        for name,shape in zip(NAMES,SHAPES):
            a=data[name+"_probability"]
            need(a.shape==(n,)+shape and a.dtype==np.dtype("<f8") and np.isfinite(a).all()
                 and ((a>=0)&(a<=1)).all(),"saved_probability_schema:"+name)


def batch(data,target,label,seed,start,evidence,output,emit,save_arrays,ledger,checkpoint):
    n=len(label)
    with ledger.phase("leaf_quality"):
        quality,correct,pixel=terminal_quality(data,target.astype(np.float64),label)
        costs=np.repeat(np.asarray((6080,9568,14496,11296,14496),dtype=np.float64),(10,100,100,10,100))
        reward=quality-5e-6*costs[None,:]
        need(np.isfinite(reward).all(),"finite_same_reward");ledger.count("leaf_quality_values",n*320)
    mass=np.full((2,2,n,320),np.nan,dtype=np.float64)
    support=np.zeros((2,n,320),dtype=np.bool_)
    scores=np.full((2,2,n,6),np.nan,dtype=np.float64);valid=np.zeros((2,2,n),dtype=np.bool_)
    arrays={"id":data["id"],"compiled_input":np.zeros(n,dtype=np.bool_),
            "qplus_attempted_input":np.zeros(n,dtype=np.bool_),
            "old_q_available":np.asarray([[row["q_valid"]]*n for row in evidence],dtype=np.bool_)}
    for name,shape in zip(NAMES,SHAPES):
        arrays[name+"_new_counts"]=np.full((n,)+shape,-1,dtype=np.int64)
        arrays[name+"_cache_hit"]=np.zeros((n,)+shape[:-1],dtype=np.bool_)
        arrays[name+"_cache_index"]=np.full((n,)+shape[:-1],-1,dtype=np.int16)
    records=[];pstar_persisted=False
    try:
        for b in range(n):
            checkpoint()
            nodes=pstar_input(data,b,ledger)
            span=Fraction.from_float(float(reward[b].max()))-Fraction.from_float(float(reward[b].min()))
            need(5*span<6,"same_saved_F64_reward_span_for_CE_bound")
            for ai,arm in enumerate(ARMS):
                mass[ai,0,b],support[ai,b],audit=pstar_reconstruct(nodes,arm,ledger)
                records.append(dict(seed=seed,arm=arm,c=0 if ai==0 else EDITS[seed],
                    input_id=int(data["id"][b]),batch_start=start,local_input=b,
                    old_q_available=bool(evidence[ai]["q_valid"]),cache_distinct_vectors_this_input=None,
                    **audit,saved_F64_reward_span_as_exact=exact(span),
                    CE_bound_scope="Ideal exponential CE on the same fixed leaf reward table, not library exp/log error.",
                    metric_values={"Pstar":None,"qplus":None}))
            ledger.count("Pstar_completed_inputs")
        with ledger.phase("Pstar_F64_leaf_score"):
            for ai in range(2):
                scores[ai,0]=metrics(mass[ai,0],quality,correct,pixel);valid[ai,0]=True
                ledger.count("metric_rows",n)
            ledger.count("Pstar_batches_scored")
        with ledger.phase("Pstar_durable_write_before_qplus"):
            save_arrays(output/("PSTAR_"+str(start).zfill(5)+".npz"),dict(id=data["id"],
                values=scores[:,0],valid=valid[:,0],old_q_available=arrays["old_q_available"]))
            pstar_persisted=True;ledger.count("Pstar_persisted_batches")
            ledger.count("Pstar_score_rows_persisted",2*n)
        if ledger.qplus_failure is None:
            for b in range(n):
                checkpoint()  # Root deadline/capacity failures never become optional qplus failures.
                arrays["qplus_attempted_input"][b]=True;ledger.count("qplus_attempted_inputs")
                def observe(name,position,node,hit):
                    shape=SHAPES[NAMES.index(name)]
                    arrays[name+"_new_counts"][b].reshape(-1,shape[-1])[position]=node.counts
                    arrays[name+"_cache_hit"].reshape(n,-1)[b,position]=hit
                    arrays[name+"_cache_index"].reshape(n,-1)[b,position]=node.cache_index
                try:
                    nodes,hits,cache_size=compile_input(data,b,ledger,observe)
                    arrays["compiled_input"][b]=True
                    for ai,arm in enumerate(ARMS):
                        mass[ai,1,b],audit=qplus_reconstruct(nodes,arm,support[ai,b],ledger)
                        records[2*b+ai].update(audit,cache_distinct_vectors_this_input=cache_size)
                except (OSError,MemoryError):raise
                except Exception as error:
                    q_failure(ledger,error,seed,start,b,int(data["id"][b]));break
            if ledger.qplus_failure is None:
                checkpoint()
                try:
                    with ledger.phase("qplus_F64_leaf_score"):
                        for ai in range(2):
                            scores[ai,1]=metrics(mass[ai,1],quality,correct,pixel);valid[ai,1]=True
                            ledger.count("metric_rows",n)
                        ledger.count("batches_fully_scored")
                except (OSError,MemoryError):raise
                except Exception as error:q_failure(ledger,error,seed,start,None,None)
    except BaseException as error:
        failure(ledger,"batch_root_failure",error,seed=seed,start=start);raise
    finally:
        with ledger.phase("batch_array_write"):
            arrays.update(new_values=scores,new_valid=valid)
            save_arrays(output/("BATCH_"+str(start).zfill(5)+".npz"),arrays)
            ledger.count("batch_arrays_written",len(arrays))
            ledger.count("batch_array_payload_bytes",sum(a.nbytes for a in arrays.values()))
        with ledger.phase("path_audit_write"):
            for row in records:
                ai=ARMS.index(row["arm"]);b=row["local_input"]
                row["Pstar_persisted_before_qplus"]=pstar_persisted
                row["qplus_attempted_input"]=bool(arrays["qplus_attempted_input"][b])
                row["qplus_counts_input_complete"]=bool(arrays["compiled_input"][b])
                row["qplus_profile_failed_at_record"]=ledger.qplus_failure is not None
                for li,law in enumerate(("Pstar","qplus")):
                    if valid[ai,li,b]:row["metric_values"][law]=dict(zip(COLUMNS,map(float,scores[ai,li,b])))
                row["qplus_status"]=("scored" if valid[ai,1,b] else
                    "attempted_without_complete_batch_score" if arrays["qplus_attempted_input"][b] else
                    "not_attempted_after_first_qplus_failure" if ledger.qplus_failure is not None else
                    "not_attempted_due_to_root_failure")
                emit(row);ledger.count("path_audit_rows")
    return scores,valid,arrays["old_q_available"],arrays["qplus_attempted_input"]


def run(bindings,closure,output,emit,save_json,save_arrays,ledger,checkpoint):
    root=Path(bindings["export_root"]);data_root=Path(bindings["data_root"])
    target=decode(data_root/"targets.npz",closure["data_files"]["targets.npz"],("id","target","label"),ledger,"target")
    need(target["target"].shape==(COUNT,64) and target["target"].dtype==np.float32
         and target["id"].dtype==target["label"].dtype==np.int64
         and target["label"].shape==target["id"].shape==(COUNT,)
         and np.array_equal(target["id"],np.arange(2000000,2010000)),"all_fixed_targets")
    values=np.full((3,2,2,COUNT,6),np.nan,dtype=np.float64)
    valid=np.zeros((3,2,2,COUNT),dtype=np.bool_);attempted=np.zeros((3,COUNT),dtype=np.bool_)
    old_q=np.zeros((3,2,COUNT),dtype=np.bool_)
    for si,seed in enumerate(SEEDS):
        for row in closure["evidence"][str(seed)]:
            for ai,e in enumerate(row["evidence"]):old_q[si,ai,row["start"]:row["stop"]]=e["q_valid"]
    need(old_q.sum(-1).tolist()==[[10000,9904],[10000,10000],[10000,10000]],"original_q_masks_complete")
    result={"complete":False,"Pstar_complete":False,"qplus_complete":False}
    try:
        for si,seed in enumerate(SEEDS):
            destination=output/str(seed);destination.mkdir()
            saved=closure["seeds"][str(seed)];evidence=closure["evidence"][str(seed)]
            for start,file,row in zip(range(0,COUNT,32),saved["batch_files"],evidence):
                checkpoint();stop=min(COUNT,start+32)
                need(file["start"]==row["start"]==start and file["stop"]==row["stop"]==stop
                     and file["path"]=="BATCH_"+str(start).zfill(5)+".npz","fixed_batch_order")
                ev=row["evidence"]
                need([x["arm"] for x in ev]==list(ARMS) and [x["c"] for x in ev]==[0,EDITS[seed]]
                     and all(type(x["q_valid"]) is bool for x in ev),"old_evidence_context")
                names=("id","image0","image_i","image_ti")+tuple(n+"_probability" for n in NAMES)
                data=decode(root/str(seed)/file["path"],{k:file[k] for k in ("bytes","sha256")},names,ledger,"export")
                saved_batch(data,target["id"][start:stop],ledger)
                v,ok,old,tried=batch(data,target["target"][start:stop],target["label"][start:stop],
                    seed,start,ev,destination,emit,save_arrays,ledger,checkpoint)
                need(np.array_equal(old_q[si,:,start:stop],old),"original_q_mask_unchanged")
                values[si,:,:,start:stop]=v;valid[si,:,:,start:stop]=ok;attempted[si,start:stop]=tried
        need(valid[:,:,0].all(),"Pstar_all_60000_rows")
        qcomplete=ledger.qplus_failure is None and bool(valid[:,:,1].all())
        need(qcomplete or ledger.qplus_failure is not None,"qplus_incomplete_without_failure")
        with ledger.phase("complete_group_tables"):
            tables=build(values,valid,target["label"],qplus_profile_complete=qcomplete)
            for name,table in tables.items():save_json(output/(name.upper()+".json"),table)
        result.update(complete=qcomplete,Pstar_complete=True,qplus_complete=qcomplete,
            qplus_first_failure=ledger.qplus_failure,columns=list(COLUMNS),laws=["Pstar","qplus"],
            counts={k:len(v) for k,v in tables.items()},old_q_available_counts=old_q.sum(-1).tolist(),
            new_available_counts=valid.sum(-1).tolist(),qplus_attempted_inputs=int(attempted.sum()),
            pooling="Per-input metric mean over three seeds, then paired; not CE of a seed mixture.",
            logical_route_MACs=[6080,9568,14496,11296,14496],fee=5e-6,gamma=5,
            scope="Posthoc new conditional profile on already observed MNIST; no model, training or acceptance.")
    except BaseException as error:
        failure(ledger,"whole_saved_profile_root_failure",error);raise
    finally:
        result["qplus_first_failure"]=ledger.qplus_failure
        with ledger.phase("per_input_final_write"):
            save_arrays(output/"PER_INPUT.npz",dict(values=values,valid=valid,old_q_available=old_q,
                qplus_attempted_input=attempted,id=target["id"],label=target["label"]))
            save_json(output/"SCORE_RESULT.json",result)
            if ledger.qplus_failure is not None:save_json(output/"QPLUS_FIRST_FAILURE.json",ledger.qplus_failure)
    return result
