"""Synthetic offline v2 integration; never imports ML or reads the natural bank."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zlib
from unittest.mock import patch

import artifact_gate
import bank_archive
import build_cloud_candidate as builder
import cloud_contract as contract
import zip_volumes as volumes
import identity_retention as retention
import retention_fixtures


def canonical(value):
    return volumes.canonical(value)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def put(path, body):
    bank_archive.put(path,body)


def rejected(function):
    try:
        function()
    except (ValueError,OSError):
        return
    raise AssertionError('Expected rejection did not occur')


def fixture_environment():
    # These identities are deliberately synthetic and never used remotely.
    return dict(python='3.13.18',packages=dict(torch='2.14.1+cpu',numpy='synthetic',
        scipy='synthetic',mpmath='synthetic'),
        module_entry_identities={n:dict(bytes=1,sha256=sha(('synthetic-'+n).encode()))
                                 for n in ('torch','numpy','scipy','mpmath')},
        qualification=dict(artifact_sha256=sha(b'synthetic-artifact'),
                           audit_sha256=sha(b'synthetic-audit'),passed=True))


def envelope(code):
    tree=ast.parse(code.decode())
    values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body
            if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
            and n.targets[0].id in ('BLOB','BLOB_SHA')}
    compressed=base64.b64decode(values['BLOB'],validate=True)
    if sha(compressed)!=values['BLOB_SHA']:
        raise AssertionError('Builder compressed identity differs')
    return json.loads(zlib.decompress(compressed))


def builder_checks(root, core_snapshot, checks):
    env=fixture_environment()
    wrong=dict(env,qualification=dict(env['qualification'],passed=False))
    rejected(lambda:contract.validate_environment(wrong))
    checks.append('uncompleted_qualification_refused_before_scientific_import')
    put(root/'environment.synthetic.json',canonical(env))
    declaration=dict(schema='hepta-private-input-manifest-v1',owning_task='synthetic-transport-only',
        is_private=True,license_name='synthetic-fixture-no-data',total_bytes=1,
        files=[dict(name='natural-bank.zip',path=str(root/'intentionally-absent-bank.zip'),
                    bytes=1,sha256=sha(b'x'))])
    put(root/'input.synthetic.json',canonical(declaration))
    seals=dict(expected_initial_sha256=None,expected_base_sha256=None)
    results=[]
    for number in (1,2):
        destination=root/('build-%d' % number)
        receipt=builder.build(core_snapshot,root/'environment.synthetic.json',root/'input.synthetic.json',
                              destination,'pilot','phase_trainable',seals)
        code=(destination/'private600_entry.py').read_bytes()
        if receipt['entry'] != dict(bytes=len(code),sha256=sha(code)) or len(code)>262144:
            raise AssertionError('Exact native source size/SHA differs')
        body=envelope(code)
        core={n.removeprefix('core/'):item for n,item in body['files'].items()
              if n.startswith('core/') and n!='core/SOURCE_MANIFEST.json'}
        original=json.loads((Path(core_snapshot)/'SOURCE_ONLY_SNAPSHOT.json').read_bytes())
        if {n:{k:v[k] for k in ('bytes','sha256')} for n,v in core.items()} != original['files']:
            raise AssertionError('Builder altered a frozen scientific source')
        for name,item in core.items():
            if item['text'].encode() != (Path(core_snapshot)/'source'/name).read_bytes():
                raise AssertionError('Embedded source text differs from frozen original bytes')
        if set(json.loads((destination/'ARTIFACT_DECLARATION.json').read_bytes())['names']) != set(contract.ARTIFACTS):
            raise AssertionError('Predeclared artifact names differ')
        if receipt['bank_payload_read'] or receipt['scientific_code_executed'] or receipt['process_request_created']:
            raise AssertionError('Source-only build scope differs')
        results.append((code,receipt,body))
    if results[0][0]!=results[1][0]:
        raise AssertionError('Same actual sources/config did not build byte-identical entry')
    if (root/'intentionally-absent-bank.zip').exists():
        raise AssertionError('Source builder unexpectedly created bank input')
    checks.extend(['frozen_21_scientific_sources_embedded_byte_identically',
                   'deterministic_bounded_source_entry_ast_only',
                   'absent_private_payload_never_opened_or_created',
                   'all_28_output_names_include_two_attestations_and_24_volumes'])
    rejected(lambda:builder.build(core_snapshot,root/'environment.synthetic.json',root/'input.synthetic.json',
        root/'forbidden-train','train','phase_trainable',seals))
    checks.append('training_without_actual_pilot_initialization_seals_refused')
    return results[0][2]['config'],results[0][1]


def artifact_checks(root, config, checks):
    config,proof,sources,payloads,entry_body,fixture_bank_sha = retention_fixtures.make(config)
    raw, retained=root/'raw',root/'retained'
    raw.mkdir(mode=0o700)
    retained.mkdir(mode=0o700)
    put(raw/'scientific_failure.json',canonical(dict(synthetic=True,completed=False)))
    for name,body in payloads.items():
        put(raw/'evidence/source'/name,body)
    put(raw/'evidence/source/ENTRY.py',entry_body)
    put(raw/'evidence/source_identities.json',canonical(sources))
    proof_raw=canonical(proof)
    put(raw/'identity_checks.json',proof_raw)
    sink=volumes.VolumeSink(retained)
    packed=volumes.pack_directory(raw,sink)
    sink.close()
    observed=sink.describe()
    entry=sha(b'synthetic-reviewed-entry-only')
    index=dict(schema='natural-private600-volume-index-v2',archive_complete=True,
        scientific_completed=False,**packed,**observed,source_sha256=entry)
    index_raw=canonical(index)
    put(retained/'natural-volume-index.json',index_raw)
    transport=dict(schema='natural-private600-transport-status-v2',transport_complete=True,
        science_completed=False,worker_exit_code=1,hold_runtime=False,
        full_exception_capture_complete=True,identity_checks_status='passed',
        identity_proof=dict(name='identity_checks.json',bytes=len(proof_raw),sha256=sha(proof_raw)),
        volume_index=dict(bytes=len(index_raw),sha256=sha(index_raw)),
        archive_bytes=observed['archive_bytes'],archive_sha256=observed['archive_sha256'])
    put(retained/'natural-transport-status.json',canonical(transport))
    identity=dict(job_id='synthetic-job',payload_sha256=sha(b'synthetic-payload'),
                  endpoint='synthetic',kernel_id='synthetic-kernel',session_id='synthetic-session')
    inputs=dict(**identity,schema='hepta-colab-private-input-attestation-cpu600-v1',
        manifest_sha256=config['input_manifest_sha256'],files=[config['bank_input']],
        total_bytes=config['bank_input']['bytes'],router_binding=dict(task_id=config['owning_task']),
        all_file_bytes_verified_before_child=True,all_file_bytes_unchanged_after_child=True)
    put(retained/'hepta-input-attestation.json',canonical(inputs))
    resources=dict(schema='hepta-colab-private-process-resource-cpu600-v1',profile=contract.PROCESS,
        identity=identity,code_sha256=entry,source_imports_before_limits=False,cgroup_enforced=False,
        actual_rlimits={n:list(v) for n,v in contract.CAPS.items()},affinity=[0],nice=15)
    put(retained/'hepta-process-resources.json',canonical(resources))
    put(retained/'stdout',b'')
    put(retained/'stderr',b'synthetic failure prefix\n')
    def native():
        entries={}
        for name in (*contract.ARTIFACTS,'stdout','stderr'):
            raw=(retained/name).read_bytes()
            entries[name]=dict(size=len(raw),sha256=sha(raw),remote_path='/synthetic/'+name)
        manifest=canonical(dict(**identity,entries=entries,errors=[]))
        terminal=dict(**identity,state='failed',exit_code=1,cloud_execution_stopped=True,
            cloud_process_group_alive=False,artifact_manifest_sha256=sha(manifest),
            artifact_manifest_size=len(manifest))
        return manifest,terminal
    def checked_gate(*arguments):
        with patch.object(retention,'BANK_IDENTITY_SHA',fixture_bank_sha):
            return artifact_gate.gate(*arguments)
    manifest,terminal=native()
    result=checked_gate(retained,manifest,terminal,config,entry)
    if not result['passed'] or result['original_worker_claimed_completed']:
        raise AssertionError('Complete failure prefix must be retained without scientific success claim')
    checks.append('complete_failed_prefix_native_hashes_CRC_and_after_attestations_accepted')
    part=retained/observed['parts'][0]['name']
    original=part.read_bytes()
    part.write_bytes(bytes([original[0]^1])+original[1:])
    rejected(lambda:checked_gate(retained,manifest,terminal,config,entry))
    part.write_bytes(original)
    checks.append('one_corrupted_volume_byte_rejected')
    placeholder=retained/'natural-result-23.zip.part'
    placeholder.unlink()
    rejected(lambda:checked_gate(retained,manifest,terminal,config,entry))
    put(placeholder,b'')
    checks.append('missing_empty_declared_volume_rejected')
    inputs['all_file_bytes_unchanged_after_child']=None
    (retained/'hepta-input-attestation.json').write_bytes(canonical(inputs))
    changed_manifest,changed_terminal=native()
    rejected(lambda:checked_gate(retained,changed_manifest,changed_terminal,config,entry))
    checks.append('freshly_resealed_manifest_without_native_after_input_check_rejected')
    inputs['all_file_bytes_unchanged_after_child']=True
    (retained/'hepta-input-attestation.json').write_bytes(canonical(inputs))
    changed_manifest,changed_terminal=native()
    changed_terminal['cloud_execution_stopped']=False
    rejected(lambda:checked_gate(retained,changed_manifest,changed_terminal,config,entry))
    checks.append('nonterminal_or_live_process_group_refused_before_release')
    for field,bad in (('hold_runtime',True),('full_exception_capture_complete',False),
                      ('identity_checks_status','failed')):
        original_value=transport[field]
        transport[field]=bad
        (retained/'natural-transport-status.json').write_bytes(canonical(transport))
        changed_manifest,changed_terminal=native()
        rejected(lambda:checked_gate(retained,changed_manifest,changed_terminal,config,entry))
        transport[field]=original_value
        checks.append('resealed_'+field+'_blocks_ordinary_collect')
    (retained/'natural-transport-status.json').write_bytes(canonical(transport))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--core-snapshot',required=True)
    args=parser.parse_args()
    before=set(sys.modules)
    checks=[]
    with tempfile.TemporaryDirectory(prefix='natural-private600-offline-') as name:
        root=Path(name).resolve()
        config,built=builder_checks(root,Path(args.core_snapshot),checks)
        artifact=artifact_checks(root,config,checks)
    if (set(sys.modules)-before)&{'torch','numpy','scipy','mpmath','model_bridge','run_worker'}:
        raise AssertionError('Offline qualification imported scientific packages or model')
    here=Path(__file__).resolve().parent
    names=('zip_volumes.py','bounded_store.py','bank_archive.py','cloud_contract.py',
           'cloud_runner.py','build_cloud_candidate.py','artifact_gate.py','qualify_cloud_v2.py',
           'identity_retention.py','retention_fixtures.py')
    report=dict(schema='natural-private600-offline-integration-v2',passed=True,
        check_count=len(checks),checks=checks,all_fixtures_explicitly_synthetic=True,
        qualification_and_bank_identities_are_not_real_execution_claims=True,
        ML_packages_imported=False,natural_bank_payload_read=False,entry_executed=False,
        remote_execution=False,synthetic_entry_size_bytes=built['entry']['bytes'],
        complete_failure_fixture_archive_bytes=artifact['archive_bytes'],
        source={n:dict(bytes=len(b),sha256=sha(b)) for n in names for b in [(here/n).read_bytes()]})
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
