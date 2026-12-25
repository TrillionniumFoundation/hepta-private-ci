"""Independent saved-origin and IO join; no model, law, compiler or exp/log evaluation."""
import hashlib
import json

SEEDS=(7103,8207,9301)
FIELDS=("spec","complete","role","nodes","model_identity","dense","wall_ns","cpu_ns","baseline_restored")
BASE={"physical_p0":(10,),"physical_pt":(10,10),"physical_pit":(10,10),
      "actor_0":(10,3),"actor_1":(10,10,3),"actor_2":(10,3)}
PHYSICAL={name+"_"+kind:("<i8" if kind=="counts" else "<f8",shape)
          for name,shape in BASE.items() for kind in ("probability","counts")}
PHYSICAL.update({n+"_logits":("<f8",BASE[n]) for n in ("actor_0","actor_1","actor_2")})
PHYSICAL.update({"feature_"+str(i):("<f8",s) for i,s in enumerate(((10,96),(10,10,96),(10,96)))})
PHYSICAL.update(images=("<f8",(111,64)),h=("<f8",(16,)),text0_logits=("<f8",(10,)),image0_logits=("<f8",(64,)))
PHYSICAL.update({"leaf_"+n:("<i8",(320,)) for n in ("token","macs","image_index","route")})
CAPS=dict(input_file_read_attempts=900,input_file_read_returned=900,input_bytes_read=8<<30,
    NPZ_open_attempts=336,NPZ_open_returned=336,NPY_member_read_attempts=9408,
    NPY_member_read_returned=9408,NPY_uncompressed_bytes_read=3<<30)


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def physical(record):
    return {k:record[k] for k in FIELDS}


def semantic(record):
    value={k:record[k] for k in FIELDS if k not in ("wall_ns","cpu_ns")}
    strip=lambda rows:[{k:v for k,v in row.items() if k not in ("wall_ns","cpu_ns")} for row in rows]
    value["nodes"]=strip(value["nodes"])
    value["dense"]=dict(value["dense"],calls=strip(value["dense"]["calls"]))
    return pin(encoded(value))


def names(seed,k):
    prefix=str(seed)+"/k"+str(k)+"/"
    return [prefix+n for n in ("TRIAL_RESULT.json","MODEL_ROLES.json")]+[
        prefix+family+str(start).zfill(3)+suffix for start in range(0,512,32)
        for family,suffix in (("ARRAYS_",".npz"),("TRACE_",".jsonl.gz"))]


class Checker:
    def __init__(self,boot,root,inner,result,files,ids):
        self.boot,self.root,self.inner,self.result,self.files,self.ids=boot,root,inner,result,files,ids
        self.cache=result["baseline_reuse"]
        self.rows,self.ready,self.active,self.member_sizes={},set(),None,{}
        self.member_maximum={}
        self.origin_count=self.hit_count=self.complete_trials=0
        self.finished=False
        self.started={t["seed"] for t in result["trials"]}
        boot.need(all(type(seed) is int and seed in SEEDS for seed in self.started)
            and self.cache["started_seeds"]==sorted(self.started),"actual_started_seed_set")
        boot.need(self.cache["schema"]=="hepta.baseline-forward-reuse.actual-started.v1"
            and self.cache["complete"] is True and self.cache["failure"] is None and self.cache["active"] is None
            and self.cache["cleanup_failures"] == []
            and self.cache["CE_cache_enabled"] is self.cache["fallback_recomputation_allowed"] is False
            and self.cache["original_forward_cost_is_counted_once"] is self.cache["path_MAC_metric_unchanged"] is True
            and set(self.cache["origins"])=={str(s) for s in self.started},"complete_saved_baseline_reuse")
        key=self.cache["key_fields"]
        self.models,self.states=key["original_model_roles"],key["semantic_state"]
        boot.need(set(self.models)==set(self.states)=={"7103","8207","9301"},"three_cache_role_and_state_sets")
        for seed in SEEDS:
            state=self.states[str(seed)]
            boot.need(state["model"]==self.models[str(seed)] and state["cpu_autocast"] is False
                and state["linear_instance_override"] is False
                and all(type(state[n]) is int and state[n]>0 for n in ("threads","interop_threads"))
                and all(type(state[n]) is bool for n in ("torch_grad_enabled","inference_mode",
                    "deterministic_algorithms","deterministic_warn_only")),"cache_semantic_state_types")
        wanted=dict(schema="hepta.baseline-forward-reuse.key.v1",
            source_freeze=boot.identity(root/"SOURCE_FREEZE.json"),original_inputs=result["input_before"],
            loaded_arrays=result["array_before"],original_model_roles=self.models,semantic_state=self.states,
            fee_f64_hex=float(5e-6).hex(),semantic_graph="fixed_batch_one_320_leaf",
            reused_scope="26 physical arrays and returned node evidence; no CE cache")
        boot.need(key==wanted and self.cache["cache_key"]==pin(encoded(wanted)),
                  "full_source_input_teacher_model_mode_key")
        self.key=self.cache["cache_key"]

    def begin_trial(self,trial,roles):
        seed,k=trial["seed"],trial["k"]
        hit=seed in self.ready
        origin=self.cache["origins"][str(seed)]
        self.boot.need(self.active is None and roles["original_identity"]==self.models[str(seed)]
            and origin["seed"]==seed and type(origin["k"]) is int and origin["ready"] is True
            and origin["cache_key"]==self.key
            and trial["baseline_reuse_kind"]==("hit" if hit else "origin")
            and trial["baseline_origin_k"]==origin["k"] and (origin["k"]<k if hit else origin["k"]==k)
            and set(origin["files"])==set(names(seed,origin["k"]))
            and all(origin["files"][n]==self.files[n] for n in names(seed,origin["k"]))
            and origin["trial_result"]==self.files[str(seed)+"/k"+str(origin["k"])+"/TRIAL_RESULT.json"],
            "one_earlier_complete_same_seed_origin")
        self.active=dict(seed=seed,k=k,hit=hit,rows=0)
        return hit

    def endpoint(self,row,endpoint):
        a,need=self.active,self.boot.need
        index=a["rows"]
        need(row["input_index"]==index<512 and row["seed"]==a["seed"]
             and row["identifier"]==self.ids[index],"parent_cache_row_order")
        e=endpoint["baseline_evaluation"]
        common={"kind","cache_key","row_key","origin_seed","origin_k","origin_index",
                "physical_record","semantic_forward","physical_arrays","state_before","state_after"}
        state=pin(encoded(self.states[str(a["seed"])]))
        need(e["cache_key"]==self.key and e["origin_seed"]==a["seed"]
             and e["origin_k"]==self.cache["origins"][str(a["seed"])]["k"] and e["origin_index"]==index
             and e["state_before"]==e["state_after"]==state
             and e["row_key"]["seed"]==a["seed"] and e["row_key"]["input_index"]==index
             and e["row_key"]["identifier"]==self.ids[index]
             and type(e["row_key"]["label"]) is int and 0<=e["row_key"]["label"]<10
             and e["row_key"]["public"]["bytes"]==1024 and e["row_key"]["target"]["bytes"]==512
             and endpoint["complete"] is True and endpoint["baseline_restored"] is True
             and endpoint["model_identity"]==self.models[str(a["seed"])],"same_saved_row_key_and_full_state")
        key=(a["seed"],index)
        if not a["hit"]:
            need(set(e)==common and e["kind"]=="origin" and key not in self.rows
                 and e["physical_record"]==pin(encoded(physical(endpoint)))
                 and e["semantic_forward"]==semantic(endpoint)
                 and e["row_key"]["public"]["sha256"]==endpoint["dense"]["calls"][0]["input_sha256"],
                 "unique_actual_baseline_origin_record")
            self.rows[key]=dict(evidence=e,nodes=pin(encoded(endpoint["nodes"])),metrics=pin(encoded(endpoint["metrics"])))
            self.origin_count+=1
        else:
            original=self.rows[key]
            extra={"trace_name","trace","array_name","array","source_trial","physical_forward_executed",
                   "node_compilation_executed","role_copy_executed","baseline_status"}
            prefix=str(a["seed"])+"/k"+str(e["origin_k"])+"/"
            stem=str((index//32)*32).zfill(3)
            trace,array=prefix+"TRACE_"+stem+".jsonl.gz",prefix+"ARRAYS_"+stem+".npz"
            need(set(e)==common|extra and e["kind"]=="hit"
                 and {k:v for k,v in e.items() if k in common and k!="kind"}
                    =={k:v for k,v in original["evidence"].items() if k!="kind"}
                 and e["trace_name"]==trace and e["trace"]==self.files[trace]
                 and e["array_name"]==array and e["array"]==self.files[array]
                 and e["source_trial"]==self.files[prefix+"TRIAL_RESULT.json"]
                 and all(e[k] is False for k in
                         ("physical_forward_executed","node_compilation_executed","role_copy_executed"))
                 and e["baseline_status"]=="already_original_no_restore_required" and "dense" not in endpoint
                 and endpoint["cached_reference_nodes"]==dict(attempted=141,returned=141)
                 and pin(encoded(endpoint["nodes"]))==original["nodes"]
                 and pin(encoded(endpoint["metrics"]))==original["metrics"],
                 "hit_reuses_complete_origin_without_fabricated_forward")
            self.hit_count+=1
        a["rows"]+=1
        return a["hit"]

    def volume_members(self,seed,k,start,members):
        selected=["input_index.npy","ids.npy"]+["baseline_"+n+".npy" for n in PHYSICAL]
        self.member_sizes[(seed,k,start)]=sum(members[n]["npy"]["bytes"] for n in selected)
        self.member_maximum[(seed,k,start)]=max(members[n]["npy"]["bytes"] for n in selected)

    def close_trial(self):
        a=self.active
        self.boot.need(a is not None and a["rows"]==512,"entire_cached_baseline_trial")
        self.ready.add(a["seed"])
        self.complete_trials+=1
        self.active=None

    def finish(self):
        need,result=self.boot.need,self.result
        need(self.active is None and self.ready==self.started and self.origin_count==512*len(self.started)
             and self.origin_count+self.hit_count==512*len(result["trials"])
             and self.complete_trials==len(result["trials"]),"all_origins_and_hits_checked")
        closed,events,expected_bytes=[],[],0
        def event(path,identity,expected):
            nonlocal expected_bytes
            events.append((str(path),identity,expected))
            expected_bytes+=identity["bytes"]
        source=self.root/"SOURCE_FREEZE.json"
        source_id=self.cache["key_fields"]["source_freeze"]
        event(source,source_id,None)
        seen,decoded,hit_trials=set(),0,0
        maximum_member, trace_reads=0,[]
        for trial in result["trials"]:
            seed,k=trial["seed"],trial["k"]
            origin=self.cache["origins"][str(seed)]
            hit=seed in seen
            closed.append(dict(seed=seed,k=k,kind="hit" if hit else "origin",
                origin_k=origin["k"],rows=512,volumes=16,complete=True))
            if hit:
                hit_trials+=1
                prefix=str(seed)+"/k"+str(origin["k"])+"/"
                for start in range(0,512,32):
                    for family,suffix in (("ARRAYS_",".npz"),("TRACE_",".jsonl.gz")):
                        name=prefix+family+str(start).zfill(3)+suffix
                        event(self.inner/name,self.files[name],self.files[name])
                    decoded+=self.member_sizes[(seed,origin["k"],start)]
                    maximum_member=max(maximum_member,self.member_maximum[(seed,origin["k"],start)])
                    trace_name=prefix+"TRACE_"+str(start).zfill(3)+".jsonl.gz"
                    extent=origin["raw_trace_bytes"][trace_name]
                    need(type(extent) is int and 0<extent<=1<<27,"bounded_origin_raw_trace")
                    trace_reads.append(dict(seed=seed,k=k,start=start,trace_name=trace_name,opened=True,
                        line_read_calls=32,eof_read_calls=1,lines=32,bytes_read=extent,
                        data_bytes=extent,sentinel_bytes=0,eof_checked=True,
                        close_attempted=True,closed=True,complete=True))
            else:
                for name in names(seed,k):
                    event(self.inner/name,self.files[name],None)
                seen.add(seed)
        event(source,source_id,source_id)
        for seed in sorted(self.started):
            origin=self.cache["origins"][str(seed)]
            wanted_raw={n:result["io_before_final_result"]["raw_reserved_bytes"][n]
                        for n in names(seed,origin["k"]) if n.endswith(".jsonl.gz")}
            need(origin["raw_trace_bytes"]==wanted_raw,"all_origin_raw_trace_extents")
            for name in names(seed,origin["k"]):
                event(self.inner/name,self.files[name],self.files[name])
        io=self.cache["IO"]
        need(self.cache["closed_trials"]==closed and len(io["events"])==len(events)
             and io["registered_caps"]==CAPS and self.cache["trace_reads"]==trace_reads,
             "exact_cached_source_sequence_and_trace_returned_bytes")
        for saved,(path,observed,expected) in zip(io["events"],events):
            need(set(saved)=={"path","expected","complete","bytes_read","observed","wall_ns","cpu_ns","reserved_bytes"}
                 and saved["path"]==path and saved["expected"]==expected and saved["observed"]==observed
                 and saved["bytes_read"]==observed["bytes"] and saved["reserved_bytes"]==observed["bytes"]+1
                 and saved["complete"] is True
                 and all(type(saved[n]) is int and saved[n]>=0 for n in ("wall_ns","cpu_ns")),
                 "whole_registered_cache_read_identity_and_cost")
        wanted=dict(input_file_read_attempts=len(events),input_file_read_returned=len(events),
            input_bytes_read=expected_bytes,NPZ_open_attempts=hit_trials*16,NPZ_open_returned=hit_trials*16,
            NPY_member_read_attempts=hit_trials*16*28,NPY_member_read_returned=hit_trials*16*28,
            NPY_uncompressed_bytes_read=decoded)
        need(io["registered_work"]==wanted and all(type(v) is int and v>=0 for v in io["registered_work"].values())
             and all(wanted[k]<=CAPS[k] for k in CAPS)
             and io["read_wall_ns"]==sum(e["wall_ns"] for e in io["events"])
             and io["read_cpu_ns"]==sum(e["cpu_ns"] for e in io["events"])
             and io["physical_model_calls"]==io["exp_log_calls"]==0,"actual_cache_IO_not_free_or_forward")
        need(io["first_rejection"] is None and io["cleanup_failures"]==[]
             and set(io["byte_reservations"])=={"input_bytes_read","NPY_uncompressed_bytes_read"},
             "no_hidden_cache_read_or_cleanup_failure")
        for key,count,total,maximum in (
            ("input_bytes_read",len(events),expected_bytes,max(v[1]["bytes"] for v in events)+1),
            ("NPY_uncompressed_bytes_read",hit_trials*16*28,decoded,maximum_member+1 if hit_trials else 0)):
            required=dict(attempted=count,admitted=count,completed=count,failed=0,refused=0,
                reserved_bytes=total+count,returned_bytes=total,released_unused_bytes=count,
                outstanding_bytes=0,maximum_outstanding_bytes=maximum)
            need(io["byte_reservations"][key]==required
                 and all(type(v) is int for v in io["byte_reservations"][key].values()),
                 "independent_byte_reservation_refold:"+key)
        self.finished=True
        return dict(schema="hepta.baseline-forward-reuse.parent-closure.started.v1",complete=True,
            started_seeds=sorted(self.started),
            origin_rows=self.origin_count,hit_rows=self.hit_count,trials=self.complete_trials,
            cache_key=self.key,actual_child_cache_IO=wanted,new_parent_model_calls=0,new_parent_exp_log_calls=0,
            scope="Independent origin/byte/state/IO join; forward provenance is the original complete trace.")

    def report(self):
        return dict(schema="hepta.baseline-forward-reuse.parent-progress.v1",
            complete=self.finished,origin_rows=self.origin_count,hit_rows=self.hit_count,
            closed_trials=self.complete_trials,ready_seeds=sorted(self.ready),
            active=None if self.active is None else dict(self.active),
            new_parent_model_calls=0,new_parent_exp_log_calls=0)
