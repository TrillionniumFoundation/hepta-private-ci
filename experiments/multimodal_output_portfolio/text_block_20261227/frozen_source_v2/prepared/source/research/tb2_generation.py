"""Fresh actual five-state depth-one graph and same-module Direct endpoints."""
import numpy as np
import natural400_media as media
import natural400_adaptive_actor_core as core
import text_block as block
import text_block_generation as generation
from actor72_support import same_words,digest
from tb2_contract import POINTS,BRANCHES
from tb2_recording import retain_live_phase

def _state_same(a,b,label):
    for k,x,y in zip(('boundary','active','age','escape'),a.arrays(),b.arrays()):same_words(x,y,label+':'+k)

def initial(owner,zero,public,kernel,meter,source_manifest):
    rows=[];plain=[]
    for i,packet in enumerate(public['packets']):
        out={}
        for path in POINTS:
            mode='direct_T' if not path else 'paid_state_T'
            p=generation.plan(packet,mode=mode)
            common_cap=generation.plan(packet,mode='paid_state_T')['required_resource_upper_bound']
            action,sign=path[0] if path else (None,None)
            uniform=None if sign is None else (0.0 if sign==-1 else 1.0-2.0**-53)
            g=generation.generate(owner,zero,public['embedding'][i],packet,kernel,
                mode=mode,physical_action=action,event_uniform=uniform,
                source_manifest_sha256=source_manifest,budget_caps=common_cap,meter=meter)
            # Explicit full actual graph locator; targets/labels are not inputs.
            name=meter.snapshot('fresh_depth1_actual_generation',g)
            g['tb2_complete_capture']=name;out[path]=g
            if path and (g['routing']['action'],g['routing']['sign'])!=(action,sign):
                raise ValueError('Explicit enumeration reached a different actual kernel branch')
        root=out[()]
        for path in POINTS[1:]:
            g=out[path]
            _state_same(root['initial_state'],g['initial_state'],'Repeated actual root')
            same_words(root['input_tape'].output,g['input_tape'].output,'Same actual encoder bridge')
            if g['input_tape'].identity!=root['input_tape'].identity:raise ValueError('Actual input-tape identity')
        first=out[((1,-1),)]
        for path in POINTS[1:]:
            for a,b in zip(first['routing']['actor_return'],out[path]['routing']['actor_return']):
                same_words(a,b,'Same root actor arithmetic')
        for a in (1,2):
            left,right=out[((a,-1),)]['routing']['signal'],out[((a,1),)]['routing']['signal']
            same_words(left.raw,right.raw,'Same kernel raw');same_words(left.probability_plus,right.probability_plus,'Same kernel p')
        source=root['terminal_composed']
        emitted=meter.call('original_static_compose',media.compose,packet,tuple(x[0] for x in source.head_tape.outputs))
        if emitted['payloads']!=root['emitted']['payloads']:
            raise ValueError('Zero new T must preserve every original hard payload')
        # Signed-zero differences from adding +0 are allowed only at logit
        # representation level. This asserts the actual hard behavior exactly.
        if not np.array_equal(root['block_tape'].text_output,source.head_tape.outputs[0][0]):
            raise ValueError('Zero T changed a numeric original text logit')
        plain.append({'emitted':emitted,'source_generation':root['tb2_complete_capture'],
            'base_owner_identity':owner.identity,'observation_identity':packet.identity})
        rows.append(out)
    projected=[]
    for i in (0,1):
        for path in POINTS:
            g=rows[i][path]
            projected.append(('row%d_path%d'%(i,POINTS.index(path)),{
                'row':i,'path':path,'base_owner':owner.identity,'block_owner':zero.identity,
                'complete_graph_capture':g['tb2_complete_capture'],'composed_identity':g['terminal_composed'].identity,
                'state_identity':core.state_id(g['terminal_state']),'emitted':g['emitted']}))
        projected.append(('row%d_original_static'%i,plain[i]))
    seal=retain_live_phase(meter,'INITIAL_GENERATION',tuple(projected))
    return {'rows':tuple(rows),'plain_static':tuple(plain),'seal':seal,
        'physical_graph_identity':digest(tuple((i,p,core.state_id(rows[i][p]['terminal_state']),
            rows[i][p]['terminal_composed'].identity) for i in (0,1) for p in POINTS)),
        'new_states_and_heads':10,'new_q_steps':128,'new_T_calls':10,'new_bundles':12}

def _candidate(owner,T,packet,origin,meter):
    if (origin['base_owner_identity']!=owner.identity or origin['packet'].identity!=packet.identity
        or T.base_owner_identity!=owner.identity):raise ValueError('No cross-owner or cross-input cached head')
    current=origin['terminal_composed']
    def forward(o,b,p,t):return block.forward(o,b,p,t,retain_partial=lambda x:meter.snapshot('candidate_T_failed_prefix',x))
    tape=meter.call('candidate_T_forward',forward,owner,T,packet,current)
    check=meter.call('candidate_T_validate',block.validate_return,owner,packet,current,tape)
    outputs=(tape.text_output,)+tuple(x[0] for x in current.head_tape.outputs[1:])
    emitted=meter.call('candidate_T_compose',media.compose,packet,outputs)
    hard=meter.call('candidate_T_hard_check',block.verify_emitted,packet,tape,emitted)
    if emitted['payloads'][1:]!=origin['emitted']['payloads'][1:]:
        raise ValueError('All three fixed nontext hard payloads changed')
    result={'base_owner_identity':owner.identity,'block_owner_identity':T.identity,
        'source_generation_capture':origin['tb2_complete_capture'],
        'source_state_identity':core.state_id(origin['terminal_state']),
        'source_composed_identity':current.identity,'block_tape':tape,'block_validation':check,
        'outputs':outputs,'emitted':emitted,'hard_check':hard,
        'new_QVI_head_encoder_calls':0,'new_codec_calls':4,
        'cached_moments_or_scores_reused':False,'target_inputs':0}
    meter.snapshot('candidate_T_complete_endpoint',result)
    return result

def candidates(owner,initial_generation,public,proposals,meter):
    shared=[];strong=[]
    for i,packet in enumerate(public['packets']):
        shared.append({p:_candidate(owner,proposals['shared_T']['owner'],packet,
            initial_generation['rows'][i][p],meter) for p in POINTS})
        strong.append(_candidate(owner,proposals['strong_direct_T']['owner'],packet,
            initial_generation['rows'][i][()],meter))
    named=[]
    for i in (0,1):
        for p in POINTS:named.append(('shared_row%d_path%d'%(i,POINTS.index(p)),shared[i][p]))
        named.append(('strong_row%d'%i,strong[i]))
    seal=retain_live_phase(meter,'FINAL_GENERATION',tuple(named))
    realization={}
    for kind in ('shared_T','strong_direct_T'):
        observed=[]
        for s in proposals[kind]['samples']:
            i,p=s['ordinal'],s['path']
            actual=(shared[i][p] if kind=='shared_T' else strong[i])['emitted']['payloads'][0]
            observed.append({'row':i,'path':p,'proposed':s['alignment']['proposed_bytes'],
                             'actual':actual,'equal':actual==s['alignment']['proposed_bytes']})
        realization[kind]={'rows':tuple(observed),'every_reachable_output_realized':all(x['equal'] for x in observed),
            'construction_usable':proposals[kind]['proposal_check']['supported'] and all(x['equal'] for x in observed)}
    meter.snapshot('full_reachable_construction_realization',realization)
    return {'shared':tuple(shared),'strong':tuple(strong),'seal':seal,'realization':realization,
        'new_T_calls':12,'new_bundles':12,'all_reachable_outputs_checked':True,
        'LP_margin_or_disjoint_parameters_imply_global_gain':False}
