"""Same fixed downstream head and ordinary hard codec at every retained exposure node."""
from fractions import Fraction as F
import struct
import numpy as np
import gc_contract as G
import natural400_media as media
from natural400_common import owned
from ds_recording import Recorder,cost,codec_hooks
from gh_codec import payload_pin
from strict_n2.words import Word,binary64
from hq_inputs import digest
import ds_contract as C
import ds_current as current
import ds_ledger


def ledger(rec,*,bundles,final):
    C.need(type(bundles) is int and 2<=bundles<=422,'Actual complete bounded joint node count')
    expected=cost(serialize=4*bundles,decode=(8 if final else 4)*bundles,
                  visible_check=(8 if final else 4)*bundles,compose=bundles)
    C.need(not rec.failed and rec.reserved==rec.returned_work==expected
           and len(rec.rows)==(22 if final else 13)*bundles,
           'Exact original compose/reward call counts in the NEW exposure matrix')
    return rec.record()


def head(node,packet,head_owner,retain):
    p=node['parent'];source=p['outputs']
    C.need(packet.identity==p['packet_identity'] and len(packet.memories[0].missing)>0,
           'Actual current packet and its input-declared missing slot')
    position=packet.memories[0].missing[0]
    beta=tuple(F(*Word(w).ratio()) for w in head_owner['bias_f64_le'])
    C.need(len(beta)==94 and all(abs(x)<=F(1,16) for x in beta), 'Original fixed bounded 94 head')
    before=tuple(struct.pack('<d',float(source[0][position,c])).hex() for c in range(33,127))
    after=[]
    for word,b in zip(before,beta):
        value=F(*Word(word).ratio())+b
        after.append(word if b==0 else binary64(value.numerator,value.denominator).le)
    text=np.array(source[0],dtype='<f8',order='C',copy=True)
    for c,word in enumerate(after,33):text[position,c]=struct.unpack('<d',bytes.fromhex(word))[0]
    outputs=(owned(text),*source[1:])
    for m in (1,2,3):C.need(outputs[m] is source[m],'Original numeric output alias')
    value={'schema':'ndu.dynamic-share.same-fixed94-head.v1','key':node['key'],'node_identity':node['identity'],
           'packet_identity':packet.identity,'head_owner_sha256':digest(head_owner),'position':position,
           'original_outputs':source,'outputs':outputs,'before94_f64le':before,'after94_f64le':tuple(after),
           'base_output_identity':G.value_identity('gc-hard.actual-output',source),
           'head_output_identity':G.value_identity('hard-quality.downstream-head-output',outputs),
           'persistent_raw_is_not_modified':True,'new_target_reads':0,
           'Stop_uses_this_node_and_this_W':True,'normative_extra_head_fee':F(0),
           'actual_head_work_is_recorded_not_claimed_free':True}
    return value,G.keep(retain,'ds.fixed_head_return',value)


def emit_and_seal(rows,*,endpoint,head_owner,source_sha,capture,store,writer):
    C.need(len(rows)==2 and all(r.endpoint==endpoint for r in rows),'One complete two-input endpoint')
    rec=Recorder(cost(serialize=1688,decode=3376,visible_check=3376,compose=422),
                 capture.retain,max_calls=12288)
    bundles=[];local=[]
    try:
        for row in rows:
            capture.set_phase(C.row_phase(endpoint,row.index,'emit'),row.packet.identity)
            emits={}
            for key,node in row.nodes.items():
                capture.gate();current.validate(row.base,row.owner,row.packet,node,row.root)
                h,hr=head(node,row.packet,head_owner,capture.snapshot)
                call_ordinal=len(rec.rows)
                with codec_hooks(rec):
                    value=rec.call('ds.original_actual_emit',cost(compose=1),media.compose,row.packet,h['outputs'])
                C.need(value['observation_identity']==row.packet.identity and value['target_accesses']==0
                    and value['complete_heads_consumed']==4
                    and all(len(value[k])==4 for k in ('payloads','decoded','visible')),
                    'All four actual ordinary payloads before any target release')
                pins=tuple(payload_pin(v) for v in value['payloads'])
                bound={'endpoint':endpoint,'row':row.index,'key':key,'node_identity':node['identity'],
                    'node_receipt':row.refs[key],'head':h,'head_receipt':hr,'emitted':value,
                    'payload_pins':pins,'original_emit_call':dict(rec.rows[call_ordinal])}
                ack=G.keep(capture.snapshot,'ds.complete_hard_bundle',bound)
                emits[key]={'value':bound,'receipt':ack}
                bundles.append({'row':row.index,'key':key,'node_identity':node['identity'],
                    'head_output_identity':h['head_output_identity'],'payload_pins':pins,'receipt':ack})
            local.append(emits)
        capture.set_phase('ds_'+endpoint+'_sealed')
        codec_ledger=ds_ledger.keep(capture.snapshot,writer,'ds.pre_target_codec_ledger',
            ledger(rec,bundles=len(bundles),final=False),'DYNAMIC_CODEC_BEFORE.'+endpoint+'.json')
        cutoff=len(store.entries);readback=store.readback_all()
        original=writer.json('DYNAMIC_PRE_TARGET_FULL_READBACK.'+endpoint+'.json',readback)
        C.need(type(readback) is dict and readback.get('passed') is True
               and type(readback.get('reports')) is tuple and readback.get('logical_captures')==cutoff
               and readback.get('model_or_codec_replays')==0 and readback.get('live_constructors')==0,
               'Complete immutable prefix readback, retained in its own sidecar')
        rr=G.keep(capture.snapshot,'ds.pre_target_readback',{'original':original,'cutoff':cutoff,
            'passed':True,'report_count':len(readback['reports']),
            'retained_return_before_validation':True,'original_report_sequence_type':'tuple'})
        value={'schema':'ndu.dynamic-share.complete-target-free-seal.v1','profile':C.PROFILE,
            'endpoint':endpoint,'source_manifest_sha256':source_sha,'run_identity':store.run_identity,
            'packet_identities':tuple(r.packet.identity for r in rows),
            'W_sha256':rows[0].W_sha256,'head_owner_sha256':digest(head_owner),
            'root_identities':tuple(r.root.identity for r in rows),
            'row_index_receipts':tuple(r.index_receipt for r in rows),'entries':tuple(bundles),
            'bundles':len(bundles),'payloads':4*len(bundles),'full_readback_receipt':rr,
            'codec_ledger':codec_ledger,
            'full_typed_readback_passed':True,'new_target_reads_before_seal':0,
            'random_sampling_calls':0,'registered_shares':C.SHARES,'common_warmup':'U',
            'one_shared_graph_for_all_policy_classes':True}
        C.need(rows[0].W_sha256==rows[1].W_sha256,'One endpoint W, both actual rows')
        identity=G.value_identity(C.PROFILE+':dynamic-share-generation',value)
        receipt=G.keep(capture.snapshot,'ds.complete_generation_seal',{'identity':identity,'value':value})
        return {'identity':identity,'value':value,'receipt':receipt,'emitted':tuple(local),'recorder':rec}
    except BaseException as error:
        failure_ledger=None
        try:failure_ledger=ds_ledger.keep(capture.snapshot,writer,'ds.failed_codec_ledger',rec.record(),
                                         'DYNAMIC_FAILED_CODEC.'+endpoint+'.json')
        except BaseException as later:error.add_note('Full codec-ledger preservation failed: '+repr(later))
        G.failure(capture.snapshot,'ds.emit_failed_prefix',error,{'endpoint':endpoint,
            'completed_bundles':tuple(bundles),'ledger':failure_ledger,
            'primitive_calls_attempted':len(rec.rows),'automatic_retry':False})
        raise


class DynamicTargetFence:
    """Exactly one original release, after both generation seals at an endpoint."""
    def __init__(self,original,sealed,store,retain,endpoint):
        self.original,self.sealed,self.store,self.retain=original,sealed,store,retain
        self.endpoint=endpoint;self.used=False;self.returned=None

    @property
    def value_digest(self):return self.original.value_digest

    def record(self):return self.original.record()

    def release(self,ordinary):
        C.need(not self.used,'This dual seal is consumed once')
        self.used=True
        s=self.sealed;v=s['value'];old=ordinary['value'];sr=s['receipt'];orr=ordinary['receipt']
        C.need(v['endpoint']==old['endpoint']==self.endpoint
            and v['run_identity']==old['run_identity']==self.store.run_identity
            and v['source_manifest_sha256']==old['source_manifest_sha256']
            and v['packet_identities']==old['observation_identities']
            and v['head_owner_sha256']==old['head_owner_sha256']
            and v['full_typed_readback_passed'] is True and old['full_typed_readback_passed'] is True
            and sr['durable'] is True and orr['durable'] is True
            and sr['run_identity']==orr['run_identity']==self.store.run_identity
            and sr['sequence']<orr['sequence']<=len(self.store.entries)
            and G.value_identity(C.PROFILE+':dynamic-share-generation',v)==s['identity'],
            'Same endpoint, complete exposure graph before complete original seal before target')
        request=G.keep(self.retain,'ds.dual_seal_target_fence',{
            'endpoint':self.endpoint,'dynamic_identity':s['identity'],'dynamic_receipt':sr,
            'ordinary_identity':ordinary['identity'],'ordinary_receipt':orr,
            'new_release_or_target_body_decode_added':False})
        returned=self.original.release(ordinary)
        self.returned=returned
        G.keep(self.retain,'ds.dual_seal_target_return',{'endpoint':self.endpoint,
            'fence_receipt':request,'original_release_receipt':returned['receipt'],
            'dynamic_generation_identity':s['identity'],'ordinary_generation_identity':ordinary['identity'],
            'target_value_digest':returned['value_digest']})
        return returned


def score(rows,sealed,fence,*,capture,writer):
    C.need(fence.used and fence.returned is not None,'Only the original completed dual-seal release')
    released=fence.returned;rec=sealed['recorder'];all_scores=[]
    C.need(tuple(released['value']['observation_identities'])==sealed['value']['packet_identities'],
           'The same two immutable original targets')
    for row in rows:
        capture.set_phase(C.row_phase(row.endpoint,row.index,'score'),row.packet.identity)
        scores={}
        for key,node in row.nodes.items():
            capture.gate();bundle=sealed['emitted'][row.index][key]
            C.need(bundle['value']['node_identity']==node['identity'],'Same generated node')
            call_ordinal=len(rec.rows)
            with codec_hooks(rec):
                hard=rec.call('ds.original_actual_reward',cost(),media.exact_reward,
                    row.packet,bundle['value']['emitted'],released['value']['targets'][row.index])
            qs=hard['per_modality']
            C.need(type(qs) is tuple and len(qs)==4 and all(type(x) is F and 0<=x<=1 for x in qs)
                and type(hard['joint']) is F and hard['joint']==(sum(qs,F(0))/4+min(qs))/2
                and hard['quality_is_exact_rational'] is True and hard['soft_gradient_claimed'] is False,
                'Original ordinary hard mean/min quality; no codec derivative')
            record={'endpoint':row.endpoint,'row':row.index,'key':key,'node_identity':node['identity'],
                'hard':hard,'bundle_receipt':bundle['receipt'],'dynamic_generation_identity':sealed['identity'],
                'dynamic_generation_receipt':sealed['receipt'],'original_target_release_receipt':released['receipt'],
                'target_value_digest':released['value_digest'],'target_law_identity':released['value']['target_law_identity'],
                'original_reward_call':dict(rec.rows[call_ordinal])}
            scores[key]={'value':record,'receipt':G.keep(capture.snapshot,'ds.bound_hard_return',record)}
        all_scores.append(scores)
    ds_ledger.keep(capture.snapshot,writer,'ds.complete_codec_ledger',
        ledger(rec,bundles=sealed['value']['bundles'],final=True),
        'DYNAMIC_CODEC_COMPLETE.'+rows[0].endpoint+'.json')
    return tuple(all_scores)
