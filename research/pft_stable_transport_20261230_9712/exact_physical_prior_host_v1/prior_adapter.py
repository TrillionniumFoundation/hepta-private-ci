"""Bounded physical-prior source adapter; original Typed/data-only modules stay frozen.

The complete B/p/offset identity is externally admitted. These routines compose
source-verified exact statistics; no model, optimization, or deployment runs.
"""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import io
import json
import numpy as np
import stream_composition as stream
from records import SharedBindings
from contexts import context_bytes
from data_axis import stat_object
from dyadic_gram import make_dyadic_stat, decode_verify_dyadic_stat, PROFILE as DYADIC_PROFILE
from limits_work import canonical_bytes, rational_wire, operation
from protected_reduction import fp64, array_identity, digest_object

PROFILE = "pft.physical-prior-dyadic-pair-stream.v1"
MAX_PHYSICAL_ROWS = 768
MAX_COORDINATES = 224
SOURCE_KEYS = {"parent","graph","features","protection","basis",
               "reference_metric","reference_global_problem"}
need = stream.need


def read_bound_basis(path, artifact_pin, expected_parent, expected_basis_identity):
    """Decode only a separately pinned recovered B artifact, not a self-admitted NPZ."""
    need(type(artifact_pin) is dict and set(artifact_pin)=={"bytes","sha256"},
         "Externally fixed artifact bytes/hash required")
    need(type(artifact_pin["bytes"]) is int and 0 < artifact_pin["bytes"] <= 1536*1024,
         "Bounded recovered B artifact required")
    with open(path,"rb") as f:
        raw=f.read(artifact_pin["bytes"]+1)
    need(len(raw)==artifact_pin["bytes"] and hashlib.sha256(raw).hexdigest()==artifact_pin["sha256"],
         "Recovered B artifact identity differs")
    with np.load(io.BytesIO(raw),allow_pickle=False) as saved:
        need(set(saved.files)=={"basis","metadata_json"},"Exact recovered B NPZ roster required")
        b=np.array(saved["basis"],copy=True)
        encoded=saved["metadata_json"].tobytes()
    need(len(encoded)<=65536,"Basis metadata byte cap")
    meta=json.loads(encoded)
    need(canonical_bytes(meta)==encoded and meta["schema"]=="pft.bound-physical-basis-source.private.v1",
         "Canonical recovered B metadata required")
    need(meta["parent"]==expected_parent and meta["generation_status"]=="EXISTING_BASIS_IDENTITY_MATCHED"
         and meta["basis_array_identity"]==expected_basis_identity
         and meta["zero_physical_prior_and_offset_validated"] is True,
         "Recovered source metadata differs from admission")
    fp64(b,"recovered B",2)
    need(b.shape==(768,224) and array_identity(b)==expected_basis_identity
         and meta["source_identity"]["basis"]==expected_basis_identity,
         "Actual recovered B values differ")
    return b,meta


def _validate_source(basis, physical_prior, offset, metadata, regularizer, row_capacity):
    b=fp64(basis,"physical basis",2)
    p=fp64(physical_prior,"physical prior",1)
    d=fp64(offset,"physical offset",1)
    rows,columns=b.shape
    need(1<=rows<=MAX_PHYSICAL_ROWS and 1<=columns<=MAX_COORDINATES
         and p.shape==d.shape==(rows,),"Physical prior source shapes")
    need(type(regularizer) is Fraction and regularizer>0,"Positive exact global regularizer")
    rational_wire(regularizer)
    need(type(row_capacity) is int and 32<=row_capacity<=512 and row_capacity%32==0
         and rows<=2*row_capacity,"At most two bounded physical-row batches required")
    need(type(metadata) is dict and set(metadata)=={"source_identity","source_array_ids"},
         "Exact source metadata roster required")
    need(type(metadata["source_identity"]) is dict
         and set(metadata["source_identity"])==SOURCE_KEYS,"Original source binding roster required")
    ids={"basis":array_identity(b),"physical_prior":array_identity(p),"offset":array_identity(d)}
    need(metadata["source_array_ids"]==ids
         and metadata["source_identity"]["basis"]==ids["basis"],
         "Full source arrays differ from frozen metadata")
    return rows,columns,ids


def make_global_contract(basis,physical_prior,offset,metadata,regularizer,implementation,
                         batch_limits,row_capacity=512):
    stream._check_limits()
    rows,n,ids=_validate_source(basis,physical_prior,offset,metadata,regularizer,row_capacity)
    need(type(implementation) is dict and implementation,"Frozen implementation identity required")
    source=metadata["source_identity"]
    need(all(type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)
             for v in source.values()),"Canonical original source digest fields required")
    need(type(batch_limits) is dict and set(batch_limits)==set(stream.DEFAULT_BATCH)
         and all(type(batch_limits[k]) in (int,float) and 0<batch_limits[k]<=limit
                 for k,limit in stream.DEFAULT_BATCH.items()),"Original cumulative gates cannot be raised")
    axis=tuple("z.%03d"%i for i in range(n))
    physical_axis=tuple("physical.%03d"%i for i in range(rows))
    groups=tuple(tuple(range(i,min(i+16,n))) for i in range(0,n,16))
    pairs=tuple((i,i) for i in range(len(groups)))+tuple(
        (i,j) for i in range(len(groups)) for j in range(i+1,len(groups)))
    batches=tuple((start,min(start+row_capacity,rows))
                  for start in range(0,rows,row_capacity))
    recipe={"kind":"exact_stored_B_transpose_B","basis":ids["basis"]}
    objective={"profile":PROFILE,"arrays":ids,"effective_prior":"exact p-minus-offset",
               "regularizer":rational_wire(regularizer),"global_prior_applications":1}
    return {"schema":PROFILE,"stage":"global_source_contract","source_identity":source,
        "source_array_ids":ids,"source_metadata_sha256":digest_object(metadata),
        "metric_recipe_sha256":digest_object(recipe),"objective_sha256":digest_object(objective),
        "physical_rows":rows,"coordinates":n,"physical_axis":physical_axis,"primal_axis":axis,
        "groups":groups,"pair_order":pairs,"row_capacity":row_capacity,"batches":batches,
        "record_count":len(pairs)*sum((stop-start+31)//32 for start,stop in batches),
        "regularizer":rational_wire(regularizer),"implementation":implementation,
        "batch_limits":dict(batch_limits),"original_typed_limits":dict(stream.EXPECTED_LIMITS),
        "unit_weights":True,"effective_prior_is_exact_difference":True,
        "physical_prior_applied":False,"full_physical_L2_solved":False}


def make_batch_contract(global_contract,batch_index):
    need(global_contract["schema"]==PROFILE
         and global_contract["stage"]=="global_source_contract","Prior global source contract required")
    need(type(batch_index) is int and 0<=batch_index<len(global_contract["batches"]),
         "Physical row batch index")
    start,stop=global_contract["batches"][batch_index]
    partitions=tuple(("physical.rows.%03d"%j,
        tuple(global_contract["physical_axis"][i:min(i+32,stop)]))
        for j,i in enumerate(range(start,stop,32)))
    need(1<=len(partitions)<=16 and 0<stop-start<=512,"Original Typed row partition caps")
    source=global_contract["source_identity"]
    global_sha=digest_object(global_contract)
    measure={"kind":"unit physical-row measure","rows":[start,stop]}
    binding=SharedBindings(
        parent=source["parent"],graph=source["graph"],features=source["features"],
        protection=source["protection"],basis=source["basis"],
        variable_metric=global_contract["metric_recipe_sha256"],
        objective=global_contract["objective_sha256"],
        variable_layout=digest_object({"axis":global_contract["primal_axis"],"atom_width":16}),
        residual_layout=digest_object({"global":global_sha,"ordered_partitions":partitions}),
        residual_metric=digest_object(measure),batch_measure=digest_object(measure),
        units=digest_object({"residual":"physical parameter delta","composition":"prior statistics only"}),
        storage=digest_object({"input":"stored F64, exact dyadic p-offset","profile":DYADIC_PROFILE}),
        cost_contract=digest_object({"typed":stream.EXPECTED_LIMITS,"batch":global_contract["batch_limits"]}),
        implementation=digest_object(global_contract["implementation"]),version=1)
    return {"schema":PROFILE,"stage":"source_batch","global_contract_sha256":global_sha,
        "source_metadata_sha256":global_contract["source_metadata_sha256"],
        "source_array_ids":global_contract["source_array_ids"],
        "metric_recipe_sha256":global_contract["metric_recipe_sha256"],
        "binding":asdict(binding),"batch_index":batch_index,"row_interval":(start,stop),
        "primal_axis":tuple(global_contract["primal_axis"]),"partitions":partitions,
        "groups":tuple(tuple(x) for x in global_contract["groups"]),
        "pair_order":tuple(tuple(x) for x in global_contract["pair_order"]),
        "coordinates":global_contract["coordinates"],"observations":stop-start,
        "row_shard_size":32,"record_count":len(partitions)*len(global_contract["pair_order"]),
        "physical_prior_applied":False,"full_physical_L2_solved":False,
        "batch_limits":global_contract["batch_limits"]}


def exact_sources(basis,physical_prior,offset):
    # Subtract after dyadic conversion: fl(p-offset) would define another prior.
    a=tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in basis)
    p=tuple(Fraction.from_float(float(x)) for x in physical_prior)
    d=tuple(Fraction.from_float(float(x)) for x in offset)
    target=tuple(x-y for x,y in zip(p,d))
    return a,target,tuple(Fraction(1) for _ in a)


def compose_prior_batch(basis,physical_prior,offset,metadata,regularizer,implementation,
                        global_contract,batch_contract,global_admitted_sha,batch_admitted_sha,
                        budget,emit):
    """Run the unchanged V3 source checker for every admitted <=32-wide record."""
    wanted=make_global_contract(basis,physical_prior,offset,metadata,regularizer,implementation,
                                budget.limits,global_contract["row_capacity"])
    need(canonical_bytes(wanted)==canonical_bytes(global_contract)
         and digest_object(wanted)==global_admitted_sha,"Global prior source admission differs")
    contract=make_batch_contract(wanted,batch_contract["batch_index"])
    need(canonical_bytes(contract)==canonical_bytes(batch_contract)
         and digest_object(contract)==batch_admitted_sha,"Prior row-batch admission differs")
    a,target,weights=exact_sources(basis,physical_prior,offset)
    # A full-row majorant, even for a partial batch, bounds the final merged cache.
    guard,guard_work=stream.checked_call(budget,stream.transport_guard,a,target,weights)
    emit({"kind":"prior_transport_admission","profile":PROFILE,"work":guard_work,
          "bound":guard,"global_contract_sha256":global_admitted_sha})
    start,stop=contract["row_interval"]
    a,target,weights=a[start:stop],target[start:stop],weights[start:stop]
    assembled={"groups":contract["groups"],"pair_order":contract["pair_order"],
        "blocks":{},"linear":{},"constant":None,"contract_sha256":batch_admitted_sha,
        "records_verified":0,"physical_prior_applied":False,"source_verification":"INCOMPLETE",
        "global_contract_sha256":global_admitted_sha,"row_interval":(start,stop)}
    context_total=stat_total=0
    for pair in contract["pair_order"]:
        budget.check(phase="prior_pair_start",pair=list(pair))
        context,sources=stream._pair_sources(a,target,weights,contract,pair,budget)
        context_raw,context_work=stream.checked_call(budget,context_bytes,context)
        context_sha=hashlib.sha256(context_raw).hexdigest()
        budget.wire(len(context_raw));context_total+=len(context_raw)
        statistics=[];seen=set()
        for partition,source in zip(context.partitions,sources):
            budget.check(phase="prior_make_statistic",pair=list(pair),tag=partition.tag)
            stat,make_work=stream.checked_call(budget,make_dyadic_stat,context,partition.tag,*source)
            raw=canonical_bytes(stat_object(stat));stat_sha=hashlib.sha256(raw).hexdigest()
            budget.wire(len(raw));stat_total+=len(raw)
            budget.check(phase="prior_verify_statistic",pair=list(pair),tag=partition.tag)
            verified,verify_work=stream.checked_call(budget,decode_verify_dyadic_stat,
                context,raw,stat_sha,*source)
            need(verified.tag==partition.tag and verified.tag not in seen,
                 "Missing/reordered/duplicate prior source record")
            need(verified==stat and canonical_bytes(stat_object(verified))==raw,
                 "Canonical prior record differs after original source verification")
            seen.add(verified.tag);statistics.append(verified)
            assembled["records_verified"]+=1
            emit({"kind":"prior_source_statistic","pair":list(pair),"tag":partition.tag,
                "context_sha256":context_sha,"context_bytes":len(context_raw),
                "raw_sha256":partition.raw_digest,"statistic_sha256":stat_sha,
                "statistic_bytes":len(raw),"width":len(context.primal_axis),
                "rows":len(partition.sample_ids),"make":make_work,"verify":verify_work})
        need(seen=={p.tag for p in context.partitions},"Incomplete row-batch roster")
        budget.check(phase="prior_pair_merge",pair=list(pair))
        (normal,linear,constant),merge_work=stream.checked_call(
            budget,stream._sum_verified,tuple(statistics),len(context.primal_axis))
        stream.accept_pair(assembled,pair,normal,linear,constant)
        emit({"kind":"prior_pair_complete","pair":list(pair),"context_work":context_work,
              "merge":merge_work,"verified_records":len(statistics),"physical_prior_applications":0})
    stream.validate_assembled(assembled)
    need(assembled["records_verified"]==contract["record_count"],"Incomplete prior source count")
    if all(x==0 for x in target):
        need(assembled["constant"]==0 and all(x==0 for v in assembled["linear"].values() for x in v),
             "Zero effective prior must retain exact zero g/c")
    assembled["source_verification"]="ORIGINAL_V3_RECOMPUTED"
    assembled["summary"]={"source_records_verified":assembled["records_verified"],
        "coordinate_pairs":len(assembled["blocks"]),
        "canonical_context_bytes_once_per_pair":context_total,
        "canonical_statistic_bytes_once_per_record":stat_total,
        "transport_admission_full_rows":guard,"physical_prior_applications":0,
        "full_physical_L2_solved":False,"strict_margin_accepted":False,
        "physical_distributed_workers":0,"model_loads":0,"model_forwards":0}
    return assembled


def _add_cached_piece(pieces,kind,trace):
    """A small <=16x16 block or <=16 vector; preserve original rational work gates."""
    with operation(trace,"prior_host_disjoint_row_piece_sum") as work:
        work.check(1<=len(pieces)<=2,"At most two completed row batches")
        if kind=="matrix":
            rows=len(pieces[0]);cols=len(pieces[0][0])
            work.check(1<=rows<=16 and 1<=cols<=16,"Bounded prior block shape")
            answer=[[Fraction(0) for _ in range(cols)] for _ in range(rows)]
            for block in pieces:
                work.check(len(block)==rows and all(len(row)==cols for row in block),"Prior block shape mismatch")
                for i in range(rows):
                    for j in range(cols):answer[i][j]=work.add(answer[i][j],block[i][j])
            return tuple(tuple(row) for row in answer)
        if kind=="vector":
            n=len(pieces[0]);work.check(1<=n<=16,"Bounded prior vector shape")
            answer=[Fraction(0) for _ in range(n)]
            for vector in pieces:
                work.check(len(vector)==n,"Prior vector shape mismatch")
                for i,x in enumerate(vector):answer[i]=work.add(answer[i],x)
            return tuple(answer)
        work.check(kind=="scalar","Known prior cache piece kind")
        answer=Fraction(0)
        for value in pieces:answer=work.add(answer,value)
        return answer


def require_source_completed(assembled,contract):
    """Origin is established by live checking or an external pinned completion receipt."""
    stream.validate_assembled(assembled)
    need(assembled.get("source_verification") in
         ("ORIGINAL_V3_RECOMPUTED","EXTERNAL_PINNED_SOURCE_RECEIPT",
          "VERIFIED_DISJOINT_SOURCE_COMPOSITION"),
         "Transport bytes alone do not establish source verification")
    need(assembled["contract_sha256"]==digest_object(contract)
         and assembled["records_verified"]==contract["record_count"]
         and assembled["physical_prior_applied"] is False,"Incomplete/mismatched prior cache")
    need(canonical_bytes(assembled["groups"])==canonical_bytes(contract["groups"])
         and canonical_bytes(assembled["pair_order"])==canonical_bytes(contract["pair_order"]),
         "Prior coordinate layout differs")


def compose_prior_batches(global_contract,batch_rows,budget,emit):
    """Host sum across disjoint physical rows, never Typed-aggregate different contexts."""
    need(global_contract["schema"]==PROFILE and global_contract["stage"]=="global_source_contract",
         "Prior global contract required")
    need(type(batch_rows) in (tuple,list) and len(batch_rows)==len(global_contract["batches"]),
         "Every admitted physical row batch required")
    need(1<=len(batch_rows)<=2,"Explicit two-cache host input boundary")
    global_sha=digest_object(global_contract);seen=set();assembled_batches=[]
    for contract,assembled in batch_rows:
        index=contract["batch_index"]
        need(index not in seen and type(index) is int,"Duplicate prior row batch")
        wanted=make_batch_contract(global_contract,index)
        need(canonical_bytes(wanted)==canonical_bytes(contract),"Foreign prior row-batch contract")
        require_source_completed(assembled,wanted)
        need(assembled["global_contract_sha256"]==global_sha
             and tuple(assembled["row_interval"])==tuple(wanted["row_interval"]),
             "Prior cache full source or row interval differs")
        seen.add(index);assembled_batches.append(assembled)
    need(seen==set(range(len(global_contract["batches"]))),"Missing physical rows")
    groups=tuple(tuple(x) for x in global_contract["groups"])
    pairs=tuple(tuple(x) for x in global_contract["pair_order"])
    out={"groups":groups,"pair_order":pairs,
         "blocks":{},"linear":{},"constant":None,"contract_sha256":global_sha,
         "global_contract_sha256":global_sha,"row_interval":(0,global_contract["physical_rows"]),
         "records_verified":sum(x["records_verified"] for x in assembled_batches),
         "physical_prior_applied":False,"source_verification":"VERIFIED_DISJOINT_SOURCE_COMPOSITION",
         "source_completion":"DISJOINT_VERIFIED_ROW_BATCHES"}
    for pair in pairs:
        budget.check(phase="prior_host_block_sum",pair=list(pair))
        out["blocks"][pair],trace=stream.checked_call(budget,_add_cached_piece,
            tuple(x["blocks"][pair] for x in assembled_batches),"matrix")
        emit({"kind":"prior_host_block_sum","pair":list(pair),"work":trace})
    for i in range(len(global_contract["groups"])):
        out["linear"][i],trace=stream.checked_call(budget,_add_cached_piece,
            tuple(x["linear"][i] for x in assembled_batches),"vector")
        emit({"kind":"prior_host_linear_sum","group":i,"work":trace})
    out["constant"],trace=stream.checked_call(budget,_add_cached_piece,
        tuple(x["constant"] for x in assembled_batches),"scalar")
    emit({"kind":"prior_host_constant_sum","work":trace})
    stream.validate_assembled(out)
    need(out["records_verified"]==global_contract["record_count"],"Incomplete global prior source count")
    # A transport re-check after summation is mandatory in the new codec.
    return out
