"""Read original numeric evidence and byte identities; no model or pixel decode."""
import hashlib,json,math,statistics,struct,zipfile
from pathlib import Path
ROOT=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/video_v2_causal_actual_rog_v1')
PUBLIC=ROOT/'public_review'
DEST=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/natural_inputs/video_v2_actual_review_v1')
def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def load(path,expected=None):
    raw=path.read_bytes()
    if expected is not None:assert hashlib.sha256(raw).hexdigest()==expected
    return json.loads(raw),identity(raw)
q,q_id=load(PUBLIC/'results/QUALIFICATION.json','f8b10b1d8d60f05ecc9b7e47466ab2376921022e043c3901801d6dde77a7c6ac')
seal,seal_id=load(PUBLIC/'results/SEALED_SELECTION.json')
receipt,receipt_id=load(PUBLIC/'RUN_RECEIPT.json')
rog,rog_id=load(ROOT/'ROG_RUN_RECEIPT.json')
manifest,manifest_id=load(Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/davis-video-v2-20261229-rgb32-v1/DATA_MANIFEST.json'),q['input_manifest_sha256'])
assert q['passed'] and q['execution_complete'] and receipt['scientific_exit_code']==0
assert q['selection_seal']==seal_id and seal['test_split_loaded'] is False
assert q['all_training_steps_completed']==1600
assert not q['global_ndu_improvement_claim'] and not q['natural_multimodal_shared_context_claim']
assert q['state_only_replay_is_fresh_model_not_fresh_os_process']
assert {k:len(v) for k,v in manifest['splits'].items()}=={'train':21,'validation':7,'test':6}
assert len(set(sum(manifest['splits'].values(),[])))==34
for rel,row in receipt['source_identities'].items():assert identity((PUBLIC/'source'/rel).read_bytes())==row
max_metric_difference=0.0
def close(actual,expected):
    global max_metric_difference
    difference=abs(actual-expected);max_metric_difference=max(max_metric_difference,difference)
    assert difference<=2e-15
def metric(row,names):
    values=row['window_horizon_mse']
    assert row['captures']==len(names) and row['windows']==len(names)*17
    assert len(values)==len(names)*17 and all(len(v)==4 for v in values)
    assert all(math.isfinite(x) and 0<=x<=1 for v in values for x in v)
    close(row['mse'],statistics.fmean(x for v in values for x in v))
    for h in range(4):close(row['per_horizon_mse'][h],statistics.fmean(v[h] for v in values))
    for i,name in enumerate(names):
        subset=values[17*i:17*(i+1)]
        close(row['capture_mse'][name],statistics.fmean(x for v in subset for x in v))
        for h in range(4):close(row['per_capture_horizon_mse'][name][h],statistics.fmean(v[h] for v in subset))
profiles={'hcsn':dict(dense_macs=2193408,root_neural_calls=8,hcsn_cell_events=448),'mlp':dict(dense_macs=762880,root_neural_calls=8,hcsn_cell_events=0)}
arms,batch_streams=[],{}
assert [(r['kind'],r['seed']) for r in q['training']]==[('hcsn',2993),('mlp',2993),('hcsn',2995),('mlp',2995)]
for run in q['training']:
    name,kind=f"{run['kind']}_{run['seed']}",run['kind']
    initial,selected=run['initial_qualification'],run['qualification']
    assert run['steps_completed']==400 and run['train_windows']==357 and run['train_captures']==21
    assert initial['passed'] and all(initial['gates'].values()) and initial['actual_per_item']==profiles[kind]
    assert initial['allocated_parameters']=={'hcsn':6656,'mlp':6328}[kind]
    assert initial['task_active_parameters']=={'hcsn':6112,'mlp':6328}[kind]
    assert initial['logical_state_bytes']=={'hcsn':28672,'mlp':17408}[kind]
    assert selected['passed'] and all(selected['gates'].values())
    assert len(selected['per_context_frame_input_abs_gradient'])==4
    assert all(x>1e-12 for x in selected['per_context_frame_input_abs_gradient'])
    assert selected['past_reverse_max_abs_delta']>1e-8 and selected['past_swap_max_abs_delta']>1e-8
    assert selected['state_resume_max_abs_delta']==0 and selected['reload_max_abs_delta']==0
    assert selected['restored_in_fresh_model_object'] and not selected['restored_in_fresh_os_process']
    assert not selected['raw_context_passed_to_resume'] and not selected['historical_v1_models_retrained']
    assert selected['parameters_with_gradient_tensor']=={'hcsn':6112,'mlp':6328}[kind]
    inactive={'stem.blocks.1.gate','stem.blocks.1.out'} if kind=='hcsn' else set()
    assert all(delta>0 for group,delta in selected['parameter_group_abs_changes'].items() if group not in inactive)
    assert all(selected['parameter_group_abs_changes'][group]==0 for group in inactive)
    assert [r['step'] for r in run['checkpoints']]==[0,50,100,200,400]
    for checkpoint in run['checkpoints']:metric(checkpoint['validation'],manifest['splits']['validation'])
    best=min(run['checkpoints'],key=lambda r:(r['validation']['mse'],r['step']))
    assert best==run['selected_checkpoint']
    chosen=seal['choices'][name]
    assert chosen['step']==best['step']==selected['selected_step']
    assert chosen['checkpoint_identity']==best['checkpoint_identity']
    assert chosen['state_dict_digest']==best['state_dict_digest']==run['selected_state_dict_digest']
    assert chosen['validation_mse']==best['validation']['mse']
    journal=[json.loads(line) for line in (PUBLIC/'results'/name/'TRAIN_PROGRESS.jsonl').read_text().splitlines()]
    assert [r['step'] for r in journal]==list(range(1,401))
    stream=hashlib.sha256()
    for entry in journal:
        assert len(entry['batch_indices'])==8 and all(type(i) is int and 0<=i<357 for i in entry['batch_indices'])
        assert math.isfinite(entry['loss']) and math.isfinite(entry['unclipped_grad_norm']) and entry['step_seconds']>0
        stream.update(struct.pack('<8q',*entry['batch_indices']))
    assert stream.hexdigest()==run['batch_sequence_sha256']
    assert abs(sum(r['step_seconds'] for r in journal)-run['actual_gradient_update_seconds'])<=1e-10
    batch_streams.setdefault(run['seed'],[]).append(stream.hexdigest())
    archive=ROOT/'artifacts'/f'video_v2_private_{name}.zip'
    assert identity(archive.read_bytes())=={k:rog['artifacts'][archive.name][k] for k in ('bytes','sha256')}
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for checkpoint in run['checkpoints']:
            members=[n for n in z.namelist() if Path(n).name==checkpoint['checkpoint']]
            assert len(members)==1 and identity(z.read(members[0]))==checkpoint['checkpoint_identity']
        members=[n for n in z.namelist() if Path(n).name=='selected_state_only.pt']
        assert len(members)==1 and identity(z.read(members[0]))==selected['state_snapshot']
    arms.append(dict(name=name,selected_step=chosen['step'],validation_mse=chosen['validation_mse'],
        test_mse=q['test'][name]['mse'],gradient_update_seconds=run['actual_gradient_update_seconds'],
        initialization=initial,full_selected_qualification=selected))
assert all(len(set(v))==1 for v in batch_streams.values()) and q['identical_training_batches_between_arms']
for score in q['test'].values():metric(score,manifest['splits']['test'])
captures=[]
for capture in manifest['splits']['test']:
    row=dict(capture=capture,copy_mse=q['test']['copy_last']['capture_mse'][capture],
        constant_velocity_mse=q['test']['clipped_constant_velocity']['capture_mse'][capture],
        individual_seed_mse={arm['name']:q['test'][arm['name']]['capture_mse'][capture] for arm in arms})
    for kind in ('hcsn','mlp'):
        average=statistics.fmean(q['test'][f'{kind}_{seed}']['capture_mse'][capture] for seed in (2993,2995))
        delta=average-row['copy_mse']
        close(delta,q['capture_comparisons'][kind]['per_capture_seed_averaged_mse_difference'][capture])
        row[kind+'_seed_average_mse']=average;row[kind+'_minus_copy']=delta
    row['hcsn_minus_mlp']=row['hcsn_seed_average_mse']-row['mlp_seed_average_mse']
    captures.append(row)
for kind in ('hcsn','mlp'):
    values=[row[kind+'_minus_copy'] for row in captures]
    assert q['capture_comparisons'][kind]['better_captures']==sum(v<0 for v in values)
    assert q['capture_comparisons'][kind]['worse_captures']==sum(v>0 for v in values)
    close(q['capture_comparisons'][kind]['mean_mse_difference_vs_copy'],statistics.fmean(values))
comparison=[]
for seed in (2993,2995):
    h,m=[next(row for row in arms if row['name']==f'{kind}_{seed}') for kind in ('hcsn','mlp')]
    comparison.append(dict(seed=seed,hcsn_test_mse=h['test_mse'],mlp_test_mse=m['test_mse'],
        hcsn_minus_mlp=h['test_mse']-m['test_mse'],hcsn_gradient_time_over_mlp=h['gradient_update_seconds']/m['gradient_update_seconds']))
report=dict(schema='hepta.video-v2-independent-actual-review.v1',passed=True,
    original_qualification=q_id,original_selection_seal=seal_id,original_run_receipt=receipt_id,
    original_rog_receipt=rog_id,data_manifest=manifest_id,source_identities_rechecked=len(receipt['source_identities']),
    actual_training_journals_checked=4,actual_updates_checked=1600,validation_sets_reaggregated=20,
    test_methods_reaggregated=6,maximum_metric_rounding_difference=max_metric_difference,
    checkpoint_blobs_rehashed=20,state_snapshot_blobs_rehashed=4,training_streams=batch_streams,
    arms=arms,test_capture_pairs=captures,seed_comparisons=comparison,
    all_test_horizons={name:row['per_horizon_mse'] for name,row in q['test'].items()},
    all_test_method_mse={name:row['mse'] for name,row in q['test'].items()},
    scientific_seconds=receipt['scientific_elapsed_seconds'],transport_seconds=rog['elapsed_seconds'],
    environment=q['environment'],peak_cgroup_memory_bytes=rog['cgroup_memory_peak_bytes'],
    limitations=['two fixed seeds and six held-out captures; overlapping windows are not independent samples',
        'all context-frame and past-intervention gates are functional evidence, not semantic understanding',
        'state replay uses a new model object in the same OS process',
        'copy is an explicit non-neural baseline; zero-head HCSN still incurs neural cost',
        'MLP has lower aggregate MSE and materially lower update time than HCSN',
        'source-read order plus seal checked; no independent OS-level test-file audit trace added',
        'video V1 failures and unavailable historical adapter remain unchanged',
        'no shared-context four-modality or global NDU improvement established'],
    neural_or_media_execution_in_this_review=False,private_media_and_weight_bytes_published=False)
DEST.mkdir(parents=True,exist_ok=True)
raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode();path=DEST/'INDEPENDENT_REVIEW.json'
with path.open('xb') as f:f.write(raw)
print(json.dumps(dict(path=str(path),identity=identity(raw),passed=True,seed_comparisons=comparison,
    all_test_method_mse=report['all_test_method_mse'],test_capture_pairs=captures,
    maximum_metric_rounding_difference=max_metric_difference)))
