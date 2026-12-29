"""Genuine old rows -> independent exact-word head -> original ordinary codec.

No old node or typed tape is fabricated or rewritten. The new head has its
own output identity and a provider join back to the genuine original node.
"""
import struct
from fractions import Fraction as F
import numpy as np
import gc_contract as C
import gc_forward
import natural400_media as media
from natural400_common import owned
from modal_recording import Recorder,cost,codec_hooks
from gh_codec import payload_pin,ledger
from strict_n2.words import Word,binary64
from hq_inputs import digest
import hq_live_contract as R


def key_text(key):
    return 'stop' if key==('stop',) else 'paid:'+str(key[1])+(':-' if key[2]==-1 else ':+')


def head(node,packet,public,owner,retain):
    key=key_text(node['key'])
    visible=next(x for x in public['nodes'] if x['key']==key)
    if (node['packet_identity']!=packet.identity or public['packet_id']!=packet.identity
            or list(packet.memories[0].missing)!=public['missing_positions']
            or visible['position']!=packet.memories[0].missing[0]):
        raise ValueError('Same complete visible input and first missing text position')
    source=node['outputs'];pos=visible['position']
    words=[struct.pack('<d',float(source[0][pos,c])).hex() for c in range(33,127)]
    if words!=visible['logit_f64_le']:raise ValueError('Fresh old generator must reproduce all 94 observed base words')
    beta=[F(*Word(w).ratio()) for w in owner['bias_f64_le']]
    if len(beta)!=94 or any(abs(x)>F(1,16) for x in beta):raise ValueError('Same finite independent owner')
    after=[]
    for word,b in zip(words,beta):
        q=F(*Word(word).ratio())+b
        after.append(word if b==0 else binary64(q.numerator,q.denominator).le)
    if all(x==0 for x in beta):
        outputs=source
    else:
        text=np.array(source[0],dtype='<f8',order='C',copy=True)
        for c,word in enumerate(after,33):text[pos,c]=struct.unpack('<d',bytes.fromhex(word))[0]
        outputs=(owned(text),*source[1:])
    for m in range(1,4):
        if outputs[m] is not source[m]:raise ValueError('Original numeric heads are carried as the same objects')
    value={'schema':R.PROFILE+'.head-return','node_identity':node['identity'],
        'packet_identity':packet.identity,'key':node['key'],'head_owner_sha256':digest(owner),
        'base_output_identity':C.value_identity('gc-hard.actual-output',source),
        'head_output_identity':C.value_identity('hard-quality.downstream-head-output',outputs),
        'original_outputs':source,'outputs':outputs,'position':pos,
        'original_full94_f64_le':tuple(words),'new_full94_f64_le':tuple(after),
        'new_head_not_original_encoder_or_T_bias':True,'new_target_reads':0,
        'normative_incremental_selector_fee':F(0),'additional_actual_work_not_claimed_free':True}
    receipt=C.keep(retain,'hq.hard.head.return',value)
    return {'value':value,'receipt':receipt}


def emit_and_seal(rows,*,endpoint,public,control,owner,source_sha,capture,store):
    if endpoint not in R.ENDPOINTS or type(rows) is not tuple or len(rows)!=2:
        raise ValueError('Two genuine old rows at one new head endpoint')
    rec=Recorder(cost(serialize=72,decode=144,visible_check=144,compose=18),capture.retain,max_calls=512)
    emitted=[];entries=[]
    try:
        for i,row in enumerate(rows):
            gc_forward.validate_row(row)
            capture.set_phase(endpoint+'_emit_row'+str(i),row['packet'].identity)
            local={}
            for key in C.KEYS:
                node=row['nodes'][key]
                selected=head(node,row['packet'],control['public_rows'][i],owner,capture.snapshot)
                call_id=len(rec.rows)+1
                with codec_hooks(rec):
                    result=rec.call('hq.hard.actual_emit',cost(compose=1),media.compose,
                                    row['packet'],selected['value']['outputs'])
                if (result['observation_identity']!=row['packet'].identity or result['target_accesses']!=0
                    or result['complete_heads_consumed']!=4 or any(len(result[k])!=4 for k in ('payloads','decoded','visible'))):
                    raise ValueError('Complete original ordinary four-modal codec return')
                pins=tuple(payload_pin(x) for x in result['payloads'])
                bound={'endpoint':endpoint,'row':i,'key':key,'base_node_identity':node['identity'],
                    'row_identity':row['identity'],'packet_identity':row['packet'].identity,
                    'head_owner_sha256':digest(owner),'head':selected,'emitted':result,
                    'payload_pins':pins,'original_emit_call':dict(rec.rows[call_id-1])}
                receipt=C.keep(capture.snapshot,'hq.hard.complete_bundle',bound)
                local[key]={'value':bound,'receipt':receipt}
                entries.append({'row':i,'key':key,'base_node_identity':node['identity'],
                    'head_output_identity':selected['value']['head_output_identity'],
                    'payload_pins':pins,'receipt':receipt})
            emitted.append(local);gc_forward.validate_row(row)
        capture.set_phase(endpoint+'_closed')
        C.keep(capture.snapshot,'hq.hard.pre_target_codec_ledger',ledger(rec,final=False))
        readback=store.readback_all()
        readback_receipt=C.keep(capture.snapshot,'hq.hard.pre_target_complete_readback',readback)
        value={'schema':R.GENERATION_SCHEMA,'profile':R.PROFILE,'endpoint':endpoint,
            'source_manifest_sha256':source_sha,'run_identity':store.run_identity,
            'cohort_identity':public['cohort_identity'],
            'observation_identities':tuple(p.identity for p in public['packets']),
            'head_owner_sha256':digest(owner),'owner_identity':rows[0]['owner'].identity,
            'critic_identity':rows[0]['control'].identity,'row_identities':tuple(r['identity'] for r in rows),
            'entries':tuple(entries),'bundles':18,'payloads':72,
            'full_readback_receipt':readback_receipt,'full_typed_readback_passed':readback['passed'],
            'new_target_reads_before_seal':0,'old_192_or_128_gate_claimed':False,
            'new_downstream_output_head_not_an_old_node_mutation':True}
        identity=C.value_identity(R.GENERATION_ID_DOMAIN,value)
        receipt=C.keep(capture.snapshot,'hq.hard.complete_generation_seal',{'identity':identity,'value':value})
        return {'identity':identity,'value':value,'receipt':receipt,'emitted':tuple(emitted),'recorder':rec}
    except BaseException as error:
        C.failure(capture.snapshot,'hq.hard.emit_failed_prefix',error,
            {'endpoint':endpoint,'completed_bundles':tuple(entries),'ledger':rec.record(),'automatic_retry':False})
        raise


def score(rows,sealed,released,*,capture):
    if (released['generation_identity']!=sealed['identity']
        or tuple(released['value']['observation_identities'])!=sealed['value']['observation_identities']):
        raise ValueError('Same actual new seal and original ordered target release')
    rec=sealed['recorder'];scores=[]
    for i,row in enumerate(rows):
        gc_forward.validate_row(row)
        capture.set_phase(sealed['value']['endpoint']+'_score_row'+str(i),row['packet'].identity)
        local={}
        for key in C.KEYS:
            emitted=sealed['emitted'][i][key];v=emitted['value'];node=row['nodes'][key]
            if (v['base_node_identity']!=node['identity']
                or v['head']['value']['base_output_identity']!=C.value_identity('gc-hard.actual-output',node['outputs'])
                or v['head']['value']['head_output_identity']!=C.value_identity('hard-quality.downstream-head-output',v['head']['value']['outputs'])):
                raise ValueError('Complete original node and separate unchanged new head output')
            call_id=len(rec.rows)+1
            with codec_hooks(rec):
                hard=rec.call('hq.hard.actual_reward',cost(),media.exact_reward,
                    row['packet'],v['emitted'],released['value']['targets'][i])
            qs=hard['per_modality']
            if (type(qs) is not tuple or len(qs)!=4 or any(type(q) is not F or not 0<=q<=1 for q in qs)
                or type(hard['joint']) is not F or hard['joint']!=(sum(qs,F())/4+min(qs))/2
                or hard['quality_is_exact_rational'] is not True or hard['soft_gradient_claimed'] is not False):
                raise ValueError('Original exact hard quality and mean/min joint')
            bound={'endpoint':sealed['value']['endpoint'],'row':i,'key':key,
                'base_node_identity':node['identity'],'base_output_identity':v['head']['value']['base_output_identity'],
                'head_output_identity':v['head']['value']['head_output_identity'],'head_owner_sha256':v['head_owner_sha256'],
                'hard':hard,'bundle_receipt':emitted['receipt'],'generation_identity':sealed['identity'],
                'generation_receipt':sealed['receipt'],'target_release_receipt':released['receipt'],
                'target_law_identity':released['value']['target_law_identity'],
                'original_reward_call':dict(rec.rows[call_id-1])}
            ack=C.keep(capture.snapshot,'hq.hard.bound_original_reward',bound)
            local[key]={'value':bound,'receipt':ack}
        scores.append(local)
    capture.set_phase(sealed['value']['endpoint']+'_hard_complete')
    C.keep(capture.snapshot,'hq.hard.complete_codec_ledger',ledger(rec,final=True))
    return tuple(scores)


def provider(scores,definitions,source_sha,retain):
    def terminal(row,key,node):
        saved=scores[row][key];v=saved['value']
        if (v['base_node_identity']!=node['identity']
            or v['base_output_identity']!=C.value_identity('gc-hard.actual-output',node['outputs'])):
            raise ValueError('Exact genuine old node -> separately emitted downstream-head reward')
        C.keep(retain,'hq.hard.provider_join',{'row':row,'key':key,'node_identity':node['identity'],
            'head_output_identity':v['head_output_identity'],'head_owner_sha256':v['head_owner_sha256'],
            'hard_receipt':saved['receipt']})
        return {'node_identity':node['identity'],'definitions':definitions,
            'provider_source_sha256':source_sha,'values':(v['hard']['joint'],*v['hard']['per_modality']),
            'derivatives':(None,)*5,'kinds':('retained_hard_constant',)*5,'hard_gradient':False,
            'scope':'Original exact emitted hard rewards after a separate downstream word head; no codec derivative'}
    return terminal
