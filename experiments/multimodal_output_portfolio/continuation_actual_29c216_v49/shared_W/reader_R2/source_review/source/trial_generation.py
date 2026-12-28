"""Saved fresh outputs -> full72 seal -> old export release -> hard terminal.

No codec/Levenshtein/quality function is called. Only stored payload bytes,
exact stored hard-score relationships and original receipt edges are checked.
"""
from fractions import Fraction
from reader_io import require, same, pin
from project_relations import PACKETS, descriptor
from inert_json import parse_json
from saved_words import WordArray

KEYS=(('stop',),)+tuple(('paid',m,s) for m in range(4) for s in (-1,1))
SHAPES=((64,257),(3072,),(16000,),(12288,))


def recorder_row(ret,row,label,expected_value=None):
    require(row['label']==label and all(row[k] is True for k in (
        'reservation_accepted','request_retained','operator_entered','returned','return_retained')),
        'Complete returned original Recorder call')
    reqseq=ret.check_ack(row['request_receipt'],label+':request')
    outseq=ret.check_ack(row['return_receipt'],label+':return')
    request=ret.value(reqseq); output=ret.value(outseq)
    require(reqseq<outseq and request['id']==row['id'] and same(request['work'],row['work']),
            'Recorder complete request/return/fee edge')
    if expected_value is not None: require(same(output,expected_value),'Original Recorder return joined')
    return request,output,reqseq,outseq


def codec_ledger(ret,value,rows,serialize,decode,visible):
    require(value['failed'] is False and len(value['rows'])==rows
            and value['reserved']==value['returned_work']
            and value['hardware_time_calibrated'] is False
            and value['target_release_authorized'] is False, 'Complete codec accounting original')
    wanted=dict.fromkeys(value['reserved'],0)
    for k,v in (('serialize',serialize),('decode',decode),('visible_check',visible),('compose',18)):
        require(k in wanted,'Actual original codec cost dimension'); wanted[k]=v
    require(value['reserved']==wanted, 'Exactly one whole18/72 codec workload')
    for i,row in enumerate(value['rows'],1):
        ret.check(); require(row['id']==i,'Sequential actual codec ledger')
        recorder_row(ret,row,row['label'])


def prefix_report(ret,receipt):
    sequence=ret.check_ack(receipt,'gh.pre_target_full_readback','before_closed')
    v=ret.value(sequence); full=ret.index['complete_readback']
    def key(r):
        return ('entry',r['entry']) if 'entry' in r else ('stencil',r['stencil']) if 'stencil' in r else ('dense',r['dense_tuple'])
    catalog={key(r):r for r in full['reports']}
    require(v['passed'] is True and v['logical_captures']==sequence-1
            and v['model_or_codec_replays']==v['live_constructors']==0,
            'Complete pre-target prefix readback precedes its own capture')
    seen=set(); entries=[]; dense=stencils=0
    for r in v['reports']:
        k=key(r); require(k not in seen and k in catalog and same(r,catalog[k]),
                         'Pre-target typed/CAS report is the independently rechecked same original')
        seen.add(k)
        if k[0]=='entry': entries.append(k[1])
        elif k[0]=='stencil': stencils+=1
        else: dense+=1
    require(entries==list(range(1,sequence)) and v['complete_external_graphs']==stencils
            and v['complete_dense_tuple_contents']==dense,
            'No missing completed original before the target-release gate')
    return sequence


def verify(ret,binding,point,baseline,tickets,result,arm):
    row_seqs=ret.series('gc.complete_row_index',2); rows=[]; nodes={}
    fees=ret.series('gc.fixed_fee_contract',2)
    inputs=ret.series('modal.input:return',2); initials=ret.series('modal.initial:return',2)
    ledgers=ret.series('gc.actual_physics_and_prefix_ledger',2)
    for row,seq in enumerate(row_seqs):
        r=ret.value(seq); f=ret.value(fees[row]); rows.append(r)
        require(r['packet_identity']==PACKETS[row] and r['owner_identity']==baseline['fixed']['checkpoint_owner']
                and r['critic_identity']==baseline['fixed']['control_owner']
                and r['keep_live'] is False and r['new_target_reads']==r['hard_codec_calls']==0
                and r['old_paid_overwrite_called'] is False and r['duration']==1.0
                and same(r['gains'],(.125,.1875,.25,.4375)), 'Fresh actual row and fixed controls')
        require(same(f['original']['fees'],baseline['fees'][row])
                and r['fee_identity']==f['original']['fee_identity']
                and f['terminal_P_is_same_active_candidate_cash_not_an_additional_charge'] is True
                and f['new_flow_price_is_normative_whole_block_P_not_measured_hardware'] is True,
                'Original complete normative fee row and placement')
        embedding=bytes.fromhex(tickets[row]['embedding_f64le_hex'])
        for s in (inputs[row],initials[row]):
            returned=ret.value(s); tape=returned[1]
            require(type(tape['embedding']) is WordArray and tape['embedding'].shape==(1,4,768)
                    and tape['embedding'].dtype=='<f8' and tape['embedding'].raw==embedding,
                    'Both actual root initialization routes consumed the new W embedding')
        require(len(r['node_returns'])==9 and tuple(tuple(x[0]) for x in r['node_returns'])==KEYS,
                'All nine fixed nodes in original order')
        for key,node_id,ack in r['node_returns']:
            key=tuple(key); label='gc.stop_current_output' if key==('stop',) else 'gc.actual_child_output'
            n=ret.ack(ack,label,'trial_row'+str(row))
            require(ret.check_ack(ack)<seq and tuple(n['key'])==key and n['identity']==node_id
                    and n['packet_identity']==PACKETS[row] and n['owner_identity']==r['owner_identity']
                    and n['base_identity']==r['base_identity'], 'Exact generated node ownership and source ACK')
            for kind in ('raws','outputs'):
                require(len(n[kind])==4 and all(type(a) is WordArray and a.dtype=='<f8' and a.shape==shape
                    for a,shape in zip(n[kind],SHAPES)), 'Complete generated four-modal original '+kind)
            require(n['time']['physical_ticks']==(0 if key==('stop',) else 16)
                    and n['time']['C0_reference_h']==1.0
                    and n['time']['these_three_clocks_are_distinct'] is True,
                    'Original state/physical/reference clock distinction')
            nodes[(row,key)]=n
        ledger=ret.value(ledgers[row])
        require(ledger['failed'] is False and ledger['reserved']==ledger['returned_work']==ledger['limits'],
                'Actual entire root/physical-prefix ledger')
        for entry in ledger['rows']: recorder_row(ret,entry,entry['label'])
    generated=ret.one('gh.generated_endpoint')
    require(generated['endpoint']=='before' and generated['new_profile']==arm['profile']
            and generated['single_trial_using_first_valid_gate_in_new_normal'] is True
            and same(generated['row_identities'],[r['identity'] for r in rows]),
            'The label before denotes this fresh normal first seal, not the old baseline')
    bundles={}; bundle_seqs=ret.series('gh.complete_bundle',18)
    for seq,(row,key) in zip(bundle_seqs,((i,k) for i in range(2) for k in KEYS)):
        b=ret.value(seq); n=nodes[(row,key)]; e=b['emitted']
        require(b['endpoint']=='before' and b['row']==row and tuple(b['key'])==key
                and b['row_identity']==rows[row]['identity'] and b['node_identity']==n['identity']
                and b['observation_identity']==PACKETS[row] and b['owner_identity']==rows[row]['owner_identity']
                and same(b['outputs'],n['outputs']) and e['observation_identity']==PACKETS[row]
                and e['target_accesses']==0 and e['complete_heads_consumed']==4
                and len(e['payloads'])==len(e['decoded'])==len(e['visible'])==4,
                'Actual full generated outputs feed the whole four-modal emitted return')
        require(same([pin(raw) for raw in e['payloads']],b['payload_pins'])
                and all(type(raw) is bytes and 0<len(raw)<=32768 for raw in e['payloads']),
                'Every exact output payload byte before target release')
        request,_,_,_=recorder_row(ret,b['original_emit_call'],'gh.actual_emit',e)
        require(request['args'][0]['identity']==PACKETS[row]
                and same(request['args'][1],n['outputs']), 'Actual compose request to complete generated output')
        bundles[(row,key)]=b
    before=ret.one('gh.pre_target_codec_ledger'); codec_ledger(ret,before,234,72,72,72)
    seal_seq=ret.series('gh.complete_generation_seal',1)[0]; seal=ret.value(seal_seq); sv=seal['value']
    pre_seq=prefix_report(ret,sv['full_readback_receipt'])
    require(max(bundle_seqs)<pre_seq<seal_seq and sv['schema']=='ndu.gc-hard.72-payload-generation.v1'
            and sv['endpoint']=='before' and sv['source_manifest_sha256']==arm['source']
            and sv['run_identity']==ret.identity and sv['cohort_identity']==point['public_cohort']
            and same(sv['observation_identities'],PACKETS) and same(sv['row_identities'],[r['identity'] for r in rows])
            and sv['bundles']==18 and sv['payloads']==72 and len(sv['entries'])==18
            and sv['full_typed_readback_passed'] is True and sv['new_target_reads_before_seal']==0
            and sv['old_192_or_128_gate_claimed'] is False and seal['identity']==result['generation_identity'],
            'Complete new18/72 seal after all original returned output bytes')
    for saved,(row,key) in zip(sv['entries'],((i,k) for i in range(2) for k in KEYS)):
        b=bundles[(row,key)]; got=ret.ack(saved['receipt'],'gh.complete_bundle')
        require(same(got,b) and all(same(saved[k],b[k]) for k in saved if k!='receipt'),
                'Each full bundle/output receipt in sealed generation')
    release_seq=ret.check_ack(result['target_release_receipt'],'gh.target_cache.return','before_closed')
    release=ret.value(release_seq); request_seq=ret.check_ack(release['request_receipt'],'gh.target_cache.request')
    request=ret.value(request_seq)
    require(seal_seq<request_seq<release_seq and request['returned'] is False
            and ret.check_ack(request['generation_receipt'],'gh.complete_generation_seal')==seal_seq
            and request['generation_identity']==release['generation_identity']==seal['identity']
            and release['source_manifest_sha256']==request['source_manifest_sha256']==arm['source']
            and release['full_export_body_reads_so_far']==3 and release['new_private_target_source_reads']==0
            and release['new_target_decodes']==0 and release['old_holdout_or_blindness_claim'] is False,
            'Actual target release belongs to this whole new seal')
    exports=binding['stage_input']['target_exports']; locations=ret.one('sw.trial.old_export_locations')
    require(locations['relocated']==exports and locations['body_reads_here']==0
            and set(locations['original'])==set(exports) and all(
                {k:locations['original'][n][k] for k in ('bytes','sha256')}==
                {k:exports[n][k] for k in ('bytes','sha256')} for n in exports), 'Only old export path relocation')
    order=('joint_target_export','joint_terminal_export','joint_readback_result')
    reqs=ret.series('Direct.export.request',3); raws=ret.series('Direct.export.raw_return',3)
    parsed=ret.series('Direct.export.parsed_return',3); prior=request_seq
    for name,sq,sr,sp in zip(order,reqs,raws,parsed):
        q=ret.value(sq); r=ret.value(sr); p=ret.value(sp)
        require(prior<sq<sr<sp<release_seq and q=={'name':name,'pin':exports[name],'byte_cap':2<<20}
                and r['name']==p['name']==name and r['pin']==exports[name],
                'Only the three ordered old export requests occur after the complete new seal')
        descriptor(r['bytes'],exports[name]); require(same(parse_json(r['bytes']),p['value']), 'Whole old export raw/parse join')
        prior=sp
    loaded=ret.one('gh.old_export_loader.complete_plain_return')
    require(same(loaded['value'],release['value']) and same(loaded['evidence'],release['original_export_evidence'])
            and release['value']['target_law_identity']==point['objective']['target_law_identity']
            and same(release['value']['observation_identities'],PACKETS)
            and loaded['old_cache_object_not_serialized_or_invoked'] is True, 'Same actual old target law and decoded values')
    hard={}; scores=ret.series('gh.bound_hard_return',18)
    for seq,(row,key) in zip(scores,((i,k) for i in range(2) for k in KEYS)):
        v=ret.value(seq); b=bundles[(row,key)]; h=v['hard_return']
        require(release_seq<seq and v['endpoint']=='before' and v['row']==row and tuple(v['key'])==key
                and v['node_identity']==nodes[(row,key)]['identity'] and v['output_identity']==b['output_identity']
                and v['generation_identity']==seal['identity'] and ret.check_ack(v['generation_receipt'])==seal_seq
                and ret.check_ack(v['target_release_receipt'])==release_seq
                and same(ret.ack(v['bundle_receipt']),b)
                and v['target_law_identity']==release['value']['target_law_identity'], 'Hard return belongs to exactly sealed bytes')
        qs=h['per_modality']
        require(len(qs)==4 and all(type(q) is Fraction and 0<=q<=1 for q in qs)
                and type(h['joint']) is Fraction and h['joint']==(sum(qs,Fraction())/4+min(qs))/2
                and h['quality_is_exact_rational'] is True and h['soft_gradient_claimed'] is False
                and h['objective']=='mean(quality)/2+min(quality)/2', 'Exact relation of the five SAVED hard returns')
        q,_,qsq,_=recorder_row(ret,v['original_reward_call'],'gh.actual_hard_reward',h)
        require(qsq>release_seq and q['args'][0]['identity']==PACKETS[row]
                and same(q['args'][1],b['emitted']) and same(q['args'][2],release['value']['targets'][row]),
                'Saved exact reward request joins actual emitted payload and released original target')
        hard[(row,key)]=v
    codec_ledger(ret,ret.one('gh.complete_codec_ledger'),396,72,144,144)
    require(result['target_cache']['failed'] is False and result['target_cache']['returns']==1
            and result['target_cache']['full_export_body_reads']==3
            and result['target_cache']['new_private_target_source_reads']==0
            and result['target_cache']['previous_exposure_not_erased'] is True
            and len(result['target_cache']['attempts'])==1
            and same(result['target_cache']['attempts'][0],dict(request,returned=True))
            and result['target_cache']['value_digest']==release['value_digest'], 'Complete one-release accounting')
    return rows,nodes,hard,{'bundles':18,'payloads':72,'actual_hard_returns':18,
        'first_target_request_sequence':request_seq,'whole_generation_seal_sequence':seal_seq,
        'pre_target_complete_readback_sequence':pre_seq,'old_export_bodies':3,
        'codec_or_quality_recomputed':False,'whole_pre_target_original_prefix_independently_checked':True}
