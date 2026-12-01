"""Authenticate original archives and bind stored row words; no new forward/DP."""
import ast
from contextlib import ExitStack
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile

from exact_screen import Row, SemanticLabel, SIGN_BIT, MAG_MASK, ONE_WORD, parts, count

MAX_MEMBER = 32 << 20
MAX_TOTAL = 256 << 20
ARMS = ('KEEP', 'FULL', 'SIGN', 'CONF')
DETAIL = ('actions', 'values', 'occupancy', 'raw_gap', 'scores')
ARRAYS = {'belief', 'logits', 'posterior'} | {a + '/' + k for a in ARMS for k in DETAIL}
TERMINAL = (0, 4, 5)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def pin(body):
    return {'bytes': len(body), 'sha256': sha(body)}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def require_pin(body, expected):
    if pin(body) != {k: expected[k] for k in ('bytes', 'sha256')}:
        raise ValueError('complete original file identity differs')
    return body


def regular(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or expected['bytes'] > MAX_MEMBER:
        raise ValueError('bounded regular original input required')
    with path.open('rb') as stream:
        body = stream.read(expected['bytes'] + 1)
    return require_pin(body, expected)


def member(archive, name, work, budget):
    budget()
    item = name if isinstance(name, zipfile.ZipInfo) else archive.getinfo(name)
    if item.file_size > MAX_MEMBER or work.get('archive_member_bytes_read', 0) + item.file_size > MAX_TOTAL:
        raise ValueError('complete repeated-member read byte cap')
    raw = archive.read(item)
    count(work, 'archive_member_reads')
    count(work, 'archive_member_bytes_read', len(raw))
    return raw


def zip_complete(body, expected_count, work, budget, inventories, role):
    archive = zipfile.ZipFile(io.BytesIO(body))
    try:
        names = archive.namelist()
        if len(names) != expected_count or len(names) != len(set(names)):
            raise ValueError('complete original ZIP member schema')
        manifest = {}
        for item in archive.infolist():
            budget()
            path = PurePosixPath(item.filename)
            if (item.is_dir() or path.is_absolute() or '..' in path.parts
                    or item.file_size > MAX_MEMBER or '\x00' in item.filename):
                raise ValueError('bounded ordinary ZIP member')
            raw = member(archive, item, work, budget)
            manifest[item.filename] = pin(raw)
            count(work, 'archive_members_verified')
        inventories[role] = manifest
        return archive
    except BaseException:
        archive.close()
        raise


def npy(body):
    if not body.startswith(b'\x93NUMPY') or body[6:8] not in (b'\x01\x00', b'\x02\x00'):
        raise ValueError('plain original NPY v1/v2 required')
    width = 2 if body[6] == 1 else 4
    length = int.from_bytes(body[8:8 + width], 'little')
    end = 8 + width + length
    if length > 65536 or end > len(body):
        raise ValueError('bounded NPY header')
    header = ast.literal_eval(body[8 + width:end].decode('latin1').strip())
    if (set(header) != {'descr', 'fortran_order', 'shape'}
            or header['fortran_order'] is not False or header['descr'] not in ('<f8', '<i8')
            or type(header['shape']) is not tuple or not 1 <= len(header['shape']) <= 2
            or any(type(n) is not int or n <= 0 for n in header['shape'])):
        raise ValueError('complete C-order original F64/I64 array')
    size = 1
    for n in header['shape']:
        size *= n
    if size * 8 != len(body) - end:
        raise ValueError('NPY shape/payload byte size')
    return header, body[end:]


def json_gzip(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        body = stream.read(8 * 1024 * 1024 + 1)
    if len(body) > 8 * 1024 * 1024:
        raise ValueError('bounded original JSON expansion')
    return json.loads(body)


def word(value):
    if type(value) not in (float, int):
        raise ValueError('original numeric scalar')
    answer = struct.unpack('<Q', struct.pack('<d', value))[0]
    parts(answer)
    return answer


def numeric_key(value):
    parts(value)
    if value & MAG_MASK == 0:
        value = 0
    return ((~value) & ((1 << 64) - 1)) if value & SIGN_BIT else value | SIGN_BIT


def pair_bounded(a, b):
    parts(a); parts(b)
    return (a & MAG_MASK <= ONE_WORD and b & MAG_MASK <= ONE_WORD
            and ((a & MAG_MASK == 0 and b & MAG_MASK == 0) or a == (b ^ SIGN_BIT)))


def selected(scores, masks):
    best = None
    for action, (value, legal) in enumerate(zip(scores, masks)):
        if legal and (best is None or numeric_key(value) > numeric_key(scores[best])):
            best = action
    if best is None:
        raise ValueError('original state has no legal action')
    return best


def oriented(hidden, sign):
    if sign == 1:
        return hidden
    if sign != -1:
        raise ValueError('original sign must be +/-1')
    result = bytearray(hidden)
    for i in range(7, len(result), 8):
        result[i] ^= 128
    return bytes(result)


def load(config, protocol, work, budget, checkpoint):
    if set(config) != {'schema', 'b49_archive', 'posterior_archive', 'attainment_archive'}:
        raise ValueError('three exact original input locators only')
    if config['schema'] != 'hepta-fit53-b49-screen-inputs-v1':
        raise ValueError('input schema')
    inventories = {}
    bodies = {}
    for role in ('b49', 'posterior', 'attainment'):
        budget()
        raw = regular(config[role + '_archive'], protocol['input_wholepins'][role + '_outer'])
        bodies[role] = raw
        count(work, 'whole_input_files_authenticated')
        count(work, 'whole_input_bytes_authenticated', len(raw))
        checkpoint('whole_input_authenticated', {'role': role, **pin(raw), 'work': dict(work)})
    with ExitStack() as stack:
        outer = {role: stack.enter_context(zip_complete(bodies[role], members, work, budget,
                    inventories, role + '_outer'))
                 for role, members in (('b49', 26), ('posterior', 41), ('attainment', 97))}
        b49_raw = require_pin(member(outer['b49'], 'actual/owner/RESULTS.zip', work, budget), protocol['input_wholepins']['b49_inner'])
        prior_raw = require_pin(member(outer['posterior'], 'actual/owner/RESULTS.zip', work, budget), protocol['input_wholepins']['posterior_inner'])
        b49 = stack.enter_context(zip_complete(b49_raw, 25, work, budget, inventories, 'b49_inner'))
        prior = stack.enter_context(zip_complete(prior_raw, 326, work, budget, inventories, 'posterior_inner'))
        system_raw = member(b49, '53/SYSTEM.json', work, budget)
        system = json.loads(system_raw)
        if (set(system) != {'fit', 'rows', 'columns', 'matrix_sha256', 'rhs_sha256', 'identities',
                           'exact_radius_source', 'margin', 'affine_proxy_is_not_F64_certificate'}
                or system['fit'] != 53 or system['rows'] != 19060 or system['columns'] != 49
                or system['matrix_sha256'] != protocol['matrix_sha256']
                or system['rhs_sha256'] != protocol['rhs_sha256']
                or system['exact_radius_source'] != 'original Q147'
                or word(system['margin']) != word(1e-8)
                or system['affine_proxy_is_not_F64_certificate'] is not True):
            raise ValueError('original strong B49 system identity')
        with zipfile.ZipFile(io.BytesIO(member(b49, '53/VECTORS.npz', work, budget))) as vectors:
            if vectors.namelist() != ['rhs.npy']:
                raise ValueError('original abstention contains RHS only')
            rhs_header, rhs = npy(member(vectors, 'rhs.npy', work, budget))
        if rhs_header['descr'] != '<f8' or rhs_header['shape'] != (19060,) or sha(rhs) != protocol['rhs_sha256']:
            raise ValueError('original RHS full words')

        att = outer['attainment']
        original_raw = require_pin(member(att, 'inputs/original/ORIGINAL_PROTOCOL.json', work, budget), protocol['input_wholepins']['original_protocol'])
        original = json.loads(original_raw)
        spec = original['fits']['53']
        if len(spec['graphs']) != 32:
            raise ValueError('original32 fixed cohort')
        model_raw = require_pin(member(att, 'inputs/original/models/fit_53.json.gz', work, budget), protocol['input_wholepins']['original_model'])
        require_pin(model_raw, spec['model'])
        model = json_gzip(model_raw)
        w2, b2 = model['network']['w2'], model['network']['b2']
        if len(w2) != 4 or len(b2) != 4 or any(len(row) != 48 for row in w2):
            raise ValueError('original4x49 head schema')
        head_words = tuple(word(value) for row, bias in zip(w2, b2) for value in (*row, bias))
        head_raw = struct.pack('<196Q', *head_words)
        head_sha = sha(head_raw)
        hidden_raw = require_pin(member(att, 'inputs/hidden.original', work, budget), protocol['input_wholepins']['H_whole'])
        require_pin(hidden_raw, spec['hidden'])
        with zipfile.ZipFile(io.BytesIO(hidden_raw)) as hidden_zip:
            if hidden_zip.namelist() != ['H.npy']:
                raise ValueError('complete original H-only NPZ')
            h_header, h_payload = npy(member(hidden_zip, 'H.npy', work, budget))
        if h_header != {'descr': '<f8', 'fortran_order': False, 'shape': (29215, 49)}:
            raise ValueError('whole original H schema')
        prior_result = json.loads(member(prior, 'RESULT.json', work, budget))
        if (prior_result['status'] != 'COMPLETE' or set(prior_result['fits']) != {'11', '23', '37', '53', '71'}
                or len(prior_result['fits']['53']) != 32):
            raise ValueError('original complete factorial status')
        expected_rows, labels, world_pins = [], [], []
        selected_count = 0
        for ordinal, item in enumerate(spec['graphs']):
            budget()
            raw = require_pin(member(att, 'inputs/original/' + item['graph']['path'], work, budget), item['graph'])
            graph = json_gzip(raw)
            n = len(graph['states'])
            keys = [canonical(state).decode() for state in graph['states']]
            if (graph['keys'] != keys or sha(canonical(keys)) != item['state_order_sha256']
                    or graph['state_order_sha256'] != item['state_order_sha256']
                    or len(graph['masks']) != n or len(graph['terminal']) != n):
                raise ValueError('original full state ordering/mask/reward length')
            start, end = item['row_start'], item['row_end']
            if not (type(start) is int and type(end) is int and 0 <= start < end <= 29215 and end - start == n):
                raise ValueError('original exact H slice')
            hidden = h_payload[start * 392:end * 392]
            public = json.loads(member(prior, f'53_{ordinal}/WORLD.json', work, budget))
            record = prior_result['fits']['53'][ordinal]
            identity = {'fit': 53, 'ordinal': ordinal, 'world_index': item['world_index'],
                        'states': n, 'graph_sha256': item['graph']['sha256'],
                        'hidden_slice_sha256': sha(hidden), 'model_sha256': spec['model']['sha256'],
                        'head_sha256': head_sha}
            if (any(record.get(k) != v for k, v in identity.items())
                    or record['whole_world_complete'] is not True
                    or record['full_terminal_words_match_stored_graph'] is not True
                    or record['certificate']['full_terminal_winner_matches_graph_everywhere'] is not True
                    or public['result'] != record or public['completed_arms'] != list(ARMS)
                    or public['reports'] != record['reports'] or set(public['arrays']) != ARRAYS):
                raise ValueError('complete saved world identity and oracle binding')
            arrays = {}
            with zipfile.ZipFile(io.BytesIO(member(prior, f'53_{ordinal}/ARRAYS.npz', work, budget))) as arrays_zip:
                if set(arrays_zip.namelist()) != {name + '.npy' for name in ARRAYS} or len(arrays_zip.namelist()) != 23:
                    raise ValueError('complete23 original array schema')
                for name in sorted(ARRAYS):
                    header, payload = npy(member(arrays_zip, name + '.npy', work, budget))
                    p = public['arrays'][name]
                    observed = {'shape': list(header['shape']),
                                'dtype': {'<f8': 'float64', '<i8': 'int64'}[header['descr']],
                                'sha256': sha(payload)}
                    if observed != p:
                        raise ValueError('original complete array words differ')
                    arrays[name] = (header, payload)
                    count(work, 'prior_array_payloads_authenticated')
            for name, shape, dtype in (('KEEP/scores', (n, 6), '<f8'), ('FULL/scores', (n, 6), '<f8'),
                                       ('KEEP/actions', (n,), '<i8'), ('posterior', (n,), '<f8')):
                if arrays[name][0]['shape'] != shape or arrays[name][0]['descr'] != dtype:
                    raise ValueError('semantic input exact shape/dtype')
            if (sha(arrays['KEEP/actions'][1]) != public['reports']['KEEP']['action_sha256']
                    or sha(arrays['KEEP/occupancy'][1]) != public['reports']['KEEP']['occupancy_sha256']
                    or struct.pack('<' + 'Q' * n, *(word(v) for v in graph['posterior'])) != arrays['posterior'][1]):
                raise ValueError('saved actual actions/posterior identity')
            for node in range(n):
                if node % 128 == 0:
                    budget()
                h = hidden[node * 392:(node + 1) * 392]
                mask = graph['masks'][node]
                terminal = graph['terminal'][node]
                scores = struct.unpack_from('<6Q', arrays['KEEP/scores'][1], node * 48)
                full = struct.unpack_from('<6Q', arrays['FULL/scores'][1], node * 48)
                action = struct.unpack_from('<q', arrays['KEEP/actions'][1], node * 8)[0]
                if (len(mask) != 6 or any(type(v) is not bool for v in mask)
                        or not all(mask[a] for a in TERMINAL) or len(terminal) != 6):
                    raise ValueError('original six-mask/legal terminals')
                for value in scores:
                    parts(value)
                t0, t4, t5 = (word(terminal[a]) for a in TERMINAL)
                if (scores[0] & MAG_MASK or t0 & MAG_MASK or not pair_bounded(scores[4], scores[5])
                        or not pair_bounded(t4, t5) or full[4:] != (t4, t5)
                        or selected(scores, mask) != action):
                    raise ValueError('actual saved class/tie/true terminal words')
                legal = [scores[a] for a in (1, 2, 3) if mask[a]]
                m = max(legal, key=numeric_key) if legal else None
                nonpositive = m is None or numeric_key(m) <= numeric_key(0)
                if action not in TERMINAL:
                    if nonpositive:
                        raise ValueError('STOP tie contradicts saved continuation')
                    if numeric_key(m) < numeric_key(ONE_WORD):
                        expected_rows.extend(((ordinal, node, 'CONTINUE_LOWER', 1, h),
                                              (ordinal, node, 'CONTINUE_UPPER', -1, h)))
                else:
                    truth_zero = t5 & MAG_MASK == 0
                    if not truth_zero:
                        labels.append(SemanticLabel(ordinal, node, item['world_index'], h, action, tuple(mask), t5))
                    if truth_zero and nonpositive:
                        continue
                    if m is not None and numeric_key(m) >= numeric_key(ONE_WORD):
                        raise ValueError('saved terminal could not beat earlier continuation')
                    if truth_zero and action not in (4, 5):
                        raise ValueError('saved STOP could not beat positive continuation')
                    sign = (-1 if t5 & SIGN_BIT else 1) if not truth_zero else (1 if action == 5 else -1)
                    expected_rows.append((ordinal, node, 'CORRECT_TERMINAL', sign, h))
            selected_count += n
            world_pins.append(identity)
            count(work, 'original_worlds_authenticated')
            count(work, 'selected_H_rows_authenticated', n)
            checkpoint('world_authenticated', {'identity': identity, 'work': dict(work)})
        if selected_count != 14413 or len(expected_rows) != 19060 or len(system['identities']) != 19060:
            raise ValueError('complete original32/all19060 row coverage')
        rows, matrix_hash = [], hashlib.sha256()
        for index, (identity, expected) in enumerate(zip(system['identities'], expected_rows)):
            budget()
            ordinal, node, kind, sign, hidden = expected
            if (set(identity) != {'ordinal', 'node', 'kind', 'sign', 'recorded_logit_lower'}
                    or (identity['ordinal'], identity['node'], identity['kind'], identity['sign']) != expected[:4]):
                raise ValueError('exact original SYSTEM row identity/order')
            word(identity['recorded_logit_lower'])  # Finite recorded value; never recompute logs or RHS.
            rhs_word = struct.unpack_from('<Q', rhs, index * 8)[0]
            parts(rhs_word)
            matrix_hash.update(oriented(hidden, sign))
            rows.append(Row(index, ordinal, node, kind, sign, hidden, rhs_word))
            count(work, 'original_matrix_rows_reconstructed_as_bytes')
        if matrix_hash.hexdigest() != protocol['matrix_sha256']:
            raise ValueError('original A full ordered-byte SHA differs')
        auth = {'schema': 'hepta-fit53-b49-screen-input-auth-v1', 'status': 'PASS',
                'worlds': world_pins, 'whole_H_shape': [29215, 49], 'selected_H_rows': 14413,
                'rows': 19060, 'columns': 49, 'matrix_sha256': matrix_hash.hexdigest(),
                'rhs_sha256': sha(rhs), 'system': pin(system_raw), 'head_sha256': head_sha,
                'Q147_source': 'first3 rows of the authenticated original4x49 head',
                'semantic_binding': 'saved KEEP masked argmax plus original true terminal reward/masks',
                'archive_inventories': inventories, 'work': dict(work),
                'new_H_head_DP_solver_calls': 0}
        checkpoint('input_authentication_complete', auth)
        return rows, head_words[:147], labels, auth
