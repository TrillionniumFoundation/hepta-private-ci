"""Restore pinned disclosed inputs; preserve the lost-run boundary explicitly."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

HERE = Path(__file__).parent
WORK = HERE.parent
AUDIT = WORK / 'runtime_wsp_recovery'
CONFIRM = Path('/tmp/hepta-wsp-3fa/neuron/advantage_confirmation_v1')
SOURCE = Path('/tmp/hepta-wsp-3fa/neuron/analytic_belief_v1')
ARCHIVES = {
    'Hepta_Q147_Advantage_Repair_and_Robust_Replay_20261201.zip': '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca',
    'Hepta_Analytic_Belief_Native_Program_20261201.zip': '0a46f8dea913d6de2f690cc348966aef046d3e3a6cb730f8e084936c8d652bfc',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, f'existing bytes differ: {path}'
    else:
        with path.open('xb') as f:
            f.write(data)


def main():
    restored = []
    for name, expected in ARCHIVES.items():
        path = WORK / name
        assert sha(path.read_bytes()) == expected
        with zipfile.ZipFile(path) as archive:
            pins = {x['path']: x for x in json.loads(archive.read('COMPLETE_MEMBERS.json'))['members']}
            if name.startswith('Hepta_Q147'):
                selected = [f'repair/confirmation/world_{i:03}/{f}' for i in range(128)
                            for f in ('arrays.private.npz', 'graph.private.json.gz')]
                destination = lambda p: CONFIRM / p.removeprefix('repair/confirmation/')
            else:
                selected = ['NATIVE_OUTPUT.private.bin']
                destination = lambda p: SOURCE / p
            for item in selected:
                data = archive.read(item)
                assert len(data) == pins[item]['bytes'] and sha(data) == pins[item]['sha256']
                put(destination(item), data)
                restored.append({'archive': name, 'member': item, **pins[item]})
    for source, target in [('root_robust_terminal.rs', 'robust_terminal.rs'),
                           ('root_replay.py', 'replay.py'),
                           ('root_PROTOCOL_from_readout.json', 'PROTOCOL.json')]:
        put(HERE / target, (AUDIT / source).read_bytes())
    assert sha((HERE / 'robust_terminal.rs').read_bytes()) == '82ce58976c3e091ca034690ba457cde364e8dc3758853fc0ca64570a911ec424'
    oracle = WORK / 'neuron_audit_repo/qualification/wsp_robust_actual_replay_20261201/validate.py'
    assert sha(oracle.read_bytes()) == 'c03df07b0595f043c31b3bf8309d3ccc15ca7733663ab7306188d7702e552449'
    receipt = {'schema': 'hepta.robust-sign.recovery.v2', 'restored_from_exact_library_bytes': restored,
               'archive_sha256': ARCHIVES, 'oracle_sha256': sha(oracle.read_bytes()),
               'restored_rust_matches_original_recorded_sha': True,
               'restored_replay_sha256': sha((HERE / 'replay.py').read_bytes()),
               'restored_replay_original_hash_available': False,
               'prior_native_gain_attempt_outcome': 'UNKNOWN_ORIGINAL_RECEIPT_LOST',
               'prior_root_observations_available': False,
               'new_run_is_recovery_replay_of_previously_disclosed_worlds': True,
               'new_random_worlds': 0, 'fresh_holdout': False}
    put(HERE / 'RESTORATION_RECEIPT.private.json', (json.dumps(receipt, indent=2) + '\n').encode())
    print(json.dumps({'restored_members': len(restored), 'rust_original_hash_matches': True,
                      'oracle_original_hash_matches': True, 'new_holdout': False}))


if __name__ == '__main__':
    main()
