"""Original Actor execution plus finite-state path-prefix qualifications."""
import hashlib
import numpy as np
import bias_program as program
import checkpoint_edit as edit
import context

def words_equal(a,b):
    return np.array_equal(np.asarray(a,dtype='<f8').view('u8'),np.asarray(b,dtype='<f8').view('u8'))

def make_actor(ctx,base_raw,candidate_raw):
    base,candidate=edit.decode(base_raw),edit.decode(candidate_raw)
    assert program.protected(base)==program.protected(candidate)
    assert program.protected_words(base)==program.protected_words(candidate)
    actor=ctx.deploy['NumpyPolicy'](candidate)
    assert np.count_nonzero(actor.network['w1'][:,3])==0
    for array in actor.network.values():array.flags.writeable=False
    actor._bias3_protected=True
    return actor

def actions(world,actor,counts,require_identity=False):
    assert actor._bias3_protected
    states,public=world['states'],world['public'];index={id(s):i for i,s in enumerate(states)}
    original_represent=actor.represent
    def cached(given_public,state):
        assert given_public is public and id(state) in index
        counts['representation_cache_hits']+=1
        return world['representations'][index[id(state)]]
    probes={0,len(states)//2,len(states)-1};snapshots={};physical=bytearray(len(states))
    failed_prefix=failed_score=0;examples=[]
    actor.represent=cached
    try:
        for i,state in enumerate(states):
            prediction=actor.predict(public,state);counts['actual_original_predict_calls']+=1
            scores=np.asarray(prediction['q'],dtype=np.float64);base=world['base_scores'][i]
            assert np.all(np.isfinite(scores)) and words_equal(scores[[0,4,5]],base[[0,4,5]])
            if require_identity:
                assert words_equal(scores,base);counts['zero_edit_score_word_checks']+=1
            mask=world['law']['masks'][i];action=int(np.argmax(np.where(mask,scores,-np.inf)))
            baseline=int(world['e6'][i]);physical[i]=action
            prefix=action not in (1,2,3) or action==baseline
            monotone=bool(np.all(scores[1:4]<=base[1:4]))
            failed_prefix+=not prefix;failed_score+=not monotone
            if (not prefix or not monotone) and len(examples)<4:
                examples.append({'physical_state':i,'state':state,
                    'state_sha256':hashlib.sha256(context.canonical(state).encode()).hexdigest(),
                    'baseline_action':baseline,'candidate_action':action,'mask':mask,
                    'baseline_scores_f64le':np.asarray(base,dtype='<f8').tobytes().hex(),
                    'candidate_scores_f64le':scores.astype('<f8').tobytes().hex(),
                    'prefix_pass':prefix,'score_monotone_pass':monotone})
            if i in probes:snapshots[i]=prediction
    finally:actor.represent=original_represent
    for i in sorted(probes):
        original=actor.predict(public,states[i]);counts['actual_original_predict_calls']+=1
        for key in ('q','belief','mass','bank','logit'):assert words_equal(original[key],snapshots[i][key])
        counts['uncached_predict_qualifications']+=1
    counts['checkpoint_world_evaluations']+=1
    counts['prefix_physical_state_checks']+=len(states)
    qualification={'checked_physical_states':len(states),'prefix_failures':failed_prefix,
        'score_monotonicity_failures':failed_score,'examples':examples,
        'prefix_qualified':failed_prefix==0,'score_monotone_qualified':failed_score==0,
        'qualified':failed_prefix==0 and failed_score==0,
        'scope':'all enumerated physical states in this world only'}
    return bytes(physical[i] for i,_ in world['augmented']['keys']),qualification

def family_actions(world,actors,identities,counts):
    assert next(iter(actors))=='e6'
    cache={};answer={};qualifications={}
    for label,actor in actors.items():
        ident=identities[label];counts['logical_candidate_world_evaluations']+=1
        if ident not in cache:cache[ident]=actions(world,actor,counts,require_identity=label=='e6')
        else:counts['identical_checkpoint_action_reuses']+=1
        answer[label],qualifications[label]=cache[ident]
    assert answer['e6']==bytes(world['e6'][i] for i,_ in world['augmented']['keys'])
    return answer,qualifications
