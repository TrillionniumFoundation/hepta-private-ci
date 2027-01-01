"""Exact serialized candidate gates, then original cached-head teacher matching."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import struct
from bounded_io import need, pin, unique, json_bytes
from teacher_inputs import AXIS, bind, common, load_case
from teacher_geometry import geometry, serialize, verify_box, comparison_rows, MUTABLE
from teacher_geometry import independently_check_serialized_state
from support_witness import verify as verify_support


def run(index, extra_metadata, matrix_ref, proposal_ref, reader, writer, work, source, ledger):
    import numpy as np
    from cached_program import CachedProgram, first_legal
    matrix = unique(reader.read(matrix_ref))
    proposal = unique(reader.read(proposal_ref))
    need(matrix['schema']=='hepta.filtered-teacher-single-LP-matrix.v1' and
        matrix['complete'] is True and matrix['teacher'] == 'filtered_direct_q147' and
        matrix['worlds'] == 177 and matrix['LP_should_start'] is True and
        matrix['original_source_index']==ledger['input_index_identity'] and
        matrix['source_index']==pin(json_bytes(index)) and
        proposal['eligible_for_exact_check'] is True and proposal['solver_calls'] == 1 and
        proposal['options']['threads']==1 and proposal['warnings']==[dict(category='OptimizeWarning',
            message="Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim.")],
        'one fixed matrix and eligible point with only exact native-thread passthrough notice')
    bind(index, reader, extra_metadata)
    need(matrix['support_index']['path']==str(Path(matrix_ref['path']).parent/'SUPPORT_INDEX.json'),
        'only original owned prepared support artifact')
    reader.scope.reads.update(r['path'] for r in index['common'].values())
    reader.scope.reads.update(r['path'] for c in index['cases'] for r in c['roles'].values())
    reader.scope.reads.add(matrix['support_index']['path'])
    support_index = unique(reader.read(matrix['support_index']))
    need(len(support_index) == 177, 'complete sealed support case axis')
    first_payload = len(reader.log)
    parent, reference, binding, schema = common(index, reader)
    parameter = geometry(parent,reference,work)
    need(pin(parent) == matrix['parent'] and pin(reference) == matrix['reference'], 'same matrix parameter words')
    hexes = proposal['point_f64_hex']
    need(type(hexes) is list and len(hexes) == 147 and all(type(t) is str and len(t)<=32 for t in hexes),
        'bounded complete sole point word encoding')
    point = [float.fromhex(t) for t in hexes]
    need(all(x.hex() == t for x,t in zip(point,hexes)), 'canonical returned float words')
    candidate = serialize(parent,reference,point,parameter,work)
    body_ref = writer.save('CANDIDATE_BODY196.f64le',candidate)
    checked_geometry = verify_box(parent,reference,candidate,parameter,work)
    need(reader.read(body_ref) == candidate, 'candidate serialized full-byte readback')
    retained = work.div(work.sum(work.mul(d,work.sub(F(struct.unpack_from('<d',candidate,8*i)[0]),p))
        for d,p,i in zip(parameter['delta'],parameter['parent'],MUTABLE)),parameter['norm'])
    counts = dict(exact_support_states=0,comparisons=0,exact_winner_mismatch=0,
        exact_margin_failure=0,topological_support_checks=0,actual_head_calls=0,
        actual_teacher_mismatch=0,protected_Q_mismatch=0,actual_changed_vs_parent=0)
    exact_sha, exact_bytes, caches, summaries, cache_bytes = hashlib.sha256(), 0, [], [], 0
    ledger['phase']='independent_serialized_exact_all_teacher_support'
    for case, support in zip(index['cases'],support_index):
        work.tick(); ledger['case_ordinal']=case['ordinal']
        need(all(case[k] == support[k] for k in AXIS) and support['source_roles'] == case['roles'],
            'same complete sealed support source axis')
        original = load_case(case,reader)
        need(support['teacher'] == pin(original['teacher']), 'unchanged sole teacher bytes')
        checked = verify_support(support['support'],original['teacher'],original['law']['masks'],
            original['law']['normalized_own_edges'],work)
        counts['topological_support_checks'] += 1
        states=support['support']['states'];flags=bytearray(case['states']);masks=[]
        failed_winner=failed_margin=0
        for state in states:
            work.tick();t=original['teacher'][state];mask=original['law']['masks'][state]
            hidden=original['hidden'][384*state:384*(state+1)]
            saved_q=original['scores'][48*state:48*(state+1)]
            # Reconstruct the original exact row hash independently of the float CSR.
            for row in comparison_rows(parameter,hidden,saved_q,mask,t,work):
                data=json_bytes(dict(axis=(case['ordinal'],state,t,row['competitor']),row=row))
                need(len(data)<=1<<20 and exact_bytes+len(data)<=2<<30,'bounded exact row identity work')
                exact_sha.update(data);exact_bytes+=len(data)
            check=independently_check_serialized_state(candidate,hidden,saved_q,mask,t,work,raise_on_failure=False)
            failed_winner+=not check['exact_teacher_match'];failed_margin+=not check['fixed_margin_passed']
            counts['comparisons']+=check['comparisons'];counts['exact_support_states']+=1
            flags[state]=1 if check['exact_teacher_match'] and check['fixed_margin_passed'] else 2
            masks.append(bytes([sum(1<<a for a in range(6) if mask[a])]))
        counts['exact_winner_mismatch']+=failed_winner;counts['exact_margin_failure']+=failed_margin
        flag_ref=writer.save(case['output_name']+'_EXACT_GATE.u8',bytes(flags))
        summaries.append({k:case[k] for k in AXIS}|dict(support=checked,exact_flags=flag_ref,
            exact_winner_mismatch=failed_winner,exact_margin_failure=failed_margin))
        cache_bytes+=len(original['hidden'])+len(original['scores'])+len(original['teacher'])+len(original['parent'])+len(masks)
        need(cache_bytes<=40<<20,'bounded original complete hidden/Q cache, not a new feature reconstruction')
        caches.append((original['hidden'],original['scores'],original['teacher'],original['parent'],
            states,b''.join(masks)))
        del original
    need(counts['exact_support_states'] == matrix['support_states'] and counts['comparisons'] == matrix['rows'] and
        exact_sha.hexdigest()==matrix['exact_row_sha256'] and exact_bytes==matrix['exact_row_hash_bytes'],
        'same entire exact row universe and count, no omitted competitors')
    payload_rows=[r for r in reader.log[first_payload:] if r['path'] != body_ref['path']]
    need(len(payload_rows)==889 and sum(r['bytes'] for r in payload_rows)==28486330,
        'entire original payload set each once during independent qualification')
    exact_ok=counts['exact_winner_mismatch']==counts['exact_margin_failure']==0
    writer.json('EXACT_SERIALIZED_GATE.json',dict(complete=True,passed=exact_ok,counts=counts,
        geometry=checked_geometry,candidate=body_ref,exact_row_sha256=exact_sha.hexdigest(),
        serialized_direction_retention=retained,actual_head_released=False))
    writer.sync_directory()
    actual_rows=[]
    if exact_ok:
        ledger['phase']='actual_original_cached_head_on_teacher_support'
        program=CachedProgram(source);ledger['program']=program
        need(program.identities['source_sha256']==schema['sources']['pinned/joint_deploy.py']['sha256'] and
            program.identities['original_predict_AST_sha256']==schema['original_predict_AST_sha256'],
            'actual original readout/Belief/decoder AST')
        network=program.network(candidate)
        for case, saved in zip(index['cases'],caches):
            work.tick();hraw,qraw,teacher,parent,states,masks=saved
            hidden=np.frombuffer(hraw,dtype='<f8').reshape(case['states'],48)
            scores,actions,bad,protected_bad,changed=bytearray(),bytearray(),0,0,0
            for k,state in enumerate(states):
                work.tick();mask=[bool(masks[k]&(1<<a)) for a in range(6)]
                q,_=program.call(network,hidden[state]);action=first_legal(q,mask)
                raw=struct.pack('<6d',*q);scores.extend(raw);actions.append(action)
                bad+=action!=teacher[state];changed+=action!=parent[state]
                protected_bad+=not all(raw[8*a:8*(a+1)]==qraw[48*state+8*a:48*state+8*(a+1)] for a in (0,4,5))
                counts['actual_head_calls']+=1
            counts['actual_teacher_mismatch']+=bad;counts['protected_Q_mismatch']+=protected_bad
            counts['actual_changed_vs_parent']+=changed
            actual_rows.append({k:case[k] for k in AXIS}|dict(support_states=len(states),
                teacher_mismatches=bad,protected_mismatches=protected_bad,changed_vs_parent=changed,
                Q=writer.save(case['output_name']+'_SUPPORT_Q6.f64le',bytes(scores)),
                actions=writer.save(case['output_name']+'_SUPPORT_ACTIONS.u8',bytes(actions))))
        need(program.calls_started==program.calls_completed==counts['actual_head_calls']==matrix['support_states'],
            'exactly one new candidate head per fixed teacher support state')
    actual_ok=exact_ok and counts['actual_teacher_mismatch']==counts['protected_Q_mismatch']==0
    writer.json('EXACT_CASE_SUMMARIES.json',summaries)
    writer.json('ACTUAL_CASE_SUMMARIES.json',actual_rows)
    ledger['phase']='qualification_complete'
    return dict(complete=True,candidate=body_ref,counts=counts,exact_gate_passed=exact_ok,
        actual_teacher_support_match=actual_ok,geometry=checked_geometry,serialized_direction_retention=retained,
        inherited_filtered_teacher_distribution_allowed=actual_ok,
        inherited_policy='filtered_direct_q147' if actual_ok else None,
        new_policy_PMF_or_DP=0,Actor=0,hidden_reconstruction=0,gradient_steps=0,
        new_worlds=0,independent_law_reads=0,production_admitted=False,
        teacher_individual_world_CVaR_worse_preserved=17,cache_bytes=cache_bytes,
        original_reads=reader.log,expanded_bytes=reader.expanded_bytes,arithmetic=work.result())
