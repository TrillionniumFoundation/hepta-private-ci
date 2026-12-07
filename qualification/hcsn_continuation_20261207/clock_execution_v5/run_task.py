"""Sealed fit/evaluate/verify phases for the fresh clock-orbit pilot.

No phase is run on import. The root agent coordinates compute. A qualification
directory is required; task fit and held-out generation have separate markers.
"""
import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
SEEDS = (880211, 880217, 880223)
TEST_SEEDS = (883501, 883503)
CAPS = (10., 100., 1000.)
CHECKPOINTS = tuple(range(0, 81, 10))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def sync(device):
    if device.type == 'cuda':
        torch.cuda.synchronize(device)


def array(value):
    return value.detach().cpu().numpy().copy()


def mse(pred, target):
    return float(np.mean((np.asarray(pred,dtype=float)-np.asarray(target,dtype=float))**2))


def guard(args):
    import importlib.util
    spec = importlib.util.spec_from_file_location('hepta_clock_source_qualification', HERE/'qualify.py')
    qualification = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(qualification)
    source_hashes = qualification.source_hashes
    seal = json.loads((args.output/'SOURCE_SEAL.json').read_text())
    if seal != source_hashes(args.renewal_root):
        raise ValueError('source/dependency differs from qualification seal')
    q = json.loads((args.output/'QUALIFICATION.json').read_text())
    if not q['all_pass']:
        raise ValueError('qualification failed; fitting blocked')
    if q['device'] != str(args.device) or q['torch'] != torch.__version__:
        raise ValueError('run qualification on the intended device/runtime before fitting or evaluation')
    return seal


def tensor(values, device):
    return torch.tensor(values, dtype=torch.float32, device=device)


def head_predictions(net, features):
    p = net.blocks()
    return ((features-net.center)/net.scale)@p['readout']+p['offset']


def install_head(net, solution, cap, train_features, train_targets):
    net.set_raw_head(solution['coefficients'], solution['intercept'], cap)
    with torch.no_grad():
        p = net.blocks()
        centered = ((train_features-net.center)/net.scale)@p['readout']
        net.parameters_flat[SLICES['offset']].copy_((train_targets.double()-centered.double()).mean().to(net.parameters_flat.dtype).reshape(1))


def diagnostics(net, inputs, targets, label, records):
    """Only the first eight training episodes enter this function."""
    with torch.no_grad():
        base = net(inputs, trajectory=True, diagnostics=True, validate=False)
    result = {'training_mse':mse(array(base['prediction']),array(targets))}
    records[label+'__trajectory'] = array(base['trajectory'])
    raw = array(net.blocks()['readout']/net.scale)
    result['raw_head_norm_by_half'] = [float(np.linalg.norm(raw[:4])),float(np.linalg.norm(raw[4:]))]
    if net.arm == 'tanh_rnn':
        result['channel_intervention'] = 'not applicable: standard RNN has no renewal/clock coordinate'
        return result
    one = torch.ones((), dtype=inputs.dtype, device=inputs.device)
    zero = torch.zeros_like(one)
    fn = lambda ga,gs: net(inputs,gates=(ga,gs),validate=False)['prediction']
    _, ja = torch.autograd.functional.jvp(fn,(one,one),(one,zero),create_graph=False)
    _, js = torch.autograd.functional.jvp(fn,(one,one),(zero,one),create_graph=False)
    result['gate_output_jvp_rms'] = [float(np.sqrt(np.mean(array(v).astype(float)**2))) for v in (ja,js)]
    with torch.no_grad():
        for name,gates in [('no_first_channel',(0.,1.)),('no_auxiliary_channel',(1.,0.))]:
            pred = net(inputs,gates=gates,validate=False)['prediction']
            result[name] = {'training_mse':mse(array(pred),array(targets)),
                'prediction_rms_change':float(np.sqrt(np.mean((array(pred).astype(float)-array(base['prediction']))**2)))}
        clocks = base['trajectory'][...,:4].reshape(-1,4)
        flow = net.reference_flow(clocks)
        lag = net.reference_flow(torch.clamp(clocks-net.delay,min=0.))
        derivative = flow['rate']-lag['rate']
        records[label+'__renewal_derivative'] = array(derivative).reshape(*base['trajectory'].shape[:2],4)
        records[label+'__refractory'] = array(flow['refractory']).reshape(*base['trajectory'].shape[:2],4)
        result['clock_range'] = [float(clocks.min().cpu()),float(clocks.max().cpu())]
        result['renewal_derivative_abs_mean'] = float(derivative.abs().mean().cpu())
        result['renewal_derivative_below_001_fraction'] = float((derivative.abs()<.001).float().mean().cpu())
        result['refractory_range'] = [float(flow['refractory'].min().cpu()),float(flow['refractory'].max().cpu())]
        result['auxiliary_range'] = [float(base['trajectory'][...,4:].min().cpu()),float(base['trajectory'][...,4:].max().cpu())]
    return result


def capture_trial(journal):
    """Snapshot completed operations without manufacturing a replacement trial."""
    records = dict(journal.get('records', {}))
    for name, values in journal.get('lists', {}).items():
        records[name] = np.asarray(values)
    if 'net' in journal:
        records['last_parameters'] = array(journal['net'].parameters_flat)
    if 'optimizer' in journal and 'net' in journal:
        state = journal['optimizer'].state.get(journal['net'].parameters_flat, {})
        for name, value in state.items():
            records['optimizer_'+name] = array(value) if torch.is_tensor(value) else np.asarray(value)
    return records


def fit_one(arm, seed, train, validation, device, path, journal):
    start = time.perf_counter()
    net = OrbitNetwork(arm,seed=seed).to(device)
    journal.update(net=net,phase='input_admission')
    xt,yt = tensor(train['inputs'],device),tensor(train['target'],device)
    xv,yv = tensor(validation['inputs'],device),tensor(validation['target'],device)
    net.validate_inputs(xt,.025)
    net.validate_inputs(xv,.025)
    records = {'initial_parameters_before_head':array(net.parameters_flat)}
    journal['records'] = records
    journal['phase'] = 'initial_features'
    sync(device)
    phase = time.perf_counter()
    with torch.no_grad():
        ft = net(xt,validate=False)['features']
        fv = net(xv,validate=False)['features']
    sync(device)
    feature_seconds = time.perf_counter()-phase
    ft_np,fv_np = array(ft),array(fv)
    center = ft_np.astype(float).mean(0).astype(np.float32)
    scale = np.maximum(ft_np.astype(float).std(0),.001).astype(np.float32)
    net.set_normalization(center,scale)
    records.update(center=center,scale=scale,initial_train_features=ft_np,initial_validation_features=fv_np)
    phase = time.perf_counter()
    frozen_params,frozen_train,frozen_val,head_metadata = [],[],[],[]
    journal.update(phase='analytic_head',lists={'frozen_parameters':frozen_params,
        'frozen_train_predictions':frozen_train,'frozen_validation_predictions':frozen_val})
    for cap in CAPS:
        solution = fit_head(ft_np,train['target'],cap)
        install_head(net,solution,cap,ft,yt)
        with torch.no_grad():
            pt,pv = array(head_predictions(net,ft)),array(head_predictions(net,fv))
        frozen_params.append(array(net.parameters_flat))
        frozen_train.append(pt)
        frozen_val.append(pv)
        head_metadata.append({k:float(solution[k]) for k in ('cap','raw_norm','multiplier','stationarity_norm','residual_mean','training_mse')})
        head_metadata[-1]['validation_mse'] = mse(pv,validation['target'])
        head_metadata[-1]['actual_raw_norm'] = float(np.linalg.norm(array(net.blocks()['readout']).astype(float)/scale))
    sync(device)
    head_seconds = time.perf_counter()-phase
    frozen_index = int(np.argmin([v['validation_mse'] for v in head_metadata]))
    # The last installed head is the fixed cap-1000 joint-training initialization.
    records['joint_initial_parameters'] = array(net.parameters_flat)
    optimizer = torch.optim.Adam([net.parameters_flat],lr=.003,betas=(.9,.999),eps=1e-8)
    journal['optimizer'] = optimizer
    cp_params,cp_train,cp_val,cp_ft,cp_fv = [],[],[],[],[]
    training_predictions,losses,gradient_norms,projection_norms = [],[],[],[]
    training_pre_parameters,training_post_parameters,training_status = [],[],[]
    journal['lists'].update(checkpoint_parameters=cp_params,
        checkpoint_train_predictions=cp_train,checkpoint_validation_predictions=cp_val,
        checkpoint_train_features=cp_ft,checkpoint_validation_features=cp_fv,
        training_preupdate_predictions=training_predictions,training_objectives=losses,
        gradient_block_norms=gradient_norms,readout_projection_norms=projection_norms,
        training_preupdate_parameters=training_pre_parameters,
        training_postupdate_parameters=training_post_parameters,training_update_status=training_status)
    checkpoint_seconds = 0.
    def checkpoint():
        nonlocal checkpoint_seconds
        sync(device)
        t0 = time.perf_counter()
        with torch.no_grad():
            ot,ov = net(xt,validate=False),net(xv,validate=False)
        sync(device)
        checkpoint_seconds += time.perf_counter()-t0
        cp_params.append(array(net.parameters_flat))
        cp_train.append(array(ot['prediction']))
        cp_val.append(array(ov['prediction']))
        cp_ft.append(array(ot['features']))
        cp_fv.append(array(ov['features']))
    checkpoint()
    sync(device)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    training_start = time.perf_counter()
    assessment_before = checkpoint_seconds
    gradient_names = None
    for step in range(80):
        journal.update(phase='training',attempted_update=step+1)
        training_pre_parameters.append(array(net.parameters_flat))
        training_status.append(0)
        optimizer.zero_grad(set_to_none=True)
        output = net(xt,validate=False)
        loss = .5*((output['prediction']-yt)**2).mean()+.5*.001*(net.blocks()['readout']**2).sum()
        if not bool(torch.isfinite(loss)):
            raise ArithmeticError('nonfinite training loss')
        loss.backward()
        gradient = net.parameters_flat.grad
        if not bool(torch.isfinite(gradient).all()):
            raise ArithmeticError('nonfinite full parameter gradient')
        blocks = net.gradient_blocks(gradient)
        gradient_names = tuple(blocks)
        gradient_norms.append([float(v.detach().cpu()) for v in blocks.values()])
        training_predictions.append(array(output['prediction']))
        losses.append(float(loss.detach().cpu()))
        torch.nn.utils.clip_grad_norm_([net.parameters_flat],1.)
        optimizer.step()
        training_status[-1] = 1
        before,after = net.project_head(1000.)
        training_post_parameters.append(array(net.parameters_flat))
        training_status[-1] = 2
        projection_norms.append([float(before.cpu()),float(after.cpu())])
        if (step+1)%10 == 0:
            checkpoint()
            print(json.dumps({'arm':arm,'seed':seed,'step':step+1,'training_objective':losses[-1]}),flush=True)
    sync(device)
    training_seconds = time.perf_counter()-training_start-(checkpoint_seconds-assessment_before)
    peak_memory = None if device.type != 'cuda' else torch.cuda.max_memory_allocated(device)
    val_scores = [mse(p,validation['target']) for p in cp_val]
    selected = int(np.argmin(val_scores))
    diag_start = time.perf_counter()
    mechanism = {}
    journal['phase'] = 'training_only_diagnostics'
    for label,index in [('initial',0),('selected',selected),('final',len(cp_params)-1)]:
        with torch.no_grad():
            net.parameters_flat.copy_(tensor(cp_params[index],device))
        mechanism[label] = diagnostics(net,xt[:8],yt[:8],label,records)
    sync(device)
    diagnostic_seconds = time.perf_counter()-diag_start
    records.update(checkpoint_steps=np.asarray(CHECKPOINTS),checkpoint_parameters=np.asarray(cp_params),
        checkpoint_train_predictions=np.asarray(cp_train),checkpoint_validation_predictions=np.asarray(cp_val),
        checkpoint_train_features=np.asarray(cp_ft),checkpoint_validation_features=np.asarray(cp_fv),
        frozen_parameters=np.asarray(frozen_params),frozen_train_predictions=np.asarray(frozen_train),
        frozen_validation_predictions=np.asarray(frozen_val),training_preupdate_predictions=np.asarray(training_predictions),
        training_objectives=np.asarray(losses),gradient_block_norms=np.asarray(gradient_norms),
        readout_projection_norms=np.asarray(projection_norms))
    records.update(capture_trial(journal))
    np.savez_compressed(path,**records)
    hidden = slice(0,SLICES['readout'].start)
    return {'arm':arm,'seed':seed,'status':'complete','candidate_file':path.name,'sha256':digest(path),
        'selected_checkpoint_index':selected,'selected_step':CHECKPOINTS[selected],
        'selected_validation_mse':val_scores[selected],'all_checkpoint_validation_mse':val_scores,
        'selected_frozen_index':frozen_index,'selected_frozen_cap':CAPS[frozen_index],
        'frozen_head_grid':head_metadata,'gradient_block_names':list(gradient_names),
        'selected_hidden_change_norm':float(np.linalg.norm(cp_params[selected][hidden]-cp_params[0][hidden])),
        'final_hidden_change_norm':float(np.linalg.norm(cp_params[-1][hidden]-cp_params[0][hidden])),
        'mechanism_training_only':mechanism,
        'seconds':{'feature_generation':feature_seconds,'analytic_head_work':head_seconds,
                   'training_excluding_checkpoint_assessment':training_seconds,
                   'checkpoint_assessment':checkpoint_seconds,'training_mechanism_diagnostics':diagnostic_seconds,
                   'whole_trial':time.perf_counter()-start},'peak_cuda_allocated_bytes_during_training':peak_memory}


def run_fit(args):
    guard(args)
    marker = args.output/'FIT_ATTEMPT.json'
    if marker.exists():
        raise ValueError('fit already attempted in this directory; no silent retry')
    write_json(marker,{'phase':'fit','device':str(args.device),'torch':torch.__version__})
    start = time.perf_counter()
    results,files = [],[]
    for number,seed in enumerate(SEEDS):
        train,validation = population(seed+1000,128),population(seed+2000,64)
        for label,pop in [('training',train),('validation',validation)]:
            path = args.output/f'{label}_{seed}.npz'
            np.savez_compressed(path,**pop)
            files.append(path)
        order = ARMS[number:]+ARMS[:number]
        for arm in order:
            path = args.output/f'candidate_{seed}_{arm}.npz'
            attempt_start = time.perf_counter()
            journal = {}
            try:
                result = fit_one(arm,seed,train,validation,args.device,path,journal)
                files.append(path)
            except Exception as error:
                result = {'arm':arm,'seed':seed,'status':'failed','error':type(error).__name__+': '+str(error),
                          'seconds':time.perf_counter()-attempt_start,'phase':journal.get('phase'),
                          'attempted_update':journal.get('attempted_update',0)}
                failure_path = path.with_name('failed_'+path.name)
                try:
                    np.savez_compressed(failure_path,**capture_trial(journal))
                    files.append(failure_path)
                    result.update(partial_file=failure_path.name,partial_sha256=digest(failure_path))
                except Exception as capture_error:
                    # Device failures may make even a last-state transfer fail;
                    # retain the exact secondary failure, never claim recovery.
                    result['partial_capture_error'] = type(capture_error).__name__+': '+str(capture_error)
            results.append(result)
            write_json(args.output/'FIT_PROGRESS.json',{'attempts':results,'seconds':time.perf_counter()-start})
    # The fixed reference saturation grid contains no task data or learned field.
    net = OrbitNetwork('renewal_clock').to(args.device)
    with torch.no_grad():
        grid = torch.linspace(0,3.125,129,device=args.device).reshape(-1,1).expand(-1,4)
        f = net.reference_flow(grid)
        lag = net.reference_flow(torch.clamp(grid-net.delay,min=0.))
        path = args.output/'reference_saturation.npz'
        np.savez_compressed(path,clock=array(grid),refractory=array(f['refractory']),derivative=array(f['rate']-lag['rate']))
        files.append(path)
    report = {'attempts':results,'seconds':time.perf_counter()-start,'torch':torch.__version__,
              'device':str(args.device),'python':platform.python_version(),'numpy':np.__version__,
              'latent_training_count':128,'latent_validation_count':64,'all_9_complete':all(r['status']=='complete' for r in results)}
    write_json(args.output/'FIT.json',report)
    files.extend([args.output/'FIT.json',args.output/'QUALIFICATION.json',args.output/'SOURCE_SEAL.json'])
    write_json(args.output/'CANDIDATES_SEAL.json',{'files':{p.name:digest(p) for p in files},
        'evaluation_generated':False,'expected_fresh_seeds':list(TEST_SEEDS)})
    print(json.dumps({'fit_finished':True,'all_9_complete':report['all_9_complete']}),flush=True)


def checked_fit(args):
    guard(args)
    seal = json.loads((args.output/'CANDIDATES_SEAL.json').read_text())
    for name,value in seal['files'].items():
        if digest(args.output/name) != value:
            raise ValueError('candidate/data seal mismatch: '+name)
    return json.loads((args.output/'FIT.json').read_text())


def run_evaluate(args):
    fit_report = checked_fit(args)
    if not any(r['status']=='complete' for r in fit_report['attempts']):
        raise ValueError('no complete candidate; no held-out population generated')
    marker = args.output/'EVALUATION_ATTEMPT.json'
    if marker.exists():
        raise ValueError('evaluation already attempted; no reuse or reselection')
    write_json(marker,{'fresh_seeds':list(TEST_SEEDS),'selection_frozen':True})
    start = time.perf_counter()
    rows,files = [],[]
    for test_seed in TEST_SEEDS:
        pop = population(test_seed,256)
        path = args.output/f'evaluation_population_{test_seed}.npz'
        np.savez_compressed(path,**pop)
        files.append(path)
        transformed = views(pop,test_seed)
        view_path = args.output/f'evaluation_views_{test_seed}.npz'
        np.savez_compressed(view_path,**{condition+'__'+name:value
            for condition,(x,y,dt) in transformed.items()
            for name,value in [('inputs',x),('target',y),('dt',np.asarray(dt))]})
        files.append(view_path)
        for candidate in fit_report['attempts']:
            if candidate['status'] != 'complete':
                continue
            saved = np.load(args.output/candidate['candidate_file'],allow_pickle=False)
            for kind in ('joint','frozen'):
                net = OrbitNetwork(candidate['arm'],candidate['seed']).to(args.device)
                net.set_normalization(saved['center'],saved['scale'])
                params = (saved['checkpoint_parameters'][candidate['selected_checkpoint_index']] if kind=='joint'
                          else saved['frozen_parameters'][candidate['selected_frozen_index']])
                with torch.no_grad():
                    net.parameters_flat.copy_(tensor(params,args.device))
                archive = {}
                for condition,(x,y,dt) in transformed.items():
                    inputs = tensor(x,args.device)
                    net.validate_inputs(inputs,dt)
                    sync(args.device)
                    t0 = time.perf_counter()
                    with torch.no_grad():
                        result = net(inputs,dt=dt,validate=False)
                    sync(args.device)
                    elapsed = time.perf_counter()-t0
                    pred,features,state = array(result['prediction']),array(result['features']),array(result['final_state'])
                    if not all(np.isfinite(v).all() for v in (pred,features,state)):
                        raise ArithmeticError('nonfinite held-out result')
                    archive[condition+'__prediction'] = pred
                    archive[condition+'__features'] = features
                    archive[condition+'__final_state'] = state
                    archive[condition+'__target'] = y
                    row = {'population':test_seed,'seed':candidate['seed'],'arm':candidate['arm'],
                           'predictor':kind,'condition':condition,'mse':mse(pred,y),
                           'zero_mse':float(np.mean(y.astype(float)**2)),'seconds_resident_inference':elapsed,
                           'diagnostics_outside_inference_timer':True}
                    row['nmse'] = row['mse']/row['zero_mse']
                    if candidate['arm'] != 'tanh_rnn':
                        with torch.no_grad():
                            flow = net.reference_flow(result['final_state'][:,:4])
                        row['mass_error'] = float((flow['active']+flow['refractory']-1).abs().max().cpu())
                        row['probability_error'] = float(torch.maximum(torch.clamp(-flow['refractory'],min=0),torch.clamp(flow['refractory']-1,min=0)).max().cpu())
                        row['clock_range'] = [float(state[:,:4].min()),float(state[:,:4].max())]
                        row['auxiliary_abs_max'] = float(abs(state[:,4:]).max())
                    rows.append(row)
                    write_json(args.output/'EVALUATION_PROGRESS.json',{'completed_rows':rows,
                        'seconds_whole_phase':time.perf_counter()-start,'selection_changed':False})
                file = args.output/f'evaluation_{test_seed}_{candidate["seed"]}_{candidate["arm"]}_{kind}.npz'
                np.savez_compressed(file,**archive)
                files.append(file)
                print(json.dumps({'evaluated':file.name,'rows':len(rows)}),flush=True)
    report = {'rows':rows,'expected_rows_if_all_fit':216,'actual_rows':len(rows),
              'seconds_whole_phase_including_transfers_and_storage':time.perf_counter()-start,
              'files_sha256':{p.name:digest(p) for p in files},'selection_changed':False,
              'device':str(args.device),'torch':torch.__version__}
    write_json(args.output/'EVALUATION.json',report)


def run_verify(args):
    from archive_verify import verify
    report = verify(args.output,checked_fit(args),SEEDS,ARMS,CHECKPOINTS,CAPS,TEST_SEEDS)
    write_json(args.output/'VERIFICATION.json',report)
    print(json.dumps(report),flush=True)
    if not report['all_pass']:
        raise SystemExit(1)


def main():
    global OrbitNetwork,ARMS,SLICES,population,views,fit_head
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase',choices=('fit','evaluate','verify'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--renewal-root',type=Path,default=HERE.parent/'renewal_accelerator')
    parser.add_argument('--device',default='cpu')
    args = parser.parse_args()
    sys.path.insert(0,str(args.renewal_root.resolve()))
    from model import OrbitNetwork,ARMS,SLICES
    from data import population,views
    from analytic_head import fit as fit_head
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    args.device = torch.device(args.device)
    if args.device.type=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable')
    {'fit':run_fit,'evaluate':run_evaluate,'verify':run_verify}[args.phase](args)


if __name__ == '__main__':
    main()
