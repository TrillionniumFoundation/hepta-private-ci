"""Exactly one frozen persistent-context qualification, with partial evidence."""
import argparse
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

EXPECTED=dict(model_forward_entries=0,stem_forward_entries=0,
    input_projection_entries=56,input_projection_completed=56,head_entries=54,head_completed=54,
    block_entries=3870,block_completed=3870,decoder_entries=48,decoder_completed=48,
    completed_block_events=16200,completed_dense_macs=125575168,completed_output_tensor_bytes=3747840)

def resources():
    affinity=sorted(os.sched_getaffinity(0));space=list(resource.getrlimit(resource.RLIMIT_AS))
    lines=Path('/proc/self/cgroup').read_text().splitlines()
    found=[x.split('::',1)[1] for x in lines if x.startswith('0::')]
    if len(found)!=1:raise RuntimeError('one actual cgroup v2 membership')
    root=Path('/sys/fs/cgroup')/found[0].lstrip('/')
    memory=(root/'memory.max').read_text().strip();cpu=(root/'cpu.max').read_text().strip()
    own=str(os.getpid()) in (root/'cgroup.procs').read_text().split()
    if len(affinity)!=1 or space!=[17179869184]*2 or memory!='2147483648' or not own:
        raise RuntimeError('fixed one-affinity/AS16GiB/whole-tree2GiB contract not established')
    return dict(affinity=affinity,address_space=space,cgroup_path=str(root),memory_max=memory,cpu_max=cpu,own_pid_present=own)

def arguments():
    p=argparse.ArgumentParser()
    for name in ('repo','inputs','input-manifest-sha256','source-freeze','freeze-sha256',
                 'prior-inputs','dependency-manifest-sha256','output'):
        p.add_argument('--'+name,required=True)
    return p.parse_args()

def main():
    args=arguments();started=time.monotonic();os.umask(0o077)
    if Path(args.output).exists():raise ValueError('new qualification output directory required')
    signal.signal(signal.SIGALRM,lambda signum,frame:(_ for _ in ()).throw(TimeoutError('180-second complete qualification deadline')))
    signal.alarm(180)
    report=dict(schema='hepta.persistent-context-content-qualification.v1',passed=False,
        execution_complete=False,scientific_launches=1,training_updates=0,optimizer_steps=0,
        native_calls=0,modalities=[],private_outputs_are_not_public=True,quality_improvement_claim=False,
        two_separate_modality_laws=True,owner_or_native_memory_integration_claim=False)
    evidence=meter=loaded=None;before=None;prior=None;restore_records=[];primary=None
    try:
        report['resources']=resources()
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from context_io import ContextEvidence, source_snapshot, snapshot, snapshot_equal, restore, all_parameters
        from context_meter import ContextMeter
        from context_common import functional
        from context_gradients import run_gradients
        from context_rejections import run_rejections
        from context_stream import ContextHead
        from context_dependencies import verify_dependencies
        from model_data import inputs, unchanged_inputs, batch, module_types, construct
        from qualified_implicit_ndu import Trace
        evidence=ContextEvidence(args.output);evidence.started=started;evidence.deadline=started+180
        evidence.source_freeze_sha256=args.freeze_sha256
        evidence.trace=Trace(maximum_calls=64)
        start=time.monotonic()
        before=source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
        prior=verify_dependencies(args.prior_inputs,args.dependency_manifest_sha256)
        if args.input_manifest_sha256!=prior['input_manifest_sha256']:raise ValueError('same original four training examples')
        loaded=inputs(args.inputs,args.input_manifest_sha256)
        evidence.input_files=loaded['before']
        modules,types=module_types(args.repo)
        evidence.host_phases['source_input_prior_import_seconds']=time.monotonic()-start
        report.update(source_before=before,prior_before=prior,input_before=loaded['before'],
            source_freeze_sha256=args.freeze_sha256,input_manifest_sha256=args.input_manifest_sha256,
            dependency_manifest_sha256=args.dependency_manifest_sha256,
            environment=dict(python=sys.version,torch=torch.__version__,torch_git=getattr(torch.version,'git_version',None),
                torch_build=torch.__config__.show(),threads=torch.get_num_threads(),interop=torch.get_num_interop_threads()))
        meter=ContextMeter(evidence);evidence.meter=meter
        for kind,seed in (('image',3301),('speech',3302)):
            evidence.emit(kind+'.setup.enter');start=time.monotonic()
            model,metadata=construct(kind,loaded,modules,types);head=ContextHead(kind,seed).eval()
            original=snapshot(model,head);restore_records.append((model,head,original))
            source,target,lengths=batch(kind,loaded)
            actual_parameters=sum(p.numel() for n,p in all_parameters(model,head))
            active_parameters=sum(p.numel() for n,p in all_parameters(model,head) if p.requires_grad)
            expected_parameters=(97296,95184) if kind=='image' else (350592,348480)
            if (actual_parameters,active_parameters)!=expected_parameters:raise ValueError('original plus context parameter count')
            meta=dict(kind=kind,passed=False,original_model=metadata,context_seed=seed,
                allocated_parameters=actual_parameters,active_parameters=active_parameters,
                allocated_parameter_tensor_bytes=sum(p.numel()*p.element_size() for n,p in all_parameters(model,head)),
                original_plus_context_parameters_unchanged=None)
            report['modalities'].append(meta);evidence.live['current_modality']=meta
            meta['original_parameters_artifact']=evidence.save_tensors(kind+'.baseline_parameters.pt',original)
            evidence.host_phases[kind+'_model_head_setup_seconds']=time.monotonic()-start
            meter.attach(kind,model,head)
            start=time.monotonic();meta['functional']=functional(kind,model,head,source,lengths,evidence)
            evidence.host_phases[kind+'_functional_inclusive_seconds']=time.monotonic()-start
            start=time.monotonic();meta['gradients']=run_gradients(kind,model,head,source,target,lengths,evidence)
            evidence.host_phases[kind+'_gradient_qualification_inclusive_seconds']=time.monotonic()-start
            start=time.monotonic();meta['rejections']=run_rejections(kind,model,head,source,lengths,evidence)
            evidence.host_phases[kind+'_rejection_qualification_inclusive_seconds']=time.monotonic()-start
            meta['original_plus_context_parameters_unchanged']=snapshot_equal(model,head,original)
            if not meta['original_plus_context_parameters_unchanged']:raise AssertionError('all-state final restoration')
            meta['passed']=all(meta[k]['passed'] for k in ('functional','gradients','rejections'))
            evidence.completed.append(kind);meter.detach()
            evidence.emit(kind+'.complete',dict(passed=meta['passed']))

        traces=evidence.trace.records
        forwards=[x for x in traces if x['phase']=='forward'];backwards=[x for x in traces if x['phase']=='backward']
        report.update(actual_forward_counts=meter.totals(),expected_forward_counts=EXPECTED,
            forward_counts_match=meter.totals()==EXPECTED,implicit_forward_calls=len(forwards),
            implicit_backward_calls=len(backwards),explicit_chain_backward_calls=evidence.explicit_chain_backward_calls,
            scalar_iterations=sum(x['scalar_iterations'] for x in forwards),private_tensor_files=dict(evidence.private_files),
            fixed_fd_pairs=sum(len(m['gradients']['finite_differences']) for m in report['modalities']),
            fixed_interface_rejections=sum(len(m['rejections']['records']) for m in report['modalities']),
            terminal_extra_advance_guards=2,host_phases=evidence.host_phases,
            weak_signal_observed=any(m['gradients']['weak_or_zero_retained'] for m in report['modalities']),
            completed_modalities=list(evidence.completed),execution_complete=True)
        report['scalar_and_call_budget_match']=(len(forwards)==38 and len(backwards)==2
            and evidence.explicit_chain_backward_calls==2 and report['scalar_iterations']==3040
            and all(x['status']=='SUCCEEDED' for x in traces) and report['fixed_fd_pairs']==16
            and report['fixed_interface_rejections']==45 and len(evidence.private_files)==48)
        expected_by_kind={'image':(1179,4932,31711232,602112),'speech':(2691,11268,93863936,3145728)}
        report['per_modality_cost_match']=all(
            tuple(meter.by_kind[k][x] for x in ('block_completed','completed_block_events','completed_dense_macs','completed_output_tensor_bytes'))==v
            and all(meter.by_kind[k][x]==28 for x in ('input_projection_entries','input_projection_completed'))
            and all(meter.by_kind[k][x]==27 for x in ('head_entries','head_completed'))
            and meter.by_kind[k]['decoder_completed']==24 for k,v in expected_by_kind.items())
        report['observed_hook_rows']=meter.snapshot()
        report['episode_evidence']=evidence.write_json('EPISODES.json',dict(
            episodes=evidence.episode_traces,internal_trace_excludes_pre_poison_and_trace_cap_refusals=True,
            external_refusal_attempts_reported_separately=True))
        report['implicit_trace_evidence']=evidence.write_json('IMPLICIT_TRACE.json',traces)
        report['functional_passed']=all(m['functional']['passed'] for m in report['modalities'])
        report['explicit_chain_passed']=all(m['gradients']['chain']['passed'] for m in report['modalities'])
        report['fixed_direction_signal_and_accuracy_passed']=all(m['gradients']['passed'] for m in report['modalities'])
        report['rejection_and_poison_passed']=all(m['rejections']['passed'] for m in report['modalities'])
        report['passed']=(report['forward_counts_match'] and report['per_modality_cost_match']
            and report['scalar_and_call_budget_match'] and all(m['passed'] for m in report['modalities']))
    except BaseException as error:
        primary=error;report.update(passed=False,error_type=type(error).__name__,error=str(error)[:1024],traceback=traceback.format_exc()[-8192:])
        if evidence is not None:evidence.preserve_failure(error)
    finally:
        signal.alarm(0)
        if evidence is not None:
            for model,head,saved in restore_records:
                try:
                    restore(model,head,saved)
                    if not snapshot_equal(model,head,saved):raise AssertionError('final parameter/flag/RNG restoration')
                except BaseException as error:
                    report['passed']=False;evidence.retention_errors.append(dict(phase='entry_restore',type=type(error).__name__,error=str(error)[:512]))
            try:
                if meter is not None:meter.detach();report['observed_hook_rows']=meter.snapshot()
                if before is not None:
                    report['source_after']=source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
                    report['sources_unchanged']=report['source_after']==before
                    report['passed']=report['passed'] and report['sources_unchanged']
                if loaded is not None:
                    report['inputs_unchanged']=unchanged_inputs(loaded)
                    report['input_after']=loaded['before']
                    report['passed']=report['passed'] and report['inputs_unchanged']
                if prior is not None:
                    report['prior_after']=verify_dependencies(args.prior_inputs,args.dependency_manifest_sha256)
                    report['priors_unchanged']=report['prior_after']==prior
                    report['passed']=report['passed'] and report['priors_unchanged']
                report.update(private_tensor_files=dict(evidence.private_files),retention_errors=evidence.retention_errors,
                    elapsed_seconds=time.monotonic()-started,peak_self_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    current_evidence=evidence.snapshot(),host_phases=evidence.host_phases,
                    full_network_contraction_claim=False,information_recoverability_lower_bound_claim=False,
                    artifact_caps_are_route_specific_and_not_bypassable=True,
                    dense_MAC_excludes_backward_scalar_nonlinear_and_host_work=True)
                report['passed']=report['passed'] and not evidence.retention_errors
                evidence.write_json('QUALIFICATION.json',report)
            except BaseException as error:
                report['passed']=False;evidence.preserve_failure(error)
                print(json.dumps(dict(artifact_error_type=type(error).__name__,artifact_error=str(error)[:512])))
        else:
            target=Path(args.output)
            if not target.exists():target.mkdir(parents=True,mode=0o700)
            with (target/'BOOTSTRAP_FAILURE.json').open('x') as f:
                json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:report.get(k) for k in ('passed','execution_complete','forward_counts_match',
        'explicit_chain_passed','fixed_direction_signal_and_accuracy_passed','weak_signal_observed','error')}))
    return 0 if report['passed'] else 1

if __name__=='__main__':
    raise SystemExit(main())
