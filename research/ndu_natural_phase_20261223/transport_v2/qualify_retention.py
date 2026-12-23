"""Focused standard-library synthetic retention and full exception-log checks."""
from contextlib import redirect_stderr
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch

import identity_retention as retention
import retention_fixtures as fixtures
from qualify_cloud_v2 import fixture_environment


def pending(proof):
    value = fixtures.copy(proof)
    value.update(status='science_pending_postcheck',after_complete=False,after={},after_details={})
    value.pop('after_sha256',None)
    return value


def main():
    checks = []
    message = 'ORIGINAL_START:'+('full-message-word-'*1800)+':ORIGINAL_END'
    output = io.StringIO()
    with redirect_stderr(output):
        try:
            raise ValueError(message)
        except BaseException as error:
            retention.log_full_exception(error)
    if len(message)<=16384 or message not in output.getvalue():
        raise AssertionError('Original long message was truncated')
    checks.append('original_exception_message_above_16384_bytes_fully_retained')
    deep = ValueError('DEEPEST_ORIGINAL')
    for number in range(12):
        deep = ExceptionGroup('depth-%d' % number,[deep])
    grouped = ExceptionGroup('all-original-children',
        [ValueError('ORIGINAL_CHILD_%02d' % n) for n in range(20)]+[deep])
    output2 = io.StringIO()
    with redirect_stderr(output2):
        retention.log_full_exception(grouped)
    if ('DEEPEST_ORIGINAL' not in output2.getvalue()
            or any('ORIGINAL_CHILD_%02d' % n not in output2.getvalue() for n in range(20))):
        raise AssertionError('ExceptionGroup members or nested depth were elided')
    checks.append('all_exception_group_children_and_depth_beyond_default_limits_retained')
    config = dict(environment=fixture_environment(),core_manifest_sha256='0'*64)
    config,original,sources,_payloads,entry,bank_sha = fixtures.make(config)
    entry_sha = hashlib.sha256(entry).hexdigest()
    with patch.object(retention,'BANK_IDENTITY_SHA',bank_sha):
        proof = pending(original)
        def identical(destination,details):
            destination.update(fixtures.copy(proof['before']))
            details['synthetic_full_snapshot'] = True
        if not retention.postcheck(proof,identical,sources,config,entry_sha) or proof['status']!='passed':
            raise AssertionError('Intact identities after failed science did not clear identity hold')
        checks.append('failed_science_with_complete_intact_identities_has_collectable_proof')
        for kind in ('source','bank','entry','environment'):
            changed = pending(original)
            def mutate(destination,details):
                destination.update(fixtures.copy(changed['before']))
                if kind == 'source':
                    destination['source_files']['adapter/synthetic_module.py']['sha256']='f'*64
                elif kind == 'bank':
                    destination['bank_files']['synthetic_member_000.bin']['sha256']='f'*64
                elif kind == 'entry':
                    destination['entry_source']['sha256']='f'*64
                else:
                    destination['environment']['actual_module_versions']['numpy']='changed'
                details['observed_mutation'] = kind
            try:
                retention.postcheck(changed,mutate,sources,config,entry_sha)
            except ValueError:
                pass
            else:
                raise AssertionError('Changed identity was accepted')
            if (changed['status']!='failed' or changed['after'] == changed['before']
                    or changed['after_details'].get('observed_mutation') != kind
                    or changed['after_sha256'] != retention.digest(changed['after'])):
                raise AssertionError('Changed/partial observations were not preserved')
            checks.append('post_'+kind+'_identity_change_keeps_runtime_hold_and_observations')
        partial = pending(original)
        def unreadable(destination,details):
            destination['source_files']={'first.py':dict(bytes=1,sha256='a'*64)}
            details['source_names_seen']=['first.py','unreadable_directory']
            raise OSError('Synthetic post-source enumeration failure')
        try:
            retention.postcheck(partial,unreadable,sources,config,entry_sha)
        except OSError:
            pass
        else:
            raise AssertionError('Unreadable postcheck was accepted')
        if (partial['status']!='failed' or partial['after_complete']
                or 'first.py' not in partial['after']['source_files']
                or partial['after_sha256'] != retention.digest(partial['after'])):
            raise AssertionError('Unreadable identity observations were discarded')
        checks.append('incomplete_enumeration_keeps_runtime_hold_and_partial_identity_proof')
    here = Path(__file__).resolve().parent
    report = dict(schema='natural-private600-retention-synthetic-v2',passed=True,
        check_count=len(checks),checks=checks,long_original_message_bytes=len(message.encode()),
        full_logged_long_exception_bytes=len(output.getvalue().encode()),
        natural_bank_or_model_read=False,ML_imported=False,remote_or_entry_execution=False,
        all_identity_fixtures_synthetic=True,production_bank_identity_not_used_as_test_data=True,
        source={n:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
            for n in ('identity_retention.py','retention_fixtures.py','cloud_runner.py',
                      'artifact_gate.py','qualify_retention.py') for b in [(here/n).read_bytes()]})
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
