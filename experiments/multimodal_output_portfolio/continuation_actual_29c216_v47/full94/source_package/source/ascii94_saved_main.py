"""Join the original same-N2 GC graph to all72 independently audited lanes.

This only checks saved actual words, complete original calls and finite
relations. It never regenerates a candidate or invokes CE/native/VJP/codec.
"""
from fractions import Fraction
import struct
import gh_io as io
from gc_saved_relations import project,words,KEYS,COLUMNS
from tl_saved_relations import Relations as OldRelations,value_pin
from tl_json import project as public_projection
from ascii94_saved_core import CoreJoins
import ascii94_contract as R


class Main(CoreJoins,OldRelations):
    def __init__(self,gate,identity):
        super().__init__(gate,identity)
        self.source=None;self.terminal_source=None

    def ingest(self,e,v):
        label=e['label']
        if label=='ascii94.original_all_11_parameter_words':self.initial_parameters=v
        # Reuse exact old proposal joins and GC joins, without relabeling entries.
        super().ingest(e,v)
        if label=='ascii94.fixed_profile':
            self.source=v['source_manifest_sha256'];self.terminal_source=v['terminal_source']
        if label=='ascii94.target_cache.return':
            self.save(e,{k:project(x) for k,x in v.items() if k!='value'}|{
                'targets':tuple(value_pin(x) for x in v['value']['targets']),
                'target_law_identity':v['value']['target_law_identity'],
                'observation_identities':v['value']['observation_identities']})
        elif label=='ascii94.actual_loaded_complete_result':
            self.final_public=public_projection(v);self.save(e,project(v))
        elif label.startswith('ascii94.') or label=='tl.pre_target_full_readback':self.save(e,project(v))

    def finish(self,public,lanes):
        self.core_join()
        wanted={(ep,r,n,stage) for ep in ('before','after') for r in range(2)
                for n in range(9) for stage in ('generate','score')}
        self.gate('all72_same_actual_node_lanes',set(lanes)==wanted,{})
        seals={};releases={};objectives={}
        for endpoint in ('before','after'):
            si,seal=self.one('ascii94.complete_generation_seal',endpoint+'_closed')
            qi,request=self.one('ascii94.target_cache.request',endpoint+'_closed')
            ri,release=self.one('ascii94.target_cache.return',endpoint+'_closed')
            value=seal['value'];rb=self.ref(value['main_readback_receipt'],'tl.pre_target_full_readback')
            self.gate('new_complete1692_seal_precedes_old_target_release',value['bundles']==1692
                and value['payload_references']==6768 and value['actual_serializer_calls']==1746
                and value['family_count']==len(value['families'])==18
                and value['full_typed_readback_passed'] is rb['passed'] is True
                and rb['model_or_codec_replays']==rb['live_constructors']==0
                and value['main_readback_receipt']['sequence']<si<qi<ri
                and request['generation_identity']==release['generation_identity']==seal['identity']
                and self.ref(request['generation_receipt'],'ascii94.complete_generation_seal')==seal
                and self.ref(release['request_receipt'],'ascii94.target_cache.request')==request
                and release['old_exposed_development_targets_only'] is True
                and value['source_manifest_sha256']==self.source
                and value['deployment_sampler_implemented'] is False,{})
            self.gate('complete_original_lane_order',tuple((e['row'],e['node_index'],e['key'])
                for e in value['families'])==tuple((r,n,k) for r in range(2) for n,k in enumerate(KEYS)),{})
            for entry in value['families']:
                key=(endpoint,entry['row'],entry['node_index'],'generate');gen=lanes[key]
                score=lanes[key[:3]+('score',)];f=gen['family'];s=score['scores']
                self.gate('actual_family_and_score_receipts_across_independent_stores',
                    gen['family_receipt']==entry['complete_family_receipt']==s['family_receipt']
                    and f['identity']==entry['family_identity']==s['family_identity']
                    and f['node_identity']==entry['node_identity']==s['node_identity']
                    and f['packet_identity']==entry['packet_identity']==s['packet_identity']
                    and f['support']['identity']==entry['support_identity']==s['support_identity']
                    and f['key']==entry['key']==s['key']
                    and project(gen['closed_original_record'])==entry['closed_lane']
                    and s['generation_receipt']==request['generation_receipt']
                    and s['generation_identity']==seal['identity']
                    and self.ref(s['release_receipt'],'ascii94.target_cache.return')==release,{})
                aq=score['anchor_request'];tq=score['table_request']
                self.gate('actual_family_original_hard_anchor_and_full_table_inputs',
                    aq['args'][0]['identity']==f['packet_identity']
                    and aq['args'][1]==f['anchor_original_emitted']
                    and io.pin(io.json_bytes(aq['args'][2]))==release['targets'][entry['row']]
                    and tq['args'][0]==tuple(o['value']['text_decoded'] for o in f['outcomes'])
                    and tq['args'][1]==aq['args'][2][0]
                    and tq['args'][2]==f['support']['position'],{})
            for stage,label in (('generate','ascii94.complete_generation_ledgers'),('score','ascii94.complete_scoring_ledgers')):
                phase=endpoint+('_closed' if stage=='generate' else '_hard_complete')
                _,ledgers=self.one(label,phase)
                local=tuple(lanes[(endpoint,r,n,stage)] for r in range(2) for n in range(9))
                summary=ledgers['summary']
                self.gate('complete18_original_lane_ledgers',ledgers['original_ledger_receipts']==tuple(x['ledger_receipt'] for x in local)
                    and summary['nodes']==18 and summary['calls']==18*(292 if stage=='generate' else 9)
                    and summary['complete_original_ledger_count']==18
                    and summary['full_originals_retained_in_separate_node_lanes'] is True,{'stage':stage})
                self.gate('same_complete_closed_lane_records',ledgers[
                    'all_complete_closed_lanes' if stage=='generate' else 'closed_lanes']==tuple(
                    project(x['closed_original_record']) for x in local),{})
            _,obj=self.one('ascii94.actual_objective',endpoint+'_objective')
            _,graph=self.one('gc.complete_scalar_graph_index',endpoint+'_objective')
            self.gate('full94_terminal_feeds_the_original_complete_GC',obj['graph_identity']==graph['identity']
                and obj['values']==graph['values'] and obj['definitions']==graph['definitions']
                and obj['generation_identity']==seal['identity'],{})
            seals[endpoint]=(si,seal);releases[endpoint]=(ri,release);objectives[endpoint]=obj
        old=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='Direct.export.raw_return']
        self.gate('same_three_exposed_exports_after_complete_before_seal',len(old)==3
            and all(seals['before'][0]<i<releases['before'][0] for i,_ in old)
            and tuple(v['name'] for _,v in old)==('joint_target_export','joint_terminal_export','joint_readback_result')
            and releases['before'][1]['targets']==releases['after'][1]['targets'],{})
        self._terminals(lanes);self._invariants(lanes);self._selection(public,objectives)
        return {'passed':True,'actual_new_N2_endpoints':2,'complete_node_lanes':72,
            'actual_original_compose_calls':36,'actual_payload_serializations':3492,
            'actual_original_complete_rewards':36,'new_exact94_quality_tables':36,
            'logical_bundles':3384,'logical_payload_references':13536,
            'native_commands':26,'native_LINEARIZE':16,'native_VJP':8,
            'decision':public['comparison']['decision'],'retained_projection_bytes':self.projection_bytes,
            'codec_model_CE_native_or_VJP_reexecution':0,
            'strict_real_interval_or_full_IEEE_derivative_claim':False}

    def _terminals(self,lanes):
        columns=identities=0
        actual=[(seq,self.objects[seq]) for seq,e in self.entries.items() if e['label']=='ascii94.terminal.complete_return']
        self.gate('complete36_full94_terminals',len(actual)==36,{})
        for seq,v in actual:
            e=self.entries[seq];endpoint=e['phase'].removesuffix('_objective');t=v['terminal']
            selected=[s for key,s in lanes.items() if key[0]==endpoint and key[3]=='score'
                      and s['score_receipt']==v['scores_receipt']]
            self.gate('one_actual94_score_table_for_terminal',len(selected)==1,{})
            s=selected[0]['scores'];table=s['joint_table'];originals=tuple((j,*q)
                for j,q in zip(table['joint'],table['per_modality']))
            self.gate('all_retained94_payoffs_enter_actual_terminal',v['scores_identity']==s['identity']
                and originals==v['all_exact_hard_rows'] and t['node_identity']==s['node_identity']
                and t['provider_source_sha256']==self.terminal_source and t['hard_gradient'] is False,{})
            returns=[(i,x) for i,x in self.objects.items() if self.entries[i]['phase']==e['phase']
                and self.entries[i]['label'].startswith('gc.terminal.') and self.entries[i]['label'].endswith('.return')
                and x['node_identity']==t['node_identity']]
            self.gate('same_terminal_return_enters_original_GC',len(returns)==1 and returns[0][1]==t
                and seq<returns[0][0],{})
            for j,cell in enumerate(v['CE_cells']):
                values=tuple(x[j] for x in originals);columns+=1
                if cell.get('kind')=='exact_equal_payoff_identity':
                    identities+=1;zero={'fraction':['0','1']}
                    self.gate('exact94_equal_payoff_identity_not_roundoff_gradient',
                        all(x==values[0] for x in values) and cell['all_original_payoffs']==values
                        and t['values'][j]==cell['value']==values[0] and cell['CE_calls']==0
                        and cell['logit_bar']==(zero,)*94,{})
                else:
                    word=struct.unpack('>d',bytes.fromhex(cell['value']['f64']))[0]
                    saved=Fraction(*map(int,t['values'][j]['fraction']))
                    self.gate('original_normalized_law_CE_word_enters_same_graph',
                        saved==Fraction.from_float(word) and cell['normalized'] is True
                        and any(x!=values[0] for x in values),{})
        self.gate('complete180_columns_with_numeric_identity',columns==180 and 108<=identities<=180,{})

    def _invariants(self,lanes):
        admitted=tuple(self.one('encoder_gc.F%d.admitted_values'%i,'two_f_saved_admission')[1] for i in range(2))
        _,weight=self.one('encoder_gc.same_shared_projection_point','two_f_saved_admission')
        self.gate('same_actual_two_F_and_shared_W',weight['both_actual_W_bytes_compared'] is True
            and weight['optimizer_steps']==0 and all(x['value_ticket']['source_manifest_sha256']==R.PROVIDER_SOURCE
            and x['old_embedding_or_target_substituted'] is False for x in admitted),{})
        checks=[self.objects[i] for i,e in self.entries.items() if e['label']=='ascii94.matched_family_check']
        self.gate('two_complete_actual_row_invariance_checks',len(checks)==2,{})
        for v in checks:
            a=self.ref(v['before_original'],'ascii94.invariant_row.return')
            b=self.ref(v['after_original'],'ascii94.invariant_row.return');f=admitted[a['row']]
            self.gate('fixed_actual_F_at_both_new_endpoints',a['packet_identity']==f['packet_identity']
                and a['input_embedding']==a['initial_embedding']==b['input_embedding']==b['initial_embedding']==f['embedding'],{})
            for name in ('input_embedding','initial_embedding','encoded','critic_words','routing_policy',
                         'routing_log_policy','routing_inverse_temperature','event_probabilities','fees'):
                self.gate('complete_saved_restricted_family_invariance',a[name]==b[name],{'row':a['row'],'field':name})
            aa=tuple(self.ref(x,'ascii94.invariant_node.return') for x in a['node_receipts'])
            bb=tuple(self.ref(x,'ascii94.invariant_node.return') for x in b['node_receipts'])
            self.gate('all_nine_node_originals_separately_retained',len(aa)==len(bb)==9 and aa==bb,{})
            for n,(x,y) in enumerate(zip(aa,bb)):
                for endpoint,z in (('before',x),('after',y)):
                    gen=lanes[(endpoint,a['row'],n,'generate')];score=lanes[(endpoint,a['row'],n,'score')]
                    q=score['scores']['joint_table']
                    self.gate('saved_invariant_payloads_scores_are_the_actual94_originals',
                        z['support']==gen['family']['support'] and z['forced_payloads']==tuple(
                            o['value']['payload_pins'] for o in gen['family']['outcomes'])
                        and z['hard_outcomes']==tuple((j,*m) for j,m in zip(q['joint'],q['per_modality'])),{})

    def _selection(self,public,objectives):
        p=self.proposal;a=objectives['before'];b=objectives['after']
        self.gate('the_same_old_proposal_owner_enters_new_endpoint',a['owner_identity']==p['old_owner']
            and b['owner_identity']==p['new_owner'] and a['critic_identity']==p['old_control']
            and b['critic_identity']==p['new_control'],{})
        cmp=public['comparison'];delta=tuple(Fraction.from_float(y)-Fraction.from_float(x)
                                            for x,y in zip(cmp['before'],cmp['after']))
        accepted=p['dot']>0 and delta[0]>0
        self.gate('independent_actual_J_word_and_proxy_acceptance',len(delta)==5
            and delta==tuple(Fraction(*x['exact_fraction']) for x in cmp['exact_F64_word_differences'])
            and delta[2:]==(Fraction(),)*3 and project(cmp['before'])==a['values'] and project(cmp['after'])==b['values']
            and cmp['accepted_local'] is accepted and cmp['decision']==('ACCEPT_LOCAL' if accepted else 'HOLD')
            and cmp['four_H_floor_is_not_an_acceptance_requirement_in_this_profile'] is True,{})
        _,selected=self.one('ascii94.complete_selected_owner_words','comparison')
        self.gate('selected_exact_original_or_trial_words',selected['parameters']==(p['trial'] if accepted else p['current'])
            and selected['local_selection_only_external_adoption'] is False,{})
        _,counts=self.one('ascii94.actual_count_admission','native_close')
        self.gate('full_public_result_matches_original_typed_return',self.final_public==public
            and public['passed'] is True and public['native_commands']==26 and public['native_contexts']==16
            and public['logical_codec_bundles']==3384 and public['logical_payload_references']==13536
            and public['actual_payload_serializations']==3492 and public['original_complete_hard_calls']==36
            and counts==project(public['actual_counts']),{})
