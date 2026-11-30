"""Read source-bound completed coefficients from a known failed, reaped owner.

This admits retained work, not a successful prior study or an independent proof
of the coefficient computation. No coefficient, score or DP is recomputed here.
"""
import gzip
import io
import json
import zipfile
import affine_envelope as A
import read_originals as I


def load(paths, protocol, worlds, old, work, budget):
    pins = protocol['prior_inputs']
    if set(paths) != set(pins):
        raise ValueError('exact prior owner file roles')
    raw = {name: I.checked(path, pins[name]) for name, path in paths.items()}
    p = json.loads(raw['protocol']); request = json.loads(raw['request'])
    final = json.loads(raw['owner']); external = json.loads(raw['external'])
    process = final['process']
    if (p['original_inputs'] != protocol['original_inputs'] or p['ray_index'] != protocol['ray_index']
            or p['source_files'] != protocol['prior_source_files']
            or request['protocol_sha256'] != pins['protocol']['sha256']
            or final['request_sha256'] != pins['request']['sha256']
            or external['request_sha256'] != pins['request']['sha256']
            or final['protocol_sha256'] != pins['protocol']['sha256']
            or final['terminal'] != 'FAILED' or final['scientific_complete']
            or final['readback_error'] is not None or process['child_exit_code'] != 1
            or not process['child_reaped'] or not process['all_children_absent_echild']
            or not process['cleanup_certain'] or not process['scientific_cost_complete']
            or process['unexpected_descendants'] or process['timed_out']
            or external['exit_code'] != 1 or external['signal'] is not None
            or not external['child_reaped'] or not 0 <= external['waited_cpu_seconds'] <= 120
            or not 0 <= external['wall_seconds'] <= 150
            or {k: final['archive'][k] for k in ('bytes','sha256')} != pins['archive']):
        raise ValueError('the exact known failed owner must be fully reaped and retained')
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw['archive'])) as z:
        names = z.namelist(); manifest = json.loads(z.read('ARTIFACT_MEMBERS.json'))
        if len(names) != len(set(names)) or set(names) != set(manifest) | {'ARTIFACT_MEMBERS.json'}:
            raise ValueError('complete retained archive membership')
        if len(names) != final['archive']['members']:
            raise ValueError('original member count')
        for name, pin in manifest.items():
            body = z.read(name)
            if len(body) != pin['bytes'] or I.sha(body) != pin['sha256']:
                raise ValueError('complete original member CRC and SHA')
            members[name] = body
            work['prior_archive_members_authenticated'] = work.get('prior_archive_members_authenticated', 0) + 1
            budget()
    result = json.loads(members['RESULT.json'])
    if (result['status'] != 'FAILED' or result['ray_index'] != protocol['ray_index']
            or result['error']['type'] != 'TimeoutError' or result['error']['message'] != 'frozen bound-only budget'
            or result['old_frontier'] != old or result['work']['coefficient_worlds_retained'] != 32
            or result['work']['exact_affine_envelopes_completed'] != 43239
            or len(result['coefficient_archives']) != 32 or len(result['intervals']) != 7):
        raise ValueError('only the identified budget failure and its completed prefix are accepted')
    selected = [x for x in old['pending'] if x['ray'] == protocol['ray_index']]
    if len(selected) != 8:
        raise ValueError('unchanged original eight-interval ray')
    for index, row in enumerate(result['intervals']):
        if (row['lo'], row['hi']) != (selected[index]['lo'], selected[index]['hi']):
            raise ValueError('exact complete prior interval prefix')
        name = f'INTERVAL_{index:02}.npz'; data = members[name]
        if len(data) != row['artifact']['bytes'] or I.sha(data) != row['artifact']['sha256']:
            raise ValueError('prior completed interval artifact')
        if json.loads(members[f'INTERVAL_{index:02}.json']) != row:
            raise ValueError('prior completed interval scalar record')
    remaining = selected[7:]
    if [(x['lo'], x['hi']) for x in remaining] != [tuple(x) for x in protocol['remaining_intervals']]:
        raise ValueError('only the one presealed missing interval may execute')
    coefficients = []; offsets = [0]
    for w, pin in zip(worlds, result['coefficient_archives']):
        budget(); body = members[pin['file']]
        if (len(body) != pin['bytes'] or I.sha(body) != pin['sha256'] or pin['world'] != w['world_index']):
            raise ValueError('whole retained world coefficient identity')
        plain = gzip.decompress(body)
        if len(plain) > 8 << 20:
            raise ValueError('bounded exact coefficient payload')
        record = json.loads(plain); rows = record['envelopes']
        if record['world'] != w['world_index'] or len(rows) != len(w['h']):
            raise ValueError('original coefficient world/state order')
        block = []
        for row in rows:
            if len(row) != 3:
                raise ValueError('three original Q actions')
            cells = []
            for cell in row:
                if len(cell) != 4:
                    raise ValueError('four exact retained coefficients')
                a, b, m, h = map(I.fraction, cell)
                if m < 0 or not 1 <= h <= 49:
                    raise ValueError('nonnegative absolute and bounded hidden sums')
                e = A.RELATIVE_ALLOWANCE * m + (h + 98 * A.TREE_FACTOR) * A.ETA / 2
                bound = A.TREE_FACTOR * ((1 + A.U) * m + 98 * A.ETA / 2)
                if bound > A.MAX_FINITE:
                    raise ArithmeticError('retained overflow premise')
                cells.append(A.Envelope(a, b, m, h, e, bound))
                work['retained_envelopes_decoded'] = work.get('retained_envelopes_decoded', 0) + 1
            block.append(cells)
        coefficients.append(block); offsets.append(offsets[-1] + len(block))
        work['retained_coefficient_worlds_authenticated'] = work.get('retained_coefficient_worlds_authenticated', 0) + 1
    return coefficients, offsets, remaining, result
