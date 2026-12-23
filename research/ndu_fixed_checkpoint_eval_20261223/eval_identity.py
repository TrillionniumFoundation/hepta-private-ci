"""Complete source/bank identity proof and unabridged original exception capture."""
import hashlib
import os
from pathlib import Path
import stat
import sys
import traceback

import bank_archive as bank
import heldout_checkpoints as cp
import cloud_contract as contract
from zip_volumes import canonical

BANK_IDENTITY_SHA = 'ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def log_full_exception(error):
    # No local variables are captured. All frames, messages, notes, causes and
    # ExceptionGroup children are printed; the provider retains original bytes.
    rendered = traceback.TracebackException.from_exception(error, capture_locals=False,
        max_group_width=sys.maxsize, max_group_depth=sys.maxsize)
    for line in rendered.format(chain=True):
        sys.stderr.write(line)
    sys.stderr.flush()


def source_snapshot(root, expected, observed, details):
    if len(expected) > 48 or sum(v['bytes'] for v in expected.values()) > 512*1024:
        raise ValueError('Bounded source-only closure required')
    names = details.setdefault('source_names_seen',[])
    directories = 0
    for parent, children, files in os.walk(root,followlinks=False,onerror=bank.walk_error):
        directories += 1
        if directories > 100 or len(names)+len(files)>48:
            raise ValueError('Unexpected source directory/file count')
        for name in children:
            if not stat.S_ISDIR((Path(parent)/name).lstat().st_mode):
                raise ValueError('Source directory symlink/special entry forbidden')
        names.extend(bank.relative((Path(parent)/name).relative_to(root).as_posix()) for name in files)
    if sorted(names) != sorted(expected):
        raise ValueError('Source closure has extra or missing files')
    for name in sorted(names):
        raw = bank.read(root/name,262144)
        observed[name] = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        if observed[name] != expected[name]:
            raise ValueError('Executed source closure changed: '+name)
    # A second enumeration detects a concurrent namespace change, including an
    # error which must propagate instead of silently omitting a subdirectory.
    after = details.setdefault('source_second_names_seen',[])
    for parent, children, files in os.walk(root,followlinks=False,onerror=bank.walk_error):
        if any(not stat.S_ISDIR((Path(parent)/n).lstat().st_mode) for n in children):
            raise ValueError('Source namespace acquired a non-directory')
        after.extend(bank.relative((Path(parent)/n).relative_to(root).as_posix()) for n in files)
        if len(after)>48:
            raise ValueError('Source namespace grew during complete pass')
    if sorted(after) != sorted(names):
        raise ValueError('Source namespace changed during complete pass')


def verify(proof, expected_sources, config, expected_entry_sha):
    if (proof.get('schema') != 'fixed-pair-eval-private600-identity-proof-v1'
            or proof.get('status') != 'passed' or proof.get('before_complete') is not True
            or proof.get('after_complete') is not True):
        raise ValueError('Both complete identity snapshots required before release')
    contract.validate_config(config)
    before, after = proof['before'],proof['after']
    fields = {'source_files','bank_files','entry_source','core_manifest_sha256','environment',
              'private_inputs','source_manifest_sha256','protocol_sha256','checkpoint_files'}
    if (set(before) != fields or set(after) != fields or before != after
            or proof.get('before_sha256') != digest(before)
            or proof.get('after_sha256') != digest(after)):
        raise ValueError('All before/after identity fields must be complete and equal')
    if (before['source_files'] != expected_sources
            or before['core_manifest_sha256'] != contract.CORE_MANIFEST_SHA
            or expected_sources.get('core/SOURCE_MANIFEST.json',{}).get('sha256') != contract.CORE_MANIFEST_SHA
            or before['entry_source'].get('sha256') != expected_entry_sha
            or type(before['entry_source'].get('bytes')) is not int
            or not 0 < before['entry_source']['bytes'] <= 262144):
        raise ValueError('Original source and exact executed entry proof')
    if (before['source_manifest_sha256'] != config['source_manifest_sha256']
            or expected_sources.get('heldout/HELDOUT_SOURCE_MANIFEST.json',{}).get('sha256')
                != config['source_manifest_sha256']
            or before['protocol_sha256'] != contract.PROTOCOL_SHA
            or expected_sources.get('heldout/HELDOUT_EVAL_PROTOCOL.json',{}).get('sha256')
                != contract.PROTOCOL_SHA
            or expected_sources.get('adapter/CORE_SOURCE_SNAPSHOT.json',{}).get('sha256')
                != contract.CORE_SNAPSHOT_SHA):
        raise ValueError('New eval protocol/closure and original scientific core pins')
    inputs = {row['name']:{k:row[k] for k in ('bytes','sha256')}
              for row in contract.private_input_rows(config)}
    if before['private_inputs'] != inputs:
        raise ValueError('Every native private original input must be unchanged')
    checkpoints = {'initial.f32le':cp.INITIAL,'head8.f32le':cp.HEAD8,
                   'initial.layout.json':cp.LAYOUTS['initial'],'head8.layout.json':cp.LAYOUTS['head8']}
    if before['checkpoint_files'] != checkpoints:
        raise ValueError('Both complete reconstructed original checkpoints/layouts unchanged')
    originals = before['bank_files']
    if (len(originals) != 295 or sum(v['bytes'] for v in originals.values()) != bank.TOTAL_BYTES
            or digest(originals) != BANK_IDENTITY_SHA
            or originals.get('BANK_MANIFEST.json',{}).get('sha256') != bank.BANK_SHA
            or originals.get('result.json',{}).get('sha256') != bank.RESULT_SHA):
        raise ValueError('Complete original 295-file bank identity')
    for name,item in originals.items():
        if (set(item) != {'name','bytes','sha256'} or item['name'] != name
                or type(item['bytes']) is not int or not 0 <= item['bytes'] <= bank.FILE_CAP):
            raise ValueError('Complete original bank descriptor')
    environment, expected = before['environment'],config['environment']
    if (environment.get('python','').split()[0] != expected['python']
            or environment.get('packages') != expected['packages']
            or environment.get('actual_module_versions') != expected['packages']
            or environment.get('module_entry_identities') != expected['module_entry_identities']
            or environment.get('qualification') != expected['qualification']):
        raise ValueError('Actual imported environment differs from completed qualification')
    return dict(source_files=len(expected_sources),bank_files=295,bank_bytes=bank.TOTAL_BYTES,
        bank_identity_sha256=BANK_IDENTITY_SHA,before_sha256=proof['before_sha256'],
        after_sha256=proof['after_sha256'],entry_source_sha256=expected_entry_sha,
        complete_checkpoint_files=4,private_input_files=6)


def postcheck(proof, capture, expected_sources, config, expected_entry_sha):
    """Mutate the retained proof in place; preserve partial observations on error."""
    proof['status'] = 'checking_after'
    try:
        capture(proof['after'],proof['after_details'])
        proof['after_complete'] = True
        proof['after_sha256'] = digest(proof['after'])
        proof['status'] = 'passed'
        proof['verified'] = verify(proof,expected_sources,config,expected_entry_sha)
        return True
    except BaseException as error:
        proof['status'] = 'failed'
        proof['failure_type'] = type(error).__name__
        raise
    finally:
        for label in ('before','after'):
            proof[label+'_sha256'] = digest(proof[label])
