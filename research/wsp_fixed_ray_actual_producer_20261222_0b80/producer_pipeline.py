"""Replay the parent fully, then the one frozen ray candidate, with original AST."""
from collections import Counter
from pathlib import Path
import gzip
import struct
import numpy as np
from input_io import need, read, unique, expand, pin
from ray_pipeline import bind, manifest, original_terminal, rational
from dyadic_direction import direction
from cached_program import CachedProgram, first_legal


def qbytes(q):
    return struct.pack('<6d', *q)


def run(protocol, allowed, log, writer, budget, source, ledger):
    allowed.update(ref['path'] for ref in protocol['metadata_inputs'].values())
    data, cases, bodies = bind(protocol, allowed, log)
    parent_raw, reference_raw = bodies
    original_terminal(data['proposal_H_status'], data['proposal_H_log'],
                      '1a29d160b7e-d253-933b', 331)
    pm = manifest(data['proposal_manifest'])
    proposal = data['proposal_result']
    need(pm['RESULT.json'] == dict(name='RESULT.json', **{
        k: protocol['metadata_inputs']['proposal_result'][k] for k in ('bytes','sha256')}),
        'proposal result manifest binding')
    need(proposal['complete'] is True and proposal['worlds'] == 177 and
         proposal['counts']['states'] == 76984 and proposal['actual_BLAS_head_calls'] == 0 and
         proposal['event'] == 'wsp0b80-development177-joint-risk-safe-ray-proposal-once-v1',
         'one completed unverified proposal')
    ref = protocol['candidate']
    need(pm['PROPOSED_BODY196.f64le'] == proposal['selected']['body'] ==
         dict(name='PROPOSED_BODY196.f64le', **{k:ref[k] for k in ('bytes','sha256')}),
         'single fixed candidate body identity')
    allowed.add(ref['path'])
    candidate_raw = read(ref, allowed, log)
    params = direction(parent_raw, candidate_raw)
    need(pin(parent_raw) == proposal['parent_body'] == data['binding']['parent_body'] and
         pin(reference_raw) == proposal['reference_body'] == data['binding']['reference_body'] and
         str(params['norm']) == proposal['selected']['norm_squared_exact'] and
         str(params['rho']) == proposal['selected']['rho_squared_exact'] and
         proposal['selected']['changed_words'] ==
         sum(parent_raw[8*i:8*(i+1)] != candidate_raw[8*i:8*(i+1)] for i in range(196)) == 147,
         'same original parent/reference and serialized candidate radius')
    program = CachedProgram(source)
    ledger['program'] = program
    schema = data['producer_schema']
    need(program.identities['original_predict_AST_sha256'] == schema['original_predict_AST_sha256'] and
         program.identities['source_sha256'] == schema['sources']['pinned/joint_deploy.py']['sha256'],
         'same original producer source and predict AST')
    networks = [program.network(parent_raw), program.network(candidate_raw)]
    cache, cache_bytes, totals = [], 0, Counter()
    parent_summaries, candidate_summaries, examples = [], [], []
    ledger['phase'] = 'complete_parent_replay_before_any_candidate'
    for case in cases:
        budget()
        refs, n = case['refs'], case['states']
        law = unique(expand(read(refs['law'], allowed, log)))
        hraw = expand(read(refs['hidden'], allowed, log))
        qraw = expand(read(refs['scores'], allowed, log))
        parent = read(refs['parent'], allowed, log)
        need(law['schema'] == 'hepta.reward147.own-parent-sparse-export.v1' and
             all(law[k] == case[k] for k in ('ordinal','case_id','group','split','states')) and
             law['feature_ref'] == case['output_name']+'/H48.f64le.gz' and
             law['parent_score_ref'] == case['output_name']+'/PARENT_Q6.f64le.gz' and
             len(hraw) == 384*n and len(qraw) == 48*n and
             len(parent) == len(law['masks']) == n,
             'complete original feature/action axes')
        need(pin(parent) == {k: law['input_roles']['parent_actions'][k] for k in ('bytes','sha256')},
             'original parent action identity')
        masks = bytearray()
        hidden = np.frombuffer(hraw, dtype='<f8').reshape(n,48)
        need(np.isfinite(hidden).all() and (np.abs(hidden) <= 1).all(), 'original cached tanh48')
        outs = bytearray()
        for i in range(n):
            if i % 64 == 0:
                budget()
            mask = law['masks'][i]
            need(len(mask) == 6 and all(type(x) is bool for x in mask) and mask[0] and mask[4] and mask[5],
                 'original strict boolean mask')
            masks.append(sum((1<<a) for a in range(6) if mask[a]))
            q, out = program.call(networks[0], hidden[i])
            need(qbytes(q) == qraw[48*i:48*(i+1)] and first_legal(q, mask) == parent[i],
                 'every parent output word and first-legal action reproduces')
            outs.extend(out.astype('<f8', copy=False).tobytes())
            totals.update(parent_head_calls=1, parent_Q_words_equal=6, parent_actions_equal=1)
        output = writer.save(case['output_name']+'_PARENT_OUT4.f64le.gz',
                             gzip.compress(bytes(outs), compresslevel=6, mtime=0))
        parent_summaries.append(dict(ordinal=case['ordinal'],case_id=case['case_id'],states=n,
            Q6_exact=pin(qraw),actions_exact=pin(parent),output=output,refs=refs))
        cache_bytes += len(hraw)+len(qraw)+len(parent)+len(masks)
        need(cache_bytes <= 40<<20, 'fixed retained cached inputs cap')
        cache.append((hraw,qraw,parent,bytes(masks)))
        del law,hidden,outs
    need(totals == dict(parent_head_calls=76984,parent_Q_words_equal=461904,parent_actions_equal=76984)
         and program.calls_started == program.calls_completed == 76984,
         'all 177 parents complete before first candidate')
    writer.json('ALL_PARENT_REPLAY_SUMMARIES.json',parent_summaries)
    ledger['phase'] = 'one_fixed_candidate_all_states'
    for case, saved in zip(cases, cache):
        budget()
        refs, n = case['refs'], case['states']
        hraw,qraw,parent,masks = saved
        hidden = np.frombuffer(hraw,dtype='<f8').reshape(n,48)
        gate = unique(expand(read(refs['gate'],allowed,log)))
        need(gate['schema'] == 'hepta.common-eta-all-state-risk-action-gate.v1' and
             all(gate[k] == case[k] for k in ('ordinal','case_id','group','split','states')) and
             gate['global_eta'] == data['global_eta']['threshold'] and
             gate['sources']['law'] == refs['law'] and gate['sources']['parent'] == refs['parent'] and
             len(gate['rows']) == n, 'same original risk gate axis and source bytes')
        counts = Counter(states=0,changed_actions=0,joint_unsafe=0,negative_mean=0,
            positive_hinge=0,unsupported_action=0,protected_Q_mismatch=0)
        qout,outs,actions = bytearray(),bytearray(),bytearray()
        for i in range(n):
            if i % 64 == 0:
                budget()
            mask = [bool(masks[i] & (1<<a)) for a in range(6)]
            q,out = program.call(networks[1],hidden[i])
            action = first_legal(q,mask)
            raw = qbytes(q)
            qout.extend(raw)
            outs.extend(out.astype('<f8',copy=False).tobytes())
            actions.append(action)
            row,bits = gate['rows'][i],gate['rows'][i]['joint_safe_bits']
            need(type(bits) is int and 0<bits<64 and bits & (1<<parent[i]) and
                 not bits & ~masks[i], 'legal joint gate contains parent')
            safe = bool(bits & (1<<action))
            mean,risk = None,None
            if row['advantages'] is None:
                need(row['prefix'] is None and bits == 1<<parent[i], 'unsupported state retains parent')
                counts['unsupported_action'] += action != parent[i]
            else:
                need(len(row['advantages']) == 6 and type(row['advantages'][action]) is list and
                     len(row['advantages'][action]) == 3, 'chosen legal action risk entry')
                mean,risk = map(rational,row['advantages'][action][:2])
                need(safe == (mean>=0 and risk<=0), 'chosen exact signs reproduce gate bit')
                counts['negative_mean'] += mean<0
                counts['positive_hinge'] += risk>0
            protected = all(raw[8*a:8*(a+1)] == qraw[48*i+8*a:48*i+8*(a+1)] for a in (0,4,5))
            changed = action != parent[i]
            counts.update(states=1,changed_actions=int(changed),joint_unsafe=int(not safe),
                          protected_Q_mismatch=int(not protected))
            if (changed or not safe or not protected) and len(examples)<32 or (case['ordinal']==8 and i==23):
                example=dict(ordinal=case['ordinal'],case_id=case['case_id'],state=i,
                    parent_action=parent[i],candidate_action=action,joint_safe=safe,
                    parent_Q6_hex=qraw[48*i:48*(i+1)].hex(),candidate_Q6_hex=raw.hex(),
                    mean_advantage=None if mean is None else str(mean),
                    max_prefix_hinge_advantage=None if risk is None else str(risk),protected_Q_equal=protected)
                if case['ordinal']==8 and i==23:
                    writer.json('FIXED_LIMITING_STATE_008_23.json',example)
                if len(examples)<32 and (changed or not safe or not protected):
                    examples.append(example)
        outputs=[writer.save(case['output_name']+'_'+name,body) for name,body in (
            ('CANDIDATE_Q6.f64le.gz',gzip.compress(bytes(qout),compresslevel=6,mtime=0)),
            ('CANDIDATE_OUT4.f64le.gz',gzip.compress(bytes(outs),compresslevel=6,mtime=0)),
            ('CANDIDATE_ACTIONS.u8',bytes(actions)))]
        candidate_summaries.append(dict(ordinal=case['ordinal'],case_id=case['case_id'],counts=dict(counts),outputs=outputs))
        totals.update(counts)
        del gate,hidden,qout,outs,actions
    need(totals['states']==76984 and program.calls_started==program.calls_completed==153968,
         'one complete parent plus candidate actual cached producer replay')
    need(len(log)==protocol['inputs']['file_reads']==907 and
         sum(x['bytes'] for x in log)==protocol['inputs']['total_pinned_input_bytes'],
         'all and only frozen 19 metadata + 888 payload reads')
    writer.json('CANDIDATE_CASE_SUMMARIES.json',candidate_summaries)
    writer.json('FIRST_32_CHANGED_OR_FAILED.json',examples)
    ledger['phase']='complete'
    gate_pass=totals['joint_unsafe']==totals['protected_Q_mismatch']==0
    return dict(complete=True,worlds=177,counts=dict(totals),original_producer=program.identities,
        actual_cached_head_calls=153968,parent_head_calls=76984,candidate_head_calls=76984,
        parent_body=pin(parent_raw),candidate_body=pin(candidate_raw),candidate_alpha_hex=proposal['selected']['alpha_hex'],
        norm_squared_exact=str(params['norm']),protected_weight_words=49,
        all_state_joint_gate_pass=gate_pass,same_complete_policy_as_parent=totals['changed_actions']==0,
        global_original177_mean_and_CVaR_weak_nonregression_sufficient=gate_pass,
        per_world_CVaR_guaranteed=False,quality_improvement_measured=False,
        cache_bytes=cache_bytes,Actor=0,hidden_reconstruction=0,DP=0,LP=0,PMF=0,
        gradient_steps=0,new_worlds=0,independent_law_reads=0,production_admitted=False,
        all_worlds_previously_exposed=True)
