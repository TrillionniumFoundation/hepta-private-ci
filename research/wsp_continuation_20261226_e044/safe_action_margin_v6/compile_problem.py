"""New TRAIN only: baseline Bellman safety, alias classes, fixed anchor rules."""
from collections import Counter
from fractions import Fraction as F
import io
import time
import numpy as np
import context
import worlds
import baseline_certificate as cert
import safety_envelope as envelope
import margin_solver as solver
import research_io as iohelper


def compile_problem(root):
    start=time.monotonic();cpu=time.process_time();p,model,base=iohelper.checked(root)
    assert p['ridge']==str(solver.RIDGE) and p['radius']==str(solver.RADIUS)
    assert p['anchor_margin']==str(solver.ANCHOR_MARGIN)
    ctx,actor,law,enumerate_states=context.load_model_context(model)
    publics=worlds.sample(p['train_seed'],p['train_worlds'],'safe-margin-v6-train')
    public_identity=iohelper.save(root/'TRAIN_PUBLICS.json',publics)
    prepared=[];pmfs=[];counts=Counter();fixture=None
    for number,public in enumerate(publics):
        old=worlds.prepare(ctx,actor,law,enumerate_states,public,model,F(1),counts,teacher=False)
        world=iohelper.as_world(old);cert.validate_world(world)
        prepared.append(world);pmfs.append(cert.distribution(world,world['baseline']))
        assert sum(len(w['keys']) for w in prepared)<=p['caps']['train_augmented_states']
        if fixture is None:
            probes=sorted({0,len(old['states'])//2,len(old['states'])-1})
            fixture={'public':public,'states':[old['states'][i] for i in probes]}
    fixture_identity=iohelper.save(root/'MATERIALIZATION_FIXTURE.private.json',fixture)
    weights=[F(1,len(prepared))]*len(prepared)
    pooled=cert.pool(pmfs,weights);eta=cert.eta_optimizer(pooled['payoff'])
    baselines=[cert.baseline_values(world,eta) for world in prepared]
    groups=envelope.classes(prepared,baselines)
    safety=envelope.safety_rows(groups);A,b=envelope.matrix(safety)
    assert len(safety)<=p['caps']['constraint_rows']
    opportunities=envelope.action_opportunities(groups,baselines,[r['occupancy'] for r in pmfs],weights)
    old_safety=envelope.occupancy_safety_rows(groups,baselines,[r['occupancy'] for r in pmfs])
    A_old,b_old=envelope.matrix(old_safety)
    arrays={'A_safety':A,'b_safety':b,'A_old_occupancy':A_old,'b_old_occupancy':b_old};anchors={}
    for category in iohelper.ANCHORS:
        action={'wait':1,'read':2,'repair':3}.get(category)
        eligible=[r for r in opportunities if r['baseline_occupancy_gain']>0 and
            (r['action']==action if action is not None else r['terminal'])]
        roots=[r for r in eligible if any(n==0 for _,n in groups[r['group']]['nodes'])]
        chosen=min(roots or eligible,key=lambda r:(-r['baseline_occupancy_gain'],r['first'],r['action'])) if eligible else None
        if chosen is None:
            anchors[category]={'available':False,'reason':'no_safe_positive_baseline_occupancy_action'}
            rows=[]
        else:
            group=groups[chosen['group']]
            rows=envelope.anchor_rows(groups,chosen['group'],chosen['action'],solver.ANCHOR_MARGIN)
            anchors[category]={'available':True,'witness':chosen,'root_preferred':bool(roots),
                'nodes':group['nodes'],'safe_actions':sorted(group['safe']),
                'baseline_action':group['baseline'],'action_name':iohelper.ACTIONS[chosen['action']],
                'baseline_score_words':group['score_words'].hex(),
                'compiled_anchor_rhs_exact_before_F64':[str(r['b']) for r in rows]}
        arrays['A_'+category],arrays['b_'+category]=envelope.matrix(rows)
    memory=io.BytesIO();np.savez_compressed(memory,**arrays);raw=memory.getvalue()
    assert len(raw)<=p['caps']['file_bytes']
    with (root/'MARGIN_PROBLEMS.private.npz').open('xb') as stream:stream.write(raw)
    result={'schema':'hepta-safe-margin-compiled-v6','runtime':iohelper.runtime(),
        'matrix':iohelper.pin(raw),'train_publics':public_identity,'fixture':fixture_identity,
        'baseline_metrics':cert.metrics(pooled,eta),'pooled_eta':eta,'anchors':anchors,
        'classes':len(groups),'safety_rows':len(safety),'old_occupancy_safety_rows':len(old_safety),
        'all_zero_safety_feasible':bool(np.all(b<=0)),
        'positive_opportunities':len([r for r in opportunities if r['baseline_occupancy_gain']>0]),
        'counts':dict(counts),'row_weight':1,'normalization':'none; one row per class/unsafe pair plus one per anchor comparison',
        'source_manifest':p['sources'],'protocol':iohelper.pin((root/'PROTOCOL.json').read_bytes()),
        'independent_law_loaded':False,'selection_worlds_generated':0,'test_worlds_generated':0,
        **iohelper.timing(start,cpu)}
    iohelper.save(root/'COMPILED.json',result)
    return result


def read_problem(root,anchor,expected_compile,variant='full'):
    raw=(root/'COMPILED.json').read_bytes();assert iohelper.pin(raw)==expected_compile
    compiled=iohelper.load(root/'COMPILED.json')
    assert compiled['runtime']==iohelper.runtime()
    matrix=iohelper.read_pinned(root,'MARGIN_PROBLEMS.private.npz',compiled['matrix'])
    with np.load(io.BytesIO(matrix),allow_pickle=False) as inputs:
        assert variant in ('full','no_safety','old_occupancy')
        prefix='old_occupancy' if variant=='old_occupancy' else 'safety'
        safety_A=inputs['A_'+prefix] if variant!='no_safety' else np.empty((0,147))
        safety_b=inputs['b_'+prefix] if variant!='no_safety' else np.empty(0)
        A=np.concatenate([safety_A,inputs['A_'+anchor]])
        b=np.concatenate([safety_b,inputs['b_'+anchor]])
    assert A.shape==(len(b),147)
    return A,b,compiled
