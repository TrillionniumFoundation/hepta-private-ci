"""Freeze all eight transports plus eight existing comparators before entropy."""
from benchmark_common import *


def freeze():
    workspace=HERE.parents[1]
    prior=HERE.parent/'e6_comparison_v1'
    previous=mc.load(prior/'FAMILY.json')
    assert mc.pin((prior/'FAMILY.json').read_bytes())['sha256']=='0ed0c6306b2bdb1335d1d0b55ce99f297dc3354af2bacfa835ac3fe27ea67c4b'
    transport=workspace/'representation_transport_20261221_a467/run_v1'
    review=mc.load(HERE/'TRANSPORT_INDEPENDENT_REVIEW.json')
    result=mc.load(transport/'RESULT.json')
    assert review['completed'] and result['completed'] and len(result['arms'])==8
    assert review['fit_result']==mc.pin((transport/'RESULT.json').read_bytes())
    assert review['protocol']==mc.pin((transport/'PROTOCOL.json').read_bytes())
    source={}
    for name,item in previous['models'].items():
        if item['rejected_development_control']:continue
        path=prior/item['file'];checked(path,item)
        source[name]=(path,item['editable'],'unchanged prior-round comparator')
    assert len(source)==8
    for name,info in result['arms'].items():
        path=transport/name/'MODEL.json';checked(path,info['model'])
        assert info['model']==review['arms'][name]['model']
        source[name]=(path,'READOUT196','fixed development-only representation transport')
    assert len(source)==16
    writer=mc.Writer(HERE/'models');models={};candidates=[]
    e6=mc.load(source['e6'][0]);net0=e6['network']
    for arm,(path,editable,origin) in sorted(source.items()):
        raw=path.read_bytes();model=mc.load(path)
        if arm!='r3':assert {k:v for k,v in model.items() if k!='network'}=={k:v for k,v in e6.items() if k!='network'}
        for key,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]:
            arr=np.asarray(model['network'][key],dtype=np.float64)
            assert arr.shape==shape and np.isfinite(arr).all()
            if editable in ('READ49','READOUT196') and key in ('w1','b1'):
                assert mc.words(arr)==mc.words(np.asarray(net0[key],dtype=np.float64))
        extension='.json.gz' if raw[:2]==b'\x1f\x8b' else '.json'
        item=writer.save(arm+extension,raw);relative='models/'+item['name']
        models[arm]=dict(file=relative,bytes=item['bytes'],sha256=item['sha256'],editable=editable,
            origin=origin,production_adoption=False,source_path=str(path.resolve()))
        candidates.append(dict(name=arm,path=str((HERE/relative).resolve()),bytes=item['bytes'],sha256=item['sha256']))
    writer.finish()
    sources=[str(p.relative_to(HERE)) for p in sorted(HERE.glob('*.py'))]
    sources+=['../margin_repair/margin_common.py','../margin_repair/INPUT_MANIFEST.json',
        '../src/pinned_io.py','../src/bounded_arithmetic.py','../src/trace_alias_and_attribution.py']
    sources+=['../margin_repair/'+str(p.relative_to(DEP)) for p in sorted((DEP/'pinned_source').rglob('*.py'))]
    prior_history=prior/'fresh_generation/generation/ALL64_PUBLICS_BEFORE_GRAPHS.json'
    primary=[a for a in models if a not in ('e6','r3')]
    teacher_pairs={a:info['teacher'] for a,info in result['arms'].items()}
    coverage=HERE.parent/'e6_coverage_v1'
    failures={}
    for name in ('fit/utility/RESULT.json','fit/cost/RESULT.json','fit_resource_v2/cost/RESULT.json','fit_warmstart_v3/utility/RESULT.json'):
        path=coverage/name;data=mc.load(path);assert not data['admitted']
        failures[name]=mc.pin(path.read_bytes())
    family=dict(schema='hepta-new-confirmation-family-v1',models=models,candidates=candidates,
        primary_comparisons=primary,primary_teacher_comparisons=teacher_pairs,new_transport_models=sorted(result['arms']),
        source_files={p:mc.pin((HERE/p).read_bytes()) for p in sources},
        saved_input_manifest=mc.pin((DEP/'INPUT_MANIFEST.json').read_bytes()),
        predecessor_family=mc.pin((prior/'FAMILY.json').read_bytes()),
        predecessor_evaluation_manifest=mc.pin((prior/'old_evaluation/OUTPUT_MANIFEST.json').read_bytes()),
        predecessor_exposed64=mc.pin(prior_history.read_bytes()),
        representation_transport_protocol=mc.pin((transport/'PROTOCOL.json').read_bytes()),
        transport_independent_review=mc.pin((HERE/'TRANSPORT_INDEPENDENT_REVIEW.json').read_bytes()),
        coverage_abstentions=failures,
        coverage_scope='All bounded failures retained; no new distinct admitted coverage model; no duplicate E6 arm added',
        new_worlds_seen_at_freeze=0,previously_exposed_evaluation_worlds=369,fit_worlds=177,known_blacklist=4432,
        prospective=dict(worlds=64,iid=32,ood=32,tapes=1,peer_duplicates='retain',no_redraw=True,round=2),
        primary_metrics=['paired canonical expected utility','inclusive policy decisions','mean per-world loss CVaR95',
            'pooled equal-world loss CVaR95','all-state and negative-world outcomes'],
        NDU='Report both J=mean utility-c*mean calls-lambda*mean per-world CVaR95 and equal-world pooled CVaR95 variant; c>=0 lambda>=0, no invented production weights',
        simultaneous_interval=dict(method='one-sided independent-draw Hoeffding with within-round union bound',
            alpha=.05,primary_arm_law_comparisons=44,paired_gain_range=[-4,4],
            repeated_round_scope='Conditional on all prior research, this new round has its own95 percent simultaneous bound. Prior round was also95 percent; no study-wide95 percent or selected-winner claim. No merging two batches as if a single predeclared holdout.'),
        quality_selection='All16 frozen models retained; no candidate, ridge, teacher, or sample selection after this round',
        comparison_scope='READ49 guards, full MLP4324 BP, and READOUT196 closed-form teacher transport have different supports and objectives; no compute-equal or from-scratch training-free claim',
        transport_fit_cost='Report existing teacher BP cost separately and include it in total causal cost; new transport uses no backward steps',
        retrospective305='Only eight new transports forwarded and evaluated; reuse checked prior comparator artifacts',
        analytic_core_frozen_except_historical_R3=True,live_model_write=False)
    with (HERE/'FAMILY.json').open('xb') as stream:stream.write(mc.jb(family))
    print(json.dumps(dict(family=mc.pin((HERE/'FAMILY.json').read_bytes()),models=len(models),primary_comparisons=len(primary))),flush=True)


if __name__=='__main__':freeze()
