"""CPU integration qualification before any full-size residual experiment."""
import argparse
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import zipfile
import numpy as np
import torch
from common import Moments, SCHEMA, decode_features, pinned_checkpoint, sha_file, source_hashes, write_json
from collect import collect, prepare, selected_npz_rows, temporal_folds, parent_transition_exposure
from fit import fit, training_statistics, feature_index, data_arrays
from runtime import decode, materialize, ResidualRuntime


def main(args):
    torch.set_num_threads(2)
    root=Path(args.output)
    root.mkdir(parents=True,exist_ok=True)
    checks={}
    rng=np.random.default_rng(49878)
    x=rng.normal(size=(137,11))
    x[:,0]=7.
    y=x@rng.normal(size=(11,4))+rng.normal(size=(137,4))*.01
    direct=Moments(11)
    direct.update(x,y)
    merged=Moments(11)
    for offset in range(0,len(x),17):
        part=Moments(11)
        part.update(x[offset:offset+17],y[offset:offset+17])
        merged.merge(part)
    max_moment_error=max(float(np.max(np.abs(getattr(direct,key)-getattr(merged,key)))) for key in ('mx','my','xx','xy','yy'))
    assert max_moment_error<1e-9
    heads=merged.heads((.01,1.))
    scale=np.maximum(x.std(0),1e-6)
    z=(x-x.mean(0))/scale
    beta=np.linalg.solve(z.T@z/len(x)+.01*np.eye(x.shape[1]),z.T@(y-y.mean(0))/len(x))
    expected_weight=beta/scale[:,None]
    expected_bias=y.mean(0)-x.mean(0)@expected_weight
    actual=heads['ridge:0.01']
    assert np.allclose(actual[0],expected_weight,atol=1e-6,rtol=1e-6)
    assert np.allclose(actual[1],expected_bias,atol=1e-6,rtol=1e-6)
    sse=np.square(x@actual[0].astype(np.float64)+actual[1].astype(np.float64)-y).sum(0)
    assert np.allclose(merged.score(actual),sse,atol=1e-9,rtol=1e-9)
    checks['streaming_centered_primal_ridge']=dict(passed=True,max_moment_error=max_moment_error,
        max_score_error=float(np.abs(merged.score(actual)-sse).max()))
    starts=np.arange(40,dtype=np.int64)*5
    ends=starts+18
    fm,vm,folds=temporal_folds(starts,ends)
    assert all(np.max(ends[fm[i]])<np.min(starts[vm[i]]) for i in range(len(folds)))
    checks['whole_window_time_purge']=dict(passed=True,folds=folds)
    times=np.asarray([[1,2,3,4],[0,1,2,3],[7,8,9,10]])
    exposed,pairs=parent_transition_exposure(times,np.asarray([10,11,12]),{10})
    assert np.array_equal(exposed,[[True,True,True],[False,True,True],[False,False,False]])
    checks['overlapping_window_physical_pair_exclusion']=dict(passed=True,unique_exposed_pairs=len(pairs))
    hidden=torch.randn(311,13).bfloat16()
    bits=hidden.view(torch.uint16).numpy()
    assert np.array_equal(decode_features({'hidden_bfloat16_bits':bits}),hidden.float().numpy())
    checks['bfloat16_features_lossless_storage']=dict(passed=True)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'permitted.npz'
        array=np.arange(30*3*2).reshape(30,3,2).astype(np.float64)
        array[15:20]=np.nan
        np.savez_compressed(path,events=array)
        with zipfile.ZipFile(path) as archive:
            selected=selected_npz_rows(archive,'events',[29,0,9,8,23])
        assert np.array_equal(selected,array[[29,0,9,8,23]])
        checks['only_permitted_npz_rows_materialized']=dict(passed=True,unrequested_nan_rows_excluded=True)
    base,binding=pinned_checkpoint(args.base,sha_file(args.base))
    assert sum(v.numel() for v in base['model'].values())<1_000_000
    assert base['trainer']['steps']==0
    phase=root/'integration'
    prepare(SimpleNamespace(output=str(phase),checkpoint=args.base,checkpoint_sha256=binding['sha256'],
        reference=args.base,reference_sha256=binding['sha256'],dataset=args.dataset,frozen_source=args.frozen_source,
        instrument_key='EURUSD',folds=3,cpu_threads=2))
    for arm in ('all','initial_body'):
        collect(SimpleNamespace(output=str(phase),arm=arm,device='cpu',batch_size=8,chunk_windows=16,time_budget=240,cpu_threads=2))
        fit(SimpleNamespace(output=str(phase),arm=arm,cpu_threads=2))
        materialize(SimpleNamespace(output=str(phase),arm=arm,cpu_threads=2,verify_device='cpu',verify_windows=8))
    plan=json.loads((phase/'plan.json').read_text())
    a=json.loads((phase/'fit/all/report.json').read_text())
    b=json.loads((phase/'fit/initial_body/report.json').read_text())
    assert a['selected']==b['selected']
    assert a['external_development']==b['external_development']
    train=data_arrays(plan,'train')
    total,fitting,validation,stats=training_statistics(plan,feature_index(phase,plan,'all'),train)
    assert total.n==len(train['raw'])*23
    for number,group in enumerate(validation):
        assert group.n==int((train['fold_validation'][number,:,None]&~train['parent_exposed']).sum())
    train['parent_exposed'][:,::2]=True
    _,_,masked_validation,_=training_statistics(plan,feature_index(phase,plan,'all'),train)
    for number,group in enumerate(masked_validation):
        assert group.n==int((train['fold_validation'][number,:,None]&~train['parent_exposed']).sum())
    checks['real_data_full_pipeline']=dict(passed=True,selected=a['selected'],paired_identical_body_results_equal=True,
        train_windows=len(train['raw']),training_transition_rows=total.n,external_test_used=False)
    artifact=phase/'fit/all/residual_model.pt'
    runtime=ResidualRuntime(artifact,sha_file(artifact),args.frozen_source)
    with np.load(plan['partitions']['development']['path'],allow_pickle=False) as data:
        raw=data['raw'][:8].copy()
    first=runtime(raw)
    perturbed=raw.copy()
    perturbed[:,13:,:4]+=1000.
    second=runtime(perturbed)
    assert torch.equal(first['prediction_raw'][:,:13],second['prediction_raw'][:,:13])
    current=torch.tensor([[[1e6,-1e6,7.,9000.]]],dtype=torch.float64)
    assert torch.equal(decode(current,torch.zeros_like(current,dtype=torch.float32),plan['normalization'])[0],current)
    unchanged_grad_state=torch.is_grad_enabled()
    runtime(raw)
    assert torch.is_grad_enabled()==unchanged_grad_state
    checks['causal_decoder_and_unclipped_persistence']=dict(passed=True,changed_future_cannot_affect_prefix=True,
        outside_input_clip_zero_decoder_is_exact=True,caller_grad_state_preserved=True)
    try:
        ResidualRuntime(args.base,binding['sha256'],args.frozen_source)
    except ValueError:
        checks['legacy_level_artifact_rejected']=dict(passed=True)
    else:
        raise AssertionError('legacy absolute head was incorrectly accepted')
    result=dict(schema=SCHEMA,passed=True,phase_sources=source_hashes(),checks=checks,
        qualification_only=True,full_size_quality_claim=False,base_checkpoint=binding)
    write_json(root/'qualification.json',result)
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('base','dataset','frozen-source','output'):
        p.add_argument('--'+field,required=True)
    main(p.parse_args())
