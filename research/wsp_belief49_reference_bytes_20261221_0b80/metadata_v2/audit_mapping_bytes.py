"""Check existing serialized words only; no floats, fit, head, DP or solver."""
from pathlib import Path
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parent/'downloaded'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    checked = []
    for role, theta_name, artifact_name, map_name in (
        ('belief', 'direct_belief49__THETA.f64le', 'direct_belief49__HEAD196.safetensors',
         'direct_belief49__HEAD196_MAPPING.json'),
        ('parent', 'THETA0.f64le', 'PARENT_HEAD196.safetensors', 'PARENT_HEAD196_MAPPING.json')):
        theta, artifact = (ROOT/theta_name).read_bytes(), (ROOT/artifact_name).read_bytes()
        mapping = json.loads((ROOT/map_name).read_bytes())
        header_length = struct.unpack('<Q', artifact[:8])[0]
        assert header_length == mapping['header_bytes'] == 392 and mapping['data_start'] == 400
        header = json.loads(artifact[8:400])
        assert mapping['artifact'] == pin(artifact) and mapping['source_theta49'] == pin(theta)
        assert len(mapping['words']) == 196
        assert sorted(row['theta49_index'] for row in mapping['words']) == list(range(196))
        assert sorted(row['file_byte_offset'] for row in mapping['words']) == list(range(400, 1968, 8))
        for row in mapping['words']:
            tensor, index = row['tensor'], row['tensor_index']
            assert tensor in ('network.w2', 'network.b2')
            head, coordinate = divmod(index, 48) if tensor == 'network.w2' else (index, 48)
            assert row['theta49_index'] == 49*head+coordinate
            assert row['theta49_byte_offset'] == 8*row['theta49_index']
            relative = header[tensor]['data_offsets'][0]+8*index
            # The original field is relative to the entire tensor-data blob,
            # not relative to the beginning of this individual named tensor.
            assert row['tensor_data_relative_byte_offset'] == relative
            assert row['file_byte_offset'] == 400+relative
            assert artifact[400+relative:408+relative] == theta[8*(49*head+coordinate):8*(49*head+coordinate+1)]
        checked.append(dict(role=role, all196_word_mapping_equal=True,
            source_theta=pin(theta), safetensors=pin(artifact), body=pin(artifact[400:])))
    parent = (ROOT/'ORIGINAL_PARENT_BODY196.f64le').read_bytes()
    belief = (ROOT/'REFERENCE_BELIEF_BODY196.f64le').read_bytes()
    mutable = list(range(144, 192))+[195]
    protected = [i for i in range(196) if i not in mutable]
    assert len(protected) == 147
    assert all(parent[8*i:8*i+8] == belief[8*i:8*i+8] for i in protected)
    result = dict(scope='byte permutation and identities only; no float decoding or numeric model operation',
        rows=checked, protected_words=147, mutable_word_axis=mutable,
        actually_differing_mutable_words=sum(parent[8*i:8*i+8] != belief[8*i:8*i+8] for i in mutable),
        calls=dict(fit=0, head=0, hidden=0, DP=0, projection=0))
    (ROOT.parent/'INDEPENDENT_MAPPING_BYTE_AUDIT.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
