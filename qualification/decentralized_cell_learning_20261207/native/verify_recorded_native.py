"""Recompute archived native integer results without running native binaries."""
import hashlib
import json
from pathlib import Path
import tarfile

Q = 1 << 24


def main():
    path = Path(__file__).with_name('NATIVE_TYPED_READBACK_EVIDENCE.tar.xz')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == 'a82e529fb8c524b0eb53c863727bfe16d1755b4a40c30c972b33b2032fe962a6'
    with tarfile.open(path, 'r:xz') as archive:
        members = archive.getmembers()
        assert len({m.name for m in members}) == len(members)
        assert all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts for m in members)

        def raw(name):
            return archive.extractfile(name).read()

        def read(name):
            return json.loads(raw(name))

        manifest = read('EVIDENCE_MANIFEST.json')['files']
        assert set(manifest) | {'EVIDENCE_MANIFEST.json'} == {m.name for m in members}
        for name, item in manifest.items():
            data = raw(name)
            assert len(data) == item['size']
            assert hashlib.sha256(data).hexdigest() == item['sha256']
        checked, heads = 0, {}
        for arm in ['parent', 'programmed']:
            head = read(arm + '/PARENT.json')
            heads[arm] = head
            inputs = read(arm.upper() + '_INPUT.json')
            outputs = read('codec-readback-01/' + arm + '/READBACK.json')
            assert raw(arm + '/PARENT.json') == raw('codec-readback-01/' + arm + '/ROUNDTRIP.json')
            assert outputs['decoded_from_bytes'] and outputs['canonical_roundtrip_equal']
            assert outputs['fit_count'] == outputs['backward_calls'] == 0
            assert not outputs['input_parent_parameters_used'] and not outputs['adoption']
            for group in ['train', 'validation']:
                assert len(inputs[group]) == len(outputs[group]) == 30
                for inp, actual in zip(inputs[group], outputs[group]):
                    values = []
                    for row in range(8):
                        accumulator = Q * head['bias_q24'][row]
                        accumulator += sum(w*x for w, x in zip(head['weights_q24'][row*10:(row+1)*10], inp['features_q24']))
                        values.append((1 if accumulator >= 0 else -1) * (abs(accumulator)//Q))
                    assert actual['row_id'] == inp['id']
                    assert actual['action_logits_q24'] == values[:6]
                    assert actual['value_q24'] == values[6] == 0
                    assert actual['uncertainty_q24'] == values[7] == Q//2
                    assert actual['abstain'] is False
                    checked += 1
        differences = [(i, b-a) for i, (a, b) in enumerate(zip(heads['parent']['weights_q24'], heads['programmed']['weights_q24'])) if a != b]
        assert differences == [(30, 16963562), (52, 19954765)]
        assert heads['parent']['bias_q24'] == heads['programmed']['bias_q24']
        assert raw('codec-readback-01/programmed/READBACK.json') == raw('codec-readback-01/decoy_input_weights/READBACK.json')
        assert read('codec-readback-01/bad_digest_EXECUTION.json')['returncode'] == 1
        assert b'ParameterDigestMismatch' in raw('codec-readback-01/bad_digest.stderr')
    print(json.dumps({'passed': True, 'archived_files_checked': len(manifest),
                      'recorded_native_evaluations_recomputed': checked,
                      'new_native_executions': 0, 'production_adoption': False}))


if __name__ == '__main__':
    main()
