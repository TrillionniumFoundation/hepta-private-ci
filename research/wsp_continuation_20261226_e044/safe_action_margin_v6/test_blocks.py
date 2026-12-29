"""Fresh finite-world blocks, fixed actual checkpoint family and complete PMFs."""
from collections import Counter
from fractions import Fraction as F
import time
import context
import worlds
import checkpoint_edit as edit
import real_actor
import baseline_certificate as cert
import research_io as iohelper


def graph_record(world):
    return {'keys':[[i,str(fee)] for i,fee in world['keys']],
        'edges':[[None if row is None else [[str(p),j,str(c)] for p,j,c in row] for row in state] for state in world['edges']],
        'masks':world['masks'],'posterior':list(map(str,world['posterior'])),'baseline':world['baseline'].hex()}


def graph_load(record):
    world={'keys':[(i,F(fee)) for i,fee in record['keys']],
        'edges':[[None if row is None else [(F(p),j,F(c)) for p,j,c in row] for row in state] for state in record['edges']],
        'masks':record['masks'],'posterior':list(map(F,record['posterior'])),'baseline':bytes.fromhex(record['baseline'])}
    cert.validate_world(world)
    return world


def evaluate_block(root,block,expected_seal,expected_materialization,expected_entropy):
    start=time.monotonic();cpu=time.process_time();p,_,_=iohelper.checked(root,allow_full=True)
    assert 0<=block<p['test_blocks']
    assert iohelper.pin((root/'CANDIDATES_SEALED.json').read_bytes())==expected_seal
    assert iohelper.pin((root/'FULL_MATERIALIZATION.json').read_bytes())==expected_materialization
    assert iohelper.pin((root/'TEST_RANDOMNESS_AFTER_SEAL.json').read_bytes())==expected_entropy
    seal=iohelper.load(root/'CANDIDATES_SEALED.json');mat=iohelper.load(root/'FULL_MATERIALIZATION.json')
    entropy=iohelper.load(root/'TEST_RANDOMNESS_AFTER_SEAL.json')
    assert mat['seal']==expected_seal==entropy['seal'] and entropy['materialization']==expected_materialization
    assert mat['runtime']==seal['runtime']==entropy['runtime']==iohelper.runtime()
    full_base=iohelper.read_pinned(root,'FULL_BASE.private.json.gz',p['checkpoint'])
    model=edit.decode(full_base);ctx,_,own,enumerate_states=context.load_model_context(model)
    actors={};identities={};unavailable=[]
    assert set(mat['full_checkpoints'])==set(iohelper.TEST_LABELS)
    for label in iohelper.TEST_LABELS:
        entry=mat['full_checkpoints'][label]
        if entry is None:
            assert label.startswith('selected_direct_');unavailable.append(label);continue
        raw=iohelper.read_pinned(root,entry['file'],entry['identity'])
        assert iohelper.pin(iohelper.head(raw).astype('<f8').tobytes())==entry['saved_head']
        actors[label]=real_actor.make_actor(ctx,full_base,raw);identities[label]=iohelper.pin(raw)['sha256']
    assert next(iter(actors))=='e6'
    own=own.__class__(actors['e6'],ctx)
    evaluation=iohelper.load(root/'EVALUATION_LAW.private.json')
    assert iohelper.pin((root/'EVALUATION_LAW.private.json').read_bytes())==p['evaluation_law']
    independent=context.load_independent(evaluation['raw'],evaluation['n_grid'])
    publics=worlds.sample(entropy['block_seeds'][block],p['test_worlds_per_block'],f'safe-margin-v6-test-{block:02d}')
    counts=Counter();records=[];graphs=[]
    for number,public in enumerate(publics):
        old=worlds.prepare(ctx,actors['e6'],own,enumerate_states,public,model,F(1),counts,teacher=False)
        chosen=real_actor.family_actions(old,actors,identities,counts)
        assert chosen['e6']==chosen['zero147']
        _,other_law,other_posterior,correction=worlds.graph(ctx,actors['e6'],independent,enumerate_states,public,model,old['states'])
        views={'learned':iohelper.as_world(old),'independent':iohelper.as_world(old,other_law,other_posterior)}
        result={'world':block*p['test_worlds_per_block']+number,'public':public,'laws':{},
                'actions':{label:iohelper.pin(action) for label,action in chosen.items()}}
        raw_graph={'world':result['world'],'laws':{},'actions':{label:action.hex() for label,action in chosen.items()}}
        for law,view in views.items():
            cert.validate_world(view);raw_graph['laws'][law]=graph_record(view);result['laws'][law]={}
            for label,action in chosen.items():
                distribution=cert.distribution(view,action)
                result['laws'][law][label]=iohelper.pmf_record(distribution)
        result['physical_states']=len(old['states']);result['augmented_states']=len(old['augmented']['keys'])
        result['normalization_max']=max(old['normalization_max'],correction)
        records.append(result);graphs.append(raw_graph)
    pmf_name=f'TEST_PMFS_{block:02d}.private.json.gz';graph_name=f'TEST_GRAPHS_{block:02d}.private.json.gz'
    pmf_identity=iohelper.save(root/pmf_name,records);graph_identity=iohelper.save(root/graph_name,graphs)
    assert pmf_identity['bytes']<=p['caps']['file_bytes'] and graph_identity['bytes']<=p['caps']['file_bytes']
    result={'schema':'hepta-safe-margin-test-block-v6','block':block,'worlds':len(publics),
        'seal':expected_seal,'materialization':expected_materialization,'entropy':expected_entropy,
        'PMFs':{'file':pmf_name,'identity':pmf_identity},'graphs':{'file':graph_name,'identity':graph_identity},
        'candidate_checkpoint_identities':identities,'unavailable':unavailable,'counts':dict(counts),
        'runtime':iohelper.runtime(),'source_manifest':p['sources'],'production_adoption':False,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/f'TEST_BLOCK_{block:02d}.json',result)
    return result
