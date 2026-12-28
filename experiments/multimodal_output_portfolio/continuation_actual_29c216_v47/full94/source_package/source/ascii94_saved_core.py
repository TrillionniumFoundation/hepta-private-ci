"""Original B R1 saved GC/native joins; only the new endpoint label differs.

The original two N2 /16 LIN/8 VJP/94 CE mathematics and joins are unchanged.
"""
from gc_saved_relations import COLUMNS, KEYS
import gh_io as io


class CoreJoins:
    def native_join(self):
        wire=[x for x in self.native if x["operation"]=="native_numeric"]
        self.gate("fresh_native_fixed_callbacks",len(self.native)==103 and len(wire)==52,{})
        req={x["sequence"]:x for x in wire if x["phase"]=="request"}
        ret={x["sequence"]:x for x in wire if x["phase"]=="returned"}
        expected=["HELLO"]+["LINEARIZE"]*8+["VJP"]*8+["LINEARIZE"]*8+["QUIT"]
        self.gate("native_unique_complete_commands",len(req)==len(ret)==26
            and set(req)==set(ret)==set(range(1,27)),{})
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
            and terminal[0]["commands"]==26 and terminal[0]["contexts"]==16
            and terminal[0]["failed"] is False and terminal[0]["terminated_on_failure"] is False
            and terminal[0]["stdout_tail_hex"]=="" and terminal[0]["stderr_hex"]=="",{})
        requests=[self.objects[i] for i,e in self.entries.items() if e["label"].startswith("gc.native.")
                  and e["label"].endswith(".request")]
        self.gate("same_actual_C0_children_on_wire",len(requests)==16
            and all(tuple(x["f64"] for x in r["children"])==words for r,words in zip(requests,native_children)),{})
    def core_join(self):
        self.native_join()
        row_indices=[(i,self.objects[i]) for i,e in self.entries.items() if e["label"]=="gc.complete_row_index"]
        self.gate("fixed_four_original_rows",len(row_indices)==4,{})
        flows={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="active.forward.return"}
        physics={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="gc.complete_physics"}
        nodes={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"] in ("gc.stop_current_output","gc.actual_child_output")}
        self.gate("complete_actual_return_inventory",
            self.counts["active.forward.return"]==32 and self.counts["gc.complete_physics"]==32
            and self.counts["gc.actual_child_output"]==32 and self.counts["gc.stop_current_output"]==4,{})
        fixed={"ascii94.generated_endpoint":2,"gc.complete_five_column_VJP":1,"gc.visible_critic:return":4,
            "gc.visible_policy:return":4,"gc.active_batch.begin":16,"gc.active_batch.complete":16,
            "gc.complete_scalar_graph_index":2}
        self.gate("fixed_named_return_counts",all(self.counts[k]==v for k,v in fixed.items()),
            {"expected":fixed,"actual":{k:self.counts[k] for k in fixed}})
        suffixes={".candidate_raw.return":80,".once_child_readout.return":80,
            ".actual_trace.return":80,".once_root_readout.return":10,
            ".once_initial.return":10,".once_input.return":10,".critic_vjp.return":10}
        self.gate("fixed_reverse_return_counts",all(sum(n for k,n in self.counts.items()
            if k.startswith("gc.") and k.endswith(s))==v for s,v in suffixes.items()),{})
        self.gate("complete_CE_and_C0_returns",
            sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith(".cell.return"))==94
            and sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith((".raw.return",".zero.return")))==188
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
        self.gate("all_thirty_six_actual_terminal_inputs",len(terminal_requests)==36,{})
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
        before_rows=[r for i,r in row_indices if self.entries[i]['phase'].startswith('before_generate_row')]
        before_nodes={identity for r in before_rows for key,identity,ref in r['node_returns'] if key!=('stop',)}
        self.gate('reverse_only_original_before_contexts',len(before_rows)==2 and set(self.groups)==
            {nodes[n]['flow_identity'] for n in before_nodes},{})
        for phase in ('before_objective','after_objective'):
            _,graph=self.one('gc.complete_scalar_graph_index',phase)
            self.gate('same_original_scalar_graph',graph['LINEARIZE']==8
                and graph['same_generated_graph_for_J_and_H'] is True,{})
            for name in COLUMNS:self.one('gc.'+name+'.complete_scalar_forward',phase)
