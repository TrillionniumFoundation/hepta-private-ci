"""Memory-only origin/IO fixtures call frozen guards; no prior artifact is opened."""
import copy
import gzip
import json
import math
import struct
from types import SimpleNamespace as NS
from baseline_saved import encoded, pin
from backtrack_math import need, SEEDS
from closed_origin_bytes import OriginAudit, PHYSICAL, physical, semantic, names, OLD
from closed_saved_io import check as check_IO
from state_cases import MemoryReads, cache_class
from robust_case_support import extract, rejection


def origin_fixture(checkpoint, tamper=False, tail=False):
    values={"baseline_"+n+".npy":bytes(32*8*math.prod(shape))
            for n,(dtype,shape) in PHYSICAL.items()}
    arrays={n:dict(dtype=dtype,shape=list(shape),**pin(bytes(8*math.prod(shape))))
            for n,(dtype,shape) in PHYSICAL.items()}
    members={n:dict(npy=dict(bytes=len(v)+128,sha256="0"*64)) for n,v in values.items()}
    members.update({n:dict(npy=dict(bytes=384,sha256="0"*64))
                    for n in ("input_index.npy","ids.npy")})
    states={str(s):dict(model=dict(fixture=s),python_rng="old-p",numpy_rng="old-n",
                        torch_cpu_rng="old-t") for s in SEEDS}
    fields=dict(schema="hepta.baseline-forward-reuse.key.v1",source_freeze=pin(b"source"),
        original_inputs={},loaded_arrays={},original_model_roles={str(s):dict(fixture=s) for s in SEEDS},
        semantic_state=states,fee_f64_hex=float(5e-6).hex(),semantic_graph="fixed_batch_one_320_leaf",
        reused_scope="26 physical arrays and returned node evidence; no CE cache")
    key=pin(encoded(fields))
    files,origins,old_files,trials={},{},{},[]
    for seed in SEEDS:
        checkpoint()
        trial=dict(seed=seed,k=0,fixture_only=True)
        trials.append(trial)
        p=str(seed)+"/k0/"
        files[p+"TRIAL_RESULT.json"]=encoded(trial)
        files[p+"MODEL_ROLES.json"]=encoded(dict(current_identity=dict(fixture=seed),
            original_identity=dict(fixture=seed),phase="baseline",poisoned=False))
        raw_sizes={}
        for start in range(0,512,32):
            rows=[]
            for index in range(start,start+32):
                spec=dict(seed=seed,weight_role="baseline",input_index=index,identifier=index)
                row_key=dict(seed=seed,input_index=index,identifier=index,public=dict(bytes=1024,sha256="p"),
                             target=dict(bytes=512,sha256="t"),label=0)
                old=dict(spec=spec,complete=True,role="posthoc_weight_endpoint",
                    nodes=[dict(returned=True)]*141,model_identity=dict(fixture=seed),
                    dense=dict(calls=[dict(input_sha256="p")]),wall_ns=0,cpu_ns=0,
                    baseline_restored=True,metrics=dict(fixture_only=True))
                old["baseline_evaluation"]=dict(kind="origin",cache_key=key,origin_seed=seed,origin_k=0,
                    origin_index=index,state_before=pin(encoded(states[str(seed)])),
                    state_after=pin(encoded(states[str(seed)])),row_key=row_key,physical_arrays=arrays,
                    physical_record=pin(encoded(physical(old))),semantic_forward=semantic(old))
                rows.append(encoded(dict(complete=True,seed=seed,input_index=index,
                                         identifier=index,endpoints=dict(baseline=old))))
            name=p+"TRACE_"+str(start).zfill(3)+".jsonl.gz"
            raw=b"".join(rows)
            if tail and seed==7103 and start==0: raw+=b"x"
            files[name]=gzip.compress(raw,mtime=0);raw_sizes[name]=len(raw)
            files[p+"ARRAYS_"+str(start).zfill(3)+".npz"]=encoded(dict(seed=seed,start=start))
        pins={n:pin(files[n]) for n in names(seed)}
        origins[str(seed)]=dict(seed=seed,k=0,ready=True,cache_key=key,files=pins,
            raw_trace_bytes=raw_sizes,trial_result=pins[p+"TRIAL_RESULT.json"])
        old_files.update({"science/"+n:v for n,v in pins.items()})
    class Reads:
        def __init__(self): self.calls=0;self.selected_calls=0;self.bytes=0
        def read(self,path,expected=None,limit=1<<27):
            raw=files[str(path.relative_to(OLD/"science"))]
            need(len(raw)<=limit and (expected is None or pin(raw)==expected),"fixture_file_identity")
            self.calls+=1;self.bytes+=len(raw)
            return raw,pin(raw)
        def selected(self,raw,inventory,layouts,checkpoint):
            self.selected_calls+=1
            row=json.loads(raw);start=row["start"]
            v=dict(values)
            v.update({n:struct.pack("<32q",*range(start,start+32))
                      for n in ("input_index.npy","ids.npy")})
            if tamper and self.selected_calls==1:
                name="baseline_h.npy"
                v[name]=b"\x01"+v[name][1:]
            return v,copy.deepcopy(members)
    reads=Reads()
    cache=dict(cache_key=key,key_fields=fields,origins=origins)
    child=dict(baseline_reuse=cache,input_before={},array_before={},trials=trials)
    history=NS(reads=reads,child=child,plan=dict(old_freeze=pin(b"source"),old_files=old_files))
    history.whole=lambda path,expected:reads.read(path,expected)
    return history,reads


def audit_case(name,root,checkpoint):
    tamper=name in ("origin_array_tamper_rejected","primary_survives_trace_close_failure")
    history,reads=origin_fixture(checkpoint,tamper= tamper,tail=name=="original_trace_EOF_required")
    if name=="original_origin_key_preserved":
        audit=OriginAudit(history,list(range(512)),checkpoint)
        need(audit.key==pin(encoded(audit.fields))
             and all({"python_rng","numpy_rng","torch_cpu_rng"}<=set(v)
                     for v in audit.fields["semantic_state"].values()),"entire_old_RNG_key_retained")
        history.child["baseline_reuse"]["cache_key"]=pin(b"forged")
        error=rejection(lambda:OriginAudit(history,list(range(512)),checkpoint),
                        "complete_original_key_including_RNG")
        return dict(expected_rejection=error,whole_origin_file_reads=reads.calls)
    audit=OriginAudit(history,list(range(512)),checkpoint)
    if name=="full_original_26_array_admission":
        audit.run()
        report=audit.report()
        need(report["complete"] is True and report["work"]==dict(rows_attempted=1536,rows_returned=1536,
            array_hashes_attempted=39936,array_hashes_returned=39936,
            array_payload_bytes_hashed=264118272)
            and len(report["trace_reads"])==48 and reads.calls==198 and reads.selected_calls==48,
            "full_synthetic_original_origin_byte_loop")
        return dict(work=report["work"],trace_count=48,whole_memory_reads=reads.calls,
                    actual_filesystem_origin_reads=0,real_NPZ_decodes=0)
    if name=="primary_survives_trace_close_failure":
        import closed_origin_bytes as module
        original=module.gzip
        class Closing:
            def __init__(self,*a,**kw): self.inner=original.GzipFile(*a,**kw)
            def readline(self,n): return self.inner.readline(n)
            def read(self,n): return self.inner.read(n)
            def close(self):
                self.inner.close()
                raise OSError("fixed_synthetic_close_failure")
        try:
            module.gzip=NS(GzipFile=Closing)
            error=rejection(audit.run,"all26_original_physical_bits")
        finally:
            module.gzip=original
        need(not audit.complete and audit.cleanup_failures==[dict(stage="external_origin_admission",
            type="OSError",message="fixed_synthetic_close_failure")],
            "original_array_error_survives_secondary_close")
        return dict(expected_rejection=error,cleanup_failures=audit.cleanup_failures,
                    attempted=audit.work,real_NPZ_decodes=0)
    rule="all26_original_physical_bits" if tamper else "whole_original_trace_EOF"
    error=rejection(audit.run,rule)
    need(not audit.complete and not audit.cleanup_failures and audit.trace_reads[-1]["closed"],
         "partial_original_origin_not_ready_and_stream_closed")
    return dict(expected_rejection=error,work=audit.work,real_NPZ_decodes=0)


def not_ready(root):
    namespace=dict(BaselineReuse=cache_class(root),need=need,SEEDS=SEEDS)
    cls=extract(root/"source/closed_origin.py",{"ClosedOrigin"},namespace)["ClosedOrigin"]
    obj=cls.__new__(cls);obj.audit=NS(complete=False)
    return rejection(lambda:obj.begin(7103,3),"only_never_run_original_slots_and_external_ready_origin")


def io_case():
    reads=MemoryReads()
    raw=b"x";p=pin(raw)
    def event(path):
        return dict(path=path,expected=p,observed=p,complete=True,bytes_read=1,reserved_bytes=2,
                    wall_ns=0,cpu_ns=0)
    before,after=event("/fixture/source-before"),event("/fixture/source-after")
    reads.events=[before,after]
    reads.member_count=1344;reads.decoded=1344;reads.maximum_member=1
    report=dict(fixture_only=True)
    audit=NS(origins={},members={(s,i):{str(j):dict(npy=dict(bytes=1)) for j in range(28)}
                                for s in SEEDS for i in range(0,512,32)},report=lambda:report)
    cache=dict(IO=reads.report(),trace_reads=[],historical_origin_admission=report)
    boot=NS(need=need)
    positive=check_IO(boot,cache,[],[before],[after],audit)
    cache["IO"]["registered_work"]["NPY_member_read_returned"]+=1
    error=rejection(lambda:check_IO(boot,cache,[],[before],[after],audit),
                    "complete_new_read_decode_work_without_historical_forward")
    return dict(positive=positive,expected_rejection=error,no_actual_origin_or_NPZ_read=True)
