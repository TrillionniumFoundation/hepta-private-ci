"""Draft one-world diagnostic: old inputs, original Actor, exact finite law."""
from collections import Counter
from fractions import Fraction as F
import hashlib,struct
from diagnostic_common import Rejection,pin,pmf,support,canonical

def original_predictions(p,block,wi,public,states,law,posterior,actor,ctx,program,counts,progress):
    predictions=[];words=[];actions=bytearray(len(states));facts=Counter()
    progress['current_world']=wi;progress['current_physical_words']=words
    for i,state in enumerate(states):
        if counts['original_Actor_calls']>=block['Actor_call_cap']:raise Rejection('Actor cap',{'world':wi})
        pred=actor.predict(public,state);counts['original_Actor_calls']+=1
        progress['last_original_prediction_words']={'i':i,'q':struct.pack('<6d',*pred['q']).hex(),
                                                    'belief':struct.pack('<d',pred['belief']).hex()}
        q,_=program.apply(pred,state['charges'],F(0),enabled=False)
        mask=law['masks'][i];actions[i]=program.choose(q,mask);pp=F(pred['belief'])
        domain=bool(mask[0] and mask[4] and mask[5])
        facts['physical_states']+=1;facts['STOP_and_both_SUBMIT_legal']+=domain
        facts['p_exactly_half']+=pp==F(1,2)
        facts['STOP_excluded_by_nonhalf_p']+=domain and pp!=F(1,2)
        facts['epsilon_1_over_64_cannot_reach_half']+=domain and abs(pp-F(1,2))>F(1,64)
        if domain and pp!=F(1,2) and actions[i]==0:raise AssertionError('STOP exclusion')
        words.append({'i':i,'state_sha256':hashlib.sha256(ctx.canonical(state).encode()).hexdigest(),
            'tick':state['tick'],'charges_word':struct.pack('<d',state['charges']).hex(),
            'belief_word':struct.pack('<d',pred['belief']).hex(),'six_score_words':struct.pack('<6d',*q).hex(),
            'mask':bytes(map(int,mask)).hex(),'posterior':str(posterior[i]),'original_action':actions[i]})
        predictions.append(pred)
    return predictions,words,bytes(actions),dict(facts)

def offset_actions(states,law,predictions,original,eta,program,counts):
    actions=bytearray(len(states));digest=hashlib.sha256();facts=Counter()
    for i,(state,pred) in enumerate(zip(states,predictions)):
        q,_=program.apply(pred,state['charges'],eta);counts['offset_program_evaluations']+=1
        digest.update(struct.pack('<6d',*q));mask=law['masks'][i];actions[i]=program.choose(q,mask)
        terminal=[a for a in (0,4,5) if mask[a]]
        old=max(terminal,key=lambda a:(pred['q'][a],-a));new=max(terminal,key=lambda a:(q[a],-a))
        facts['physical_full_action_changes']+=actions[i]!=original[i]
        facts['physical_terminal_triple_changes']+=old!=new
        facts['physical_continuation_blocks_STOP']+=bool(mask[0] and q[4]<=0 and q[5]<=0 and any(mask[a] and q[a]>0 for a in (1,2,3)))
    return bytes(actions),dict(facts),digest.hexdigest()

def effects(augmented,old_actions,new_actions,before,after,physical_facts):
    counts=Counter(physical_facts);matrix=[[0]*6 for _ in range(6)];old_mass=new_mass=F(0);witness=[]
    for n,(old,new) in enumerate(zip(old_actions,new_actions)):
        matrix[old][new]+=1
        if old==new:continue
        counts['augmented_action_changes']+=1
        counts['changes_at_original_positive_occupancy']+=bool(before['occupancy'][n])
        counts['changes_at_candidate_positive_occupancy']+=bool(after['occupancy'][n])
        old_mass+=before['occupancy'][n];new_mass+=after['occupancy'][n]
        if len(witness)<20 and (before['occupancy'][n] or after['occupancy'][n]):
            i,fee=augmented['keys'][n]
            witness.append({'n':n,'physical':i,'fee':fee,'old':old,'new':new,
                            'old_occupancy':before['occupancy'][n],'candidate_occupancy':after['occupancy'][n]})
    return {'counts':dict(counts),'augmented_action_transition_counts':matrix,
            'original_expected_changed_state_visits':old_mass,'candidate_expected_changed_state_visits':new_mass,
            'root_old':old_actions[0],'root_new':new_actions[0],'witnesses_first20':witness}

def certificates_and_reference(world,etas,distributions,actions,cert):
    result={};reference={};before=distributions['e6']
    for eta in etas:
        base=cert.baseline_values(world,eta);facts=Counter();weighted=F(0)
        if support(cert,before,eta)+cert.RISK*eta!=base['values'][0]:raise AssertionError('baseline DP bridge')
        for n,(i,fee) in enumerate(world['keys']):
            choices=[a for a in (0,4,5) if world['masks'][i][a]]
            best=max(choices,key=lambda a:(base['Q'][n][a],-a))
            if best==0:
                facts['STOP_true_terminal_only_first_argmax']+=1
                facts['at_original_positive_occupancy']+=bool(before['occupancy'][n])
                weighted+=before['occupancy'][n]
        reference[str(eta)]={'counts':dict(facts),'original_expected_STOP_terminal_optimal_visits':weighted}
        for label,after in distributions.items():
            gain=negative=F(0);unsafe=reachable=0
            for n,action in enumerate(actions[label]):
                advantage=base['advantage'][n][action];mass=after['occupancy'][n];gain+=mass*advantage
                if advantage<0:unsafe+=1;reachable+=bool(mass);negative+=mass*advantage
            old=support(cert,before,eta);new=support(cert,after,eta)
            if gain!=new-old:raise AssertionError('candidate occupancy telescope')
            result.setdefault(label,{})[str(eta)]={'support_gain':gain,'before_support':old,'after_support':new,
                'unsafe_all_states':unsafe,'unsafe_candidate_reachable_states':reachable,'negative_occupied_advantage_sum':negative}
    return result,reference

def replay_one(p,block,wi,public,saved_row,ctx,actor,own,enumerate_states,model,worlds,risk,cert,program,counts,progress):
    states,law,posterior,correction=worlds.graph(ctx,actor,own,enumerate_states,public,model)
    counts['existing_world_graph_reconstructions']+=1
    augmented=risk.augment(law,states,Counter());size=len(augmented['keys'])
    expected=next(x for x in p['world_records'] if x['cohort']==block['cohort'] and x['index']==wi)
    if size!=expected['expected_augmented_states'] or len(states)>size:
        raise Rejection('state-count cross-environment mismatch',{'world':wi,'physical':len(states),'augmented':size,'expected':expected})
    pred,words,physical_actions,structural=original_predictions(p,block,wi,public,states,law,posterior,actor,ctx,program,counts,progress)
    original=bytes(physical_actions[i] for i,_ in augmented['keys'])
    if pin(original)!=expected['e6_actions']:
        raise Rejection('baseline action cross-environment mismatch',{'world':wi,'expected':expected['e6_actions'],
            'actual':pin(original),'actual_actions_hex':original.hex(),'physical_predictions':words})
    world={'keys':augmented['keys'],'masks':law['masks'],'posterior':posterior,'edges':augmented['edges'],'baseline':original}
    cert.validate_world(world);before=cert.distribution(world,original)
    if pmf(before)!=saved_row['PMFs']['e6']:
        raise Rejection('baseline exact PMF cross-environment mismatch',{'world':wi,
            'expected':saved_row['PMFs']['e6'],'actual':pmf(before),'physical_predictions':words})
    counts['baseline_action_and_exact_PMF_matches']+=1
    # Offset effects start only after both immutable E6 bridges pass.
    etas=list(map(F,p['program_eta_menu']));labels=['offset_eta_0','offset_eta_1','offset_eta_original_train']
    distributions={'e6':before};actions={'e6':original};changes={};score_hashes={}
    for label,eta in zip(labels,etas):
        ph,facts,score_sha=offset_actions(states,law,pred,physical_actions,eta,program,counts)
        chosen=bytes(ph[i] for i,_ in augmented['keys']);after=cert.distribution(world,chosen)
        distributions[label]=after;actions[label]=chosen;score_hashes[label]=score_sha
        changes[label]=effects(augmented,original,chosen,before,after,facts)
    certificates,reference=certificates_and_reference(world,etas,distributions,actions,cert)
    brier=error=visit_mass=F(0);root_domain=bool(law['masks'][0][0] and law['masks'][0][4] and law['masks'][0][5])
    exclusion_mass=epsilon_mass=F(0)
    for n,(i,fee) in enumerate(augmented['keys']):
        pp=F(pred[i]['belief']);truth=posterior[i];mass=before['occupancy'][n];mask=law['masks'][i]
        error+=mass*(pp-truth)**2;brier+=mass*((pp-truth)**2+truth*(1-truth));visit_mass+=mass
        if mask[0] and mask[4] and mask[5]:
            if pp!=F(1,2):exclusion_mass+=mass
            if abs(pp-F(1,2))>F(1,64):epsilon_mass+=mass
    graph={'keys':augmented['keys'],'masks':law['masks'],'edges':augmented['edges'],'posterior':posterior}
    report={'world':wi,'public_sha256':pin(canonical(public))['sha256'],'physical_states':len(states),'augmented_states':size,
        'graph_identity':pin(canonical(graph)),'original_structural_counts':structural,
        'original_root_STOP_excluded':root_domain and pred[0]['belief']!=.5,
        'PMFs':{k:pmf(v) for k,v in distributions.items()},'actions':{k:{**pin(v),'hex':v.hex()} for k,v in actions.items()},
        'offset_score_sha256':score_hashes,'effects':changes,'certificates':certificates,'true_terminal_reference':reference,
        'fee_audit':augmented['audit'],'law_probability_normalization_max':correction,
        'baseline_occupancy_belief':{'visit_mass':visit_mass,'squared_posterior_error_sum':error,'expected_Brier_sum':brier,
            'expected_STOP_excluded_visits':exclusion_mass,'epsilon_1_over_64_excluded_visits':epsilon_mass},
        'numeric_scope':'new p/q are actual local-environment values; matching old actions/PMF does not prove old ROG p/q bit identity'}
    return report,{'world':wi,'records':words}
