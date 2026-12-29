"""Optional actual old-codec bridge, callable only by a separately reviewed host.

The host must load the genuine checkpoint, two original F returns and input
packets with the same HardCapture. It must own the fresh native client and a
complete typed-store lifecycle. This module is not a CPU600 native profile.
"""
import hashlib
import json
import struct
from pathlib import Path
from fractions import Fraction as F
import gc_contract as C
import gc_forward
import gc_objective
import modal_native_adapter as native
import saved_checkpoint
import modal_proposals as proposals
from strict_n2.words import Word
from hq_inputs import validate,digest,no_duplicate
import hq_live_contract as R
import hq_live_codec as codec
from hq_live_targets import Targets


INPUTS=('BEFORE.original.json','CONTROL.original.json','ORIGIN.original.json',
        'RESULT.json','PROPOSAL.json','OLD_HARD_ENDPOINT_REQUEST.json','READ_RESULT.json')


def artifact_json(raw):
    """Parse complete separately pinned artifacts, without imposing control's 256 KiB cap."""
    if type(raw) is not bytes or not 0 < len(raw) <= 4 << 20:
        raise ValueError('Complete bounded original A artifact')
    def reject(_):
        raise ValueError('No implicit scientific float in a retained A artifact')
    return json.loads(raw,object_pairs_hook=no_duplicate,parse_float=reject,parse_constant=reject)


def source_snapshot(legacy_root,package,retain):
    root=Path(legacy_root).resolve()
    lock=json.loads((Path(package)/'provenance/LEGACY_SOURCE_LOCK.json').read_bytes())
    actual={}
    for name,expected in lock['files'].items():
        path=root/name
        if path.is_symlink() or not path.is_file():raise ValueError('Complete frozen original legacy source tree')
        raw=path.read_bytes();pin={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        if pin!=expected:raise ValueError('Changed original legacy member: '+name)
        actual[name]=pin
    import sys
    loaded={}
    for name,module in tuple(sys.modules.items()):
        file=getattr(module,'__file__',None)
        if not file:continue
        path=Path(file).resolve()
        try:relative=str(path.relative_to(root))
        except ValueError:continue
        if relative not in actual:raise ValueError('Loaded legacy module outside exact source lock')
        loaded[name]=relative
    for name in ('gc_forward','gc_objective','modal_native_adapter','natural400_media','gc_contract'):
        if name not in loaded:raise ValueError('Actual imported original source identity: '+name)
    result={'root':str(root),'manifest_sha256':lock['source_manifest_sha256'],
            'complete_files':actual,'loaded_original_module_paths':loaded}
    C.keep(retain,'hq.hard.legacy_source_snapshot',result)
    return result


def admitted_math(raws,root_admission,source_sha,retain):
    if (type(raws) is not dict or set(raws)!=set(INPUTS)
        or root_admission.get('schema')!=R.PROFILE+'.root-live-prerequisites'
        or root_admission.get('passed') is not True
        or root_admission.get('source_manifest_sha256')!=source_sha):
        raise ValueError('Actual root-reviewed source, math reader and old source prerequisites')
    for flag in ('full_original_checkpoint_and_F_admitted','same_point_reference_admitted',
                 'original_native_compatibility_admitted','actual_runtime_and_typed_retention_admitted'):
        if root_admission.get(flag) is not True:raise ValueError('Unclosed live prerequisite: '+flag)
    files={}
    for name in INPUTS:
        raw=raws[name]
        if type(raw) is not bytes or len(raw)>4<<20:raise ValueError('Complete pinned math artifact')
        got={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        if got!=root_admission['math_artifact_pins'][name]:raise ValueError('Changed admitted math artifact')
        files[name]=artifact_json(raw)
        C.keep(retain,'hq.hard.math_original.'+name,{'raw':raw,'pin':got})
    data,control,origin,_,owner=validate(raws[INPUTS[0]],raws[INPUTS[1]],raws[INPUTS[2]])
    result,proposal,request,reader=(files[x] for x in INPUTS[3:])
    if (root_admission.get('A_source_manifest_sha256')!=R.A_SOURCE_MANIFEST
        or control['head_source_manifest_sha256']!=R.A_SOURCE_MANIFEST or reader['passed'] is not True
        or reader['producer_result']!=root_admission['math_artifact_pins']['RESULT.json']
        or reader['producer_source_manifest_sha256']!=R.A_SOURCE_MANIFEST
        or reader['complete_65_node_gradient_and_94_owner_words_checked'] is not True
        or reader['proposal_gate_pass']!=result['proposal_gate_pass']
        or result['hard_gate_pass'] is not None or result['final_adoption'] is not False
        or result['before_oracle']['owner']!=owner
        or result['after_oracle']['owner']!=proposal['candidate_owner']
        or request['before_owner']!=owner or request['candidate_owner']!=proposal['candidate_owner']
        or request['old_acceptance_epoch_sha256']!=control['old_acceptance_epoch_sha256']
        or digest(proposal['candidate_owner'])!=proposal['candidate_owner_sha256']):
        raise ValueError('Same actual independently read finite law step, distinct old acceptance')
    C.keep(retain,'hq.hard.root_prerequisite_reference',root_admission)
    return data,control,owner,proposal['candidate_owner'],result


def run(base,owner,critic,kernel,public,price,adapter,client,forward_values,*,
        legacy_root,package,source_sha,capture,store,target_exports,
        math_originals,root_admission,old_reference):
    """One genuine base N2 reused under two downstream heads; no optimizer here."""
    retain=capture.snapshot
    if (native._CLIENTS.get(adapter) is not client or client.sequence!=1 or client.contexts
        or client.failed or client.closed):raise ValueError('Exactly one fresh task-owned original native HELLO')
    sources=source_snapshot(legacy_root,package,retain)
    data,control,before_head,after_head,math_result=admitted_math(math_originals,root_admission,source_sha,retain)
    if (old_reference.get('schema')!=R.PROFILE+'.root-old-reference'
        or old_reference.get('passed') is not True
        or old_reference['acceptance_epoch_sha256']!=control['old_acceptance_epoch_sha256']
        or old_reference['original_owner_identity']!=owner.identity
        or old_reference['original_critic_identity']!=critic.identity
        or old_reference['original_base_identity']!=base.identity
        or old_reference['original_kernel_source_id']!=kernel.source_id
        or tuple(x['packet_identity'] for x in forward_values)!=tuple(p.identity for p in public['packets'])
        or tuple(row['packet_id'] for row in data['rows'])!=tuple(p.identity for p in public['packets'])):
        raise ValueError('Same independently admitted old generator, two actual F inputs and objective epoch')
    reference_raw=json.dumps(old_reference,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
    if hashlib.sha256(reference_raw).hexdigest()!=root_admission['old_reference_canonical_sha256']:
        raise ValueError('Old reference belongs to the separate root admission')
    for k in ('base_native_commit','build_source_manifest_sha256','binary_sha256'):
        if adapter.native_binding[k]!=old_reference['native_binding'][k]:
            raise ValueError('Actual original numeric worker identity is explicitly admitted')
    C.keep(retain,'hq.hard.original_reference',old_reference)
    frozen=saved_checkpoint.frozen_words(base,kernel)
    learned=C.value_identity('encoder-GC-fixed-owner',proposals.arrays(owner,critic))
    rows=[];objectives=[];tapes=[];seals=[];primary=None;targets=None
    paired=Path(legacy_root)/'dependencies/hard_gc/dependencies/gc/dependencies/active/dependencies/joint/dependencies/paired'
    try:
        for i in range(2):
            capture.set_phase('base_generate_row'+str(i),public['packets'][i].identity)
            row=gc_forward.generate_row(base,owner,critic,forward_values[i]['embedding'],
                public['packets'][i],kernel,price,gains=C.GAINS,retain=retain,keep_live=False)
            C.same(row['root'].input_tape.embedding,forward_values[i]['embedding'],'Actual original F word binding')
            rows.append(row)
        rows=tuple(rows)
        C.keep(retain,'hq.hard.generated_N2',{'row_identities':tuple(r['identity'] for r in rows),
            'one_base_N2_two_independent_heads':True,'original_parameter_updates':0})
        targets=Targets(paired,public,owner.source_manifest_sha256,
            source_sha=source_sha,run_identity=store.run_identity,retain=retain)
        if type(target_exports) is not dict or set(target_exports)!=set(targets.exports):
            raise ValueError('Exactly the three old exposed target exports')
        for name,original in targets.exports.items():
            supplied=target_exports[name]
            if set(supplied)!={'path','bytes','sha256'} or any(supplied[k]!=original[k] for k in ('bytes','sha256')):
                raise ValueError('Only old exposed export paths may relocate')
        C.keep(retain,'hq.hard.target_export_relocation',{'original':targets.exports,'new':target_exports,'body_reads_here':0})
        targets.exports=dict(target_exports)
        definitions=tuple(old_reference['original_definition_identities'])
        for endpoint,head_owner in zip(R.ENDPOINTS,(before_head,after_head)):
            sealed=codec.emit_and_seal(rows,endpoint=endpoint,public=public,control=control,
                owner=head_owner,source_sha=source_sha,capture=capture,store=store)
            seals.append(sealed)
            if endpoint=='before':
                actual=[[list(sealed['emitted'][i][key]['value']['payload_pins']) for key in C.KEYS] for i in range(2)]
                if actual!=old_reference['ordinary_payload_pins']:
                    raise ValueError('Zero-head original deterministic endpoint must replay every payload byte pin')
            else:
                for i in range(2):
                    for key in C.KEYS:
                        old_bundle=seals[0]['emitted'][i][key]['value']['emitted']
                        new_bundle=sealed['emitted'][i][key]['value']['emitted']
                        position=sealed['emitted'][i][key]['value']['head']['value']['position']
                        old_text,new_text=(v['decoded'][0][1] for v in (old_bundle,new_bundle))
                        if (old_bundle['payloads'][1:]!=new_bundle['payloads'][1:]
                            or len(old_text)!=len(new_text) or old_text[:position]!=new_text[:position]
                            or old_text[position+1:]!=new_text[position+1:]):
                            raise ValueError('Only the declared single text position may change at the actual hard endpoint')
            released=targets.release(sealed)
            if released['value']['target_law_identity']!=old_reference['original_target_law_identity']:
                raise ValueError('The original ordinary-codec target law remains exactly fixed')
            scored=codec.score(rows,sealed,released,capture=capture)
            capture.set_phase(endpoint+'_old_paid_objective')
            tape=gc_objective.evaluate(base,owner,critic,rows,adapter,
                codec.provider(scored,definitions,source_sha,retain),definitions=definitions,
                provider_source=source_sha,retain=retain,keep_live=False)
            tapes.append(tape)
            words=[struct.pack('<d',float(x['value'])).hex() for x in tape.columns]
            if endpoint=='before' and words!=old_reference['original_five_f64_le']:
                raise ValueError('Fresh zero-head original J and all four H must replay exactly')
            if endpoint=='after' and tuple(words[2:])!=objectives[0]['values_f64_le'][2:]:
                raise ValueError('Original unchanged numeric heads must reproduce H_I/H_A/H_V words')
            value={'endpoint':endpoint,'head_owner_sha256':digest(head_owner),
                'old_acceptance_epoch_sha256':control['old_acceptance_epoch_sha256'],
                'values_f64_le':tuple(words),'graph_identity':tape.identity,'definitions':definitions,
                'generation_identity':sealed['identity'],'generation_receipt':sealed['receipt'],
                'target_release_receipt':released['receipt'],'native_binding':adapter.native_binding,
                'exact_original_paid_J_source_called':True,'hard_quality_derivatives':None}
            receipt=C.keep(retain,'hq.hard.original_paid_endpoint',value)
            objectives.append(dict(value,receipt=receipt))
            saved_checkpoint.require_frozen(base,kernel,frozen)
            if C.value_identity('encoder-GC-fixed-owner',proposals.arrays(owner,critic))!=learned:
                raise ValueError('Original generator, drive and critic parameters remain unchanged')
        capture.set_phase('hard_native_close');client.close()
        if client.failed or not client.closed or client.sequence!=18 or len(client.contexts)!=16:
            raise ValueError('One HELLO, 16 fresh LINEARIZE, no VJP, one QUIT')
        target_record=targets.record()
        if target_record['failed'] or target_record['returns']!=2 or target_record['full_export_body_reads']!=3:
            raise ValueError('Two complete fresh releases of the same three old export bodies')
        old,new=(F(*Word(v['values_f64_le'][0]).ratio()) for v in objectives)
        improved=new>old
        result={'schema':R.PROFILE+'.result','completed':True,'head_parameter_count':94,
            'source_manifest_sha256':source_sha,'objectives':tuple(objectives),
            'proposal_gate_pass':math_result['proposal_gate_pass'],'hard_word_J_strictly_improves':improved,
            'hard_word_J_difference':{'numerator':str((new-old).numerator),
                'denominator':str((new-old).denominator)},'four_H_floor_used':False,
            'two_gate_numeric_condition':math_result['proposal_gate_pass'] and improved,
            'target_cache':target_record,'actual_count_admission':capture.qualify(),
            'original_state_event_preferences_fees_and_Stop_action_structure_preserved':True,
            'Stop_terminal_value_recomputed_through_same_new_head':True,
            'Stop_value_not_held_fixed_against_a_new_head':True,
            'original_encoder_or_T_bias_updates':0,'foundation_training_claim':False,
            'full_hard_saved_reader_actual':None,'final_external_adoption':False}
        C.keep(retain,'hq.hard.complete_return',result)
        return result
    except BaseException as error:
        primary=error
        C.failure(retain,'hq.hard.failed_prefix',error,{'rows':tuple(r['identity'] for r in rows),
            'completed_endpoints':tuple(objectives),'automatic_retry':False,'external_adoption':False})
        raise
    finally:
        errors=[]
        for tape in tapes:
            try:gc_objective.finish(tape,primary=primary)
            except BaseException as error:errors.append(error)
        if not client.closed:
            try:client.close()
            except BaseException as error:errors.append(error)
        try:
            after=source_snapshot(legacy_root,package,retain)
            if (after['manifest_sha256']!=sources['manifest_sha256']
                or after['complete_files']!=sources['complete_files']
                or any(after['loaded_original_module_paths'].get(k)!=v
                       for k,v in sources['loaded_original_module_paths'].items())):
                raise ValueError('Old source bytes or already loaded module identities changed during bridge')
            saved_checkpoint.require_frozen(base,kernel,frozen)
            if C.value_identity('encoder-GC-fixed-owner',proposals.arrays(owner,critic))!=learned:
                raise ValueError('Original learned parameter words changed during bridge')
        except BaseException as error:errors.append(error)
        if errors:
            if primary is None:raise errors[0]
            for error in errors:primary.add_note('Live bridge closure: '+repr(error))
