"""Fresh-process qualification of actual context states and free-running outputs."""
import argparse
import json
import math
from pathlib import Path
import time

import torch

from video_data import canonical,sha,tensors
from video_models import HCSNVideo,make_model,pinned_types,gradients,changes,row_events


def check_file(path,digest):
    if path.is_symlink() or sha(path.read_bytes())!=digest:raise ValueError('frozen private/public file identity mismatch')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--subset',type=Path,required=True);parser.add_argument('--subset-sha256',required=True)
    for name in ('config','checkpoint','reference'):
        parser.add_argument('--'+name,type=Path,required=True);parser.add_argument('--'+name+'-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    if args.output.exists():raise ValueError('new qualification output required')
    torch.set_num_threads(2);torch.set_num_interop_threads(1);started=time.perf_counter()
    for name in ('config','checkpoint','reference'):check_file(getattr(args,name),getattr(args,name+'_sha256'))
    config=json.loads(args.config.read_bytes());torch.manual_seed(config['seed'])
    if config['subset_sha256']!=args.subset_sha256 or config['checkpoint']['sha256']!=args.checkpoint_sha256:
        raise ValueError('configuration/checkpoint/subset binding mismatch')
    if args.checkpoint.stat().st_size!=config['checkpoint']['bytes']:raise ValueError('checkpoint byte count mismatch')
    types=pinned_types(args.repo);model=make_model(config['kind'],types)
    for key,value in model.configuration.items():
        if config[key]!=value:raise ValueError('complete model configuration mismatch: '+key)
    initial={name:value.detach().clone() for name,value in model.named_parameters()}
    model.load_state_dict(torch.load(args.checkpoint,map_location='cpu',weights_only=True),strict=True);model.eval()
    manifest,data=tensors(args.subset,args.subset_sha256);context,target,_=data['train'];context,target=context[:8],target[:8]
    reference=torch.load(args.reference,map_location='cpu',weights_only=True)
    input_sha=sha(context.contiguous().numpy().tobytes())
    if reference['input_sha256']!=input_sha:raise ValueError('fixed independent reload input mismatch')
    whole=torch.cat((context,target),dim=1).detach().clone().requires_grad_(True)
    output=model(whole[:,:4],trace=True);output['encoded'].retain_grad()
    for state in output['states']:state.retain_grad()
    loss=(output['prediction']-whole[:,4:].detach()).square().mean();loss.backward(retain_graph=True)
    receipt=gradients(model);updates=changes(model,initial)
    state_grad=[float(value.grad.detach().double().square().sum()) if value.grad is not None else 0. for value in output['states']]
    input_grad=float(whole.grad[:,:4].double().square().sum());encoded_grad=float(output['encoded'].grad.double().square().sum())
    later_loss=(output['prediction'][:,1:]-target[:,1:]).square().mean()
    feedback=torch.autograd.grad(later_loss,output['generated_frames'][0],allow_unused=True)[0]
    feedback_norm=0. if feedback is None else float(feedback.detach().double().square().sum())
    with torch.no_grad():
        normal=output['prediction'].detach();states=[value.detach() for value in output['states']]
        manual=model.rollout(states)['prediction'];swapped=model.rollout([v.roll(1,0) for v in states])['prediction']
        zero=model.rollout([torch.zeros_like(v) for v in states])['prediction']
        reversed_output=model(context.flip(1));prefix_reordered=model(context[:,[2,0,1,3]])
        repeated_last=model(context[:,-1:].expand(-1,4,-1,-1,-1))
        altered=whole.detach().clone();altered[:,4:]=1-altered[:,4:]
        altered_prediction=model(altered[:,:4])['prediction']
        state_difference=lambda result:max(float((a-b).abs().max()) for a,b in zip(result['states'],states))
        diagnostic=dict(independent_reload_max_abs_error=float((normal-reference['prediction']).abs().max()),
            initial_state_reference_max_abs_error=max(float((a-b).abs().max()) for a,b in zip(states,reference['states'])),
            state_only_rollout_max_abs_error=float((normal-manual).abs().max()),
            first_frame_state_decode_max_abs_error=float((normal[:,0]-model.decode(states)).abs().max()),
            swap_matches_donor_output_max_abs_error=float((swapped-normal.roll(1,0)).abs().max()),
            swapped_output_max_abs_change=float((swapped-normal).abs().max()),zero_output_max_abs_change=float((zero-normal).abs().max()),
            zero_initial_state_across_input_output_spread=float((zero-zero[:1]).abs().max()),
            full_context_reverse_state_change=state_difference(reversed_output),
            full_context_reverse_output_change=float((reversed_output['prediction']-normal).abs().max()),
            earlier_three_frames_reordered_state_change=state_difference(prefix_reordered),
            earlier_three_frames_reordered_output_change=float((prefix_reordered['prediction']-normal).abs().max()),
            earlier_frames_replaced_by_last_state_change=state_difference(repeated_last),
            earlier_frames_replaced_by_last_output_change=float((repeated_last['prediction']-normal).abs().max()),
            future_target_replacement_output_error=float((altered_prediction-normal).abs().max()),
            future_target_input_gradient_max_abs=float(whole.grad[:,4:].abs().max()))
        chunk_error=None
        if isinstance(model,HCSNVideo):
            first=model.stem(row_events(context[:,:2]));second=model.stem(row_events(context[:,2:]),state=first['state'])
            chunk_states=[tensor for pair in second['state'] for tensor in pair]
            chunk_error=max(float((a-b).abs().max()) for a,b in zip(chunk_states,states))
        diagnostic['hcsn_context_chunking_state_max_abs_error']=chunk_error
    finite=bool(torch.isfinite(output['prediction']).all()) and all(torch.isfinite(v).all().item() for v in output['states'])
    gates=dict(active_gradients=receipt['passed'],finite_actual_path=finite,
        nonzero_actual_path_derivatives=all(math.isfinite(v) and v>0 for v in [input_grad,encoded_grad,*state_grad]),
        selected_checkpoint_trained=config['selected_step']>0 and config['steps_executed']==100 and updates['all_active_groups_updated'],
        inactive_parameters_unchanged=updates['inactive_unchanged'],
        independent_reload=diagnostic['independent_reload_max_abs_error']<=1e-6 and diagnostic['initial_state_reference_max_abs_error']<=1e-6,
        state_only_generator=diagnostic['state_only_rollout_max_abs_error']<=1e-6 and diagnostic['first_frame_state_decode_max_abs_error']<=1e-6,
        swap_intervention=diagnostic['swap_matches_donor_output_max_abs_error']<=1e-6 and diagnostic['swapped_output_max_abs_change']>1e-7,
        zero_intervention=diagnostic['zero_initial_state_across_input_output_spread']<=1e-6 and diagnostic['zero_output_max_abs_change']>1e-7,
        actual_input_intervention=diagnostic['full_context_reverse_state_change']>1e-7 and diagnostic['full_context_reverse_output_change']>1e-7,
        no_future_target_path=diagnostic['future_target_replacement_output_error']==0 and diagnostic['future_target_input_gradient_max_abs']==0,
        hcsn_chunk_state_contract=chunk_error is None or chunk_error<=2e-6,
        hcsn_predicted_frame_feedback=not isinstance(model,HCSNVideo) or (math.isfinite(feedback_norm) and feedback_norm>0))
    result=dict(schema='hepta.real-video-state-qualification.v1',kind=config['kind'],passed=all(gates.values()),gates=gates,
        subset_sha256=args.subset_sha256,configuration_sha256=args.config_sha256,checkpoint_sha256=args.checkpoint_sha256,
        reference_sha256=args.reference_sha256,input_tensor_sha256=input_sha,input_split='first eight fixed training windows; no selection',
        target_detached_for_input_derivative=True,actual_initial_states_detached=False,
        actual_initial_state_shapes=[list(v.shape) for v in output['states']],actual_initial_state_gradient_squared_l2=state_grad,
        actual_context_frame_gradient_squared_l2=[float(whole.grad[:,i].double().square().sum()) for i in range(4)],
        input_gradient_squared_l2=input_grad,encoded_gradient_squared_l2=encoded_grad,
        first_generated_frame_gradient_from_later_frames_squared_l2=feedback_norm,
        active_gradient_receipt=receipt,trained_parameter_changes=updates,diagnostics=diagnostic,
        temporal_diagnostics_are_not_quality_gates=True,
        limitations=['Full-context reversal also changes last observed frame; earlier-frame-only reorder is separately reported even when exactly zero.',
            'Nonzero derivatives and free-running feedback establish function, not useful motion prediction.',
            'Actual graph probe uses fixed training windows; quality is evaluated separately on held-out captures.'],
        torch=torch.__version__,elapsed_seconds=time.perf_counter()-started)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(canonical(result))
    print(json.dumps(dict(passed=result['passed'],kind=result['kind'],elapsed_seconds=result['elapsed_seconds'])))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__':
    main()
