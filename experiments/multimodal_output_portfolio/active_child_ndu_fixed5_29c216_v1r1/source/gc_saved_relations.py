"""Independent saved-word causal joins; never calls a forward, VJP, CE or codec."""
from collections import Counter
from fractions import Fraction
import hashlib,math,struct
import gc_io as io

COLUMNS=("J","H_T","H_I","H_A","H_V")
CASES=("center","parameters_minus","parameters_plus","gain_minus","gain_plus")
KEYS=(("stop",),)+tuple(("paid",m,s) for m in range(4) for s in (-1,1))
PARAMETERS=("T_weight","T_bias","I_weight","I_bias","A_weight","A_bias","V_weight","V_bias",
            "modal_drive","critic_weight","critic_bias")

def words(a):
    import numpy as np
    if type(a) is not np.ndarray:raise TypeError("Exact saved ndarray")
    return {"dtype":a.dtype.str,"shape":list(a.shape),"bytes":a.nbytes,
            "sha256":io.sha(a.tobytes(order="C"))}

def project(value):
    """Small relation projection only AFTER whole typed graph validation."""
    import numpy as np
    active=set();visits=0
    def walk(v):
        nonlocal visits
        visits+=1
        if visits>200000:raise ValueError("Finite saved relation projection")
        if type(v) is np.ndarray:return {"array_words":words(v)}
        if type(v) is Fraction:return {"fraction":[str(v.numerator),str(v.denominator)]}
        if type(v) is bytes:return {"bytes":len(v),"sha256":io.sha(v)}
        if type(v) is float:
            if not math.isfinite(v):raise ValueError("Finite saved relation scalar")
            return {"f64":struct.pack(">d",v).hex()}
        if v is None or type(v) in (str,int,bool):return v
        if type(v) not in (tuple,list,dict):raise TypeError("Inert saved relation only")
        if id(v) in active:raise ValueError("No relation cycle")
        active.add(id(v))
        try:
            if type(v) is dict:return {k:walk(x) for k,x in v.items()}
            return tuple(walk(x) for x in v)
        finally:active.remove(id(v))
    return walk(value)

def node(v):
    return {k:project(v[k]) for k in ("identity","key","base_identity","owner_identity","packet_identity",
        "parent_identity","physical_identity","flow_identity","state","raws","outputs",
        "path_budget","event_identity","time")}

class Relations:
    def __init__(self,gate):
        self.gate=gate;self.counts=Counter();self.entries={};self.objects={}
        self.native=[];self.projection_bytes=0;self.active_group=None;self.groups={}
    def save(self,e,value):
        raw=io.json_bytes(value);self.projection_bytes+=len(raw)
        if self.projection_bytes>64<<20:raise ValueError("Finite retained semantic projection cap")
        self.objects[e["sequence"]]=value
    def ingest(self,e,v):
        import numpy as np
        label=e["label"];self.entries[e["sequence"]]=e;self.counts[label]+=1
        if label in ("gc.stop_current_output","gc.actual_child_output"):
            self.save(e,node(v))
        elif label=="gc.complete_physics":
            t=v["trace"]
            self.save(e,{"identity":v["identity"],"parent_identity":v["parent_identity"],
              "mode":v["mode"],"sign":v["sign"],"cache":v["cache"]["identity"],
              "readout":v["cache"]["readout_tape"]["identity"],"state":project(v["state"]),
              "initial":project(t["initial"]),"parameters":project(t["parameters"]),
              "inputs":project(t["inputs"]),"ticks":len(t["steps"])})
        elif label=="active.forward.return":
            p=v["parent_original"];modes=v["active_modes"]
            self.gate("active_forward_aliases",v["output"]["state"] is p["state"]
                and all(v["output"][role][m] is p[role][m] for m in range(4) if m not in modes
                        for role in ("raws","outputs")),{"entry":e["sequence"]})
            self.save(e,{"identity":v["identity"],"mask":v["mask"],"modes":modes,
              "owner_identity":v["owner_identity"],"parent_identity":v["parent_identity"],
              "cache_identity":v["cache_identity"],"parent_origin":p["origin_node_identity"],
              "readout_identity":p["composed"]["readout_tape"]["identity"],
              "state":project(v["output"]["state"]),"raws":project(v["output"]["raws"]),
              "outputs":project(v["output"]["outputs"]),"candidate_returns":v["candidate_returns"],
              "remaining_after":v["remaining_after"],"gains":v["gains"],"duration":v["duration"],
              "cash_increment":project(v["cash_increment"]),"cash_after":project(v["cash_after"]),
              "already_paid_prefix":project(v["already_paid_prefix"])})
        elif label.startswith("active.candidate.") and label.endswith(".return"):
            self.save(e,{"identity":v["identity"],"mode":v["modality"],
                "owner":v["owner"]["identity"],"cache":v["source_composed_identity"]})
        elif label.startswith("gc.terminal.") and label.endswith(".request"):
            self.save(e,{"row":v["args"][0],"key":v["args"][1],"node":node(v["args"][2])})
        elif label=="gc.native_callback":
            self.native.append(v);self.save(e,project(v))
        elif label=="gc.active_batch.begin":
            fid=v["forward_identity"]
            self.gate("unique_once_active_batch",fid not in self.groups,{"forward":fid})
            self.groups[fid]={"begin":v,"returns":{},"readout":{},"candidates":{},"candidate_results":{},"complete":None}
            self.active_group=fid;self.save(e,project(v))
        elif label.startswith("gc.active_batch."):
            if self.active_group is None:raise ValueError("Reverse outside actual active batch")
            g=self.groups[self.active_group];parts=label.split(".")
            if label=="gc.active_batch.complete":
                g["complete"]=v;self.save(e,project(v));self.active_group=None
            elif len(parts)>=3 and parts[2] in COLUMNS:
                col=parts[2]
                if label.endswith(".once_child_readout.request"):
                    g["readout"][col]={"tape":v["args"][0]["identity"],"seed":words(v["args"][1])}
                elif label.endswith(".once_child_readout.return"):
                    g["readout"][col]["weights"]=project(v["weights"])
                elif label.endswith(".candidate_raw.return"):
                    g["candidate_results"][col]=project({k:v[k] for k in (
                        "text_weight","text_bias","numeric_weights","numeric_biases")})
                elif label.endswith(".candidate_raw.request"):
                    g["candidates"][col]={"cache":v["args"][2]["identity"],"candidate":v["args"][3]["identity"]}
                elif label=="gc.active_batch."+col+".return":
                    if col in g["returns"]:raise ValueError("Duplicate active column")
                    g["returns"][col]={"forward_identity":v["forward_identity"],
                        "feature_bar":words(v["feature_bar"]),"calls":(v["candidate_raw_calls"],v["readout_calls"]),
                        "remaining":v["remaining_after"],"receipt":e["sequence"],
                        "fixed_readout_diagnostic":project(v["fixed_readout_diagnostic"]),
                        "parameters":project(v["parameters"])}
                self.save(e,project(v) if label.endswith(".return") and ".candidate_raw." not in label
                          and ".once_child_readout." not in label else {"label":label})
        elif (label in ("gc.complete_row_index","gc.complete_scalar_graph_index","gc.complete_case",
             "gc.complete_directional_VJP","gc.complete_qualification_result","gc.actual_loaded_complete_result",
             "gc.actual_count_admission","gc.original_input_ledger","gc.original_checkpoint_ledger",
             "gc.actual_physics_and_prefix_ledger","gc.complete_five_column_VJP")
             or label.startswith("gc.native.") or
             (label.startswith("gc.terminal.") and label.endswith(".return")) or
             (label.startswith("gc.") and label.endswith(".complete_scalar_forward")) or
             (label.startswith("gc.C0_vjp.") and label.endswith(".request")) or
             (label.startswith("gc.") and ".fixed_fd." in label and label.endswith(".return"))):
            if label=="gc.complete_five_column_VJP":
                self.save(e,{k:project(v[k]) for k in ("parameter_order","parameter_matrix","native_VJP",
                     "active_tapes_consumed_once","columns")})
            else:self.save(e,project(v))
    def one(self,label,phase=None):
        a=[(i,self.objects[i]) for i,e in self.entries.items()
           if e["label"]==label and (phase is None or e["phase"]==phase)]
        self.gate("one_named_saved_return",len(a)==1,{"label":label,"phase":phase,"count":len(a)})
        return a[0]
    def ref(self,r,label):
        e=self.entries[r["sequence"]]
        self.gate("original_durable_reference",r["durable"] is True and r["sha256"]==e["sha256"]
            and e["label"]==label,{"sequence":e["sequence"],"label":label})
        return self.objects[r["sequence"]]
    def native_join(self):
        wire=[x for x in self.native if x["operation"]=="native_numeric"]
        self.gate("fresh_native_fixed_callbacks",len(self.native)==199 and len(wire)==100,{})
        req={x["sequence"]:x for x in wire if x["phase"]=="request"}
        ret={x["sequence"]:x for x in wire if x["phase"]=="returned"}
        expected=["HELLO"]+["LINEARIZE"]*8+["VJP"]*8+["LINEARIZE"]*32+["QUIT"]
        self.gate("native_unique_complete_commands",len(req)==len(ret)==50
            and set(req)==set(ret)==set(range(1,51)),{})
        native_children=[]
        for i,op in enumerate(expected,1):
            q,r=req[i],ret[i];qb=bytes.fromhex(q["raw_hex"]);rb=bytes.fromhex(r["raw_hex"])
            qs=qb[:-1].decode("ascii").split("\t");rs=rb[:-1].decode("ascii").split("\t")
            self.gate("complete_native_wire_binding",qb.endswith(b"\n") and rb.endswith(b"\n")
                and b"\r" not in qb+rb and q["command"]==r["command"]==op
                and qs[:2]==[op,str(i)] and rs[:4]==["OK",str(i),op,q["request_sha256"]]
                and q["request_sha256"]==io.sha(qb[:-1]) and r["return_sha256"]==io.sha(rb)
                and rs[-1]=="DENY_ALL",{"command":i,"operation":op})
            if op=="LINEARIZE":
                self.gate("native_linearize_width",len(qs)==9 and len(rs)==22 and rs[4]==str(i),{"command":i})
                native_children.append(tuple(qs[-2:]))
            if op=="VJP":
                self.gate("native_center_handle_once",qs[2]==str(i-8) and len(qs)==6 and len(rs)==17,{"command":i})
        terminal=[x for x in self.native if x["operation"]=="native_worker_terminal"]
        self.gate("actual_native_terminal",len(terminal)==1 and terminal[0]["exit_code"]==0
            and terminal[0]["commands"]==50 and terminal[0]["contexts"]==40
            and terminal[0]["failed"] is False and terminal[0]["terminated_on_failure"] is False
            and terminal[0]["stdout_tail_hex"]=="" and terminal[0]["stderr_hex"]=="",{})
        requests=[self.objects[i] for i,e in self.entries.items() if e["label"].startswith("gc.native.")
                  and e["label"].endswith(".request")]
        self.gate("same_actual_C0_children_on_wire",len(requests)==40
            and all(tuple(x["f64"] for x in r["children"])==words for r,words in zip(requests,native_children)),{})
    def finish(self,public_result):
        self.native_join()
        row_indices=[(i,self.objects[i]) for i,e in self.entries.items() if e["label"]=="gc.complete_row_index"]
        self.gate("fixed_ten_original_rows",len(row_indices)==10,{})
        flows={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="active.forward.return"}
        physics={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="gc.complete_physics"}
        nodes={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"] in ("gc.stop_current_output","gc.actual_child_output")}
        self.gate("complete_actual_return_inventory",
            self.counts["active.forward.return"]==80 and self.counts["gc.complete_physics"]==80
            and self.counts["gc.actual_child_output"]==80 and self.counts["gc.stop_current_output"]==10,{})
        fixed={"gc.complete_case":5,"gc.complete_five_column_VJP":1,"gc.visible_critic:return":10,
            "gc.visible_policy:return":10,"gc.active_batch.begin":16,"gc.active_batch.complete":16,
            "gc.complete_scalar_graph_index":5}
        self.gate("fixed_named_return_counts",all(self.counts[k]==v for k,v in fixed.items()),
            {"expected":fixed,"actual":{k:self.counts[k] for k in fixed}})
        suffixes={".candidate_raw.return":80,".once_child_readout.return":80,
            ".actual_trace.return":80,".once_root_readout.return":10,
            ".once_initial.return":10,".once_input.return":10,".critic_vjp.return":10}
        self.gate("fixed_reverse_return_counts",all(sum(n for k,n in self.counts.items()
            if k.startswith("gc.") and k.endswith(s))==v for s,v in suffixes.items()),{})
        self.gate("complete_CE_and_C0_returns",
            sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith(".cell.return"))==235
            and sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith((".raw.return",".zero.return")))==470
            and sum(n for k,n in self.counts.items() if k.startswith("gc.C0_vjp.") and k.endswith(".return"))==8,{})
        for _,row in row_indices:
            self.gate("fixed_actual_node_order",tuple(x[0] for x in row["node_returns"])==KEYS,{})
            for key,identity,ref in row["node_returns"]:
                label="gc.stop_current_output" if key==("stop",) else "gc.actual_child_output"
                n=self.ref(ref,label)
                self.gate("row_node_receipt_join",n["identity"]==identity and n["key"]==key
                    and n["owner_identity"]==row["owner_identity"] and n["packet_identity"]==row["packet_identity"],{})
                if key==("stop",):continue
                f=flows[n["flow_identity"]];p=physics[n["physical_identity"]];m=key[1]
                self.gate("real_physics_then_active_output",p["parent_identity"]==row["parent_identity"]
                    and p["mode"]==m and p["sign"]==key[2] and p["ticks"]==16
                    and f["parent_origin"]==p["identity"] and f["cache_identity"]==p["cache"]
                    and f["mask"]==1<<m and tuple(f["modes"])==(m,)
                    and f["state"]==n["state"] and f["raws"]==n["raws"] and f["outputs"]==n["outputs"],{})
                for c in f["candidate_returns"]:
                    original=self.ref(c["receipt"],"active.candidate."+str(m)+".return")
                    self.gate("same_actual_active_candidate",c["identity"]==original["identity"]
                        and original["owner"]==f["owner_identity"] and original["cache"]==f["cache_identity"],{})
        terminal_requests=[(self.entries[i],v) for i,v in self.objects.items()
                           if self.entries[i]["label"].startswith("gc.terminal.") and self.entries[i]["label"].endswith(".request")]
        self.gate("all_ninety_actual_terminal_inputs",len(terminal_requests)==90,{})
        for e,q in terminal_requests:
            n=nodes[q["node"]["identity"]]
            self.gate("terminal_consumes_actual_generated_words",q["node"]==n,{})
            _,ret=self.one(e["label"][:-8]+".return",e["phase"])
            self.gate("terminal_result_source_binding",ret["node_identity"]==n["identity"]
                and ret["hard_gradient"] is False and ret["kinds"]==("declared_smooth_terminal",)*5,{})
        self.gate("sixteen_consumed_contexts",len(self.groups)==16 and self.active_group is None,{})
        for fid,g in self.groups.items():
            f=flows[fid]
            original_forward=self.ref(g["begin"]["forward_receipt"],"active.forward.return")
            self.gate("same_forward_consumed_once",original_forward["identity"]==fid,{})
            self.gate("five_columns_of_same_context",tuple(g["returns"])==COLUMNS
                and set(g["readout"])==set(COLUMNS) and set(g["candidates"])==set(COLUMNS)
                and set(g["candidate_results"])==set(COLUMNS)
                and g["complete"] is not None and g["begin"]["original_context_transferred_once"] is True,{})
            for col in COLUMNS:
                r=g["returns"][col];rd=g["readout"][col];ca=g["candidates"][col]
                self.gate("candidate_and_once_readout_actual_join",r["forward_identity"]==fid and r["calls"]==(1,1)
                    and rd["tape"]==f["readout_identity"] and rd["seed"]==r["feature_bar"]
                    and rd["weights"]==r["fixed_readout_diagnostic"]
                    and g["candidate_results"][col]==r["parameters"]
                    and ca["cache"]==f["cache_identity"]
                    and ca["candidate"]==f["candidate_returns"][0]["identity"],{"column":col})
            self.gate("five_reserved_reverse_calls_closed",not any(g["returns"][COLUMNS[-1]]["remaining"].values())
                and tuple(x[0] for x in g["complete"]["returns"])==COLUMNS,{})
            for col,ref in g["complete"]["returns"]:
                self.ref(ref,"gc.active_batch."+col+".return")
                self.gate("complete_batch_original_return",ref["sequence"]==g["returns"][col]["receipt"],{})
        for case in CASES:
            _,c=self.one("gc.complete_case",case+"_objective")
            _,g=self.one("gc.complete_scalar_graph_index",case+"_objective")
            self.gate("same_C0_and_four_H_graph",c["case"]==case and c["row_identities"]==g["row_identities"]
                and c["values"]==g["values"] and c["definitions"]==g["definitions"]
                and g["same_generated_graph_for_J_and_H"] is True and g["LINEARIZE"]==8,{})
            for name in COLUMNS:
                self.one("gc."+name+".complete_scalar_forward",case+"_objective")
        _,center=self.one("gc.complete_case","center_objective")
        self.gate("only_the_actual_center_contexts_consumed",set(self.groups)==
            {fid for row in center["child_flow_identities"] for fid in row},{})
        _,actual=self.one("gc.actual_loaded_complete_result")
        self.gate("complete_saved_result_matches_public",actual==project(public_result),{})
        for c in COLUMNS:
            for direction in ("parameters","gain"):
                self.one("gc.fixed_fd."+c+"."+direction+".return","fixed_comparisons")
        self.gate("fixed_ten_comparisons",len(public_result["comparisons"])==10
            and all(v["passed"] is True for v in public_result["comparisons"].values()),{})
        self.gate("original_source_matrix_admission",public_result["actual_counts"]["passed"] is True
            and public_result["actual_counts"]["actual"]==public_result["actual_counts"]["expected"]
            and public_result["native_commands"]==50 and public_result["native_contexts"]==40
            and public_result["center_reverse"]["parameter_shape"]==[16255,5]
            and public_result["passed"] is True,{})
        return {"node_returns":90,"physical_child_returns":80,"active_flow_returns":80,
            "distinct_node_identities":len(nodes),"distinct_physics_identities":len(physics),
            "distinct_active_flow_identities":len(flows),"native_commands":50,
            "native_LINEARIZE":40,"native_VJP":8,"five_column_contexts":16,
            "readout_request_return_joins":80,"terminal_actual_word_joins":90,
            "retained_projection_bytes":self.projection_bytes,
            "model_codec_gradient_reexecution":0,"rigorous_derivative_error_claim":False}

