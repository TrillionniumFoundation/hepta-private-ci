"""One original collect/six evaluation from already bound feature caches.

The outer owner authenticates the original functions/model and paired cache/index
identities, including the current trunk. Required cache_binding carries the sealed
index/feature pins and receipt SHA; it does not authenticate its own caller.
This helper calls no encoder on its owned
path. The synchronous sink must be source-bound and serialization-only; arbitrary
Python callbacks are not sandboxed. All original metric arrays are retained.
"""
import hashlib
import math
import random
import time
from types import FunctionType, MethodType
import numpy as np
import feature_cache as C

PAIRS=(("it",0,2),("ti",2,0),("ia",0,1),("ai",1,0),("at",1,2),("ta",2,1))
MAX_SCORE_ENTRIES=100_000_000


def bump(work,key,count=1):
    work[key]=work.get(key,0)+count


def state_words(value,torch,work):
    if not isinstance(value,torch.Tensor) or value.dtype!=torch.float32:
        raise ValueError("complete original F32 state")
    source=value.detach().cpu().contiguous().numpy()
    if source.dtype!=np.dtype("<f4") or not np.isfinite(source).all():
        raise ValueError("complete finite little-endian F32 state")
    result=np.array(source,dtype="<f4",order="C",copy=True)
    if result.tobytes()!=source.tobytes():raise ValueError("state word copy")
    result.flags.writeable=False
    bump(work,"state_words_copied",result.size)
    return result


def same_state(model,saved,torch,work):
    state=model.state_dict()
    return set(state)==set(saved) and all(tuple(state[k].shape)==v.shape
        and state_words(state[k],torch,work).tobytes()==v.tobytes() for k,v in saved.items())


def collect_source_namespace(function,namespace,torch):
    """Admit plain collect or one actual runtime torch.no_grad wrapper.

    The source-bound outer loader still authenticates the original body and
    decorator AST. This check authenticates that a wrapper is the same runtime
    mechanism, closes over that namespace's function, and uses no_grad.clone.
    It never unwraps the invoked function or admits arbitrary Python decorators.
    """
    if type(function)is not FunctionType:
        raise ValueError("original collect function")
    if function.__globals__ is namespace:
        if hasattr(function,"__wrapped__"):
            raise ValueError("plain collect cannot hide a wrapper chain")
        return "plain_original_function"
    def reference_body():pass
    reference=torch.no_grad()(reference_body)
    if (type(reference)is not FunctionType
            or function.__code__ is not reference.__code__
            or function.__globals__ is not reference.__globals__
            or function.__code__.co_freevars!=reference.__code__.co_freevars
            or set(reference.__code__.co_freevars)!={"ctx_factory","func"}
            or len(reference.__code__.co_freevars)!=2
            or function.__closure__ is None or reference.__closure__ is None):
        raise ValueError("only one original torch.no_grad collect wrapper")
    actual=dict(zip(function.__code__.co_freevars,
                    (cell.cell_contents for cell in function.__closure__)))
    expected=dict(zip(reference.__code__.co_freevars,
                      (cell.cell_contents for cell in reference.__closure__)))
    body=actual["func"];factory=actual["ctx_factory"];reference_factory=expected["ctx_factory"]
    if (type(body)is not FunctionType or body.__globals__ is not namespace
            or hasattr(body,"__wrapped__") or getattr(function,"__wrapped__",None)is not body
            or type(factory)is not MethodType or type(reference_factory)is not MethodType
            or factory.__func__ is not reference_factory.__func__
            or type(factory.__self__)is not torch.no_grad
            or type(reference_factory.__self__)is not torch.no_grad):
        raise ValueError("source namespace and exact no_grad clone binding")
    return "single_original_torch_no_grad_wrapper"


def evaluate_cached(model,namespace,sets,features,*,cache_binding,work,prefix,emit,budget):
    import torch
    if work or prefix or not isinstance(namespace,dict):
        raise ValueError("fresh isolated cached-evaluation phase")
    functions={k:namespace.get(k) for k in ("collect","rank","six","chunks")}
    if any(not callable(f) for f in functions.values()) or any(
            type(functions[k])is not FunctionType or functions[k].__globals__ is not namespace
            for k in ("rank","six")):
        raise ValueError("original rank/six shared source namespace")
    collect_namespace_contract=collect_source_namespace(functions["collect"],namespace,torch)
    if len(sets)!=3 or len(features)!=3:
        raise ValueError("three independently indexed original views")
    indices=[C.index_view(x,torch).copy() for x in sets]
    lengths=[len(x) for x in indices]
    if (any(not 1<=n<=65536 for n in lengths) or lengths[1]!=lengths[2]
            or lengths[1] not in (lengths[0],5*lengths[0])):
        raise ValueError("original one-to-one or one-to-five paired view extents")
    if any(len(np.unique(x))!=len(x) or np.any(x<0) or np.any(x>=40000) for x in indices):
        raise ValueError("unique bounded original indices per view")
    if any(not isinstance(a,np.ndarray) or a.dtype!=np.dtype("<f4")
            or a.shape!=(n,64) or not np.isfinite(a).all() for a,n in zip(features,lengths)):
        raise ValueError("complete finite F32 feature cache per original index row")
    score_entries=sum(lengths[i]*lengths[j] for _role,i,j in PAIRS)
    if score_entries>MAX_SCORE_ENTRIES:
        raise ValueError("bounded complete six-direction score extent")
    index_pins=[C.identity(x) for x in indices]
    feature_pins=[C.identity(x) for x in features]
    if type(cache_binding)is not dict or set(cache_binding)!={"indices","features","receipt_sha256"}:
        raise ValueError("complete outer-authenticated sealed cache binding")
    receipt_sha=cache_binding["receipt_sha256"]
    if type(receipt_sha)is not str or len(receipt_sha)!=64 or any(c not in "0123456789abcdef" for c in receipt_sha):
        raise ValueError("complete sealed cache receipt SHA256")
    for family,actual in (("indices",index_pins),("features",feature_pins)):
        records=cache_binding[family]
        if type(records)is not list or len(records)!=3:
            raise ValueError("three sealed cache "+family+" identities")
        for record,observed in zip(records,actual):
            if (type(record)is not dict or set(record)!={"shape","dtype","bytes","sha256"}
                    or type(record["shape"])is not list or any(type(n)is not int for n in record["shape"])
                    or type(record["bytes"])is not int or record!=observed):
                raise ValueError("sealed cache "+family+" word/order binding differs")
    params=dict(model.named_parameters());buffers=dict(model.named_buffers())
    if len(params)!=17 or len(buffers)!=13 or set(model.state_dict())!=set(params)|set(buffers):
        raise ValueError("original17 Parameters/13 buffers/30 state contract")
    if any(p.grad is not None for p in params.values()):
        raise ValueError("original gradient slots must be None")
    if (tuple(model.center.shape)!=(3,64) or model.center.dtype!=torch.float32
            or len(model.head)!=3 or any(tuple(h.weight.shape)!=(16,64)
                or h.weight.dtype!=torch.float32 or h.bias is not None for h in model.head)):
        raise ValueError("original bias-free three64-to16 heads and3x64 center")
    if any(t.device!=model.center.device for t in model.state_dict().values()):
        raise ValueError("one original model device")
    if any(m._forward_pre_hooks or m._forward_hooks for m in model.modules()):
        raise ValueError("original unhooked forward path")
    if torch.is_autocast_enabled("cpu") or torch.is_autocast_enabled("cuda"):
        raise ValueError("original F32 no-autocast evaluation")
    start_cpu,start_wall=time.process_time(),time.monotonic()
    work.update(complete=False,collect_namespace_contract=collect_namespace_contract,
        collect_calls_attempted=0,collect_calls_completed=0,
        six_calls_attempted=0,six_calls_completed=0,head_calls_attempted=0,
        head_calls_completed=0,head_rows_attempted=0,head_rows_completed=0,
        rank_calls_attempted=0,rank_calls_completed=0,rank_chunks_attempted=0,
        rank_chunks_completed=0,rank_query_rows_attempted=0,rank_query_rows_completed=0,
        rank_score_entries_attempted=0,rank_score_entries_completed=0,
        sink_calls_attempted=0,sink_calls_completed=0,state_words_copied=0)
    original={k:state_words(v,torch,work) for k,v in model.state_dict().items()}
    modes=[(m,bool(m.training)) for m in model.modules()]
    flags=[(p,bool(p.requires_grad)) for p in params.values()]
    rng=(random.getstate(),np.random.get_state(),torch.get_rng_state(),
         torch.cuda.get_rng_state_all() if torch.cuda.is_initialized() else None)
    had_feat="feat" in vars(model);saved_feat=vars(model).get("feat")
    had_forward="forward" in vars(model);saved_forward=vars(model).get("forward")
    original_forward=model.forward
    installed=False;callback_active=False;active_head=None;active_rank=None
    head_inflight=False;rank_inflight=False;rank_chunk_inflight=False
    offsets=[0,0,0];chunks=[[] for _ in range(3)]
    feature_tensors=[];embedding_tensors=None;rank_arrays={};rank_records=[]
    summary=None;mean_mrr=None

    def publish(record):
        nonlocal callback_active
        prefix.append(record)
        bump(work,"sink_calls_attempted")
        try:
            callback_active=True
            with torch.no_grad():emit(record,dict(work))
        finally:
            callback_active=False
        bump(work,"sink_calls_completed")
        if any(m.training for m,_mode in modes):
            raise ValueError("serialization sink changed eval mode")
        if torch.is_autocast_enabled("cpu") or torch.is_autocast_enabled("cuda"):
            raise ValueError("serialization sink changed autocast")
        budget()

    def cached_feat(j,idx):
        if callback_active:
            raise ValueError("serialization-only sink cannot invoke model/encoder")
        if active_head is None or type(j)is not int or j!=active_head["view"] or active_head["feat_seen"]:
            raise ValueError("one frozen feature read per owned original forward")
        got=C.index_view(idx,torch)
        offset,count=active_head["offset"],active_head["count"]
        if got.tobytes()!=indices[j][offset:offset+count].tobytes():
            raise ValueError("cached feature original index order")
        active_head["feat_seen"]=True
        bump(work,"frozen_feature_reads");bump(work,"frozen_feature_rows",count)
        return feature_tensors[j].narrow(0,offset,count)

    class OriginalCalls:
        def __getattr__(self,name):return getattr(model,name)
        def __call__(self,j,idx):
            nonlocal active_head,head_inflight
            budget()
            if type(j)is not int or j not in (0,1,2) or active_head is not None:
                raise ValueError("nonrecursive original view call")
            if isinstance(idx,np.ndarray)!=isinstance(sets[j],np.ndarray):
                raise ValueError("original index container")
            offset=offsets[j];count=min(32,lengths[j]-offset)
            got=C.index_view(idx,torch)
            if count<=0 or len(got)!=count or got.tobytes()!=indices[j][offset:offset+count].tobytes():
                raise ValueError("complete original ordered32 chunk")
            active_head=dict(view=j,offset=offset,count=count,feat_seen=False)
            bump(work,"head_calls_attempted");bump(work,"head_rows_attempted",count)
            head_inflight=True
            try:
                result=model(j,idx)
                head_inflight=False
                bump(work,"head_calls_completed");bump(work,"head_rows_completed",count)
                if not active_head["feat_seen"]:raise ValueError("stock forward bypassed frozen feature")
                array=C.words(result,torch,work)
                if array.shape!=(count,16):raise ValueError("original16-dimensional embedding")
                chunks[j].append(array)
                publish(dict(kind="EMBEDDING_RETURN",view=j,row_start=offset,row_end=offset+count,
                    tensor=array,pin=C.identity(array)))
                offsets[j]+=count
                return result
            finally:active_head=None

    def checked_chunks(x,size):
        nonlocal rank_chunk_inflight
        if active_rank is None:
            if size!=32:raise ValueError("original collect chunk32")
            for value in functions["chunks"](x,size):
                budget();bump(work,"collect_chunks_yielded")
                yield value
            return
        if size!=180 or not isinstance(x,np.ndarray) or x.dtype!=np.dtype("<i8"):
            raise ValueError("original rank chunk180 query indices")
        nquery=active_rank["query_rows"]
        if x.tobytes()!=np.arange(nquery,dtype="<i8").tobytes():
            raise ValueError("original complete rank query sequence")
        offset=0
        for value in functions["chunks"](x,size):
            count=min(180,nquery-offset)
            if (not isinstance(value,np.ndarray) or value.dtype!=np.dtype("<i8")
                    or value.shape!=(count,) or value.tobytes()!=x[offset:offset+count].tobytes()):
                raise ValueError("original rank query chunk")
            budget();rank_chunk_inflight=True
            bump(work,"rank_chunks_attempted");bump(work,"rank_query_rows_attempted",count)
            bump(work,"rank_score_entries_attempted",count*active_rank["gallery_rows"])
            yield value
            rank_chunk_inflight=False
            bump(work,"rank_chunks_completed");bump(work,"rank_query_rows_completed",count)
            bump(work,"rank_score_entries_completed",count*active_rank["gallery_rows"])
            offset+=count;active_rank["completed_query_rows"]=offset
            budget()
        if offset!=nquery:raise ValueError("complete original rank query coverage")

    def checked_rank(q,g,role,n):
        nonlocal active_rank,rank_inflight
        index=len(rank_records)
        if index>=6 or active_rank is not None or embedding_tensors is None:
            raise ValueError("exactly six nonrecursive original rank calls")
        expected,i,j=PAIRS[index]
        if role!=expected or type(n)is not int or n!=lengths[0] or q is not embedding_tensors[i] or g is not embedding_tensors[j]:
            raise ValueError("original six-direction view/label identity")
        record=dict(role=role,query_view=i,gallery_view=j,query_rows=lengths[i],
            gallery_rows=lengths[j],base_items=n,multiplicity=max(lengths[i],lengths[j])//n,
            score_entries=lengths[i]*lengths[j],completed_query_rows=0)
        active_rank=record
        bump(work,"rank_calls_attempted");rank_inflight=True
        try:
            value=functions["rank"](q,g,role,n)
            rank_inflight=False;bump(work,"rank_calls_completed")
            if (not isinstance(value,np.ndarray) or value.dtype!=np.dtype("<f8")
                    or value.shape!=(n,4) or not np.isfinite(value).all()
                    or record["completed_query_rows"]!=lengths[i]):
                raise ValueError("complete original per-item rank metrics")
            array=np.array(value,dtype="<f8",order="C",copy=True)
            if array.tobytes()!=value.tobytes(order="C"):raise ValueError("rank metric word copy")
            array.flags.writeable=False
            rank_arrays[role]=array
            record["result_pin"]=C.identity(array)
            rank_records.append(record)
            publish(dict(kind="DIRECTION_METRICS",role=role,tensor=array,pin=C.identity(array),
                metric_columns=["recall_at_1","recall_at_10","reciprocal_rank","nll"],
                work_record=dict(record)))
            return value
        finally:active_rank=None

    try:
        budget()
        for a in features:
            value=torch.from_numpy(np.array(a,dtype="<f4",order="C",copy=True)).to(model.center.device)
            if C.words(value,torch,work).tobytes()!=a.tobytes(order="C"):
                raise ValueError("frozen feature device transfer changed words")
            feature_tensors.append(value);bump(work,"feature_device_copies_completed");budget()
        model.feat=cached_feat
        namespace["chunks"]=checked_chunks;namespace["rank"]=checked_rank;installed=True
        model.eval()
        with torch.no_grad():
            bump(work,"collect_calls_attempted")
            embedding_tensors=functions["collect"](OriginalCalls(),sets,True)
            bump(work,"collect_calls_completed")
            if offsets!=lengths or not isinstance(embedding_tensors,(tuple,list)) or len(embedding_tensors)!=3:
                raise ValueError("complete original collect")
            embeddings=[]
            for j,value in enumerate(embedding_tensors):
                array=C.words(value,torch,work)
                expected=np.concatenate(chunks[j],axis=0)
                if array.shape!=(lengths[j],16) or array.tobytes()!=expected.tobytes():
                    raise ValueError("original collect concatenation words")
                embeddings.append(array)
            budget();bump(work,"six_calls_attempted")
            metric_result=functions["six"](embedding_tensors)
            bump(work,"six_calls_completed")
            if not isinstance(metric_result,tuple) or len(metric_result)!=2:
                raise ValueError("original six summary and per-item data")
            summary,data=metric_result
            roles=[role for role,_i,_j in PAIRS]
            if (type(summary)is not dict or set(summary)!={"mean_r10","directions"}
                    or type(summary["directions"])is not dict or list(summary["directions"])!=roles
                    or type(data)is not dict or list(data)!=roles or len(rank_records)!=6):
                raise ValueError("complete original six output schema/order")
            for role in roles:
                values=summary["directions"][role]
                if (type(values)is not list or len(values)!=4
                        or any(type(v)is not float or not math.isfinite(v) for v in values)
                        or not isinstance(data[role],np.ndarray)
                        or data[role].tobytes(order="C")!=rank_arrays[role].tobytes()):
                    raise ValueError("unmodified original direction values")
            if type(summary["mean_r10"])is not float or not math.isfinite(summary["mean_r10"]):
                raise ValueError("finite original mean_r10")
            mean_mrr=float(np.mean([summary["directions"][role][2] for role in roles]))
            if not math.isfinite(mean_mrr):raise ValueError("finite derived original-column mean_mrr")
            publish(dict(kind="SIX_SUMMARY",original_summary=summary,derived_mean_mrr=mean_mrr,
                mean_mrr_definition="NumPy mean of the six original direction summaries at column2"))
        if (work["head_calls_completed"]!=sum((n+31)//32 for n in lengths)
                or work["head_rows_completed"]!=sum(lengths)
                or work["rank_calls_completed"]!=6
                or work["rank_query_rows_completed"]!=sum(lengths[i] for _r,i,_j in PAIRS)
                or work["rank_score_entries_completed"]!=score_entries):
            raise ValueError("complete deterministic evaluation work")
        budget()
    except BaseException as exc:
        work["failure_type"]=type(exc).__name__;work["failure_message"]=str(exc)[:512]
        prefix.append(dict(kind="FAILED_PREFIX",work=dict(work)))
        raise
    finally:
        errors=[]
        work["unresolved_head_calls"]=int(head_inflight)
        work["unresolved_rank_calls"]=int(rank_inflight)
        work["unresolved_rank_chunks"]=int(rank_chunk_inflight)
        work["unresolved_collect_calls"]=work["collect_calls_attempted"]-work["collect_calls_completed"]
        work["unresolved_six_calls"]=work["six_calls_attempted"]-work["six_calls_completed"]
        work["namespace_unchanged_before_restore"]=(
            namespace.get("collect")is functions["collect"] and namespace.get("six")is functions["six"]
            and namespace.get("rank")is (checked_rank if installed else functions["rank"])
            and namespace.get("chunks")is (checked_chunks if installed else functions["chunks"]))
        try:work["model_words_unchanged_before_restore"]=same_state(model,original,torch,work)
        except BaseException as exc:
            work["model_words_unchanged_before_restore"]=False;errors.append(type(exc).__name__)
        namespace.update(functions)
        if had_feat:model.feat=saved_feat
        elif "feat" in vars(model):delattr(model,"feat")
        forward_before_cleanup=getattr(model.forward,"__func__",model.forward)
        work["original_forward_unchanged"]=forward_before_cleanup is getattr(original_forward,"__func__",original_forward)
        if had_forward:model.forward=saved_forward
        elif "forward" in vars(model):delattr(model,"forward")
        with torch.no_grad():
            state=model.state_dict()
            for k,value in original.items():
                try:state[k].copy_(torch.from_numpy(np.array(value,copy=True)).to(state[k].device))
                except BaseException as exc:errors.append(type(exc).__name__)
            for p,flag in flags:
                try:p.grad=None;p.requires_grad_(flag)
                except BaseException as exc:errors.append(type(exc).__name__)
        for module,mode in modes:module.training=mode
        try:
            random.setstate(rng[0]);np.random.set_state(rng[1]);torch.set_rng_state(rng[2])
            if rng[3]is not None:torch.cuda.set_rng_state_all(rng[3])
            elif torch.cuda.is_initialized():errors.append("UnexpectedCUDAInitialization")
        except BaseException as exc:errors.append(type(exc).__name__)
        work["model_words_restored"]=same_state(model,original,torch,work)
        work["modes_restored"]=all(m.training==mode for m,mode in modes)
        work["gradient_slots_and_flags_restored"]=all(p.grad is None and p.requires_grad==flag for p,flag in flags)
        work["feature_method_restored"]=("feat" in vars(model))==had_feat and (not had_feat or vars(model)["feat"]is saved_feat)
        work["namespace_restored"]=all(namespace.get(k)is value for k,value in functions.items())
        current=np.random.get_state()
        work["rng_restored"]=random.getstate()==rng[0] and current[0]==rng[1][0] and np.array_equal(
            current[1],rng[1][1]) and current[2:]==rng[1][2:] and torch.equal(torch.get_rng_state(),rng[2])
        if rng[3]is not None:
            actual=torch.cuda.get_rng_state_all()
            work["rng_restored"]=work["rng_restored"] and len(actual)==len(rng[3]) and all(torch.equal(a,b) for a,b in zip(actual,rng[3]))
        work["input_index_words_unchanged"]=[C.identity(C.index_view(x,torch)) for x in sets]==index_pins
        work["input_feature_words_unchanged"]=[C.identity(x) for x in features]==feature_pins
        work["evaluation_encoder_calls_on_owned_path"]=0
        work["evaluation_backward_calls_on_owned_path"]=0;work["optimizer_updates"]=0
        work["zero_sink_encoder_claim_requires_source_bound_serialization_only_sink"]=True
        work["arbitrary_python_callback_is_not_sandboxed"]=True
        work["cleanup_errors"]=errors
        work["body_cpu_seconds"]=time.process_time()-start_cpu;work["body_wall_seconds"]=time.monotonic()-start_wall
        required=("model_words_unchanged_before_restore","model_words_restored","modes_restored",
            "gradient_slots_and_flags_restored","feature_method_restored","namespace_restored",
            "namespace_unchanged_before_restore","original_forward_unchanged","rng_restored",
            "input_index_words_unchanged","input_feature_words_unchanged")
        if errors or not all(work.get(k,False) for k in required):
            raise RuntimeError("cached evaluation read-only/restoration contract failed")
    budget();work["complete"]=True
    return dict(schema="hepta-scalenet-original-cached-evaluation-v1",embeddings=embeddings,
        embedding_pins=[C.identity(x) for x in embeddings],original_six_summary=summary,
        mean_r10=summary["mean_r10"],mean_mrr=mean_mrr,direction_arrays=rank_arrays,
        direction_work=rank_records,indices=index_pins,feature_pins=feature_pins,view_rows=lengths,
        cache_binding_receipt_sha256=receipt_sha,
        current_state_pins={k:C.identity(v) for k,v in original.items()},work=dict(work),
        original_collect_calls=1,original_six_calls=1,metric_selection_performed=False,
        source_cache_current_trunk_and_pairing_authenticated_here=False,
        callback_ack_is_durability_proof=False,production_adoption=False)
