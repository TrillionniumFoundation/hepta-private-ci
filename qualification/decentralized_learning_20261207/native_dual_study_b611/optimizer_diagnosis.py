"""Same-objective native dual / actual CPU autograd diagnosis, no qualification."""
import argparse
import copy
import json
from pathlib import Path
import time
from exact_relation import check, Q
from map_qwen_features import quantize
from native_runs import execute, read, save, sha


def metrics(source, scores, targets):
    result={}
    for split in ['train','validation']:
        rows=source[split]; observed=[targets[row['id']] for row in rows]
        choices=[max(range(6),key=lambda a:values[a]) for values in scores[split]]
        assert len(choices)==len(rows)
        denied=[i for i,row in enumerate(observed) if row['is_denied_state']]
        result[split]=dict(rows=len(rows),
            teacher_agreement=sum(a==row['sampled_teacher_class_index'] for a,row in zip(choices,observed)),
            environment_correct=sum('ABCDEF'[a]==row['environment_oracle_metadata_only'] for a,row in zip(choices,observed)),
            denied_rows=len(denied),denied_errors=sum(choices[i]!=5 for i in denied),
            choices=choices,independent_generalization=False)
    return result


def readback_bp(theta, name, source, parent, parent_scores, targets, args, root):
    import numpy as np
    case=root/name;case.mkdir()
    array=theta.detach().contiguous().numpy().copy()
    assert array.shape==(1025,6) and array.dtype==np.float64 and np.isfinite(array).all()
    with (case/'PARAMETERS.npz').open('xb') as stream:np.savez(stream,parameters=array)
    mapped=copy.deepcopy(source);mapped['profile']='native-feature-map-only-v1'
    mapped['parent_action_weights_q24']=[quantize(v) for row in array[:-1].T for v in row]
    mapped['parent_action_bias_q24']=[quantize(v) for v in array[-1]]
    for split in ['train','validation']:
        for row in mapped[split]:del row['action']
    save(case/'INPUT.json',mapped)
    actual=execute(Path(args.binary),args.binary_pin,case/'INPUT.json',case/'native',case/'execution')
    assert actual['returncode']==0 and not actual['candidate_persisted']
    native=read(case/'native/MAP.json');candidate=read(case/'native/PARENT.json')
    comparison={**{'parent_'+s:parent_scores[s] for s in ['train','validation']},
                **{'candidate_'+s:native['parent_'+s] for s in ['train','validation']}}
    relation=check(source,parent,candidate,comparison,artifact_relation='standalone_parameter_readback')
    save(case/'EXACT_RELATION.json',relation)
    result=dict(method=name,parameters_sha256=sha(case/'PARAMETERS.npz'),relation=relation,
                metrics=metrics(source,{s:native['parent_'+s] for s in ['train','validation']},targets),
                actual_native_readback=actual,successor_or_model_update_lineage=False)
    return case,result


def main():
    p=argparse.ArgumentParser()
    for name in ['binary','binary-pin','protocol','mapping','targets','out']:p.add_argument('--'+name,required=True)
    args=p.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    protocol=read(args.protocol);assert protocol['profile']=='format-valid-35-observed-teacher-optimizer-diagnosis-v1'
    assert sha(args.targets)==protocol['observed_actions_sha256']
    assert sha(args.mapping)==protocol['mapped_input_sha256'] and sha(args.binary)==args.binary_pin
    exported=read(args.targets);mapped=read(args.mapping)
    assert exported['train_invalid_ids']==['teacher-train-17'] and not exported['native_fit_label_contract_available']
    assert exported['qualification_result_sha256']==protocol['qualification_result_sha256']
    targets={row['source_case_id']:row for row in exported['rows']};assert len(targets)==48
    source=copy.deepcopy(mapped);source['profile']='native-dual-head-study-v1'
    source['source_context']=json.dumps(dict(profile=protocol['profile'],targets_sha256=sha(args.targets),
                                           all_wrong_teacher_labels_retained=True),sort_keys=True)
    excluded=[]
    for split in ['train','validation']:
        selected=[]
        for row in source[split]:
            target=targets[row['id']];assert target['partition']==split
            if not target['strict_label_available']:
                excluded.append(target['id']);continue
            assert target['numeric_parity_qualified']
            row['action']=target['sampled_teacher_class_index'];assert type(row['action']) is int
            selected.append(row)
        source[split]=selected
    assert excluded==['teacher-train-17'] and len(source['train'])==35 and len(source['validation'])==12
    assert mapped['input_width']==1024 and mapped['action_width']==6
    save(out/'INTENT.json',dict(protocol=protocol,protocol_sha256=sha(args.protocol),
        excluded_original_invalid_ids=excluded,oracle_correctness_used_to_select_rows=False,
        original_36_row_contract_remains_failed=True,
        source_pins={name:sha(Path(__file__).with_name(name)) for name in
          ['optimizer_diagnosis.py','exact_relation.py','map_qwen_features.py','native_runs.py']},
        binary_sha256=args.binary_pin))
    import torch
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    z=torch.tensor([row['features_q24']+[Q] for row in source['train']],dtype=torch.float64)/Q
    y=torch.zeros((35,6),dtype=torch.float64)
    for i,row in enumerate(source['train']):y[i,row['action']]=1
    b0=torch.cat((torch.tensor(source['parent_action_weights_q24'],dtype=torch.float64).reshape(6,1024).T,
                  torch.tensor(source['parent_action_bias_q24'],dtype=torch.float64)[None,:]),dim=0)/Q
    summaries=[];total_backward=0
    save(out/'RUNTIME.json',dict(torch_version=torch.__version__,device='cpu',dtype='float64',
                                z_shape=list(z.shape),y_shape=list(y.shape),b0_shape=list(b0.shape)))
    for ridge in protocol['ridge_grid']:
        source['ridge']=ridge;root=out/('lambda-'+str(ridge));root.mkdir();save(root/'INPUT.json',source)
        execution=execute(Path(args.binary),args.binary_pin,root/'INPUT.json',root/'native',root/'native-execution')
        assert execution['returncode']==0
        native=read(root/'native/RESULT.json');parent=read(root/'native/PARENT.json')
        relation=check(source,parent,read(root/'native/CANDIDATE.json'),native)
        save(root/'NATIVE_EXACT_RELATION.json',relation)
        parent_scores={s:native['parent_'+s] for s in ['train','validation']}
        native_summary=dict(method='native_dual',ridge=ridge,backward_calls=0,relation=relation,
            metrics=metrics(source,{s:native['candidate_'+s] for s in ['train','validation']},targets),
            parent_metrics=metrics(source,parent_scores,targets),execution=execution,
            fit_elapsed_ns=native['fit_elapsed_nanos'],solver_elapsed_ns=native['solver_elapsed_nanos'],
            freeze_elapsed_ns=native['freeze_elapsed_nanos'],solver_payload_bytes=native['solver_payload_bytes_bound'],
            solver_multiply_adds=native['solver_multiply_adds'])
        save(root/'NATIVE_SUMMARY.json',native_summary);summaries.append(native_summary)

        def objective(theta):return (z@theta-y).square().sum()+ridge*(theta-b0).square().sum()
        setup=time.perf_counter_ns();theta=b0.clone().requires_grad_()
        lr=1.0/(2.0*(float(z.square().sum())+ridge))
        sgd=torch.optim.SGD([theta],lr=lr,momentum=protocol['sgd']['momentum'],nesterov=False)
        setup_ns=time.perf_counter_ns()-setup;compute_ns=0;compute_cpu_ns=0
        for step in range(1,protocol['sgd']['steps']+1):
            start=time.perf_counter_ns();cpu=time.process_time_ns()
            sgd.zero_grad(set_to_none=True);loss=objective(theta);loss.backward();sgd.step()
            compute_cpu_ns+=time.process_time_ns()-cpu;compute_ns+=time.perf_counter_ns()-start
            total_backward+=1
            if step in protocol['sgd']['checkpoints']:
                with torch.no_grad():continuous=float(objective(theta))
                case,result=readback_bp(theta,'sgd-'+str(step),source,parent,parent_scores,targets,args,root)
                result.update(ridge=ridge,backward_calls=step,optimizer_compute_ns=compute_ns,
                              optimizer_cpu_ns=compute_cpu_ns,optimizer_setup_ns=setup_ns,
                              lr=lr,continuous_float64_objective=continuous)
                save(case/'RESULT.json',result);summaries.append(result)
        setup=time.perf_counter_ns();theta=b0.clone().requires_grad_();lbfgs=torch.optim.LBFGS([theta],**protocol['lbfgs'])
        setup_ns=time.perf_counter_ns()-setup;calls=[0]
        def closure():
            lbfgs.zero_grad(set_to_none=True);loss=objective(theta);loss.backward();calls[0]+=1;return loss
        start=time.perf_counter_ns();cpu=time.process_time_ns();lbfgs.step(closure)
        compute_cpu_ns=time.process_time_ns()-cpu;compute_ns=time.perf_counter_ns()-start
        total_backward+=calls[0]
        with torch.no_grad():continuous=float(objective(theta))
        case,result=readback_bp(theta,'lbfgs',source,parent,parent_scores,targets,args,root)
        state=lbfgs.state[theta]
        result.update(ridge=ridge,backward_calls=calls[0],optimizer_compute_ns=compute_ns,
                      optimizer_cpu_ns=compute_cpu_ns,optimizer_setup_ns=setup_ns,
                      continuous_float64_objective=continuous,iterations=state['n_iter'],func_evals=state['func_evals'])
        save(case/'RESULT.json',result);summaries.append(result)
        print('completed lambda',ridge,'all six declared outputs',flush=True)
    result=dict(status='completed',rows=summaries,actual_native_fits=4,actual_bp_optimizer_paths=8,
                actual_native_parameter_readbacks=20,backward_calls=total_backward,
                original_36_row_contract_remains_failed=True,independent_generalization=False,
                fresh_evaluations=0,new_full_model_forwards=0,adoption=False,useful_work_qualified=False,
                best_lambda_or_checkpoint_selected=False,shared_teacher_cost_counted_once_seconds=777.468095)
    assert len(summaries)==24;save(out/'RESULT.json',result)


if __name__=='__main__':main()
