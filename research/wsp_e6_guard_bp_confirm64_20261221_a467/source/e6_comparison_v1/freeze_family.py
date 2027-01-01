"""Seal every weight and evaluation rule before one prospective tape is drawn."""
from benchmark_common import *

def freeze():
    workspace=HERE.parents[1];bp=workspace/'full_mlp_bp_20261221_a467/run_v1'
    direct=HERE.parent/'e6_improvement_v1/fit_padded'
    fit=mc.load(direct/'RESULT.json')
    source={'e6':(HERE.parent/'e6_improvement_v1/data/E6_MODEL.json.gz','baseline',False),
            'r3':(workspace/'generator_recovery/models.private/r3.json.gz','baseline',False)}
    primary=[]
    for family in ('utility','cost'):
        name=family+'_minimum_norm_read49';assert fit['arms'][name]['admitted']
        source[name]=(direct/name/'MODEL.json','READ49',False);primary.append(name)
        source[family+'_dual2000_raw_read49']=(direct/(family+'_dual2000_read49')/'PROPOSED_MODEL.json','READ49',True)
    for name in ('adam_lr1e3_step1000','adam_lr1e3_step5000','adam_lr3e4_step1000','adam_lr3e4_step5000'):
        source[name]=(bp/name/'MODEL.json','MLP4324',False);primary.append(name)
    writer=mc.Writer(HERE/'models');models={};candidates=[]
    e6=mc.load(source['e6'][0]);base_nonnet={k:v for k,v in e6.items() if k!='network'}
    for arm,(path,editable,rejected) in source.items():
        raw=path.read_bytes();model=mc.load(path)
        if editable in ('READ49','MLP4324'):
            assert {k:v for k,v in model.items() if k!='network'}==base_nonnet,(arm,'nonnetwork change')
        for key,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]:
            arr=np.asarray(model['network'][key],dtype=np.float64);assert arr.shape==shape and np.isfinite(arr).all()
        extension='.json.gz' if raw[:2]==b'\x1f\x8b' else '.json'
        record=writer.save(arm+extension,raw);relative='models/'+record['name']
        models[arm]=dict(file=relative,bytes=record['bytes'],sha256=record['sha256'],editable=editable,
            rejected_development_control=rejected,production_adoption=False,source_path=str(path.resolve()))
        candidates.append(dict(name=arm,path=str((HERE/relative).resolve()),bytes=record['bytes'],sha256=record['sha256']))
    writer.finish()
    sources=[str(p.relative_to(HERE)) for p in sorted(HERE.glob('*.py'))]
    sources += ['../margin_repair/margin_common.py','../margin_repair/INPUT_MANIFEST.json',
        '../src/pinned_io.py','../src/bounded_arithmetic.py','../src/trace_alias_and_attribution.py']
    sources += ['../margin_repair/'+str(p.relative_to(DEP)) for p in sorted((DEP/'pinned_source').rglob('*.py'))]
    generator=workspace/'generator_recovery/new_confirmation64_preparation/generate_confirmation.py'
    family=dict(schema='hepta-new-confirmation-family-v1',models=models,candidates=candidates,
        primary_comparisons=primary,source_files={p:mc.pin((HERE/p).read_bytes()) for p in sources},
        saved_input_manifest=mc.pin((DEP/'INPUT_MANIFEST.json').read_bytes()),
        direct_fit_protocol=mc.pin((HERE.parent/'e6_improvement_v1/FIT_PROTOCOL_PADDED.json').read_bytes()),
        full_MLP_BP_protocol=mc.pin((bp/'PROTOCOL.json').read_bytes()),
        generator=dict(path=str(generator),**mc.pin(generator.read_bytes())),
        new_worlds_seen_at_freeze=0,old_worlds_exposed=305,fit_worlds=177,known_blacklist=4368,
        prospective=dict(worlds=64,iid=32,ood=32,tapes=1,peer_duplicates='retain',no_redraw=True),
        primary_metrics=['paired canonical expected utility','inclusive policy decisions','mean per-world loss CVaR95','all-state and negative-world outcomes'],
        NDU='J=equal-world mean utility-c*equal-world mean calls-lambda*mean per-world lossCVaR95, c>=0 lambda>=0; no invented prices',
        simultaneous_interval='Hoeffding one-sided95 union bound12 primary arm-law means; paired gain range[-4,4]; equal32iid32ood conditional blacklist target',
        quality_selection='No winner or parameter selection after new-world results; preserve all positive and negative worlds',
        comparison_scope='READ49 guarded minimum-norm parameter solve versus actual MLP4324 Adam distillation with different support/objective; not compute-equal algorithms',
        dual_control_scope='Exactly2000 dual-gradient steps on each49D QP; raw rejected controls retained, not full-network BP',
        all_candidate_analytic_core_frozen_except_historical_R3=True,live_model_write=False)
    with (HERE/'FAMILY.json').open('xb') as stream:stream.write(mc.jb(family))
    print(json.dumps(dict(family=mc.pin((HERE/'FAMILY.json').read_bytes()),models=len(models),primary_comparisons=primary)),flush=True)

if __name__=='__main__':freeze()
