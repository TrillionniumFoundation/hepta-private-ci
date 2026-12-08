"""Prepare a fresh operation after the canonical Decision join failure; no numerical work."""
from pathlib import Path
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile

SOURCE = '6cb367e72dec0074609503cd25917f3b8539ee5f'
PREVIOUS = 'qualification-results/native-fresh-readout-chain-preparation-20261208-v2/'
OLD_CONFIG = 'fcbf131590e7abb63ad363b1feff4a59181e6d7056372b52bf6ed867ff3626f9'
SECOND_CONFIG = 'f3397a342548697af944461bb449f5c8b51c3821c713c8a5e473cf3d8fb5889e'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()+b'\n'

def main(repository, output):
    repository, output = Path(repository), Path(output)
    def original(path):
        return subprocess.check_output(['git', 'show', SOURCE+':'+path], cwd=repository)
    with tarfile.open(fileobj=io.BytesIO(original(PREVIOUS+'source-config.tar.gz')), mode='r:gz') as archive:
        members = archive.getmembers()
        assert all(m.isfile() for m in members)
        assert len({m.name for m in members}) == len(members)
        files = {m.name:archive.extractfile(m).read() for m in members}
    pins = json.loads(original(PREVIOUS+'MANIFEST.json'))
    assert set(files) == set(pins)|{'MANIFEST.json'}
    for name, record in pins.items():
        assert len(files[name]) == record['bytes'] and sha(files[name]) == record['sha256'], name
    assert sha(files['CONFIG.json']) == OLD_CONFIG
    old = json.loads(files['CONFIG.json'])
    second_raw = (repository/'qualification-results/native-fresh-readout-chain-preparation-20261208-v3/CONFIG.json').read_bytes()
    assert sha(second_raw) == SECOND_CONFIG
    second = json.loads(second_raw)
    config = json.loads(files['CONFIG.json'])
    output_root = '/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v3-execution'
    config['output'] = output_root
    config['namespace'] = 'research:ca1a-normal-fresh-readout-20261208-v3'
    config['program']['directory'] = output_root+'/software-task'
    config['next_program']['directory'] = output_root+'/software-next-task'
    config['training']['directory'] = output_root+'/gradient'
    config['program']['run_id'] = 'fresh-readout-chain-v3-train'
    config['next_program']['run_id'] = 'fresh-readout-chain-v3-next'
    config['training'].update(snapshot_id='fresh-readout-chain-v3-dataset', attempt_id='fresh-readout-chain-v3-fit',
                              model_lease_id='fresh-readout-chain-v3-model-update')
    assert config['process'] == old['process'] == second['process']
    for prior in [old, second]:
        assert config['output'] != prior['output'] and config['namespace'] != prior['namespace']
        for section in ['program','next_program']:
            assert {k:v for k,v in config[section].items() if k not in ['directory','run_id']} == {
                k:v for k,v in prior[section].items() if k not in ['directory','run_id']}
        ignore = ['directory','snapshot_id','attempt_id','model_lease_id']
        assert {k:v for k,v in config['training'].items() if k not in ignore} == {
            k:v for k,v in prior['training'].items() if k not in ignore}
    files['CONFIG.json'] = canonical(config)
    namespace = {'__name__':'frozen_static_config_contract'}
    exec(compile(original(PREVIOUS+'prepare_v2.py'), PREVIOUS+'prepare_v2.py', 'exec'), namespace)
    contracts = ('src/bin/hepta-learning-research.rs','src/research_learning_namespace.rs','src/research_readout_memory.rs',
                 'src/research_frozen_program_entry.rs','src/research_fresh_readout_entry.rs',
                 'tests/research_fresh_readout_entry.rs','src/registered_verification_plan.rs')
    with tempfile.TemporaryDirectory(prefix='normal-v4-contract-') as temp:
        mirror = Path(temp)
        for name in contracts:
            destination = mirror/'codex-rs/hepta-agentd'/name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(original('codex-rs/hepta-agentd/'+name))
        report = namespace['inspect_config'](config, files, mirror)
    report.update(schema='hepta.normal-readout-new-identity-after-native-canonical-join-failure.v1',
        source_commit=SOURCE, prior_actual_job='1a2560a8ec2-e37d-1c9dc', prior_result='FAILED_NATIVE_CANONICAL_DECISION_JOIN',
        first_config_sha256=OLD_CONFIG, second_config_sha256=SECOND_CONFIG, new_config_sha256=sha(files['CONFIG.json']),
        same_complete_workload_bytes={name:pins[name] for name in ['workload-train.json','workload-next.json']},
        old_namespace_and_grants_reused=False, both_original_failures_and_costs_preserved=True,
        new_execution_directory=output_root, actual_forwards=0, actual_fits=0, actual_programs=0,
        independent_science_n=0, adoption='NO_ADOPTION', status='PREPARED_NOT_EXECUTED')
    for name, raw in [('CONFIG.json',files['CONFIG.json']),('STATIC-CROSSCHECK.json',canonical(report))]:
        with (output/name).open('xb') as stream:
            stream.write(raw)
    print(json.dumps({'status':'PREPARED_NOT_EXECUTED','source_commit':SOURCE,
        'config_sha256':sha(files['CONFIG.json']),'config_bytes':len(files['CONFIG.json']),
        'gates':len(report['gates']),'actual_forwards':0,'actual_fits':0},sort_keys=True))

if __name__ == '__main__':
    main(*sys.argv[1:])
