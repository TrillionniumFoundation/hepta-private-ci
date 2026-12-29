"""Score actual serialized checkpoints via original predict; cache only represent."""
import numpy as np
import checkpoint_edit as edit


def words_equal(a,b):
    return np.array_equal(np.asarray(a,dtype='<f8').view('u8'),np.asarray(b,dtype='<f8').view('u8'))


def make_actor(ctx,base_raw,candidate_raw):
    base,candidate=edit.decode(base_raw),edit.decode(candidate_raw)
    assert edit.protected(base)==edit.protected(candidate)
    assert edit.protected_words(base)==edit.protected_words(candidate)
    actor=ctx.deploy['NumpyPolicy'](candidate)
    assert np.count_nonzero(actor.network['w1'][:,3])==0,'fixed E6 fee-input column contract'
    for array in actor.network.values():array.flags.writeable=False
    actor._head147_representation_qualified=True
    return actor


def actions(world,actor,counts,require_identity=False):
    assert actor._head147_representation_qualified
    states,public=world['states'],world['public'];index={id(s):i for i,s in enumerate(states)}
    original_represent=actor.represent
    def cached(given_public,state):
        assert given_public is public and id(state) in index
        counts['representation_cache_hits']+=1
        return world['representations'][index[id(state)]]
    probes={0,len(states)//2,len(states)-1};snapshots={};physical=bytearray(len(states))
    actor.represent=cached
    try:
        for i,state in enumerate(states):
            prediction=actor.predict(public,state);counts['actual_original_predict_calls']+=1
            scores=np.asarray(prediction['q'],dtype=np.float64)
            assert words_equal(scores[[0,4,5]],world['base_scores'][i,[0,4,5]])
            if require_identity:
                assert words_equal(scores,world['base_scores'][i]);counts['zero_edit_score_word_checks']+=1
            physical[i]=int(np.argmax(np.where(world['law']['masks'][i],scores,-np.inf)))
            if i in probes:snapshots[i]=prediction
    finally:actor.represent=original_represent
    for i in sorted(probes):
        original=actor.predict(public,states[i]);counts['actual_original_predict_calls']+=1
        for key in ('q','belief','mass','bank','logit'):assert words_equal(original[key],snapshots[i][key])
        counts['uncached_predict_qualifications']+=1
    counts['checkpoint_world_evaluations']+=1
    return bytes(physical[i] for i,_ in world['augmented']['keys'])


def family_actions(world,actors,identities,counts):
    assert next(iter(actors))=='e6'
    cache={};answer={}
    for label,actor in actors.items():
        ident=identities[label]
        counts['logical_candidate_world_evaluations']+=1
        if ident not in cache:
            cache[ident]=actions(world,actor,counts,require_identity=label=='e6')
        else:counts['identical_checkpoint_action_reuses']+=1
        answer[label]=cache[ident]
    assert answer['e6']==bytes(world['e6'][i] for i,_ in world['augmented']['keys'])
    return answer
