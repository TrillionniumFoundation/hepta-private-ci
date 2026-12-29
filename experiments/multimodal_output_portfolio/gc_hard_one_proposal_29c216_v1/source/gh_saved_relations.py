"""Saved-only full joins for the new hard72/one-proposal profile; no numerical replay."""
from fractions import Fraction
import hashlib, json, math, struct
from gc_saved_relations import Relations as Base, project, words, COLUMNS, KEYS, PARAMETERS
import gh_contract as R
import gh_io as io

def arrays_from_owners(owner, control):
    return dict(zip(PARAMETERS, (owner['text_owner']['weight'], owner['text_owner']['bias'],
        owner['weights'][0], owner['biases'][0], owner['weights'][1], owner['biases'][1],
        owner['weights'][2], owner['biases'][2], owner['drive_raw'], control['weight'], control['bias'])))

def fingerprint(v): return io.sha(io.json_bytes(project(v)))
def original_payloads(v): return tuple({'bytes':len(b),'sha256':io.sha(b)} for b in v)

class Relations(Base):
    def __init__(self, gate):
        super().__init__(gate)
        self.capsules={}
    def ingest(self, e, v):
        super().ingest(e, v)
        label=e['label']
        if label.startswith('gc.') and label.endswith('.complete_VJP'):
            self.save(e,project(v))
        elif label=='gh.complete_bundle':
            self.gate('actual_complete_bundle_payloads',v['payload_pins']==original_payloads(v['emitted']['payloads']),{'sequence':e['sequence']})
            self.save(e,{k:project(v[k]) for k in ('endpoint','row','key','row_identity','node_identity',
                'observation_identity','owner_identity','output_identity','payload_pins','original_emit_call')}
                | {'outputs':project(v['outputs'])})
        elif label=='gh.actual_emit:return':
            self.save(e,{'payloads':original_payloads(v['payloads']),
                         'observation_identity':v['observation_identity'],'target_accesses':v['target_accesses']})
        elif label=='gh.actual_hard_reward:request':
            self.save(e,{'id':v['id'],'packet':v['args'][0]['identity'],
                'payloads':original_payloads(v['args'][1]['payloads']),
                'target_row_fingerprint':fingerprint(v['args'][2])})
        elif label=='gh.actual_hard_reward:return': self.save(e,project(v))
        elif label=='gh.target_cache.return':
            self.save(e,{k:project(v[k]) for k in ('endpoint','generation_identity','request_receipt',
                'value_digest','source_manifest_sha256','target_manifest_sha256','original_export_evidence',
                'full_export_body_reads_so_far','new_private_target_source_reads','new_target_decodes')}
                | {'target_law_identity':v['value']['target_law_identity'],
                   'observation_identities':v['value']['observation_identities'],
                   'target_row_fingerprints':tuple(fingerprint(x) for x in v['value']['targets'])})
        elif label=='gh.proposal.request':
            self.save(e,{'owner_identity':v['owner']['identity'],'control_identity':v['control']['identity'],
                'current':project(arrays_from_owners(v['owner'],v['control'])),
                'directions':project(v['directions']),'step':project(v['step']),
                'source_manifest_sha256':v['source_manifest_sha256']})
        elif label=='gh.proposal.return':
            self.save(e,{'old_actuator_identity':v['old_actuator_identity'],
                'old_critic_identity':v['old_critic_identity'],'owner_identity':v['actuator']['identity'],
                'control_identity':v['critic']['identity'],
                'actual_parameter_words':project(arrays_from_owners(v['actuator'],v['critic'])),
                **{k:project(v[k]) for k in ('step','proposal_source','proposal_source_sha256','changes',
                    'direction_identity','full_new_hard_generation_required','old_hard_G_M_cache_reusable',
                    'hard_NDU_gradient_claimed','automatic_adoption')}})
        elif label=='gh.final_saved_parameter_choice':
            self.save(e,{'decision':v['decision'],'owner_identity':v['owner']['identity'],
                'control_identity':v['control']['identity'],'trial_owner_identity':v['trial_owner']['identity'],
                'trial_control_identity':v['trial_control']['identity'],'external_adoption':v['external_adoption']})
        elif label=='gh.pre_target_full_readback':
            self.save(e,{'passed':v['passed'],'logical_captures':v['logical_captures'],
                'model_or_codec_replays':v['model_or_codec_replays'],'live_constructors':v['live_constructors']})
        elif label=='gh.endpoint.complete_word_binding':
            self.save(e,project(v)); self.capsules[v['endpoint']]=e['sequence']
        elif label=='Direct.export.raw_return':
            self.gate('actual_old_export_bytes',len(v['bytes'])==v['pin']['bytes'] and io.sha(v['bytes'])==v['pin']['sha256'],{'name':v['name']})
            self.save(e,{'name':v['name'],'pin':v['pin']})
        elif label.startswith('gh.') or label in ('Direct.export.request','Direct.export.parsed_return'):
            if label in ('gh.old_export_loader.complete_plain_return',):
                self.save(e,{'target_value_fingerprint':fingerprint(v['value']),
                    'terminal_definition_identity':v['old_terminal_identity']})
            elif label=='Direct.export.parsed_return': pass
            else:self.save(e,project(v))

    def native_join(self):
        wire=[x for x in self.native if x["operation"]=="native_numeric"]
        self.gate("fresh_native_fixed_callbacks",len(self.native)==135 and len(wire)==68,{})
        req={x["sequence"]:x for x in wire if x["phase"]=="request"}
        ret={x["sequence"]:x for x in wire if x["phase"]=="returned"}
        expected=["HELLO"]+["LINEARIZE"]*16+["VJP"]*8+["LINEARIZE"]*8+["QUIT"]
        self.gate("native_unique_complete_commands",len(req)==len(ret)==34
            and set(req)==set(ret)==set(range(1,35)),{})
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
            and terminal[0]["commands"]==34 and terminal[0]["contexts"]==24
            and terminal[0]["failed"] is False and terminal[0]["terminated_on_failure"] is False
            and terminal[0]["stdout_tail_hex"]=="" and terminal[0]["stderr_hex"]=="",{})
        requests=[self.objects[i] for i,e in self.entries.items() if e["label"].startswith("gc.native.")
                  and e["label"].endswith(".request")]
        self.gate("same_actual_C0_children_on_wire",len(requests)==24
            and all(tuple(x["f64"] for x in r["children"])==words for r,words in zip(requests,native_children)),{})
    def finish(self,public_result):
        self.native_join()
        row_indices=[(i,self.objects[i]) for i,e in self.entries.items() if e["label"]=="gc.complete_row_index"]
        self.gate("fixed_four_original_rows",len(row_indices)==4,{})
        flows={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="active.forward.return"}
        physics={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"]=="gc.complete_physics"}
        nodes={v["identity"]:v for i,v in self.objects.items() if self.entries[i]["label"] in ("gc.stop_current_output","gc.actual_child_output")}
        self.gate("complete_actual_return_inventory",
            self.counts["active.forward.return"]==32 and self.counts["gc.complete_physics"]==32
            and self.counts["gc.actual_child_output"]==32 and self.counts["gc.stop_current_output"]==4,{})
        fixed={"gh.generated_endpoint":2,"gc.complete_five_column_VJP":1,"gc.visible_critic:return":4,
            "gc.visible_policy:return":4,"gc.active_batch.begin":16,"gc.active_batch.complete":16,
            "gc.complete_scalar_graph_index":3}
        self.gate("fixed_named_return_counts",all(self.counts[k]==v for k,v in fixed.items()),
            {"expected":fixed,"actual":{k:self.counts[k] for k in fixed}})
        suffixes={".candidate_raw.return":80,".once_child_readout.return":80,
            ".actual_trace.return":80,".once_root_readout.return":10,
            ".once_initial.return":10,".once_input.return":10,".critic_vjp.return":10}
        self.gate("fixed_reverse_return_counts",all(sum(n for k,n in self.counts.items()
            if k.startswith("gc.") and k.endswith(s))==v for s,v in suffixes.items()),{})
        self.gate("complete_CE_and_C0_returns",
            sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith(".cell.return"))==141
            and sum(n for k,n in self.counts.items() if k.startswith("gc.") and k.endswith((".raw.return",".zero.return")))==282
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
        self.gate("all_fifty_four_actual_terminal_inputs",len(terminal_requests)==54,{})
        for e,q in terminal_requests:
            n=nodes[q["node"]["identity"]]
            self.gate("terminal_consumes_actual_generated_words",q["node"]==n,{})
            _,ret=self.one(e["label"][:-8]+".return",e["phase"])
            self.gate("terminal_result_source_binding",ret["node_identity"]==n["identity"]
                and ret["hard_gradient"] is False and ret["kinds"]==(("declared_smooth_terminal",)*5 if e["phase"]=="surrogate_before" else ("retained_hard_constant",)*5),{})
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
        before_rows=[r for i,r in row_indices if self.entries[i]['phase'].startswith('before_row')]
        before_nodes={identity for r in before_rows for key,identity,ref in r['node_returns'] if key!=('stop',)}
        self.gate('reverse_only_original_before_contexts',len(before_rows)==2 and set(self.groups)==
            {nodes[n]['flow_identity'] for n in before_nodes},{})
        for phase in R.OBJECTIVES:
            _,graph=self.one('gc.complete_scalar_graph_index',phase)
            self.gate('same_original_scalar_graph',graph['LINEARIZE']==8
                and graph['same_generated_graph_for_J_and_H'] is True,{})
            for name in COLUMNS:self.one('gc.'+name+'.complete_scalar_forward',phase)
        bundle_rows=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='gh.complete_bundle']
        hard_rows=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='gh.bound_hard_return']
        self.gate('exact_new_hard_matrix',len(bundle_rows)==len(hard_rows)==36
            and self.counts['gh.actual_emit:return']==self.counts['gh.actual_hard_reward:return']==36
            and self.counts['codec.serialize:return']==144 and self.counts['codec.decode:return']==296
            and self.counts['codec.visible:return']==288,{})
        by_bundle={(v['endpoint'],v['row'],v['key']):(i,v) for i,v in bundle_rows}
        by_hard={(v['endpoint'],v['row'],v['key']):(i,v) for i,v in hard_rows}
        self.gate('no_missing_or_duplicate_hard_nodes',len(by_bundle)==len(by_hard)==36,{})
        seals={};releases={};endpoint_summaries={}
        for endpoint in R.ENDPOINTS:
            si,sealed=self.one('gh.complete_generation_seal',endpoint+'_closed')
            qseq,request=self.one('gh.target_cache.request',endpoint+'_closed')
            rseq,released=self.one('gh.target_cache.return',endpoint+'_closed')
            rb=self.ref(sealed['value']['full_readback_receipt'],'gh.pre_target_full_readback')
            self.gate('new72_seal_precedes_target',sealed['value']['endpoint']==endpoint
                and sealed['value']['bundles']==18 and sealed['value']['payloads']==72
                and sealed['value']['full_typed_readback_passed'] is True and rb['passed'] is True
                and rb['model_or_codec_replays']==rb['live_constructors']==0
                and sealed['value']['full_readback_receipt']['sequence']<si<qseq<rseq
                and request['generation_identity']==released['generation_identity']==sealed['identity']
                and self.ref(request['generation_receipt'],'gh.complete_generation_seal')==sealed
                and self.ref(released['request_receipt'],'gh.target_cache.request')==request,{})
            seals[endpoint]=(si,sealed);releases[endpoint]=(rseq,released)
            prefix=[(i,v) for i,v in bundle_rows if v['endpoint']==endpoint]
            self.gate('fixed_row_node_bundle_order',[(v['row'],v['key']) for i,v in prefix]==
                [(r,k) for r in range(2) for k in KEYS] and all(i<si for i,v in prefix),{})
            for item in sealed['value']['entries']:
                bi,bundle=by_bundle[(endpoint,item['row'],item['key'])]
                self.gate('generation_manifest_actual_bundle',self.ref(item['receipt'],'gh.complete_bundle')==bundle
                    and item['payload_pins']==bundle['payload_pins']
                    and item['node_identity']==bundle['node_identity'],{})
                n=nodes[bundle['node_identity']]
                original_emit=self.ref(bundle['original_emit_call']['return_receipt'],'gh.actual_emit:return')
                self.ref(bundle['original_emit_call']['request_receipt'],'gh.actual_emit:request')
                self.gate('generated_output_to_original_codec',bundle['outputs']==n['outputs']
                    and bundle['owner_identity']==n['owner_identity']
                    and original_emit['payloads']==bundle['payload_pins']
                    and original_emit['observation_identity']==n['packet_identity']
                    and original_emit['target_accesses']==0,{})
                hi,hard=by_hard[(endpoint,item['row'],item['key'])]
                call=hard['original_reward_call']
                q=self.ref(call['request_receipt'],'gh.actual_hard_reward:request')
                ret=self.ref(call['return_receipt'],'gh.actual_hard_reward:return')
                self.gate('exact_reward_after_same_target_and_payload',rseq<call['request_receipt']['sequence']
                    <call['return_receipt']['sequence']<hi
                    and q['payloads']==bundle['payload_pins'] and q['packet']==n['packet_identity']
                    and q['target_row_fingerprint']==released['target_row_fingerprints'][item['row']]
                    and ret==hard['hard_return'] and hard['generation_identity']==sealed['identity']
                    and self.ref(hard['bundle_receipt'],'gh.complete_bundle')==bundle
                    and self.ref(hard['target_release_receipt'],'gh.target_cache.return')==released, {})
                fractions=[Fraction(int(v['fraction'][0]),int(v['fraction'][1])) for v in ret['per_modality']]
                joint=Fraction(int(ret['joint']['fraction'][0]),int(ret['joint']['fraction'][1]))
                self.gate('original_exact_mean_min_relation',len(fractions)==4
                    and all(0<=x<=1 for x in fractions) and joint==(sum(fractions,Fraction())/4+min(fractions))/2
                    and ret['quality_is_exact_rational'] is True and ret['soft_gradient_claimed'] is False,{})
            _,summary=self.one('gh.complete_hard_endpoint','hard_'+endpoint)
            _,graph=self.one('gc.complete_scalar_graph_index','hard_'+endpoint)
            self.gate('actual_hard_scalar_result',summary['scalar_graph_identity']==graph['identity']
                and summary['values']==graph['values'] and summary['definitions']==graph['definitions']
                and summary['generation_identity']==sealed['identity']
                and summary['target_law_identity']==released['target_law_identity'],{})
            endpoint_summaries[endpoint]=summary
        self.gate('same_original_targets_across_endpoints',releases['before'][1]['value_digest']==
            releases['after'][1]['value_digest'] and releases['before'][1]['target_row_fingerprints']==
            releases['after'][1]['target_row_fingerprints'],{})
        terminal_by_phase={}
        for i,e in self.entries.items():
            if e['label'].startswith('gc.terminal.') and e['label'].endswith('.return'):
                value=self.objects[i];terminal_by_phase[(e['phase'],value['node_identity'])]=value
        hard_by_node={(v['endpoint'],v['node_identity']):v for i,v in hard_rows}
        for (phase,identity),terminal in terminal_by_phase.items():
            if phase.startswith('hard_'):
                h=hard_by_node[(phase[5:],identity)]['hard_return']
                self.gate('hard_fraction_to_actual_terminal',terminal['values']==(h['joint'],*h['per_modality'])
                    and terminal['derivatives']==(None,)*5,{})
        inherited=[(i,self.objects[i]) for i,e in self.entries.items()
                   if e['label']=='gh.surrogate_terminal.return']
        boundaries=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='gh.surrogate_boundary']
        self.gate('exact_eighteen_original_SSE_provider_calls',len(inherited)==len(boundaries)==18,{})
        for (i,v),(j,b) in zip(inherited,boundaries):
            self.gate('original_surrogate_return_to_same_graph_boundary',i<j
                and b['inherited_terminal']==v and b['output_identity']==v['output_identity']
                and b['boundary']==terminal_by_phase[('surrogate_before',b['node_identity'])]
                and v['hard_gradient'] is False and v['real_expression_gradient_evaluated_in_F64'] is True,{})
        for i,e in self.entries.items():
            if not (e['label'].startswith('gc.native.') and e['label'].endswith('.request')):continue
            n=self.objects[i];children=tuple(terminal_by_phase[(e['phase'],identity)]['values'][0]
                for identity in n['child_node_identities'])
            self.gate('actual_terminal_values_feed_C0',children==n['child_terminal_values'],{})
        old_requests=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='Direct.export.request']
        old_returns=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='Direct.export.raw_return']
        self.gate('only_three_old_export_reads_after_first_seal',len(old_requests)==len(old_returns)==3
            and all(seals['before'][0]<i<releases['before'][0] for i,v in old_requests+old_returns)
            and tuple(v['name'] for i,v in old_requests)==('joint_target_export','joint_terminal_export','joint_readback_result')
            and tuple(v['name'] for i,v in old_requests)==tuple(v['name'] for i,v in old_returns),{})
        for endpoint in R.ENDPOINTS:
            _,ledger=self.one('gh.complete_codec_ledger',endpoint+'_hard_complete')
            self.gate('actual_all_path_codec_ledger',len(ledger['rows'])==396 and ledger['failed'] is False
                and ledger['limits']==ledger['reserved']==ledger['returned_work'],{})
            for call in ledger['rows']:
                self.gate('complete_original_codec_call',all(call[x] is True for x in
                    ('reservation_accepted','request_retained','operator_entered','returned','return_retained'))
                    and call['request_receipt']['sequence']<call['return_receipt']['sequence'],{})
        _,direction=self.one('gh.proposal_direction','one_proposal')
        _,request=self.one('gh.proposal.request','one_proposal')
        _,trial=self.one('gh.proposal.return','one_proposal')
        jreverse=self.ref(direction['reverse_column_receipt'],'gc.J.complete_VJP')
        self.gate('actual_J_surrogate_gradient_source',direction['gradient']==jreverse['parameters']
            and request['directions']==direction['directions'] and direction['step']==request['step']==trial['step']
            and direction['owner_identity']==request['owner_identity']==trial['old_actuator_identity']
            and direction['control_identity']==request['control_identity']==trial['old_critic_identity']
            and trial['proposal_source']=='continuous_surrogate_VJP'
            and trial['hard_NDU_gradient_claimed'] is False and trial['automatic_adoption'] is False
            and trial['full_new_hard_generation_required'] is True and trial['old_hard_G_M_cache_reusable'] is False,{})
        raw_blocks={};projected={}
        for i,e in self.entries.items():
            if e['label']!='gh.original_proposal':continue
            v=self.objects[i]
            if v['phase']=='raw_joint_block_proposal':raw_blocks[v['name']]=v
            elif v['phase']=='projected_joint_block_return':projected[v['name']]=v['projected']
        self.gate('all_eleven_actual_projected_owner_blocks',tuple(raw_blocks)==tuple(projected)==PARAMETERS
            and projected==trial['actual_parameter_words']
            and all(raw_blocks[k]['old']==request['current'][k]
                    and raw_blocks[k]['direction']==request['directions'][k] for k in PARAMETERS),{})
        self.gate('before_after_use_only_exact_proposed_owners',endpoint_summaries['before']['owner_identity']==request['owner_identity']
            and endpoint_summaries['before']['critic_identity']==request['control_identity']
            and endpoint_summaries['after']['owner_identity']==trial['owner_identity']
            and endpoint_summaries['after']['critic_identity']==trial['control_identity'],{})
        _,saved=self.one('gh.actual_word_comparison','hard_comparison')
        plain=public_result['decision'];a=plain['before'];b=plain['after']
        actual=b[0]>a[0] and all(b[i]>=a[i] for i in range(1,5))
        self.gate('original_word_gate_not_a_new_objective_run',saved==project(plain)
            and tuple(plain['before_words'])==tuple(struct.pack('<d',x).hex() for x in a)
            and tuple(plain['after_words'])==tuple(struct.pack('<d',x).hex() for x in b)
            and project(a)==endpoint_summaries['before']['values']
            and project(b)==endpoint_summaries['after']['values']
            and plain['accepted'] is actual and plain['decision']==('ACCEPT_LOCAL' if actual else 'HOLD'),{})
        _,chosen=self.one('gh.final_saved_parameter_choice','hard_comparison')
        self.gate('hold_preserves_original_local_state',chosen['owner_identity']==
            (trial['owner_identity'] if actual else request['owner_identity']) and chosen['control_identity']==
            (trial['control_identity'] if actual else request['control_identity']) and chosen['external_adoption'] is False,{})
        _,full=self.one('gh.actual_loaded_complete_result')
        self.gate('full_return_public_result_join',full==project(public_result)
            and public_result['passed'] is True and public_result['actual_counts']['actual']==R.matrix()
            and public_result['actual_counts']['expected']==R.matrix()
            and public_result['native_commands']==34 and public_result['native_contexts']==24,{})
        return {'passed':True,'actual_N2_endpoints':2,'hard_bundles':36,'hard_payloads':144,
            'exact_hard_returns':36,'native_commands':34,'native_LINEARIZE':24,'native_VJP':8,
            'surrogate_reverse_contexts':16,'one_actual_candidate':1,'decision':plain['decision'],
            'new_forward_codec_gradient_interval_calls':0,'retained_projection_bytes':self.projection_bytes,
            'surrogate_is_not_hard_generator_gradient':True,'uniform_real_acceptance_claim':False}

    def check_capsules(self, run, public_result):
        for endpoint in R.ENDPOINTS:
            entry=self.capsules[endpoint];saved=self.objects[entry]
            info=public_result['endpoint_capsules'][endpoint]
            root=run/'endpoints'/endpoint
            self.gate('actual_capsule_fixed_path',info['root']==str(root),{})
            capsule=io.read_json(root/'CAPSULE.json',4<<20,info['capsule'])
            receipt=capsule.pop('capture_receipt')
            self.gate('complete_capsule_typed_binding',receipt['sequence']==entry
                and self.ref(receipt,'gh.endpoint.complete_word_binding')==project(capsule),{})
            self.gate('capsule_new_profile_not_old192',capsule['schema']=='ndu.gc-hard.digital-endpoint-capsule.v1'
                and capsule['different_from_old_48_bundle_capsule'] is True
                and capsule['exact_normalized_problem_not_evaluated'] is True
                and capsule['actual_machine_J_uses_original_raw_log_CE'] is True,{})
            by_name={f['path']:f for f in capsule['files']}
            self.gate('full_capsule_file_namespace',len(by_name)==288
                and {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}==set(by_name)|{'CAPSULE.json'},{})
            for name,pin in by_name.items():
                io.relative(name);io.read_file(root/name,4<<20,pin)
            bundles={(v['row'],v['key']):v for i,v in self.objects.items()
                if self.entries[i]['label']=='gh.complete_bundle' and v['endpoint']==endpoint}
            for row in capsule['rows']:
                self.gate('capsule_node_order',tuple(tuple(x['key']) for x in row['entries'])==KEYS,{})
                for node in row['entries']:
                    b=bundles[(row['row'],tuple(node['key']))]
                    self.gate('capsule_actual_output_and_payload',node['node_identity']==b['node_identity']
                        and tuple({k:p[k] for k in ('bytes','sha256')} for p in node['payload_files'])==b['payload_pins']
                        and all(p['bytes']==q['array_words']['bytes'] and p['sha256']==q['array_words']['sha256']
                            and p['shape']==q['array_words']['shape'] for p,q in zip(node['output_files'],b['outputs'])),{})
        return {'capsules':2,'complete_files':578,'new_strict_interval_calls':0}
