"""Ten fixed N2 flow forwards, one N2 VJP, four fixed symmetric FD checks."""
from pathlib import Path
import gc, json, math
import numpy as np
import modal_actuators as act
import modal_proposals as proposals
from modal_recording import Recorder, cost
from natural400_common import owned
import mm4_inputs, mm4_restore, saved_checkpoint, hl_contract
import h2_engine
from h2_calls import call, keep
import gain_contract as C
import gain_parent as parent_api
from gain_primitive import JointStepPrimitive
import gain_probe as probe
import gain_directions as directions
import gain_io as io


def _warmup_work():
    return cost(input=1, initial=1, readout=2, head4=2, actor=1, kernel=4,
        q_step=16, actuator=5, scalar_multiply=296608, scalar_add=311901,
        tanh=14917, sigmoid=5, critic=1, routing_policy=1)


def _complete(recorder, expected):
    value = recorder.record()
    if (len(recorder.rows) != expected or recorder.failed or
        recorder.returned_work != recorder.reserved or recorder.reserved != recorder.limits):
        raise ValueError('Actual whole original work differs from the fixed source matrix')
    return value


def run(root, source_sha, store):
    root = Path(root); paired = root/'dependencies/paired'; base_root = paired/'dependencies/base'
    store.set_phase('inputs')
    raw = io.read_file(paired/'metadata/PUBLIC_INPUT_BINDING.original.json', C.META_CAP)
    if io.sha(raw) != hl_contract.PUBLIC_SOURCE: raise ValueError('Exact published two-development input binding')
    admitted = mm4_inputs.admit_public_binding(json.loads(raw), str(base_root))
    keep(store.snapshot, 'gain.complete_public_source_admission', {'raw':raw,'admitted':admitted})
    ir = Recorder(cost(decode=8), store.retain, max_calls=128)
    public = mm4_inputs.load_public(admitted, ir)
    base, kernel = mm4_restore.load(admitted, recorder=ir)
    keep(store.snapshot, 'gain.inputs.ledger', _complete(ir,65))
    store.set_phase('checkpoint')
    metadata = io.read_json(paired/'metadata/JOINT_CHECKPOINT_METADATA.json', C.META_CAP)
    cr = Recorder(cost(), store.retain, max_calls=128)
    owner, control = saved_checkpoint.load(base, kernel, metadata, recorder=cr)
    keep(store.snapshot, 'gain.checkpoint.ledger', _complete(cr,61))
    frozen = saved_checkpoint.frozen_words(base,kernel)
    old_controls = {n: proposals.arrays(owner,control)[n].tobytes() for n in proposals.NAMES[8:]}
    keep(store.snapshot, 'gain.fixed_original_words', {'old23_and_kernel':frozen,
        'old_drive_and_critic':old_controls, 'before_owner':owner, 'before_critic':control,
        'foundation_encoder_loaded':False,'embedding_promotion_only':True})
    parents = []; warmup = []
    for row in range(2):
        packet = public['packets'][row]
        if tuple(len(act.selected_positions(packet,m,0)) for m in range(4)) != C.SELECTED_COUNTS:
            raise ValueError('Exact fixed original support widths')
        store.set_phase('warmup_row%d'%row, packet.identity)
        rec = Recorder(_warmup_work(), store.retain, max_calls=128)
        root_return = h2_engine.prepare_root(base,owner,public['embeddings'][row],packet,recorder=rec)
        choice, decision_receipt = h2_engine.decision(base,owner,control,packet,kernel,root_return['node'],4,recorder=rec)
        node, node_receipt = h2_engine.child(base,owner,packet,root_return['node'],choice,0,1,recorder=rec)
        parent = call(store.snapshot,'gain.fixed_warmup_parent',parent_api.from_h2_node,base,packet,node)
        parent_api.validate(base,packet,parent); parents.append(parent)
        ledger = _complete(rec,44)
        receipt = keep(store.snapshot,'gain.warmup.ledger',ledger)
        warmup.append({'row':row,'packet_identity':packet.identity,'path':((0,1),),
            'root_return':root_return['root_return_receipt'],'decision':decision_receipt,
            'node':node_receipt,'parent_identity':parent['identity'],'ledger':receipt,
            'charged_candidate_blocks':5,'charged_q_ticks':16,'charged_readout_head_pairs':2})
        del rec,root_return,choice,node
        gc.collect()
    store.set_phase('fixed_directions')
    definition = call(store.snapshot,'gain.fixed_directions',directions.build,owner,control,tuple(parents),public['packets'])
    results = {}; analytic_rows = []; aggregate_counts = {'forward':0,'candidate':0,'reverse':0,'candidate_reverse':0}
    for case in C.CASES:
        phase_owner, phase_control = owner, control
        sign = -1 if case.endswith('_minus') else 1
        group = case.rsplit('_',1)[0] if case.endswith(('_minus','_plus')) else None
        if group == 'generator':
            store.set_phase(case+'_owner')
            proposal = directions.perturb_owner(base,owner,control,definition,sign,source_sha,store.snapshot)
            phase_owner, phase_control = proposal['actuator'], proposal['critic']
        rows = []
        for row in range(2):
            packet = public['packets'][row]; parent = parents[row]
            store.set_phase(case+'_row%d'%row,packet.identity)
            gains = owned(np.array(C.GAIN_CENTER,dtype='<f8'))
            if case == 'zero_gain': gains = owned(np.zeros(4,dtype='<f8'))
            elif group == 'gain': gains = owned(gains+sign*C.STEP*definition['gain'])
            elif group == 'physical':
                boundary = owned(parent['state'].boundary+sign*C.STEP*definition['rows'][row]['physical'])
                parent = parent_api.with_boundary(base,packet,parent,boundary,
                    invoke=lambda label,fn,*a:call(store.snapshot,label,fn,*a))
                keep(store.snapshot,'gain.complete_physical_endpoint',parent)
                parent_api.validate(base,packet,parent)
            elif group == 'raw':
                keep(store.snapshot,'gain.raw_endpoint.inputs',{'parent_identity':parent['identity'],
                    'direction':definition['rows'][row]['raw'],'signed_step':sign*C.STEP})
                def endpoint():
                    return parent_api.with_raw(base,packet,parent,definition['rows'][row]['raw'],sign*C.STEP,
                                               retain=store.snapshot)
                parent = call(store.snapshot,'gain.complete_raw_endpoint',endpoint)
                parent_api.validate(base,packet,parent)
            keep(store.snapshot,'gain.actual_forward_inputs',{'case':case,'row':row,'parent':parent,
                'owner':phase_owner,'gains':gains,'duration':C.DURATION})
            runner = JointStepPrimitive(base,packet,retain=store.snapshot)
            budget = C.forward_work()
            if case == 'center': budget = {k:budget[k]+C.reverse_work()[k] for k in C.WORK_KEYS}
            tape = runner.forward(phase_owner,parent,gains,C.DURATION,budget,keep_live=(case=='center'))
            forward_receipt = runner.last_forward_receipt
            observed = call(store.snapshot,'gain.target_free_probe',probe.evaluate,packet,tape,
                            seed=.5 if case=='center' else None)
            reverse_receipt = None
            if case == 'center':
                reverse = runner.vjp(tape,observed['output_bar'],observed['raw_bar'],observed['state_bar'])
                reverse_receipt = runner.last_reverse_receipt
                projected = call(store.snapshot,'gain.center_directional_vjp',directions.directional,reverse,definition,row)
                analytic_rows.append(projected)
                if any(reverse['remaining_after'].values()): raise ValueError('Full center budget did not close')
            elif any(tape['remaining_after'].values()): raise ValueError('Full forward budget did not close')
            if case == 'zero_gain':
                checks = tuple(tape['output'][role][m].tobytes()==parent[role][m].tobytes()
                    for role in ('raws','outputs') for m in range(4))
                keep(store.snapshot,'gain.zero_gain_original_word_comparison',
                    {'checks':checks,'candidate_blocks_actually_called':runner.candidate_calls,'charge':tape['charge']})
                if not all(checks) or runner.candidate_calls != 4: raise ValueError('Zero gain is exact carry, not free compute')
            rows.append({'row':row,'parent_identity':parent['identity'],'owner_identity':phase_owner.identity,
                'forward_identity':tape['identity'],'complete_forward_return':forward_receipt,
                'complete_reverse_return':reverse_receipt,'probe_value':observed['value']})
            for key, value in (('forward',runner.forwards),('candidate',runner.candidate_calls),
                ('reverse',runner.reverses),('candidate_reverse',runner.candidate_reverse_calls)):
                aggregate_counts[key] += value
            runner.release()
            del runner,tape,observed,parent
            if case=='center': del reverse
            gc.collect()
        result = {'case':case,'rows':tuple(rows),'probe_mean':math.fsum(x['probe_value'] for x in rows)/2}
        keep(store.snapshot,'gain.complete_case.return',result); results[case]=result
        saved_checkpoint.require_frozen(base,kernel,frozen)
        for name in proposals.NAMES[8:]:
            if proposals.arrays(phase_owner,phase_control)[name].tobytes()!=old_controls[name]:
                raise ValueError('Drive/critic words changed in fixed eight-generator qualification')
        if group=='generator': del proposal
    store.set_phase('comparison')
    fd = {}
    for group in C.GROUPS:
        analytic = math.fsum(row[group] for row in analytic_rows)
        fd[group] = call(store.snapshot,'gain.fixed_fd.'+group,directions.compare,
            results[group+'_plus']['probe_mean'],results[group+'_minus']['probe_mean'],analytic)
    complete = {'schema':C.PROFILE,'source_manifest_sha256':source_sha,
        'cohort_identity':public['cohort_identity'],'development_episodes':('P18_08','P31_06'),
        'original_base_identity':base.identity,'kernel_identity':kernel.source_id,
        'checkpoint_sha256':metadata['sha256'],'before_owner_identity':owner.identity,
        'warmup':tuple(warmup),'cases':results,'direction_identity':definition['identity'],
        'directional_comparisons':fd,'actual_operator_counts':aggregate_counts,
        'matrix':C.qualification_matrix(),'all_actual_returns_separately_retained':True,
        'new_target_reads':0,'fresh_encoder_calls':0,'native_calls':0,
        'training_or_hard_quality_gain_claimed':False,'passed':all(v['passed'] for v in fd.values())}
    keep(store.snapshot,'GAIN.COMPLETE_RESULT',complete)
    if aggregate_counts != {'forward':20,'candidate':80,'reverse':2,'candidate_reverse':8}:
        raise ValueError('Fixed actual primitive call matrix differs')
    if not complete['passed']: raise ValueError('Preregistered four-direction comparison failed; no retry')
    return complete
