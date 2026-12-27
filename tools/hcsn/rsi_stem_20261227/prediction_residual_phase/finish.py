"""Materialize both fixed selections, then verify complete dev on the actual runtime."""
import argparse
import json
from pathlib import Path
import time
from types import SimpleNamespace
import numpy as np
import torch
from common import decode_features, sha_file, validate_plan, write_json
from fit import data_arrays, ErrorSums, feature_index, chunks
from runtime import materialize, ResidualRuntime


def run(args):
    torch.set_num_threads(args.cpu_threads)
    root=Path(args.output)
    plan=validate_plan(root)
    for arm in ('all','initial_body'):
        selection=root/'fit'/arm/'selection.json'
        report=json.loads((selection.parent/'report.json').read_text())
        if sha_file(selection)!=report['selection_sha256']:
            raise ValueError('both selections must already be frozen before verification')
    results={}
    started=time.perf_counter()
    for arm in ('all','initial_body'):
        folder=root/'fit'/arm
        if not (folder/'materialization.json').exists():
            materialize(SimpleNamespace(output=args.output,arm=arm,cpu_threads=args.cpu_threads,
                verify_device=args.device,verify_windows=8))
        verified=json.loads((folder/'materialization.json').read_text())
        report=json.loads((folder/'report.json').read_text())
        artifact=folder/'residual_model.pt'
        runtime=ResidualRuntime(artifact,verified['artifact']['sha256'],plan['frozen_source'],args.device)
        data=data_arrays(plan,'development')
        index=feature_index(root,plan,arm)
        feature_parts=[]
        for record,features,_ in chunks(index,'development'):
            feature_parts.append(features)
        expected=np.concatenate(feature_parts)
        w=runtime.model.heads['prediction'].weight.detach().cpu()
        b=runtime.model.heads['prediction'].bias.detach().cpu()
        with torch.no_grad():
            cpu_increment=torch.nn.functional.linear(torch.from_numpy(expected),w,b).numpy()
        norm=plan['normalization']
        scale=np.asarray(norm['feature_std'][:4])
        delta=(data['next_raw'].astype(np.float64)-data['raw'][:,:-1,:4])/scale
        cpu_sums=ErrorSums()
        cpu_sums.add(cpu_increment.astype(np.float64)-delta)
        gpu_sums=ErrorSums()
        hidden_error=kernel_error=decoder_error=0.
        tick=time.perf_counter()
        for start in range(0,len(expected),8):
            stop=min(start+8,len(expected))
            output=runtime(data['raw'][start:stop])
            hidden=output['hidden'][:,:-1].float().cpu().numpy()
            increment=output['prediction_increment_normalized'][:,:-1].float().cpu().numpy()
            raw_prediction=output['prediction_raw'][:,:-1].cpu().numpy()
            direct=data['raw'][start:stop,:-1,:4].astype(np.float64)+scale*increment.astype(np.float64)
            hidden_error=max(hidden_error,float(np.abs(hidden-expected[start:stop]).max()))
            kernel_error=max(kernel_error,float(np.abs(increment-cpu_increment[start:stop]).max()))
            decoder_error=max(decoder_error,float(np.abs(raw_prediction-direct).max()))
            gpu_sums.add(increment.astype(np.float64)-delta[start:stop])
        actual,cpu=gpu_sums.result(scale),cpu_sums.result(scale)
        logged=report['external_development']['metrics']['selected_fp32_readout']
        if hidden_error!=0 or decoder_error>1e-12 or abs(cpu['mse']-logged['mse'])>1e-10:
            raise AssertionError('runtime features/decoder/CPU score differ from the frozen phase')
        results[arm]=dict(selected=report['selected'],artifact=verified['artifact'],
            actual_runtime_metrics=actual,recomputed_cpu_readout_metrics=cpu,
            cpu_vs_logged_mse_absolute_difference=abs(cpu['mse']-logged['mse']),
            runtime_vs_cpu_mse_absolute_difference=abs(actual['mse']-cpu['mse']),
            max_increment_runtime_vs_cpu_abs=kernel_error,hidden_vs_collection_max_abs=hidden_error,
            decoder_formula_max_abs=decoder_error,verification_forward_seconds=time.perf_counter()-tick,
            windows=len(expected),transition_rows=len(expected)*23,batch_size=8)
        del runtime
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    final=dict(schema=plan['schema'],device=args.device,torch_version=str(torch.__version__),
        source_sha256=sha_file(__file__),plan_sha256=sha_file(root/'plan.json'),
        external_development_used_for_selection=False,external_test_used=False,
        arms=results,total_materialization_and_verification_seconds=time.perf_counter()-started)
    write_json(root/'runtime_verification.json',final)
    print(json.dumps(final),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    p.add_argument('--device',default='cuda')
    p.add_argument('--cpu-threads',type=int,default=2)
    run(p.parse_args())
