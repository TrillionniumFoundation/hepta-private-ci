"""Current standard-library routes joined to prior real ROG file identities."""
import os
import sys

from endpoint_evidence import pin

PYTHON = '/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python'
VERSION = '3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]'


def snapshot(evidence, declared, source_rows):
    evidence.tick()
    if sys.executable != PYTHON or sys.version != VERSION or sys.implementation.name != 'cpython':
        raise ValueError('actual qualified Python route/version required')
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError('isolated -I -S -B runtime required')
    if sys.platform != 'linux' or sys.float_info.mant_dig != 53 or sys.float_info.max_exp != 1024:
        raise ValueError('Linux IEEE binary64 Python interface required')
    if os.path.realpath(sys.executable) != '/usr/bin/python3.12' or os.path.realpath('/proc/self/exe') != '/usr/bin/python3.12':
        raise ValueError('actual executable target mismatch')
    allowed = {r['path']: r for r in declared['files']}
    if len(allowed) != 237:
        raise ValueError('exact parent runtime allowlist')
    source = {r['path']: r for r in source_rows}
    selected = set(declared['critical_paths'])
    modules, private = [], []
    if len(sys.modules) > 256:
        raise ValueError('bounded standard-library module inventory')
    for name, module in sorted(tuple(sys.modules.items())):
        evidence.tick()
        if name == 'torch' or name.startswith(('torch.', 'numpy', 'multitarget_control', 'joint_training')):
            raise ValueError('old candidate/model package must not be imported')
        spec = getattr(module, '__spec__', None)
        row = {'name': name, 'origin': getattr(spec, 'origin', None),
               'file': getattr(module, '__file__', None),
               'cached': getattr(module, '__cached__', None)}
        for attribute in ('file', 'cached'):
            candidate = row[attribute]
            if candidate is None:
                continue
            if not isinstance(candidate, str) or not candidate.startswith('/'):
                raise ValueError('absolute actual module route required')
            if attribute == 'cached' and not os.path.exists(candidate):
                continue
            path = os.path.realpath(candidate)
            if path in source:
                private.append({'module': name, 'attribute': attribute, 'path': path})
            elif path in allowed:
                selected.add(path)
            else:
                raise ValueError('loaded module file outside fixed source/runtime closure: ' + path)
        modules.append(row)
    raw_maps = evidence.special_maps()
    mapping_rows = []
    for line in raw_maps.decode('utf-8').splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or not fields[5].startswith('/'):
            continue
        path = fields[5]
        if path.endswith(' (deleted)') or os.path.realpath(path) != path or path not in allowed:
            raise ValueError('unbound current mapped file: ' + path)
        selected.add(path)
        mapping_rows.append({'path': path, 'permissions': fields[1], 'offset': fields[2],
                             'device': fields[3], 'inode': fields[4]})
    if sum(allowed[path]['bytes'] for path in selected) > 64*1024*1024:
        raise ValueError('runtime snapshot 64 MiB cap')
    files = []
    for path in sorted(selected):
        _, record = evidence.read(path, allowed[path], limit=16*1024*1024, keep=False)
        files.append(record)
    records = {r['path']: r for r in files}
    for row in mapping_rows:
        meta = records[row['path']]['metadata_decimal']
        device = tuple(int(word, 16) for word in row['device'].split(':'))
        if int(row['inode']) != int(meta[1]) or device != (os.major(int(meta[0])), os.minor(int(meta[0]))):
            raise ValueError('mapped inode/device differs from its complete file read')
    return {'schema': 'ndu.shared-endpoint.runtime-observation.v1',
            'executable': sys.executable, 'process_executable': os.path.realpath('/proc/self/exe'),
            'version': sys.version, 'prefix': sys.prefix, 'base_prefix': sys.base_prefix,
            'flags': {'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site,
                      'dont_write_bytecode': sys.dont_write_bytecode},
            'files': files, 'modules': modules, 'private_source_modules': private,
            'maps_text': raw_maps.decode('utf-8'), 'maps_pin': pin(raw_maps),
            'mapped_rows': mapping_rows, 'model_imports': 0,
            'closure_scope': 'currently loaded module files/caches and mapped files plus fixed critical identities; does not claim every possible future Python import',
            'maps_text_equality_required': False}
