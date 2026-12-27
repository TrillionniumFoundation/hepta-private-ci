"""After seal only: original full gzip materialization and one test entropy draw."""
import copy
import os
import time
from fractions import Fraction as F
import numpy as np
import context
import checkpoint_edit as edit
import real_actor
import research_io as iohelper


def materialize(root,expected_seal,original_path):
    start=time.monotonic();cpu=time.process_time();p,model,base=iohelper.checked(root,allow_full=True)
    seal_raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert iohelper.pin(seal_raw)==expected_seal
    seal=iohelper.load(root/'CANDIDATES_SEALED.json');assert seal['runtime']==iohelper.runtime()
    assert seal['protocol']==iohelper.pin((root/'PROTOCOL.json').read_bytes())
    assert not (root/'TEST_RANDOMNESS_AFTER_SEAL.json').exists()
    full_base=original_path.read_bytes();assert iohelper.pin(full_base)==p['checkpoint']
    full_model=edit.decode(full_base);reduced=copy.deepcopy(full_model)
    evaluation={'raw':reduced.pop('nominal_raw'),'n_grid':reduced['n_grid']}
    assert edit.canonical(reduced)==edit.canonical(model)
    with (root/'FULL_BASE.private.json.gz').open('xb') as stream:stream.write(full_base)
    assert iohelper.save(root/'EVALUATION_LAW.private.json',evaluation)==p['evaluation_law']
    fixture=iohelper.load(root/'MATERIALIZATION_FIXTURE.private.json')
    assert iohelper.pin((root/'MATERIALIZATION_FIXTURE.private.json').read_bytes())==seal['fixture']
    ctx,_,_,_=context.load_model_context(model);radius=F(p['radius'])
    full_dir=root/'full';full_dir.mkdir(exist_ok=False);staged=root/'staged';staged.mkdir(exist_ok=False)
    zero,zero_receipt=edit.apply(full_base,np.zeros((3,49)),radius);assert zero==full_base
    baseline={'file':'FULL_BASE.private.json.gz','identity':iohelper.pin(full_base),
        'saved_head':iohelper.pin(iohelper.head(full_base).astype('<f8').tobytes()),'edit':zero_receipt}
    entries={'e6':baseline,'zero147':baseline};staging={};predictions=0
    for label in iohelper.SELECTED:
        chosen=seal['selected'][label]
        if chosen is None:
            entries[label]=None;staging[label]=None;continue
        if chosen=='e6':
            full=full_base;receipt=zero_receipt;learner=base
        else:
            assert chosen in seal['candidate_entries']
            learner,delta=iohelper.read_candidate(root,seal['candidate_entries'][chosen],base,radius)
            full,receipt=edit.apply(full_base,delta,radius)
        assert real_actor.words_equal(iohelper.head(full),iohelper.head(learner))
        comparison=edit.decode(full);comparison.pop('nominal_raw')
        assert edit.canonical(comparison)==edit.canonical(edit.decode(learner))
        left=real_actor.make_actor(ctx,base,learner);right=real_actor.make_actor(ctx,full_base,full)
        for state in fixture['states']:
            a,b=left.predict(fixture['public'],state),right.predict(fixture['public'],state);predictions+=2
            for key in ('q','belief','mass','bank','logit'):assert real_actor.words_equal(a[key],b[key])
        name='full/'+label+'.private.json.gz'
        with (root/name).open('xb') as stream:stream.write(full)
        entries[label]={'file':name,'identity':iohelper.pin(full),'edit':receipt,
            'saved_head':iohelper.pin(iohelper.head(full).astype('<f8').tobytes())}
        stage='staged/'+label+'.private.json.gz'
        with (root/stage).open('xb') as stream:stream.write(full)
        staging[label]={'file':stage,'identity':iohelper.pin(full),'edit':receipt}
    result={'schema':'hepta-safe-margin-full-materialization-v6','seal':expected_seal,
        'full_checkpoints':entries,'staging':staging,'base':iohelper.pin(full_base),
        'zero_full_checkpoint_byte_identity':True,'all_saved147_words_match_seal':True,
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],'actual_original_predict_calls':predictions,
        'test_worlds_generated':0,'production_adoption':False,**iohelper.timing(start,cpu)}
    iohelper.save(root/'FULL_MATERIALIZATION.json',result)
    return result


def test_entropy(root,expected_seal,expected_materialization):
    p,_,_=iohelper.checked(root,allow_full=True)
    assert iohelper.pin((root/'CANDIDATES_SEALED.json').read_bytes())==expected_seal
    assert iohelper.pin((root/'FULL_MATERIALIZATION.json').read_bytes())==expected_materialization
    mat=iohelper.load(root/'FULL_MATERIALIZATION.json')
    assert mat['seal']==expected_seal and mat['runtime']==iohelper.runtime()
    assert not (root/'TEST_RANDOMNESS_AFTER_SEAL.json').exists()
    identities=[]
    for label in iohelper.SELECTED:
        entry=mat['full_checkpoints'][label]
        if entry is None:
            identities.append(None)
        else:
            iohelper.read_pinned(root,entry['file'],entry['identity'])
            identities.append(entry['identity'])
    if mat['zero_full_checkpoint_byte_identity'] and all(ident==p['checkpoint'] for ident in identities):
        for label in iohelper.SELECTED:
            stage=mat['staging'][label]
            assert stage['identity']==p['checkpoint']
            iohelper.read_pinned(root,stage['file'],stage['identity'])
        result={'schema':'hepta-safe-margin-exact-no-difference-v6','completed':True,
            'seal':expected_seal,'materialization':expected_materialization,
            'all_five_selected_complete_checkpoints_byte_equal_E6':True,
            'difference_for_identical_programs':'exactly zero on every input under the same law',
            'statistical_claim':'byte identity, not a confidence interval or general algorithm equivalence',
            'test_entropy_generated':False,'test_worlds_generated':0,'population_quality_gain_claimed':False,
            'raw_fit_train_selection_results_retained':True,'all_research_stages_already_original_bytes':True,
            'production_adoption':False}
        iohelper.save(root/'NO_DIFFERENCE_TERMINAL.json',result)
        return result
    entropy=os.urandom(32)
    sequence=np.random.SeedSequence(list(np.frombuffer(entropy,dtype='<u4').astype(int)))
    seeds=[int.from_bytes(child.generate_state(4,dtype=np.uint32).astype('<u4').tobytes(),'little')
           for child in sequence.spawn(p['test_blocks'])]
    result={'schema':'hepta-safe-margin-test-randomness-v6','entropy_hex':entropy.hex(),
        'block_seeds':seeds,'blocks':p['test_blocks'],'worlds_per_block':p['test_worlds_per_block'],
        'seal':expected_seal,'materialization':expected_materialization,'runtime':iohelper.runtime(),
        'generated_only_after_seal_and_full_materialization':True}
    iohelper.save(root/'TEST_RANDOMNESS_AFTER_SEAL.json',result)
    return result
