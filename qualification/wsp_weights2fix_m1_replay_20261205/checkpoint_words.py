"""Read the two pinned PyTorch ZIP state dictionaries without Torch or model execution.

Only three globals in their already inspected pickle metadata are admitted.
The tensor rebuild function returns descriptors, never tensors or executable code.
"""
from collections import OrderedDict
from io import BytesIO
from pathlib import PurePosixPath
import hashlib
import math
import pickle
import struct
import zipfile


STORAGE = object()


def rebuild(storage, offset, shape, stride, requires_grad, hooks):
    assert type(storage) is dict and type(offset) is int and offset == 0
    assert type(shape) is tuple and type(stride) is tuple and len(shape) == len(stride)
    assert all(type(v) is int and v > 0 for v in shape)
    assert type(requires_grad) is bool and isinstance(hooks, OrderedDict) and not hooks
    n = 1
    expected = []
    for width in reversed(shape):
        expected.append(n); n *= width
    assert stride == tuple(reversed(expected)) and storage['numel'] == n
    return {'storage': storage, 'offset': offset, 'shape': shape, 'stride': stride}


class MetadataReader(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) == ('collections', 'OrderedDict'):
            return OrderedDict
        if (module, name) == ('torch._utils', '_rebuild_tensor_v2'):
            return rebuild
        if (module, name) == ('torch', 'FloatStorage'):
            return STORAGE
        raise ValueError(('unapproved pickle global', module, name))

    def persistent_load(self, pid):
        assert type(pid) is tuple and len(pid) == 5
        kind, dtype, key, location, numel = pid
        assert kind == 'storage' and dtype is STORAGE
        assert type(key) is str and key.isdecimal() and str(int(key)) == key
        assert location in ('cpu', 'cuda:0') and type(numel) is int and 0 < numel <= 1000000
        return {'key': key, 'location': location, 'numel': numel}


def read_state(raw, expected_records):
    assert len(raw) <= 1048576
    result, storage_names = OrderedDict(), {}
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        infos = archive.infolist()
        assert 0 < len(infos) <= 512
        assert len({i.filename for i in infos}) == len(infos)
        prefix = infos[0].filename.rsplit('/', 1)[0]
        assert archive.read(prefix + '/byteorder') == b'little'
        meta = archive.read(prefix + '/data.pkl')
        assert len(meta) <= 65536
        state = MetadataReader(BytesIO(meta)).load()
        assert isinstance(state, OrderedDict) and list(state) == [r['name'] for r in expected_records]
        for record, (name, descriptor) in zip(expected_records, state.items()):
            assert type(descriptor) is dict
            storage = descriptor['storage']; key = storage['key']
            assert key not in storage_names
            member = prefix + '/data/' + key
            data = archive.read(member)
            assert len(data) == storage['numel'] * 4 == record['bytes']
            assert list(descriptor['shape']) == record['shape'] and record['dtype'] == 'float32'
            assert hashlib.sha256(data).hexdigest() == record['sha256']
            assert all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', data))
            result[name] = data; storage_names[member] = name
        data_members = {i.filename for i in infos if PurePosixPath(i.filename).parent == PurePosixPath(prefix + '/data')}
        assert data_members == set(storage_names)
        assert archive.testzip() is None
    return result, storage_names


def compare(original, edited):
    assert set(edited) - set(original) == {'stem.0.0.bias'}
    assert not (set(original) - set(edited))
    differences = []
    for name, old in original.items():
        new = edited[name]
        assert len(old) == len(new)
        changes = [{'index': i//4, 'before_f32_le_hex': old[i:i+4].hex(), 'after_f32_le_hex': new[i:i+4].hex()}
                   for i in range(0, len(old), 4) if old[i:i+4] != new[i:i+4]]
        if changes:
            differences.append({'name': name, 'total_words': len(old)//4, 'changed_words': len(changes), 'changes': changes})
    assert {r['name']: r['changed_words'] for r in differences} == {'up1.conv.0.weight': 324, 'head.2.bias': 1}
    assert len(edited['stem.0.0.bias']) == 24
    return {'existing_words_changed': 325, 'new_words': 6,
            'original_f32_words': sum(map(len, original.values()))//4,
            'edited_f32_words': sum(map(len, edited.values()))//4,
            'new_parameter': {'name': 'stem.0.0.bias', 'f32_le_hex': edited['stem.0.0.bias'].hex()},
            'differences': differences, 'model_calls': 0, 'torch_imports': 0}
