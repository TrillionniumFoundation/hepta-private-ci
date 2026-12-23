"""Explicit new proposal worker; retain complete originals under unchanged native limits."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import bank_archive as bank
import cloud_contract as contract
import identity_retention as retention
import proposal_binding as proposal
from zip_volumes import VolumeSink, canonical, pack_directory

TOTAL_CAP = 96*1024**2
SMALL_CAP = 65536


def small(path, value):
    body = canonical(value)
    if len(body) > SMALL_CAP:
        raise ValueError('Small transport receipt cap exceeded')
    bank.put(path, body)
    return dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())


def capture_identity(destination, details, root, identities, entry, bank_root, boot, config, inputs):
    destination['source_files'] = {}
    retention.source_snapshot(root,identities,destination['source_files'],details)
    body = bank.read(Path(entry),262144)
    destination['entry_source'] = dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
    destination['bank_files'] = {}
    bank.validate(bank_root,observed=destination['bank_files'],details=details)
    boot.verify(root/'core',config['core_manifest_sha256'])
    destination['core_manifest_sha256'] = config['core_manifest_sha256']
    destination['environment'] = contract.import_environment(config['environment'])
    destination['private_inputs'] = {}
    proposal.private_input_snapshot(inputs,config,destination['private_inputs'])
    proposal.validate_sources(root,config,identities)
    destination['proposal_source_manifest_sha256'] = config['proposal_source_manifest_sha256']


def main(config, source_root, entry_source, started, source_identities):
    work = Path.cwd().resolve()
    source_root = Path(source_root)
    raw_root = work/'scientific-originals'
    report = dict(schema='natural-proposal-private-worker-v1', completed=False,
        foundation_encoder_loaded=False, encoder_forward_calls=0,
        population_improvement_claimed=False, deployment_accepted=False,
        original_scientific_run_function_unchanged=False,
        original_actual_generator_source_unchanged=True,
        scientific_worker='proposal_worker.run',scientific_store_selected_by_mode=True)
    progress = dict(stage='private600-admission',pending=None,actual_trees=0,actual_batches=0)
    status = dict(schema='natural-proposal-private600-transport-status-v1', science_completed=False,
        transport_complete=False, hold_runtime=True, full_exception_capture_complete=True,
        full_terminal_collection_and_after_attestation_pending=True,
        automatic_release_authorized=False, public_scientific_output_publication_authorized=False)
    store, modules, sink, failure, boot, inputs = None, None, None, None, None, None
    extracted_bank_ready, identity_complete, entry_sha, proof_item = False, False, None, None
    proof = dict(schema='natural-proposal-private600-identity-proof-v1', status='not_started',
        before_complete=False, after_complete=False, before={}, after={},
        before_details={}, after_details={}, admission_observations=dict(files={},details={}))
    source_root = source_root.resolve()
    def failed(error, stage):
        nonlocal failure
        failure = failure or error
        try:
            retention.log_full_exception(error)
        except BaseException as capture_error:
            status['full_exception_capture_complete'] = False
            status['exception_capture_error'] = dict(type=type(capture_error).__name__,
                                                     message=str(capture_error)[:1024])
        report.setdefault('failures',[]).append(dict(stage=stage,type=type(error).__name__,
            message=str(error)[:2048],summary_traceback=traceback.format_exc()[-16384:]))
    try:
        # These predeclared zero files are real placeholders, never data claims.
        sink = VolumeSink(work)
        inputs, observed = contract.resource_guard(work,entry_source,config)
        report['resources'], entry_sha = observed, observed['source_sha256']
        admission = proof['admission_observations']
        retention.source_snapshot(source_root,source_identities,admission['files'],admission['details'])
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(source_root/'core'))
        sys.path.insert(0,str(source_root/'proposal'))
        proposal.validate_sources(source_root,config,source_identities)
        boot = importlib.import_module('source_bootstrap')
        core = source_root/'core'
        manifest = boot.verify(core,config['core_manifest_sha256'])
        if manifest['environment'] != {k:config['environment'][k] for k in ('python','packages')}:
            raise ValueError('Core environment manifest differs from qualified v2 binding')
        from proposal_store import Store, QualificationStore
        remaining = config['cooperative_seconds']-(time.monotonic()-started)
        store_type = QualificationStore if config['mode'] == 'qualify-only' else Store
        store = store_type(raw_root,remaining)
        def expired(_signum,_frame):
            raise TimeoutError('Cooperative scientific wall/CPU deadline')
        signal.signal(signal.SIGALRM,expired)
        signal.signal(signal.SIGXCPU,expired)
        signal.setitimer(signal.ITIMER_REAL,max(0.001,remaining))
        for name in sorted(source_identities):
            store.write('evidence/source/'+name,bank.read(source_root/name,262144),262144)
        store.write('evidence/source/ENTRY.py',bank.read(Path(entry_source),262144),262144)
        store.json('evidence/execution_binding.json',config,65536)
        store.json('evidence/source_identities.json',source_identities,65536)
        progress['stage'] = 'hash-only-full-bank-admission'
        admitted = bank.extract(inputs/'natural-bank.zip',config['bank_input'],work/'bank')
        extracted_bank_ready = True
        store.json('evidence/full_bank_hash_admission.json',admitted,65536)
        if config['mode'] == 'capability-train':
            progress['stage'] = 'external-independent-loss-admission'
            raw = bank.read(inputs/'loss-qualification.json',16384)
            numerical = bank.read(source_root/'proposal'/'NUMERICAL_QUALIFICATION_PROTOCOL.json',65536)
            admitted_loss = proposal.verify_loss_admission(raw,config,numerical)
            store.write('evidence/loss_qualification.original.json',raw,16384)
            report['external_loss_admission'] = dict(
                input_identity=config['loss_qualification_input'],
                independent_audit=admitted_loss['independent_audit'],
                original_archive=admitted_loss['original_archive'],
                science_replayed_by_worker=False,verified_against_complete_source_bindings=True)
        else:
            report['external_loss_admission'] = None
        progress['stage'] = 'qualified-actual-imports'
        environment = contract.import_environment(config['environment'])
        modules, engine, scientific_environment = boot.load(core,manifest)
        if scientific_environment['module_entry_identities'] != environment['module_entry_identities']:
            raise ValueError('Module identity changed during scientific bootstrap')
        store.json('environment.json',dict(qualified=environment,scientific=scientific_environment),65536)
        worker = importlib.import_module('proposal_worker')
        progress['stage'] = 'before-science-complete-identity-snapshot'
        capture_identity(proof['before'],proof['before_details'],source_root,source_identities,
                         entry_source,work/'bank',boot,config,inputs)
        proof['before_complete'] = True
        proof['before_sha256'] = retention.digest(proof['before'])
        proof['status'] = 'science_pending_postcheck'
        store.json('identity_before.json',dict(snapshot=proof['before'],details=proof['before_details'],
            sha256=proof['before_sha256']),262144)
        binding = dict(schema='natural-proposal-private600-run-call-v1',mode=config['mode'],
            arm=config['arm'],bank_root=str(work/'bank'),
            expected_initial_sha256=config['expected_initial_sha256'],
            expected_base_sha256=config['expected_base_sha256'])
        report.update(mode=config['mode'],arm=config['arm'],
            source_manifest_sha256=config['core_manifest_sha256'],
            qualification=config['environment']['qualification'],
            proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
            proposal_protocol_sha256=config['proposal_protocol_sha256'],
            numerical_protocol_sha256=config['numerical_protocol_sha256'],
            independent_reader_manifest_sha256=config['independent_reader_manifest_sha256'])
        worker.run(binding,modules,engine,store,report,progress)
        status['scientific_function_returned'] = True
    except BaseException as error:
        failed(error,progress['stage'])
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        # Keep the native hard CPU/wall limits. Soft CPU exhaustion gets a
        # bounded finalization attempt; no child/process limits are increased.
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        scientific_last_stage = progress['stage']
        if boot is not None and extracted_bank_ready:
            try:
                progress['stage'] = 'after-science-complete-identity-snapshot'
                def capture_after(destination,details):
                    capture_identity(destination,details,source_root,source_identities,
                                     entry_source,work/'bank',boot,config,inputs)
                identity_complete = retention.postcheck(proof,capture_after,source_identities,config,entry_sha)
            except BaseException as error:
                proof['status'] = 'failed'
                proof['failure_type'] = type(error).__name__
                failed(error,'post-science-identity-check')
        else:
            proof['status'] = 'incomplete_admission'
        for label in ('before','after'):
            proof[label+'_sha256'] = retention.digest(proof[label])
        report['completed'] = bool(status.get('scientific_function_returned') and
                                   identity_complete and failure is None)
        status['science_completed'] = report['completed']
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report.update(last_stage=scientific_last_stage,actual_trees=progress['actual_trees'],
            actual_batches=progress['actual_batches'],whole_scientific_seconds=time.monotonic()-started,
            process_CPU_seconds=usage.ru_utime+usage.ru_stime,
            process_CPU_measurement='RUSAGE_SELF cumulative without subtraction of baseline',
            RSS_high_water_bytes=usage.ru_maxrss*1024)
        try:
            if store is not None:
                proof_item = store.json('identity_checks.json',proof,262144,final=True)
                if modules is not None and progress['pending']:
                    store.json('failure_partial_tree.json',
                        modules['tree_records'].partial_record(progress['pending']),131072,final=True)
                opened = progress.get('bank')
                if opened is not None:
                    store.json('input_accesses.json',dict(records=opened.access_log,
                        identities=opened.identities),65536,final=True)
                store.finish(report)
            else:
                raw_root.mkdir(mode=0o700,exist_ok=False)
                bank.put(raw_root/'preflight_failure.json',canonical(report))
                body = canonical(proof)
                if len(body)>262144:
                    raise ValueError('Partial identity proof cap exceeded')
                bank.put(raw_root/'identity_checks.json',body)
                proof_item = dict(name='identity_checks.json',bytes=len(body),
                                  sha256=hashlib.sha256(body).hexdigest())
        except BaseException as error:
            failed(error,'raw-finalization')
            status['raw_finalization_failure'] = dict(type=type(error).__name__,message=str(error)[:1024])
        try:
            if sink is None:
                raise ValueError('Volume allocation did not complete; retain owned runtime')
            packing_started = time.monotonic()
            packed = pack_directory(raw_root,sink)
            sink.close()
            volumes = sink.describe()
            index = dict(schema='natural-proposal-private600-volume-index-v1',archive_complete=True,
                scientific_completed=report['completed'],**packed,**volumes,
                source_sha256=hashlib.sha256(Path(entry_source).read_bytes()).hexdigest(),
                private_scientific_output=True,original_directory_removed=False,
                native_logs_not_embedded=True,after_native_input_attestation_pending=True)
            index_identity = small(work/'natural-volume-index.json',index)
            logs = contract.provider_log_sizes(work)
            # Reserve both complete native receipts and the final status. The
            # final gate rechecks actual logs after the entire process stops.
            conservative_total = volumes['archive_bytes']+sum(logs.values())+index_identity['bytes']+3*SMALL_CAP
            if conservative_total > TOTAL_CAP:
                raise ValueError('Observed archive/log/receipt total exceeds 96 MiB; retain originals')
            status.update(transport_complete=True,archive_sha256=volumes['archive_sha256'],
                archive_bytes=volumes['archive_bytes'],volume_index=index_identity,
                observed_provider_log_sizes=logs,conservative_observed_total_bytes=conservative_total,
                total_budget_bytes=TOTAL_CAP,packing_seconds=time.monotonic()-packing_started,
                used_parts=volumes['used_parts'],empty_placeholders=volumes['empty_placeholders'])
        except BaseException as error:
            failed(error,'archive-pack-describe-or-budget')
            status['transport_failure'] = dict(type=type(error).__name__,message=str(error)[:1024])
            if sink is not None:
                try:
                    sink.close()
                except BaseException as close_error:
                    failed(close_error,'volume-close')
        try:
            print(json.dumps(dict(schema='natural-proposal-private600-exit-v1',
                completed=report['completed'] and status['transport_complete'] and failure is None,
                worker_exit_code=1 if failure is not None else 0,
                final_terminal_artifact_gate_required=True),sort_keys=True),flush=True)
        except BaseException as error:
            failed(error,'final-provider-stdout')
        status.update(worker_exit_code=1 if failure is not None else 0,
            last_scientific_stage=scientific_last_stage,whole_source_seconds=time.monotonic()-started,
            scientific_report_completed=report['completed'],identity_checks_status=proof['status'],
            identity_proof=proof_item,
            hold_runtime=not (identity_complete and status['full_exception_capture_complete']
                and status['transport_complete'] and 'raw_finalization_failure' not in status))
        try:
            small(work/'natural-transport-status.json',status)
        except BaseException as error:
            failed(error,'transport-status-write')
    return 1 if failure is not None else 0
