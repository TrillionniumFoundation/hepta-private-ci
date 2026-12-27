"""TRAIN-window full-latent qualification; no fitting or external test evaluation."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

import numpy as np
import torch

from checkpoint_runtime import CheckpointRuntime, digest_json, hash_file
from runtime_contract import ContractError, EventEnvelope, EventScope, Q24
from shared_latent_runtime import CheckpointLatentRuntime, SharedLatentSession, TRANSFORMS


def preserved(session, previous, state):
    assert session.clock.previous == previous
    if state is None:
        assert session._state is None
    else:
        assert len(state) == len(session._state)
        assert all(torch.equal(a, b) for old, new in zip(state, session._state) for a, b in zip(old, new))


def rejection(call):
    try:
        call()
    except ContractError as exc:
        return str(exc)
    raise AssertionError('expected explicit ContractError')


def qualify_stream(base, raw, times, episode, transform):
    runtime = CheckpointLatentRuntime.from_verified_runtime(base, transform=transform)
    scope = EventScope('qualification-agent', 'qualification-run', digest_json('qualification-only-principal'), f'window-{episode}')
    captured = []
    def capture(module, args, output):
        captured.append(output['hidden'][0, 0].detach().to(torch.float64).cpu().numpy())
    handle = base.model.register_forward_hook(capture)
    readouts, failures, roundoff = [], [], 0.
    try:
        for t, row in enumerate(raw):
            before = len(captured)
            cells = tuple(f'cell-{i}' for i in range(4096)) if t == 0 else ('cell-0', 'cell-4095')
            try:
                result = runtime.step(row, scope=scope, logical_sequence=t+1,
                    monotonic_micros=t*1000, deadline_micros=t*1000+1_000_000,
                    source_frontier=base.training_dataset_sha256, ndu_snapshot_digest=digest_json('qualification-only-ndu'),
                    observed_at_micros=int(times[t])*1000, cell_ids=cells)
            except ContractError as exc:
                failures.append(dict(event=t, error=str(exc), observed_raw_abs_max=float(np.abs(captured[-1]).max()) if len(captured)>before else None))
                break
            assert len(captured) == before + 1, 'multiple model invocations for shared event'
            exported = np.asarray(result['shared_features_q24'], np.float64) / Q24
            target = captured[-1] if transform == 'raw_hidden_v1' else np.tanh(captured[-1])
            assert len(exported) == base.model.config.width
            error = float(np.abs(exported-target).max());roundoff=max(roundoff,error)
            assert error <= .50001/Q24
            assert result['shared_cell_count'] == len(cells)
            assert len(result['representation']['drive_q24']) == len(result['representation']['prediction_q24']) == 4
            assert result['decision']['status'] == 'abstain' and result['decision']['action_proposal'] is None
            assert result['decision']['uncertainty'] is None and result['decision']['confidence_ppm'] is None
            assert result['native_owner_receipt'] is None and result['new_role_heads_trained'] is False
            readouts.append(result)
    finally:
        handle.remove()
    # A separate diagnostic full-sequence profile is never imported into runtime.
    parameter = next(base.model.parameters())
    values=np.asarray([base.encode(row)[0] for row in raw],np.float64)/Q24
    with torch.no_grad():
        batch=base.model(torch.as_tensor(values,device=parameter.device,dtype=parameter.dtype)[None])
    batch_hidden=batch['hidden'][0].detach().to(torch.float64).cpu().numpy()
    stream=np.asarray(captured)
    drift=float(np.abs(stream-batch_hidden[:len(stream)]).max()) if len(stream) else None
    return dict(transform=transform,manifest=runtime.manifest,episode=int(episode),source_split='train',
        requested_events=len(raw),accepted_events=len(readouts),range_or_contract_rejections=failures,
        forward_calls=len(captured),shared_first_event_cell_count=4096,full_hidden_width=base.model.config.width,
        export_rounding_max_abs=roundoff,stream_vs_full_sequence_hidden_max_abs=drift,
        bitwise_equivalence_across_profiles_claimed=False,
        raw_hidden_abs_max=float(np.abs(stream).max()) if len(stream) else None,
        all_readouts_advisory_abstain=True,legacy_representation_width=4,
        latent_encoder_digest=runtime.binding.encoder_digest)


def qualify_transactions(base, first_raw):
    runtime=CheckpointLatentRuntime.from_verified_runtime(base, transform='tanh_unit_v1')
    session=runtime.session
    scope=EventScope('qualification-agent','rollback-run',digest_json('qualification-only-principal'),'rollback-stream')
    values,_=base.encode(first_raw)
    def event(sequence, binding=None):
        return EventEnvelope(scope,binding or runtime.binding,sequence,sequence*1000,sequence*1000+1_000_000,
            base.training_dataset_sha256,digest_json(dict(qualification_input=values)),digest_json('qualification-only-ndu'))
    shared=session.forward(event(1),values,('cell-a','cell-b'))['shared']
    assert shared.for_cell('cell-a') is shared.for_cell('cell-b')
    previous=session.clock.previous
    state=tuple(tuple(value.clone() for value in layer) for layer in session._state)
    bad_generation=replace(runtime.binding,generation=runtime.binding.generation+1)
    messages={}
    for name,call in (
        ('generation',lambda:session.forward(event(2,bad_generation),values,('cell-a',))),
        ('duplicate_cells',lambda:session.forward(event(2),values,('cell-a','cell-a'))),
        ('input_range',lambda:session.forward(event(2),(9*Q24,)+values[1:],('cell-a',))),
    ):
        messages[name]=rejection(call);preserved(session,previous,state)
    cold=runtime.new_session()
    assert cold.model is runtime.model and cold.session._state is None and cold.session.clock.previous is None
    # Force a post-forward legacy-port failure. Outer runtime must discard the
    # trial session even though its full-latent export succeeded.
    def bad_legacy(module,args,out):
        out=dict(out);out['heads']=dict(out['heads']);out['heads']['prediction']=out['heads']['prediction'].clone()
        out['heads']['prediction'][0,0,0]=9
        return out
    handle=base.model.register_forward_hook(bad_legacy)
    try:
        messages['legacy_post_forward']=rejection(lambda:cold.step(first_raw,scope=scope,logical_sequence=1,
            monotonic_micros=0,deadline_micros=1_000_000,source_frontier=base.training_dataset_sha256,
            ndu_snapshot_digest=digest_json('qualification-only-ndu'),cell_ids=('cell-a',)))
    finally:
        handle.remove()
    assert cold.session._state is None and cold.session.clock.previous is None
    assert cold._observed_time is None
    raw_runtime=CheckpointLatentRuntime.from_verified_runtime(base,transform='raw_hidden_v1')
    assert raw_runtime.binding.encoder_digest != runtime.binding.encoder_digest
    assert raw_runtime.binding.output_schema_digest != runtime.binding.output_schema_digest
    def bad_hidden(module,args,out):
        out=dict(out);out['hidden']=out['hidden'].clone();out['hidden'][0,0,0]=9
        return out
    handle=base.model.register_forward_hook(bad_hidden)
    try:
        messages['raw_hidden_range']=rejection(lambda:raw_runtime.session.forward(event(1,raw_runtime.binding),values,('cell-a',)))
    finally:
        handle.remove()
    assert raw_runtime.session._state is None and raw_runtime.session.clock.previous is None
    def mutate_private_state_then_fail(module,args,kwargs):
        kwargs['state'][0][0].add_(1)
        raise ContractError('qualification-only failing state consumer')
    handle=base.model.register_forward_pre_hook(mutate_private_state_then_fail,with_kwargs=True)
    try:
        messages['private_prestate']=rejection(lambda:session.forward(event(2),values,('cell-a',)))
    finally:
        handle.remove()
    preserved(session,previous,state)
    # Last check: corrupt only the disposable in-memory model, never its file.
    with torch.no_grad():
        next(base.model.parameters()).view(-1)[0].add_(1.)
    messages['weight_mutation']=rejection(lambda:session.forward(event(2),values,('cell-a',)))
    preserved(session,previous,state)
    messages['new_session_after_weight_mutation']=rejection(runtime.new_session)
    return dict(status='passed',same_immutable_tuple_for_cells=True,cold_session_shares_only_weights=True,
        preforward_rejections_preserve_state=True,legacy_post_forward_rejection_rolls_back=True,
        raw_out_of_range_rejected_without_commit=True,explicit_transform_changes_schema_and_binding=True,
        mutating_failed_consumer_cannot_change_committed_state=True,ordinary_weight_mutation_rejected=True,
        disposable_memory_weight_fault_after_all_measurements=True,checkpoint_file_written=False,
        rejection_messages=messages)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint',required=True);parser.add_argument('--expected-sha256')
    parser.add_argument('--dataset',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--device',default='cpu');parser.add_argument('--generation',type=int,default=1)
    parser.add_argument('--max-windows',type=int,default=1);parser.add_argument('--max-events',type=int,default=8)
    parser.add_argument('--cpu-threads',type=int,default=1)
    parser.add_argument('--allow-qualification-checkpoint',action='store_true')
    args=parser.parse_args()
    if min(args.max_windows,args.max_events,args.cpu_threads)<1 or args.max_events>24:
        parser.error('positive windows/threads and 1..24 events required')
    torch.set_num_threads(args.cpu_threads);started=time.perf_counter()
    base=CheckpointRuntime(args.checkpoint,device=args.device,generation=args.generation,
        expected_sha256=args.expected_sha256,allow_qualification_checkpoint=args.allow_qualification_checkpoint)
    if hash_file(args.dataset)!=base.training_dataset_sha256:
        raise ValueError('dataset bytes differ from trained normalization source')
    if base.manifest['target_scale'] and base.model.config.width not in (1024,2048,2560):
        raise ValueError('unexpected target-scale hidden width')
    with np.load(args.dataset,allow_pickle=False) as data:
        ids=np.asarray(data['train_indices'],np.int64)[:args.max_windows]
        raw=np.asarray(data['events_raw'][ids,:args.max_events],np.float32)
        times=np.asarray(data['observed_at_ms'][ids,:args.max_events],np.int64)
    streams=[]
    for index,episode in enumerate(ids):
        for transform in TRANSFORMS:
            streams.append(qualify_stream(base,raw[index],times[index],int(episode),transform))
    transactions=qualify_transactions(base,raw[0,0])
    checkpoint_unchanged=hash_file(args.checkpoint)==base.manifest['checkpoint_sha256']
    assert checkpoint_unchanged
    bounded=[row for row in streams if row['transform']=='tanh_unit_v1']
    status='passed' if all(row['accepted_events']==row['requested_events'] for row in bounded) else 'incomplete'
    source=Path(__file__).parent
    report=dict(schema='hepta.hcsn.shared-latent-qualification.v1',status=status,
        source_split='train',used_window_indices=ids.tolist(),test_evaluated=False,training_updates=0,
        checkpoint=base.manifest,streams=streams,transactions=transactions,
        checkpoint_file_unchanged=checkpoint_unchanged,seconds=time.perf_counter()-started,
        source_hashes={name:hash_file(source/name) for name in ('shared_latent_runtime.py','qualify_shared_latent_runtime.py',
            'checkpoint_runtime.py','runtime_contract.py','model.py','config.py')},
        limits=['Full latent availability does not establish general semantics or trained role heads.',
                'Raw export rejects outside [-8,8]; bounded transform has its own schema and future training requirements.',
                'Only TRAIN windows are used; no fitting, test selection, owner admission or role training.',
                'Different chunk/scan profiles carry no cross-profile bitwise guarantee.',
                'The last test corrupts only a disposable in-memory tensor to verify rejection.'])
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=status,parameters=base.manifest['parameters'],hidden_width=base.model.config.width,
        streams=[{k:r[k] for k in ('transform','accepted_events','requested_events','raw_hidden_abs_max',
            'export_rounding_max_abs','stream_vs_full_sequence_hidden_max_abs')} for r in streams],
        transactions=transactions['status'],checkpoint_file_unchanged=checkpoint_unchanged,seconds=report['seconds'])))
    raise SystemExit(0 if status=='passed' else 1)


if __name__=='__main__':
    main()
