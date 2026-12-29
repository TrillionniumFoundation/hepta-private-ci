"""Build offline local test cases for the unmodified PFT V1 readers."""
import json
from pathlib import Path
import struct
import numpy as np
import projection as p
from source import canon, digest, read, require

PIN = '41bf6746feec4e0b86a881498e0a4a7b92b6ae90a0784117eaead3e7c1f24433'
MAGIC = b'hepta.pft.parameter-shards.v1\0'
BOUND = b'hepta.pft.boundary-handoff.v1\0'
# Exactly this order is used by decode_pft_boundary_handoff_v1.
FIELDS = ['request', 'code', 'runtime', 'graph', 'metric', 'residual', 'layout',
          'measure', 'base', 'dataset', 'boundary']
TESTS = ['solve', 'linear', 'forward', 'workers']


def wire(parts, binding):
    chunks = [MAGIC]
    for k in ['base', 'graph', 'layout']:
        chunks.append(bytes.fromhex(binding[k]))
    chunks.append(struct.pack('>3Q', 1, len(parts), sum(t['elements'] for t in parts)))
    for t in parts:
        chunks.append(struct.pack('>4Q', t['index'], t['elements'], t['bytes'],
                                  {'F32LE': 1, 'F64LE': 2}[t['encoding']]))
        for key in ['layout_sha256', 'payload_sha256']:
            chunks.append(bytes.fromhex(t[key]))
    return b''.join(chunks)


def save_case(out, kind, operation, parts, binding, evidence=None):
    wire_bytes = wire(parts, binding)
    manifest = digest(wire_bytes)
    (out/(kind+'.bin')).write_bytes(wire_bytes)
    params = sum(t['elements'] for t in parts)
    packet = dict(operation=operation, kind=kind, parts=parts, manifest=manifest,
                  params=params, binding=binding)
    if evidence:
        require(all(0 < len(canon(evidence[k])) <= 2**20 for k in TESTS), 'bounded evidence')
        records = []
        for key in TESTS:
            raw = canon(evidence[key])
            (out/(key+'.json')).write_bytes(raw)
            records.append(digest(raw))
        ids = [digest(operation.encode())] + [binding[k] for k in FIELDS] + [manifest] + records
        raw = BOUND + b'\0' + b''.join(bytes.fromhex(x) for x in ids)
        raw += struct.pack('>8Q', 1, 1, 2, params, 1, 1, 2, params)
        (out/'handoff.bin').write_bytes(raw)
        packet.update(handoff=digest(raw), records=records)
    (out/(kind+'.json')).write_bytes(canon(packet))
    return manifest


def bind_edit(out, model, size, data, rhs, runtime):
    d = model['width']
    layouts = []
    for owner in range(2):
        layouts.append(dict(owner=owner, variable='first.rows', start_row=2*owner,
                            shape=[2, d], dtype='F32LE', order='row-major', byte_offset=0,
                            offset_in_first_delta=owner*8*d, file=f'rows{owner}.f32le'))
    fixed = model['stem_parts'][:2]
    operation = 'offline-edit-' + size
    graph = dict(name='hcsn.first-edit.constrained.v1', ordinal=size, width=d,
                 decoder=model['stem']['graph'], parent=model['parent'],
                 fixed=[t['payload_sha256'] for t in fixed], variable='first.rows',
                 addresses=[40, 773], protected=[[0, 40], [773, 805]],
                 equation='sqrt(0.75*d)*C[:,0:805].T@Z.T=Y', objective='min 0.5*||Z||_F^2',
                 deployed='first drive with +/- pairs, one renewal tick, signed contrast',
                 tolerance=p.TOL)
    base = Path(__file__).parent
    sources = {k: digest((base/k).read_bytes()) for k in ['source.py', 'projection.py', 'trial.py']}
    docs = dict(graph=graph, code=sources, runtime=runtime, layout=layouts, dataset=data,
                metric=dict(spd='I', coordinates='field-lane,column', shape=[4, d]),
                residual=dict(spd='I', coordinates='DCT-index,field-lane', shape=[805, 4]),
                measure=dict(mass=1, indices=[0, 805], stop='exclusive'),
                boundary=dict(samples=733, right_hand_side_f64le=rhs.tobytes().hex()))
    binding = {name: digest(canon(body)) for name, body in docs.items()}
    binding['base'] = model['parent']
    docs['request'] = dict(binding=dict(binding), operation=operation, generation=1, budget=1,
                           logical_partitions=2, coordinates=4*d, scope='LOCAL-TEST-ONLY')
    binding['request'] = digest(canon(docs['request']))
    for key, value in docs.items():
        (out/('control-'+key+'.json')).write_bytes(canon(value))
    return operation, layouts, binding


def acquire(out, folder, model):
    d = model['width']
    basis, inputs, _ = model['stem_parts']
    if folder:
        raw = read(folder/basis['file'], basis['payload_sha256'])
    else:
        raw = p.generated(d, model['clock'])
        if digest(raw) != basis['payload_sha256']:
            raw = p.generated(d, model['clock'], scalar=True)
        require(digest(raw) == basis['payload_sha256'], 'platform libm differs, use --archive')
    (out/basis['file']).write_bytes(raw)
    v = np.frombuffer(raw, '<f8')
    c = v[:-d].reshape(d, d)
    heads = read(folder/inputs['file'], inputs['payload_sha256']) if folder else p.heads(c)
    require(digest(heads) == inputs['payload_sha256'], 'heads')
    (out/inputs['file']).write_bytes(heads)
    for field in model['event_parts']:
        raw = (read(folder/field['file'], field['payload_sha256']) if folder
               else bytes.fromhex(field['raw']))
        require(digest(raw) == field['payload_sha256'], 'event')
        (out/field['file']).write_bytes(raw)
    x = np.frombuffer(bytes.fromhex(model['probe']['features_f32le']), '<f4')
    w = np.frombuffer(b''.join((out/t['file']).read_bytes() for t in model['event_parts']), '<f4')
    require(np.float32(np.clip(np.sum(w*x), 0, 1)).tobytes().hex() == model['probe']['issued_f32le'],
            'event forecast')
    return c, v[-d:], heads


def execute(root, inputs, archive, runtime):
    doc = json.loads(read(inputs, PIN))
    values, rhs = p.targets(doc['data'])
    for size, model in doc['models'].items():
        out = root/size
        out.mkdir()
        source = archive/size if archive else None
        c, clock, heads = acquire(out, source, model)
        op, layouts, binding = bind_edit(out, model, size, doc['data'], rhs, runtime)
        partitions, z = p.solve(c, rhs, binding['request'], out)
        active = model['stem_parts'][2]
        require(digest(z) == active['payload_sha256'], 'exact archive delta')
        if source:
            require(read(source/active['file'], active['payload_sha256']) == z.tobytes(), 'delta')
        (out/active['file']).write_bytes(z.tobytes())
        linear = p.linear_check(c, rhs, z)
        forward = p.forward(model, c, clock, heads, z, values)
        parts = [dict(index=i, file=loc['file'], encoding='F32LE', bytes=8*len(c),
                      elements=2*len(c), layout_sha256=digest(canon(loc)),
                      payload_sha256=partitions[i]['output']) for i, loc in enumerate(layouts)]
        manifests = {}
        # The full field and event are checked only as transport formats. Missing job facts stay zero.
        for kind, base in [('stem', model['parent']), ('event', model['stem_sha256'])]:
            transport = {k: '00'*32 for k in FIELDS}
            transport.update(model[kind], base=base)
            manifests[kind] = save_case(out, kind, 'offline-'+kind+'-'+size,
                                        model[kind+'_parts'], transport)
        records = dict(solve=dict(algorithm='minimum-norm DCT synthesis', request=binding['request'],
                                  partition_sha256=digest(canon(partitions)), solution=digest(z),
                                  steps=1, linear=1, residual=linear['errors']),
                       linear=linear, forward=forward, workers=partitions)
        manifests['edit'] = save_case(out, 'edit', op, parts, binding, records)
        yield dict(size=size, graph=binding['graph'], layout=binding['layout'], manifests=manifests,
                   scope='python-local-checks', transport_source='archive' if source else 'regenerated',
                   physical=model['stem_elements'], mutable=int(z.size), edit_sha256=digest(z),
                   errors=linear['errors'], probes={k:v for k,v in forward.items() if 'scores' not in k})

