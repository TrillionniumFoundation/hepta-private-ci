"""Mocked whole-reader control flow; no natural bank, model or numerical replay."""
from fractions import Fraction as F
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import time
import traceback
import types
from unittest.mock import patch

import audit_natural as driver


class BundleFixture:
    def __init__(self, mode, extra=False):
        names = ['ARTIFACT_MANIFEST.json','verification.json','objects/synthetic.dat']
        if mode == 'train':
            names.append('fixed_generator_oracle.json')
        if extra:
            names.append('unexpected-metadata.json')
        self.files = {name:dict(name=name,bytes=1,sha256='a'*64) for name in names}
        self.read_names, self.before, self.original_bytes = set(), (0,0,0,0,123,0,0), len(names)
        self.closed, self.checked_closed = False, False

    def complete_manifest(self):
        self.read_names.update(('ARTIFACT_MANIFEST.json','verification.json'))
        return dict(completed=True)

    def read(self, name):
        self.read_names.add(name)
        return b'x'

    def close(self):
        self.closed = True

    def close_checked(self):
        self.checked_closed = True


def scenario(mode='train', extra=False, source_changed=False, unmatched_object=False,
             prior_gate_failure=False, illegal_pilot_oracle=False):
    bundle, calls = BundleFixture(mode,extra), []
    if illegal_pilot_oracle:
        bundle.files['fixed_generator_oracle.json']=dict(name='fixed_generator_oracle.json',bytes=1,sha256='a'*64)
    bank_module = types.ModuleType('audit_bank')
    class Bank:
        def __init__(self, root, mode):
            assert root == Path('/synthetic-bank')
            calls.append(('bank-admit',mode))
        def postcheck(self):
            calls.append(('bank-postcheck',))
    bank_module.BankAudit = Bank
    execution = types.ModuleType('audit_execution')
    def execute(*_args):
        calls.append(('execution-binding',))
        return dict(passed=True,mocked_kernel=True)
    execution.verify_execution = execute
    schedule = types.ModuleType('audit_schedule')
    def schedule_check(received, _report, config, _bank):
        assert received is bundle and config['mode']==mode
        calls.append(('schedule',mode))
        if prior_gate_failure:
            raise ValueError('Synthetic earlier retained-chain failure')
        bundle.read('objects/synthetic.dat')
        return dict(batches=[dict(passed=True,prefix='eval_final',trees=8,atom_count=584,total_count=8192,
            original_endpoints=dict(lower=['0','1'],upper=['1','1']),context_indices=list(range(8)),
            tree_json_identities=[dict(bytes=1,sha256='a'*64)]*8)],
            original_payload_names=[] if unmatched_object else ['objects/synthetic.dat'])
    schedule.verify_pilot = schedule_check
    schedule.verify_training = schedule_check
    oracle = types.ModuleType('audit_oracle')
    def verify_oracle(read, validated, prefix):
        calls.append(('oracle',prefix))
        assert prefix=='eval_final' and validated['prefix']==prefix
        assert validated['original_endpoints']==dict(lower=['0','1'],upper=['1','1'])
        assert len(validated['tree_json_identities'])==8 and validated['context_indices']==list(range(8))
        read('fixed_generator_oracle.json')
        return dict(passed=True,mocked_numeric_oracle=True)
    oracle.verify_oracle = verify_oracle
    external = {Path('/synthetic-config'):b'config',Path('/synthetic-build'):b'build'}
    admissions = []
    def source_admission(expected):
        assert expected == 'c'*64
        admissions.append(expected)
        return dict(source='changed' if source_changed and len(admissions)>1 else 'same')
    args = types.SimpleNamespace(source_manifest_sha256='c'*64,config=Path('/synthetic-config'),
        build_receipt=Path('/synthetic-build'),archive=Path('/synthetic-archive'),archive_sha256='a'*64,
        build_receipt_sha256='b'*64,bank_root=Path('/synthetic-bank'))
    config = dict(mode=mode,arm='phase_trainable')
    progress = {}
    modules = dict(audit_bank=bank_module,audit_execution=execution,audit_schedule=schedule,audit_oracle=oracle)
    def run():
        with patch.dict(sys.modules,modules),patch.object(driver,'source_admission',source_admission), \
             patch.object(driver,'Bundle',lambda *_args:bundle), \
             patch.object(driver,'original_file',lambda name,_cap:external[name]), \
             patch.object(driver,'verify_source_binding',lambda *_args:(config,dict(entry_sha256='d'*64))):
            return driver.run(args,progress)
    return run,bundle,calls,admissions,progress


def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('Malformed synthetic full-reader control flow was accepted')


def checks(rows):
    def passed(name):
        rows.append(dict(case=name,passed=True))
    run,bundle,calls,admissions,progress = scenario()
    result = run()
    assert result['passed'] and result['original_archive_bytes']==123
    assert bundle.checked_closed and not bundle.closed and len(admissions)==2
    assert calls==[('execution-binding',),('bank-admit','train'),('schedule','train'),
                  ('oracle','eval_final'),('bank-postcheck',)]
    assert progress['stage']=='complete' and result['schedule']['fixed_generator_oracle']['passed']
    passed('training_driver_order_and_serialized_batch_oracle_interface')
    run,bundle,calls,admissions,_ = scenario('pilot')
    assert run()['passed'] and len(admissions)==2 and bundle.checked_closed
    assert calls==[('execution-binding',),('bank-admit','pilot'),('schedule','pilot'),('bank-postcheck',)]
    passed('pilot_never_calls_eval_oracle_and_still_postchecks_bank_and_reader')
    run,bundle,calls,_,_ = scenario(extra=True)
    rejected(run)
    assert bundle.closed and not bundle.checked_closed and ('bank-postcheck',) not in calls
    passed('unread_original_member_prevents_success_and_closes_archive')
    run,bundle,_,_,_ = scenario(unmatched_object=True)
    rejected(run)
    assert bundle.closed
    passed('unaccounted_actual_media_object_prevents_success')
    run,bundle,calls,_,_ = scenario(prior_gate_failure=True)
    rejected(run)
    assert bundle.closed and not any(row[0]=='oracle' for row in calls)
    passed('earlier_schedule_failure_cannot_run_oracle_or_publish_success')
    run,bundle,calls,_,_ = scenario(source_changed=True)
    rejected(run)
    assert bundle.closed and ('bank-postcheck',) in calls and not bundle.checked_closed
    passed('reader_source_change_on_final_identity_check_prevents_success')
    run,bundle,calls,_,_ = scenario('pilot',illegal_pilot_oracle=True)
    rejected(run)
    assert bundle.closed and not any(row[0]=='oracle' for row in calls)
    passed('pilot_with_retained_posttraining_oracle_is_rejected')
    assert driver.serial(dict(a=F(-1,8),b=(F(3,7),))) == dict(a=['-1','8'],b=[['3','7']])
    passed('recursive_fraction_serialization_preserves_exact_sign_and_denominator')
    with tempfile.TemporaryDirectory(prefix='natural-reader-interface-') as temporary:
        root=Path(temporary).resolve()
        bank=root/'synthetic-bank';bank.mkdir()
        marker=bank/'NOT_A_NATURAL_BANK.txt';marker.write_bytes(b'Only a synthetic read-only path marker.\n')
        before=marker.read_bytes()
        for location in (bank/'audit-output',bank):
            args=types.SimpleNamespace(output=location,bank_root=bank)
            rejected(lambda:driver.prepare_output(args))
            assert sorted(p.name for p in bank.iterdir())==[marker.name] and marker.read_bytes()==before
        passed('bank_internal_and_bank_root_outputs_rejected_before_any_bank_change')
        alias=root/'bank-alias';alias.symlink_to(bank,target_is_directory=True)
        args=types.SimpleNamespace(output=alias/'audit-output',bank_root=bank)
        rejected(lambda:driver.prepare_output(args))
        assert sorted(p.name for p in bank.iterdir())==[marker.name] and marker.read_bytes()==before
        passed('symlink_parent_output_rejected_before_any_bank_change')
        outside=root/'new-private-audit'
        args=types.SimpleNamespace(output=outside,bank_root=bank)
        driver.prepare_output(args)
        assert outside.is_dir() and stat.S_IMODE(outside.stat().st_mode)==0o700 and not list(outside.iterdir())
        (outside/'old-receipt').write_bytes(b'preserved')
        rejected(lambda:driver.prepare_output(args))
        assert (outside/'old-receipt').read_bytes()==b'preserved'
        passed('new_outside_private_directory_accepts_and_existing_receipt_directory_rejects')
        long_message='BEGIN_FULL_MESSAGE:'+('synthetic-long-error-'*1800)+':END_FULL_MESSAGE'
        nested=ValueError('DEEPEST_RETAINED_ERROR')
        for index in range(12):
            nested=ExceptionGroup('nested-%d'%index,[nested])
        error=ExceptionGroup('full independent reader failure',
            [ValueError('RETAINED_CHILD_%02d'%index) for index in range(20)]
            +[ValueError(long_message),nested])
        output=root/'failed-private-audit'
        argv=['audit_natural.py','--archive',str(root/'no-real-archive.zip'),'--bank-root',str(bank),
            '--config',str(root/'no-real-config'),'--build-receipt',str(root/'no-real-build'),
            '--output',str(output),'--archive-sha256','a'*64,'--build-receipt-sha256','b'*64,
            '--source-manifest-sha256','c'*64]
        with patch.object(sys,'argv',argv),patch.object(driver,'run',side_effect=error),redirect_stdout(io.StringIO()):
            assert driver.main()==1
        full=(output/'FAILURE_TRACEBACK.private.txt').read_text()
        assert long_message in full and 'DEEPEST_RETAINED_ERROR' in full
        assert all('RETAINED_CHILD_%02d'%index in full for index in range(20))
        result=json.loads((output/'AUDIT_RESULT.private.json').read_bytes())
        assert result['passed'] is False and result['scientific_reexecution'] is False
        assert all(stat.S_IMODE(path.stat().st_mode)==0o600 for path in output.iterdir())
        assert sorted(p.name for p in bank.iterdir())==[marker.name] and marker.read_bytes()==before
        passed('original_full_long_exception_and_wide_deep_group_retained_in_private_failure_files')
    assert not any(name in sys.modules for name in ('torch','numpy','scipy','mpmath','model_bridge','run_worker'))
    passed('no_producer_or_scientific_library_imports_or_real_input_reads')


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    target=Path(parser.parse_args().output)
    if target.exists():
        raise FileExistsError('Preserve every prior driver interface qualification receipt')
    root=Path(__file__).resolve().parent
    names=('qualify_driver_interfaces.py','audit_natural.py','audit_bundle.py')
    original={name:(root/name).read_bytes() for name in names}
    started,rows,error=time.monotonic(),[],None
    try:
        checks(rows)
        assert all((root/name).read_bytes()==raw for name,raw in original.items())
    except BaseException as caught:
        error=dict(type=type(caught).__name__,message=str(caught),
            frames=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                    for f in traceback.extract_tb(caught.__traceback__)])
    report=dict(schema='natural-phase-independent-driver-interface-qualification-v1',passed=error is None,
        checks=len(rows),results=rows,error=error,elapsed_seconds=time.monotonic()-started,
        sources={name:dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()) for name,raw in original.items()},
        mocked_kernels=['archive/source admission','execution identity','bank','schedule numerical audit','oracle'],
        actual_kernels=['complete driver orchestration','all-member and media coverage','final reader checks',
                        'exception close','exact recursive Fraction serialization','read-only output boundary',
                        'complete private failure traceback and create-only receipts'],
        natural_bank_or_outputs_read=False,producer_or_ML_imported=False,
        scope='Whole-reader control-flow interfaces only; no independent media, parameter, physics or model replay.')
    with target.open('x') as handle:
        json.dump(report,handle,sort_keys=True,indent=2);handle.write('\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','error','elapsed_seconds')},sort_keys=True))
    return 0 if error is None else 1


if __name__=='__main__':
    raise SystemExit(main())
