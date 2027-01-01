"""Read the existing panel and pack controls; never import an arithmetic oracle."""
import hashlib
import json
from pathlib import Path
import struct
import zipfile

HERE = Path(__file__).resolve().parent
PREPARED_SHA = 'f9fa1753c780d00ef255e568fafbfb18ed624640afeb0121d9638b2c7ac80c89'
PANEL_SHA = '4160b4129e9f374c69aa6ca70a234a7ec96885b800c80e443c1652b890f4d69d'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def word(raw, offset):
    return struct.unpack_from('<Q', raw, offset)[0]


def nonce(label):
    return hashlib.sha256(b'hepta.gaussian.numeric-r0.synthetic-nonce\0' + label.encode('ascii')).digest()


def control(model, cursor):
    raw = bytearray(128)
    raw[:8] = b'GPOBSR00'
    struct.pack_into('<QQQQQ', raw, 8, 1, cursor, 0, 7, cursor)
    raw[48:80] = model[32:64]
    raw[80:112] = nonce('oracle-zero-prefix-' + str(cursor))
    return bytes(raw)


def materialize(archive):
    assert sha(archive.read_bytes()) == PREPARED_SHA
    with zipfile.ZipFile(archive) as source:
        assert source.testzip() is None
        raw_panel = source.read('panel/PANEL.json')
        assert sha(raw_panel) == PANEL_SHA
        panel = json.loads(raw_panel)
        assert panel['oracle_prefix_frames'] == 65 and panel['oracle_prefix_observations'] == [0] * 64
        manifest = json.loads(source.read('panel/FILE_MANIFEST.json'))
        rows = {row['path']: row for row in manifest['files']}

        def get(name):
            raw = source.read('panel/' + name)
            assert len(raw) == rows[name]['bytes'] and sha(raw) == rows[name]['sha256']
            return raw

        seed = next(row for row in panel['buffer_cases'] if row['id'] == 'seed_uniform')
        exhausted = next(row for row in panel['buffer_cases'] if row['id'] == 'reject_horizon64')
        model_path = seed['arguments'][0]['file']['path']
        model = get(model_path)
        assert model == get('models/uniform.bin') and len(model) == 1712
        seed_control = get(seed['arguments'][1]['file']['path'])
        initial_output = get(seed['arguments'][2]['file']['path'])
        exhausted_control = get(exhausted['arguments'][2]['file']['path'])
        assert len(initial_output) == 17584 and word(initial_output, 120) == 1
        assert exhausted['expected_return'] == 10 and len(seed_control) == len(exhausted_control) == 128
        frames = []
        for cursor in range(65):
            name = 'oracle_prefix/frame_' + format(cursor, '02d') + '.bin'
            raw = get(name)
            expected_nonce = bytes(32) if cursor == 0 else nonce('oracle-zero-prefix-' + str(cursor - 1))
            assert len(raw) == 17584 and raw[:8] == b'GPSTATR0'
            assert [word(raw, offset) for offset in (8, 16, 24, 64, 72, 80, 120, 152)] == [1, cursor, 64, 0, 7, cursor, 1, 0]
            assert raw[32:64] == model[32:64] and raw[88:120] == expected_nonce
            if cursor == 0:
                assert raw == get(seed['expected_buffers'][-1]['file']['path'])
            frames.append({'cursor': cursor, 'sequence': cursor, 'path': name,
                           'bytes': len(raw), 'sha256': sha(raw), 'nonce_hex': expected_nonce.hex()})
        controls = []
        for cursor in range(64):
            raw = control(model, cursor)
            assert raw[80:112].hex() == frames[cursor + 1]['nonce_hex']
            controls.append({'cursor': cursor, 'sequence': cursor, 'observation': 0,
                             'bytes': 128, 'sha256': sha(raw), 'bytes_hex': raw.hex()})
        assert [word(exhausted_control, offset) for offset in (8, 16, 24, 32, 40)] == [1, 64, 0, 7, 64]
        assert exhausted_control[48:80] == model[32:64] and exhausted_control[112:] == bytes(16)
        return {
            'schema': 'hepta.gaussian-pairwise.native-history-inputs.r0',
            'status': 'metadata_only_no_new_oracle_candidate_VM_native_execution',
            'original_prepared_archive_sha256': PREPARED_SHA, 'original_panel_sha256': PANEL_SHA,
            'trajectory': {'prior': 'uniform', 'observations': [0] * 64,
                           'synthetic_generation': 7, 'seed_sequence': 0, 'final_sequence': 64,
                           'new_random_samples': 0, 'business_observation_authority': False},
            'model': {'path': model_path, 'bytes': len(model), 'sha256': sha(model), 'model_id_hex': model[32:64].hex()},
            'initial_output': {'path': seed['arguments'][2]['file']['path'], 'bytes': len(initial_output), 'sha256': sha(initial_output)},
            'seed_control': {'path': seed['arguments'][1]['file']['path'], 'bytes': 128, 'sha256': sha(seed_control), 'bytes_hex': seed_control.hex()},
            'step_controls': controls, 'expected_frames': frames,
            'post_limit_control': {'path': exhausted['arguments'][2]['file']['path'], 'bytes': 128,
                                   'sha256': sha(exhausted_control), 'bytes_hex': exhausted_control.hex(), 'expected_return': 10},
            'boundary': {'expected_frames_are_comparison_only': True,
                         'step_state_must_be_previous_original_captured_output': True,
                         'no_post_T64_next_forecast': True, 'no_owner_or_adoption': True},
            'planned': {'native_seed': 1, 'native_successful_steps': 64, 'native_exhaustion_rejection': 1,
                        'native_calls': 66, 'original_capture_buffers': 263, 'successful_native_frames': 65,
                        'full_capture_bytes': 2424944, 'VM': 0, 'new_compiler': 0, 'new_oracle_generation': 0}}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepared', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    value = materialize(args.prepared)
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with args.out.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'bytes': len(raw), 'sha256': sha(raw), 'expected_prefixes_reused': 65,
                      'controls_packed': 64, 'new_oracle_candidate_VM_native_calls': 0}))
