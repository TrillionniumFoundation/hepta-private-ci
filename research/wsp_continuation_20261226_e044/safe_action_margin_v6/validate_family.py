"""Real serialized Actor validation and predeclared selection; no residual scores."""
from collections import Counter
from fractions import Fraction as F
import json
import time
import context
import worlds
import real_actor
import baseline_certificate as cert
import fixed_eta_certificate
import research_io as iohelper


def family_inputs(root,compiled_identity):
    p,model,base=iohelper.checked(root)
    compiled=iohelper.load(root/'COMPILED.json')
    assert iohelper.pin((root/'COMPILED.json').read_bytes())==compiled_identity
    assert compiled['runtime']==iohelper.runtime()
    entries={};raws={};receipts={};unavailable={}
    for label in iohelper.RAW_LABELS:
        raw=(root/('FIT_'+label+'.json')).read_bytes();row=json.loads(raw)
        assert row['label']==label and row['compiled']==compiled_identity
        assert row['protocol']==iohelper.pin((root/'PROTOCOL.json').read_bytes())
        assert row['runtime']==compiled['runtime'] and row['source_manifest']==p['sources']
        receipts[label]=iohelper.pin(raw)
        if row['candidate'] is None:
            unavailable[label]=row['status'];continue
        candidate,delta=iohelper.read_candidate(root,row['candidate'],base,F(p['radius']))
        entries[label]=row['candidate'];raws[label]=candidate
    return p,model,base,compiled,entries,raws,receipts,unavailable


def evaluate_publics(model,base,raws,publics,global_eta=None):
    ctx,_,own,enumerate_states=context.load_model_context(model)
    actors={'e6':real_actor.make_actor(ctx,base,base)}
    identities={'e6':iohelper.pin(base)['sha256']}
    actors['zero147']=real_actor.make_actor(ctx,base,base)
    identities['zero147']=identities['e6']
    for label,raw in raws.items():
        actors[label]=real_actor.make_actor(ctx,base,raw);identities[label]=iohelper.pin(raw)['sha256']
    own=own.__class__(actors['e6'],ctx);counts=Counter();prepared=[]
    selected={label:[] for label in actors};pmfs={label:[] for label in actors}
    records=[]
    for number,public in enumerate(publics):
        old=worlds.prepare(ctx,actors['e6'],own,enumerate_states,public,model,F(1),counts,teacher=False)
        view=iohelper.as_world(old);cert.validate_world(view)
        action=real_actor.family_actions(old,actors,identities,counts)
        assert action['zero147']==action['e6']
        prepared.append(view);record={'world':number,'actions':{},'PMFs':{}}
        for label,chosen in action.items():
            selected[label].append(chosen);distribution=cert.distribution(view,chosen)
            pmfs[label].append(distribution)
            record['actions'][label]=iohelper.pin(chosen)
            record['PMFs'][label]=iohelper.pmf_record(distribution)
        records.append(record)
    eta=cert.eta_optimizer(cert.pool(pmfs['e6'])['payoff']) if global_eta is None else global_eta
    baselines=[cert.baseline_values(world,eta) for world in prepared]
    counts['exact_PMF_evaluations']=3*len(publics)*len(actors)
    if global_eta is not None:
        certificates={label:fixed_eta_certificate.check(prepared,chosen,baselines,eta)
                      for label,chosen in selected.items()}
        summaries={label:{'eta':eta,'support_gain':r['support_gain'],
            'safe_all_states':r['safe_all_states'],'safe_reachable_states':r['safe_reachable_states'],
            'unsafe_all_states':len(r['unsafe_all']),'unsafe_reachable_states':len(r['unsafe_reachable'])}
            for label,r in certificates.items()}
        return summaries,certificates,records,dict(counts)
    certificates={label:cert.certify(prepared,chosen,baselines,require_all_states=True)
                  for label,chosen in selected.items()}
    summaries={label:{'baseline':r['baseline'],'candidate':r['candidate'],
        'eta':r['eta'],'support_gain':r['support_gain'],'actual_J_gain':r['actual_J_gain'],
        'candidate_eta_gap':r['candidate_eta_gap'],'safe_all_states':not r['unsafe_all'],
        'safe_reachable_states':not r['unsafe_reachable'],
        'unsafe_all_states':len(r['unsafe_all']),'unsafe_reachable_states':len(r['unsafe_reachable']),
        'strict_support_improvement':r['strict_support_improvement']} for label,r in certificates.items()}
    return summaries,certificates,records,dict(counts)


def validate_train_block(root,compiled_identity,block):
    start=time.monotonic();cpu=time.process_time()
    p,model,base,compiled,entries,raws,receipts,unavailable=family_inputs(root,compiled_identity)
    publics=json.loads(iohelper.read_pinned(root,'TRAIN_PUBLICS.json',compiled['train_publics']))
    assert len(publics)==p['train_worlds']
    assert 0<=block<p['train_validation_blocks']
    size=p['train_worlds']//p['train_validation_blocks'];assert size*p['train_validation_blocks']==p['train_worlds']
    start_world=block*size
    summaries,certificates,records,counts=evaluate_publics(model,base,raws,publics[start_world:start_world+size],F(compiled['pooled_eta']))
    for record in records:record['world']+=start_world
    full_name=f'TRAIN_CERTIFICATES_{block:02d}.private.json.gz'
    pmf_name=f'TRAIN_PMFS_{block:02d}.private.json.gz'
    full=iohelper.save(root/full_name,certificates);pmfs=iohelper.save(root/pmf_name,records)
    result={'schema':'hepta-safe-margin-train-block-v6','block':block,'worlds':size,
        'compiled':compiled_identity,'fit_receipts':receipts,'unavailable':unavailable,
        'candidate_entries':entries,'summaries':summaries,
        'full_certificates':{'file':full_name,'identity':full},'PMF_records':{'file':pmf_name,'identity':pmfs},
        'counts':counts,'runtime':iohelper.runtime(),'source_manifest':p['sources'],
        'protocol':iohelper.pin((root/'PROTOCOL.json').read_bytes()),
        'selection_worlds_generated':0,'test_worlds_generated':0,'independent_law_loaded':False,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/f'TRAIN_VALIDATION_BLOCK_{block:02d}.json',result)
    return result


def merge_train(root,compiled_identity,block_identities):
    start=time.monotonic();cpu=time.process_time()
    p,model,base,compiled,entries,raws,receipts,unavailable=family_inputs(root,compiled_identity)
    assert len(block_identities)==p['train_validation_blocks']
    blocks=[];records=[];counts=Counter();artifacts=[]
    for number,identity in enumerate(block_identities):
        name=f'TRAIN_VALIDATION_BLOCK_{number:02d}.json'
        row=json.loads(iohelper.read_pinned(root,name,identity))
        assert row['block']==number and row['compiled']==compiled_identity
        assert row['fit_receipts']==receipts and row['candidate_entries']==entries
        assert row['unavailable']==unavailable and row['runtime']==iohelper.runtime()
        artifact=row['PMF_records'];iohelper.read_pinned(root,artifact['file'],artifact['identity'])
        records+=iohelper.load(root/artifact['file']);blocks.append(row);counts.update(row['counts'])
        artifacts.append({'receipt':{'file':name,'identity':identity},'certificates':row['full_certificates'],'PMFs':artifact})
    assert [r['world'] for r in records]==list(range(p['train_worlds']))
    labels=('e6','zero147')+tuple(raws)
    assert all(set(r['PMFs'])==set(labels) for r in records)
    pmfs={label:[iohelper.pmf_load(r['PMFs'][label]) for r in records] for label in labels}
    eta=F(compiled['pooled_eta']);baseline=cert.metrics(cert.pool(pmfs['e6']),eta)
    assert baseline['eta_gap']==0
    assert iohelper.canonical(baseline)==iohelper.canonical(compiled['baseline_metrics'])
    summaries={}
    for label in labels:
        candidate=cert.metrics(cert.pool(pmfs[label]),eta)
        support_gain=candidate['support']-baseline['support'];J_gain=candidate['J']-baseline['J']
        from_blocks=sum((F(row['summaries'][label]['support_gain'])*row['worlds']/p['train_worlds'] for row in blocks),F(0))
        assert support_gain==from_blocks and J_gain-support_gain==candidate['eta_gap']
        unsafe_all=sum(row['summaries'][label]['unsafe_all_states'] for row in blocks)
        unsafe_reachable=sum(row['summaries'][label]['unsafe_reachable_states'] for row in blocks)
        if unsafe_all==0:assert support_gain>=0 and J_gain>=support_gain
        summaries[label]={'baseline':baseline,'candidate':candidate,'eta':eta,'support_gain':support_gain,
            'actual_J_gain':J_gain,'candidate_eta_gap':candidate['eta_gap'],
            'safe_all_states':unsafe_all==0,'safe_reachable_states':unsafe_reachable==0,
            'unsafe_all_states':unsafe_all,'unsafe_reachable_states':unsafe_reachable,
            'strict_support_improvement':unsafe_all==0 and support_gain>0}
    gates={label:{'available':label in summaries,
        'safe_all_states':bool(label in summaries and summaries[label]['safe_all_states']),
        'J_strictly_improves':bool(label in summaries and summaries[label]['actual_J_gain']>0)}
        for label in iohelper.RAW_LABELS}
    result={'schema':'hepta-safe-margin-train-validation-v6','compiled':compiled_identity,
        'fit_receipts':receipts,'unavailable':unavailable,'candidate_entries':entries,
        'summaries':summaries,'gates':gates,'block_artifacts':artifacts,
        'counts':dict(counts),'runtime':iohelper.runtime(),'source_manifest':p['sources'],
        'protocol':iohelper.pin((root/'PROTOCOL.json').read_bytes()),
        'selection_worlds_generated':0,'test_worlds_generated':0,'independent_law_loaded':False,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/'TRAIN_VALIDATION.json',result)
    return result


def select_and_seal(root,compiled_identity,training_identity):
    start=time.monotonic();cpu=time.process_time()
    p,model,base,compiled,entries,raws,receipts,unavailable=family_inputs(root,compiled_identity)
    train=iohelper.load(root/'TRAIN_VALIDATION.json')
    assert iohelper.pin((root/'TRAIN_VALIDATION.json').read_bytes())==training_identity
    assert train['compiled']==compiled_identity and train['fit_receipts']==receipts
    assert train['runtime']==iohelper.runtime() and train['candidate_entries']==entries
    publics=worlds.sample(p['selection_seed'],p['selection_worlds'],'safe-margin-v6-selection')
    public_identity=iohelper.save(root/'SELECTION_PUBLICS.json',publics)
    summaries,certificates,records,counts=evaluate_publics(model,base,raws,publics)
    full=iohelper.save(root/'SELECTION_CERTIFICATES.private.json.gz',certificates)
    pmfs=iohelper.save(root/'SELECTION_PMFS.private.json.gz',records)
    gates={label:{'available':label in summaries,
        'train_safe_and_improves':all(train['gates'][label].values()),
        'selection_safe_all_states':bool(label in summaries and summaries[label]['safe_all_states']),
        'selection_J_strictly_improves':bool(label in summaries and summaries[label]['actual_J_gain']>0)}
        for label in iohelper.RAW_LABELS}
    selected={};selection_notes={}
    for method in iohelper.METHODS:
        chosen='e6'
        for anchor in iohelper.ANCHORS:
            label=method+'_'+anchor
            if all(gates[label].values()) and summaries[label]['candidate']['J']>summaries[chosen]['candidate']['J']:
                chosen=label
        selected['selected_'+method]=chosen
        selection_notes['selected_'+method]='maximum exact selection J among TRAIN/selection safe strict improvements; fixed anchor ties'
    direct=selected['selected_direct']
    for method in iohelper.ABLATIONS:
        key='selected_'+method
        if direct=='e6':
            selected[key]='e6';selection_notes[key]='primary Direct has no selected witness; mechanism contrast is an explicit no-op'
        else:
            anchor=direct.removeprefix('direct_');assert anchor in iohelper.ANCHORS
            label=method+'_'+anchor
            if label not in entries:
                selected[key]=None;selection_notes[key]='inherited witness arm unavailable; no substitute or reselection'
            else:
                selected[key]=label;selection_notes[key]='inherits primary Direct witness, irrespective of ablation safety or J failure'
    result={'schema':'hepta-safe-margin-candidates-sealed-v6','selected':selected,'selection_notes':selection_notes,
        'gates':gates,'summaries':summaries,'unavailable':unavailable,'candidate_entries':entries,
        'compiled':compiled_identity,'training_validation':training_identity,'fit_receipts':receipts,
        'selection_publics':public_identity,'full_certificates':full,'PMF_records':pmfs,
        'fixture':compiled['fixture'],'runtime':iohelper.runtime(),'source_manifest':p['sources'],
        'protocol':iohelper.pin((root/'PROTOCOL.json').read_bytes()),'counts':counts,
        'test_worlds_generated':0,'independent_law_loaded':False,'production_adoption':False,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/'CANDIDATES_SEALED.json',result)
    return result
