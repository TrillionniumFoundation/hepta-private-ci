"""Fixed 677d, same Q32 CE: finite rational dual bounds, never model adoption.

Prepared source only. The author does not execute this scientific program.
The entry point is for one separately reviewed ROOT-controlled stdlib process.
"""
import hashlib
import importlib.util
import io
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction as F

SCHEMA = 'hepta.fixed677d.same-CE.dual-DP.v1'
CURRENT = '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'
FLOOR_CENTER = '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2'
MAP_SHA = 'f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5'
CORE_SHA = 'bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a'
XZ_SHA = '27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130'
ZIP_SHA = 'ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67'
MANIFEST_SHA = '0bb08a33046c930f7ef71852085eba1eb05a2f15e6c1477806636dbabcb29037'
DATA_COMMIT = 'fe66932432d7967e2e50e3b19487f3f2a215a502'
ARCHIVE_PATH = ('experiments/multimodal_output_portfolio/control/continuation_20261217/'
                'audio_bias_inverse_v1/full_reception/originals_59_failed_prefix.zip.xz')
EMBEDDED = {
    'run_bound': '1de736ef6ed62ee9698109c0ee776c5415b4a456d13091b880b39bd315a90ef1',
    'recovery_quality': 'b71d16562c59a7ada34b606ce1b22bd86027080c37c50abc5aa395c7644cb252',
    'recovery_functional': '329a745282cf285bd9e86008fc159d3ba45ef2ff4f88d7d17adf18e6d08e7481',
}
DOMAINS = ('public_history', 'actor_feature')
CAPS = {
    'source.original.py': 65536, 'input.original.json': 98304,
    'interval_core.original.py': 16384, 'mapping.original.json': 327680,
    'baseline_interval.original.json': 4096, 'ADMISSION.json': 131072,
    'EXP_INTERVALS.json': 131072, 'BASELINE_REPLAY.json': 16384,
    'ZERO_CERTIFICATES.json': 1048576, 'SEARCH.jsonl': 1048576,
    'FINAL_CERTIFICATES.json': 1048576, 'RESULT.json': 65536,
    'RECEIPT.json': 65536, 'ARTIFACT_MANIFEST.json': 16384,
}
MAX_OUTPUT = 4 << 20
MAX_BITS, MAX_WORK, MAX_DP_CALLS = 512, 8000000, 1264
SOFT_CPU, SOFT_WALL = 150, 165
B = None


class Limited(RuntimeError):
    pass


class Rejected(ValueError):
    pass


def guard(ok, message):
    if not ok:
        raise Rejected(message)


class Budget:
    def __init__(self):
        self.wall0, self.cpu0 = time.monotonic(), time.process_time()
        self.units = self.checks = self.dp_calls = self.peak_bits = 0
        self.exp_calls = self.log_calls = 0
        self.interval_work = {'exp_terms': 0, 'exp_squares': 0, 'log_terms': 0}

    def clock(self):
        if time.monotonic() - self.wall0 >= SOFT_WALL:
            raise Limited('one shared wall budget')
        if time.process_time() - self.cpu0 >= SOFT_CPU:
            raise Limited('one shared CPU budget')

    def tick(self, amount=1):
        self.units += amount
        if self.units > MAX_WORK:
            raise Limited('one shared work-unit budget')
        if self.units % 256 == 0:
            self.clock()

    def keep(self, value):
        guard(type(value) is F, 'Fraction arithmetic only')
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.peak_bits = max(self.peak_bits, bits)
        if bits > MAX_BITS:
            raise Limited('DP rational bit budget')
        return value

    def record(self):
        return {'work_units': self.units, 'checks': self.checks,
                'dp_calls': self.dp_calls, 'peak_DP_rational_bits': self.peak_bits,
                'exp_calls': self.exp_calls, 'log_calls': self.log_calls,
                'interval_work': dict(self.interval_work),
                'CPU_seconds': time.process_time() - self.cpu0,
                'wall_seconds': time.monotonic() - self.wall0,
                'maxrss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def need(ok, message):
    B.tick()
    B.checks += 1
    guard(ok, message)


def add(a, b):
    B.tick()
    return B.keep(a + b)


def sub(a, b):
    B.tick()
    return B.keep(a - b)


def mul(a, b):
    B.tick()
    return B.keep(a * b)


def div(a, b):
    B.tick()
    need(b != 0, 'nonzero exact divisor')
    return B.keep(a / b)


def total(values):
    answer = F(0)
    for value in values:
        answer = add(answer, value)
    return answer


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def rat(value):
    need(type(value) is list and len(value) == 2, 'rational pair schema')
    for word in value:
        need(type(word) is str and 0 < len(word) <= 160, 'bounded decimal token')
        need(word == str(int(word)), 'canonical decimal token')
    need(int(value[1]) > 0, 'positive denominator')
    return B.keep(F(int(value[0]), int(value[1])))


def endpoint(value):
    need(type(value) is dict and set(value) == {'numerator', 'denominator'},
         'CE endpoint object schema, not a quality pair')
    return rat([value['numerator'], value['denominator']])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {'bytes': len(raw), 'sha256': sha(raw),
            'computed_git_object': hashlib.sha1(
                b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def canonical(value, newline=True):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode() + (b'\n' if newline else b'')


def unique_object(items):
    result = {}
    for key, value in items:
        guard(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def parsed(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(Rejected('JSON nonfinite')))


def read_file(path, cap, wanted=None):
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        guard(not parent.is_symlink(), 'no symlink in admitted path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        guard(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap, 'bounded regular input')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
        after = os.fstat(fd)
        guard((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
              == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
              'input unchanged while read')
        guard(len(raw) == before.st_size and (wanted is None or sha(raw) == wanted),
              'input size and SHA')
        return raw
    finally:
        os.close(fd)


class Output:
    def __init__(self, root):
        self.root, self.sizes = Path(root).absolute(), {}
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.stream = None

    def save(self, name, raw):
        guard(name in CAPS and name not in self.sizes and type(raw) is bytes,
              'declared create-only output')
        guard(len(raw) <= CAPS[name] and sum(self.sizes.values()) + len(raw) <= MAX_OUTPUT,
              'individual and cumulative output budgets')
        with (self.root / name).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        guard(read_file(self.root / name, max(1, CAPS[name])) == raw, 'output full readback')
        self.sizes[name] = len(raw)

    def save_json(self, name, value):
        self.save(name, canonical(value))

    def open_search(self):
        self.stream = (self.root / 'SEARCH.jsonl').open('xb')
        self.sizes['SEARCH.jsonl'] = 0

    def log(self, value):
        raw = canonical(value)
        guard(self.stream is not None and self.sizes['SEARCH.jsonl'] + len(raw)
              <= CAPS['SEARCH.jsonl'] and sum(self.sizes.values()) + len(raw) <= MAX_OUTPUT,
              'bounded full search log')
        self.stream.write(raw)
        self.sizes['SEARCH.jsonl'] += len(raw)

    def close_search(self):
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
            self.stream = None

    def manifest(self):
        records = []
        for name in sorted(self.sizes):
            raw = read_file(self.root / name, max(1, CAPS[name]))
            guard(len(raw) == self.sizes[name], 'final output length')
            records.append({'name': name, **identity(raw)})
        self.save_json('ARTIFACT_MANIFEST.json', {
            'schema': SCHEMA + '.artifacts', 'files': records,
            'manifest_excludes_itself': True, 'all_output_caps_enforced_by_source': True,
            'total_before_manifest': sum(self.sizes.values())})


def history(pieces):
    return b''.join(len(piece).to_bytes(8, 'big') + piece for piece in pieces)


def row(terms):
    return [[j, *pair(value)] for j, value in sorted(terms.items()) if value]


def sdot(terms, vector):
    return total(mul(rat([n, d]), vector[j]) for j, n, d in terms)


def configure():
    need(sys.version_info[:3] == (3, 12, 16) and sys.platform == 'linux',
         'new bounded stdlib Python 3.12.16 profile')
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (160, 161))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    available = sorted(os.sched_getaffinity(0))
    need(bool(available), 'nonempty allowed CPU affinity')
    os.sched_setaffinity(0, {available[0]})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    def alarm(_signum, _frame):
        signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 175 - (time.monotonic() - B.wall0)))
        raise Limited('170-second interrupt; 175-second hard process exit')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 170 - (time.monotonic() - B.wall0)))
    sys.dont_write_bytecode = True
    return {'python': sys.version, 'executable': sys.executable, 'uname': list(os.uname()),
            'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
            'CPU': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'FSIZE': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'NOFILE': list(resource.getrlimit(resource.RLIMIT_NOFILE)),
            'CORE': list(resource.getrlimit(resource.RLIMIT_CORE)),
            'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0),
            'hard_cgroup_memory_or_CPU_claim': False, 'child_processes': 0,
            'private_cloud_profile_admitted': False}


def admit(spec, data_root, mapping_raw):
    need(spec['schema'] == SCHEMA + '.input' and spec['data_commit'] == DATA_COMMIT,
         'fixed new problem input')
    need(spec['domains'] == list(DOMAINS) and spec['current_checkpoint_sha256'] == CURRENT
         and spec['floor_checkpoint_sha256'] == FLOOR_CENTER, 'fixed domains and different centers')
    need(sha(mapping_raw) == MAP_SHA, 'unmodified published public-history mapping')
    mapping = parsed(mapping_raw)
    compressed = read_file(Path(data_root) / ARCHIVE_PATH, 3961184, XZ_SHA)
    need(len(compressed) == 3961184, 'fixed complete failed59 XZ')
    dec = lzma.LZMADecompressor(memlimit=64 << 20)
    raw = dec.decompress(compressed, max_length=23360176)
    need(dec.eof and not dec.unused_data and len(raw) == 23360175 and sha(raw) == ZIP_SHA,
         'bounded single-stream original ZIP')
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) == len({i.filename for i in infos}) == 59, '59 exact unique ZIP names')
    for item in infos:
        need(not item.is_dir() and not item.filename.startswith('/')
             and all(p not in ('', '.', '..') for p in item.filename.split('/'))
             and item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 1
             and 0 < item.file_size <= 4 << 20, 'bounded flat relative original member')
    manifest_raw = z.read('ARTIFACT_MANIFEST.json')
    need(sha(manifest_raw) == MANIFEST_SHA, 'fixed failed-prefix manifest')
    manifest = parsed(manifest_raw)
    files = {v['name']: v for v in manifest['files']}
    need(len(files) == 58 and set(files) | {'ARTIFACT_MANIFEST.json'} == {i.filename for i in infos},
         'manifest covers all original members')
    reads = {}
    def original(name):
        B.clock()
        body = z.read(name)
        need(len(body) == files[name]['bytes'] and sha(body) == files[name]['sha256'],
             'CRC, bytes and manifest SHA: ' + name)
        reads[name] = identity(body)
        return body
    source_pins = {name: identity(original('source_originals/' + name))
                   for name in ('tree.py', 'legacy_model.py', 'codec.py', 'interval.py')}
    core_raw = original('source_originals/interval.py')
    need(sha(core_raw) == CORE_SHA, 'exact original exp/log core')
    need(sha(original('checkpoints/proposed.f32le')) == CURRENT, 'fixed current 677d checkpoint')
    fixed = {}
    need(set(spec['embedded_originals']) == set(EMBEDDED), 'three original metadata roles')
    for key, wanted in EMBEDDED.items():
        body = spec['embedded_originals'][key].encode()
        need(sha(body) == wanted, 'verbatim original metadata: ' + key)
        fixed[key] = parsed(body)
        reads['embedded/' + key] = identity(body)
    floors = fixed['run_bound']['generator_continuation']['quality_floors']
    need(floors == fixed['recovery_quality']['fixed_floors']
         and floors['checkpoint_sha256'] == FLOOR_CENTER, 'unchanged original32 floor origin')
    variables, x0, equations, inequalities, leaves, objectives = [], [], [], [], [], []
    nodes, feature_nodes, aliases, feature_aliases, root_keys = {}, {}, [], [], []
    contexts, atoms = [], []
    def index(c, h, a):
        return 45 * c + 5 * h + a
    for c in range(8):
        t = parsed(original(f'train_candidate/tree_{c:02d}.json'))
        bundle = original(f'train_candidate/tree_{c:02d}.payloads.bin')
        ps, ns, ls, bs = t['payloads'], t['policy_nodes'], t['leaves'], t['first_branches']
        need((len(ps), len(ns), len(ls), len(bs)) == (76, 9, 73, 8), 'canonical complete H2 shape')
        need(t['requested_modalities'] == [True] * 4 and t['root_legal_actions'] == list(range(5)),
             'five legal actions and four fixed requested modalities')
        need(t['payloads_fully_saved'] and t['payload_storage']['count'] == 76
             and not t['payload_storage']['deduplicated'], 'all canonical raw payloads retained')
        need(t['payload_storage']['bundle']['sha256'] == sha(bundle)
             and t['payload_storage']['bundle']['bytes'] == len(bundle), 'bundle identity')
        bodies, at = [], 0
        for j, payload in enumerate(ps):
            need(t['payload_storage']['offsets'][j] == at, 'contiguous raw payload')
            body = bundle[at:at + payload['bytes']]
            at += payload['bytes']
            need(len(body) == payload['bytes'] and sha(body) == payload['sha256'], 'raw payload SHA')
            need(payload['structural_complete'] and payload['decoded_valid']
                 and 0 <= rat(payload['quality']) <= 1, 'saved complete quality, not target rescoring')
            bodies.append(body)
        need(at == len(bundle), 'exact bundle end')
        h0, mask = bytes.fromhex(ns[0]['state_f32_hex']), struct.pack('<4f', 1, 1, 1, 1)
        root = (h0, mask)
        need(len(h0) == 64 and t['encoder_memory']['f32_hex'] == h0.hex(), 'fixed initial memory')
        root_keys.append(history(root))
        need(sha(root_keys[-1]) == t['initial_public_sha256'], 'full root history and saved digest')
        k = ns[0]['integer_counts']
        for h, node in enumerate(ns):
            need(node['legal_actions'] == list(range(5)) and node['completed_modalities'] == [True] * 4
                 and node['remaining_refines'] == (2 if h == 0 else 1), 'node public menu and budget')
            ell = node['integer_counts']
            need(len(ell) == 5 and sum(ell) == 16 and min(ell) >= 1, 'original D16 minmass')
            if h:
                a = (h - 1) // 2
                key = history(root + (bytes([a]), bodies[4 + 9 * (h - 1)]))
                need(sha(key) == bs[h - 1]['public_key'] and bs[h - 1]['first_action'] == a,
                     'full raw child history')
                reach = F(k[a], 32)
            else:
                key, reach = root_keys[-1], F(1)
            need(sha(key) == node['public_history_sha256'], 'node public history digest')
            if key in nodes:
                old_c, old_h, old_node = nodes[key]
                need(old_c == c and old_h == 1 and h == 2 and node == old_node,
                     'exact public alias and equal incoming chance mass')
                aliases.append((c, old_h, h))
                for a in range(5):
                    equations.append({'kind': 'alias', 'terms': row({index(c, h, a): F(1),
                                      index(c, old_h, a): F(-1)}), 'rhs': pair(F(0))})
            else:
                nodes[key] = (c, h, node)
            rem = node['remaining_refines']
            feature = bytes.fromhex(node['state_f32_hex']) + struct.pack('<2f', rem / 2, (2 - rem) / 2) + mask
            need(len(feature) == 88, 'exact original22 F32 actor input words')
            if feature in feature_nodes:
                old_c, old_h = feature_nodes[feature]
                need(old_c == c and old_h == h - 1 and h in (2, 4, 6, 8),
                     'feature alias is a same-action equal-reach sibling pair')
                need(ns[old_h]['policy_f32_hex'] == node['policy_f32_hex']
                     and ns[old_h]['integer_counts'] == ell, 'saved alias output identity only')
                feature_aliases.append((c, old_h, h))
            else:
                feature_nodes[feature] = (c, h)
            flow = {index(c, h, a): F(1) for a in range(5)}
            if h:
                flow[index(c, 0, (h - 1) // 2)] = F(-1, 2)
            equations.append({'kind': 'flow', 'terms': row(flow), 'rhs': pair(F(0 if h else 1))})
            for a in range(5):
                j = index(c, h, a)
                variables.append({'index': j, 'context': c, 'node': h, 'action': a})
                x0.append(mul(reach, F(ell[a], 16)))
                mm = {j: F(1)}
                if h:
                    mm[index(c, 0, (h - 1) // 2)] = F(-1, 32)
                inequalities.append({'kind': 'minmass', 'terms': row(mm),
                                     'rhs': pair(F(0) if h else F(1, 16))})
                objectives.append([])
        qrows = [{}, {}, {}, {}]
        for ell, leaf in enumerate(ls):
            if ell == 0:
                h, a, chance, path = 0, 4, F(1), ['STOP']
            else:
                r, offset = divmod(ell - 1, 9)
                h, first, sigma = 1 + r, r // 2, (-1, 1)[r % 2]
                a, chance = (4, F(1)) if offset == 0 else ((offset - 1) // 2, F(1, 2))
                path = [first, sigma, 'STOP'] if offset == 0 else [first, sigma, a, (-1, 1)[(offset - 1) % 2]]
            j = index(c, h, a)
            need(leaf['path'] == path and mul(x0[j], chance) == F(leaf['count'], 1024),
                 'canonical leaf law')
            need(leaf['structural_complete'] and leaf['terminal_status'] == 'complete'
                 and leaf['count'] > 0, 'all73 positive complete leaves')
            qs = [rat(ps[p]['quality']) for p in leaf['payload_ids']]
            joint = add(div(total(qs), F(8)), div(min(qs), F(2)))
            fee = F(8 + 5 * leaf['depth'] + 1 + (leaf['depth'] < 2), 64)
            need(joint == rat(leaf['quality']) and fee == rat(leaf['fee'])
                 and sub(joint, fee) == rat(leaf['reward']), 'saved quality, fee, reward relation')
            need(round(mul(sub(joint, fee), F(1 << 32))) == leaf['reward_q32_raw'], 'same Q32 payoff')
            for modality in range(4):
                qrows[modality][j] = add(qrows[modality].get(j, F(0)), mul(chance, qs[modality]))
            lid = len(leaves)
            leaves.append({'index': lid, 'context': c, 'leaf': ell, 'path': path,
                           'variable': j, 'chance': pair(chance), 'reward_q32_raw': leaf['reward_q32_raw'],
                           'quality': list(map(pair, qs))})
            objectives[j].append([lid, *pair(div(chance, F(8)))])
            atoms.append({'count': leaf['count'], 'reward_q32_raw': leaf['reward_q32_raw'],
                          'continuation_f64_bits': '0000000000000000'})
        frow = floors['rows'][c]
        need(frow['video_id'] == t['video_id'], 'original floor context')
        means = [total(mul(value, x0[j]) for j, value in qrows[m].items()) for m in range(4)]
        for modality in range(4):
            kap = rat(frow['policy_law_quality_floor'][modality])
            need(means[modality] >= kap, 'current677d feasible for original floor')
            inequalities.append({'kind': 'quality', 'context': c, 'modality': modality,
                                 'terms': row(qrows[modality]), 'rhs': pair(kap)})
        need(list(map(pair, means)) == fixed['recovery_quality']['candidate']['contexts'][c]['policy_weighted_quality'],
             'saved recovery means match rebuilt physical law')
        contexts.append({'video_id': t['video_id'], 'floors': frow['policy_law_quality_floor'],
                         'baseline_means': list(map(pair, means)), 'root_counts': k})
    need(len(set(root_keys)) == 8 and len(nodes) == 64 and len(feature_nodes) == 40,
         'fixed distinct roots, public groups and actor feature groups')
    need(aliases == [(c, 1, 2) for c in range(8)]
         and feature_aliases == [(c, h - 1, h) for c in range(8) for h in (2, 4, 6, 8)],
         'complete fixed equal-reach alias sets, no hidden features')
    for rr in equations:
        need(sdot(rr['terms'], x0) == rat(rr['rhs']), 'baseline original equality')
    for rr in inequalities:
        need(sdot(rr['terms'], x0) >= rat(rr['rhs']), 'baseline original inequality')
    strict_input = original('train_candidate/interval_input.json')
    need(canonical({'eta_f64_bits': '3ff0000000000000', 'atoms': atoms}, False) == strict_input,
         'exact original584-atom strict input')
    interval_raw = original('train_candidate/interval.json')
    interval = parsed(interval_raw)
    center = min(l['reward_q32_raw'] for l in leaves)
    for leaf in leaves:
        leaf['shifted_exponent_numerator_q32'] = leaf['reward_q32_raw'] - center
    rebuilt = {'schema': 'hepta.frozen677d.same-Q32-CE.occupancy-mapping.v1',
               'variables': variables, 'baseline_occupancy': list(map(pair, x0)),
               'equalities': equations, 'greater_equal_inequalities': inequalities,
               'objective_terms_by_variable': objectives, 'leaves': leaves,
               'center_q32_raw': center, 'Q': 1 << 32, 'global_context_probability': pair(F(1, 8)),
               'exponential_coefficients_computed': False, 'optimizer_executed': False,
               'all_variables_nonnegative': True}
    need(canonical(rebuilt) == mapping_raw, 'complete frozen public matrix original bytes')
    need(interval['input_sha256'] == sha(strict_input) and interval['atom_count'] == 584
         and interval['total_count'] == 8192 and endpoint(interval['center']) == F(center, 1 << 32),
         'current same-CE interval identity')
    need(center == 2662452046 and len({l['reward_q32_raw'] for l in leaves}) == 408
         and max(l['shifted_exponent_numerator_q32'] for l in leaves) == 833634973,
         'fixed408 exponent calls, all arguments below one half')
    need(all(rat(l['quality'][0]) == 1 for l in leaves)
         and all(rat(c['floors'][0]) == 1 for c in contexts), 'text multiplier may stay zero exactly')
    return mapping, core_raw, interval_raw, interval, atoms, {
        'schema': SCHEMA + '.admission', 'input_members': reads, 'source_pins': source_pins,
        'contexts': contexts, 'public_alias_pairs': aliases, 'feature_alias_pairs': feature_aliases,
        'public_groups': 64, 'feature_groups': 40, 'current_checkpoint_sha256': CURRENT,
        'floor_checkpoint_sha256': FLOOR_CENTER, 'full_matrix_bytes_rebuilt': True,
        'all608_raw_payloads_verified': True, 'target_rescoring': False,
        'dev_tree_or_target_read': False, 'computed_git_identities_are_not_publication_claims': True}


def split_matrix(mapping, domain, context):
    start = 45 * context
    equal, greater = [], []
    for source, destination in ((mapping['equalities'], equal),
                                (mapping['greater_equal_inequalities'], greater)):
        for rr in source:
            if rr['terms'][0][0] // 45 != context:
                continue
            need(all(j // 45 == context for j, _, _ in rr['terms']), 'no cross-root matrix row')
            item = dict(rr)
            item['terms'] = [(j - start, rat([n, d])) for j, n, d in rr['terms']]
            item['rhs'] = rat(rr['rhs'])
            destination.append(item)
    if domain == 'actor_feature':
        for a in (1, 2, 3):
            for b in range(5):
                equal.append({'kind': 'alias', 'terms': [(5 * (1 + 2 * a) + b, F(-1)),
                             (5 * (2 + 2 * a) + b, F(1))], 'rhs': F(0)})
    need(len(equal) == (14 if domain == 'public_history' else 29) and len(greater) == 49,
         'exact domain row dimensions')
    quality = [[F(0)] * 45 for _ in range(4)]
    kappa = [F(0)] * 4
    for rr in greater:
        if rr['kind'] == 'quality':
            m = rr['modality']
            kappa[m] = rr['rhs']
            for j, coefficient in rr['terms']:
                quality[m][j] = coefficient
    return {'domain': domain, 'context': context, 'equal': equal, 'greater': greater,
            'quality': quality, 'kappa': kappa}


def minimal(values):
    need(len(values) == 5, 'five-action vector')
    best = 0
    for j in range(1, 5):
        B.tick()
        if values[j] < values[best]:
            best = j
    low = values[best]
    slack = [sub(value, low) for value in values]
    answer = add(low, div(total(slack), F(16)))
    counts = [1] * 5
    counts[best] += 11
    return low, slack, answer, counts


def propose_dual(block, lower, upper, quality_lambda):
    B.dp_calls += 1
    need(B.dp_calls <= MAX_DP_CALLS, 'one shared1264 DP-call cap')
    need(len(quality_lambda) == 4 and quality_lambda[0] == 0
         and all(F(0) <= value <= 65536 for value in quality_lambda), 'fixed nonnegative multiplier domain')
    modified = [sub(lower[j], total(mul(quality_lambda[m], block['quality'][m][j])
                                   for m in range(4))) for j in range(45)]
    y, mm, counts = [F(0)] * 9, [[F(0)] * 5 for _ in range(9)], [None] * 9
    alias_y, root_values = {}, [F(0)] * 5
    for a in range(4):
        hm, hp = 1 + 2 * a, 2 + 2 * a
        vm, vp = modified[5 * hm:5 * hm + 5], modified[5 * hp:5 * hp + 5]
        joined = block['domain'] == 'actor_feature' or a == 0
        if joined:
            averaged = [div(add(x, z), F(2)) for x, z in zip(vm, vp)]
            low, slack, value, menu = minimal(averaged)
            y[hm] = y[hp] = low
            mm[hm], mm[hp] = list(slack), list(slack)
            counts[hm], counts[hp] = list(menu), list(menu)
            for b in range(5):
                alias_y[(hm, hp, b)] = div(sub(vp[b], vm[b]), F(2))
            root_values[a] = value
        else:
            ym, sm, tm, cm = minimal(vm)
            yp, sp, tp, cp = minimal(vp)
            y[hm], y[hp], mm[hm], mm[hp], counts[hm], counts[hp] = ym, yp, sm, sp, cm, cp
            root_values[a] = div(add(tm, tp), F(2))
    root_values[4] = modified[4]
    y[0], mm[0], root_value, counts[0] = minimal(root_values)
    equal_weights = []
    for rr in block['equal']:
        if rr['kind'] == 'flow':
            columns = [j for j, coefficient in rr['terms'] if coefficient == 1]
            need(len(columns) == 5 and len({j // 5 for j in columns}) == 1, 'flow-row node identity')
            equal_weights.append(y[columns[0] // 5])
        else:
            minus = [j for j, coefficient in rr['terms'] if coefficient == -1]
            plus = [j for j, coefficient in rr['terms'] if coefficient == 1]
            need(len(minus) == len(plus) == 1 and minus[0] % 5 == plus[0] % 5,
                 'same-action linear alias row')
            equal_weights.append(alias_y[(minus[0] // 5, plus[0] // 5, plus[0] % 5)])
    inequality_weights = []
    for rr in block['greater']:
        if rr['kind'] == 'quality':
            inequality_weights.append(quality_lambda[rr['modality']])
        else:
            columns = [j for j, coefficient in rr['terms'] if coefficient == 1]
            need(len(columns) == 1, 'minmass column identity')
            j = columns[0]
            inequality_weights.append(mm[j // 5][j % 5])
    value = add(root_value, total(mul(lam, k) for lam, k in zip(quality_lambda, block['kappa'])))
    certificate = {'domain': block['domain'], 'context': block['context'],
                   'quality_lambda': list(quality_lambda), 'equal_y': equal_weights,
                   'greater_lambda': inequality_weights, 'value': value,
                   'node_minima': y, 'relaxed_D16_counts': counts}
    verify_dual_and_witness(block, lower, upper, certificate)
    return certificate


def verify_dual_and_witness(block, lower, upper, certificate):
    """Direct original sparse-column verification, independent of the DP recurrence."""
    columns, objective = [F(0)] * 45, F(0)
    need(len(certificate['equal_y']) == len(block['equal'])
         and len(certificate['greater_lambda']) == len(block['greater']), 'complete dual dimensions')
    for rows, weights, nonnegative in ((block['equal'], certificate['equal_y'], False),
                                       (block['greater'], certificate['greater_lambda'], True)):
        for rr, weight in zip(rows, weights):
            need(not nonnegative or weight >= 0, 'dual inequality multiplier sign')
            objective = add(objective, mul(rr['rhs'], weight))
            for j, coefficient in rr['terms']:
                columns[j] = add(columns[j], mul(coefficient, weight))
    need(all(x == c for x, c in zip(columns, lower)), 'all45 original dual columns equal lower cost')
    need(objective == certificate['value'], 'original matrix dual objective')
    menus = certificate['relaxed_D16_counts']
    x = []
    for h, menu in enumerate(menus):
        need(len(menu) == 5 and min(menu) == 1 and max(menu) == 12 and sum(menu) == 16,
             'abstract minmass extreme menu, not an NN realization')
        reach = F(1) if h == 0 else F(menus[0][(h - 1) // 2], 32)
        x.extend(mul(reach, F(k, 16)) for k in menu)
    for rr in block['equal']:
        need(total(mul(coefficient, x[j]) for j, coefficient in rr['terms']) == rr['rhs'],
             'relaxed witness flow and complete domain aliases')
    for rr in block['greater']:
        if rr['kind'] == 'minmass':
            need(total(mul(coefficient, x[j]) for j, coefficient in rr['terms']) >= rr['rhs'],
                 'relaxed witness exact positive minmass')
    means = [total(mul(q, xx) for q, xx in zip(row_values, x)) for row_values in block['quality']]
    lo = total(mul(c, xx) for c, xx in zip(lower, x))
    hi = total(mul(c, xx) for c, xx in zip(upper, x))
    residuals = [sub(q, k) for q, k in zip(means, block['kappa'])]
    corrected = sub(lo, total(mul(lam, residual) for lam, residual
                             in zip(certificate['quality_lambda'], residuals)))
    need(corrected == objective, 'relaxed witness attains modified objective')
    certificate.update(original_matrix_dual_checked=True, witness_quality_means=means,
                       witness_floor_residuals=residuals,
                       witness_satisfies_this_context_four_floors=all(v >= 0 for v in residuals),
                       witness_cost_interval=[lo, hi], neural_realization=None)


def json_value(value):
    if type(value) is F:
        return pair(value)
    if type(value) in (list, tuple):
        return [json_value(v) for v in value]
    if type(value) is dict:
        return {str(k): json_value(v) for k, v in value.items()}
    guard(value is None or type(value) in (str, int, bool, float), 'bounded report value type')
    return value


def core_call(core, name, *args):
    B.clock()
    before = sum(B.interval_work.values())
    answer = getattr(core, name)(*args, B.interval_work)
    B.tick(sum(B.interval_work.values()) - before)
    if name == 'exp_negative':
        B.exp_calls += 1
        need(B.exp_calls <= 408 and B.interval_work['exp_terms'] <= 16320
             and B.interval_work['exp_squares'] == 0, 'one fixed shared exponent cache')
    else:
        B.log_calls += 1
        need(B.log_calls <= 7 and B.interval_work['log_terms'] <= 672, 'one shared strict log budget')
    B.clock()
    return answer


def coefficients(core, mapping, atoms, saved_interval):
    need(core.BITS == 192 and core.EXP_DEGREE == 40 and core.LOG_TERMS == 96,
         'unchanged original interval constants')
    rewards = sorted({leaf['reward_q32_raw'] for leaf in mapping['leaves']})
    center = F(mapping['center_q32_raw'], 1 << 32)
    cache = {}
    for reward in rewards:
        argument = sub(F(reward, 1 << 32), center)
        need(0 <= argument < F(1, 2), 'fixed centered exponent domain')
        cache[reward] = core_call(core, 'exp_negative', argument)
    lower, upper = [F(0)] * 360, [F(0)] * 360
    for leaf in mapping['leaves']:
        lo, hi = cache[leaf['reward_q32_raw']]
        j, chance = leaf['variable'], rat(leaf['chance'])
        lower[j] = add(lower[j], mul(chance, F(lo, core.GRID)))
        upper[j] = add(upper[j], mul(chance, F(hi, core.GRID)))
    lo_sum = sum(a['count'] * cache[a['reward_q32_raw']][0] for a in atoms)
    hi_sum = sum(a['count'] * cache[a['reward_q32_raw']][1] for a in atoms)
    pl, pu = max(F(1, 8192), F(lo_sum, 8192 * core.GRID)), min(F(1), F(hi_sum, 8192 * core.GRID))
    log_two = core_call(core, 'log_unit', F(2))
    log_lo = F(core_call(core, 'log_positive', pl, log_two)[0], core.GRID)
    log_hi = F(core_call(core, 'log_positive', pu, log_two)[1], core.GRID)
    ce_lo = max(center, sub(center, log_hi))
    ce_hi = min(F(max(rewards), 1 << 32), sub(center, log_lo))
    need(pl == endpoint(saved_interval['partition_interval']['lower'])
         and pu == endpoint(saved_interval['partition_interval']['upper'])
         and ce_lo == endpoint(saved_interval['ce_interval']['lower'])
         and ce_hi == endpoint(saved_interval['ce_interval']['upper']),
         'cached numeric partition and CE exactly equal original current677d interval')
    baseline = [rat(q) for q in mapping['baseline_occupancy']]
    need(div(total(mul(c, x) for c, x in zip(lower, baseline)), F(8)) == pl
         and div(total(mul(c, x) for c, x in zip(upper, baseline)), F(8)) == pu,
         'same root-mass convention and old policy lower/upper cost')
    return lower, upper, log_two, cache, {
        'center': pair(center), 'partition': [pair(pl), pair(pu)],
        'CE': [pair(ce_lo), pair(ce_hi)], 'matches_all_four_saved_numeric_endpoints': True,
        'matches_original_work_metadata': False, 'new_NN_or_model_execution': False}


def cost_bound(core, log_two, mapping, interval, values, bound_origin):
    need(len(values) == 8, 'all eight conditional roots in one global bound')
    lower_cost = div(total(values), F(8))
    need(F(1, 8192) <= lower_cost <= endpoint(interval['partition_interval']['lower']) <= 1,
         'positive useful dual cost and actual feasible baseline consistency')
    log_lower = F(core_call(core, 'log_positive', lower_cost, log_two)[0], core.GRID)
    upper_ce = sub(F(mapping['center_q32_raw'], 1 << 32), log_lower)
    current_lo = endpoint(interval['ce_interval']['lower'])
    need(upper_ce >= current_lo, 'same-objective upper and actual NN lower consistent')
    gap = sub(upper_ce, current_lo)
    return {'bound_origin': bound_origin, 'root_mass': 'conditional1; global1/8',
            'scaled_cost_lower': pair(lower_cost), 'strict_log_lower': pair(log_lower),
            'same_Q32_CE_upper': pair(upper_ce), 'actual677d_CE_lower': pair(current_lo),
            'NN_actor_only_Q32_gain_upper': pair(gap),
            'unquantized_gain_upper_with_two_rounding_errors': pair(add(gap, F(1, 1 << 32))),
            'optimality_claim': False, 'new_neural_policy_or_weights': None}


def run(source_raw, input_raw, spec, data_root, mapping_raw, out, state):
    mapping, core_raw, interval_raw, saved_interval, atoms, admission = admit(spec, data_root, mapping_raw)
    out.save('interval_core.original.py', core_raw)
    out.save('baseline_interval.original.json', interval_raw)
    out.save_json('ADMISSION.json', admission)
    module_spec = importlib.util.spec_from_file_location('frozen_exact_interval', out.root / 'interval_core.original.py')
    core = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(core)
    lower, upper, log_two, cache, replay = coefficients(core, mapping, atoms, saved_interval)
    out.save_json('EXP_INTERVALS.json', {'schema': SCHEMA + '.exp', 'grid_bits': 192,
        'center_q32_raw': mapping['center_q32_raw'], 'core_sha256': CORE_SHA,
        'rows': [{'reward_q32_raw': r, 'lower_grid_integer': str(lo), 'upper_grid_integer': str(hi)}
                 for r, (lo, hi) in sorted(cache.items())]})
    out.save_json('BASELINE_REPLAY.json', replay)
    blocks = {(domain, c): split_matrix(mapping, domain, c) for domain in DOMAINS for c in range(8)}
    for domain in DOMAINS:
        for c in range(8):
            block = blocks[domain, c]
            cert = propose_dual(block, lower[45 * c:45 * c + 45], upper[45 * c:45 * c + 45], [F(0)] * 4)
            state['zero'][domain].append(cert)
            state['best'][domain].append(cert)
            out.log({'stage': 'zero', 'domain': domain, 'context': c, 'value': pair(cert['value']),
                     'all_original_dual_columns_checked': True})
        state['bounds'][domain] = cost_bound(core, log_two, mapping, saved_interval,
            [certificate['value'] for certificate in state['zero'][domain]], 'all8 zero multipliers')
        state['zero_bounds'][domain] = state['bounds'][domain]
    need(all(state['zero']['actor_feature'][c]['value'] >= state['zero']['public_history'][c]['value']
             for c in range(8)), 'feature zero bound tightens same-cost public zero bound')
    state['zero_bounds'] = dict(state['bounds'])
    out.save_json('ZERO_CERTIFICATES.json', json_value({'certificates': state['zero'], 'bounds': state['zero_bounds']}))
    grid = [F(0)] + [F(1, 1 << (-k)) if k < 0 else F(1 << k) for k in range(-8, 17)]
    need(len(grid) == 26 and list(map(pair, grid)) == spec['multiplier_grid'], 'frozen26 rational grid values')
    for domain in DOMAINS:
        for c in range(8):
            block = blocks[domain, c]
            for modality in (1, 2, 3):
                start = list(state['best'][domain][c]['quality_lambda'])
                for grid_index, value in enumerate(grid):
                    lam = list(start)
                    lam[modality] = value
                    cert = propose_dual(block, lower[45 * c:45 * c + 45], upper[45 * c:45 * c + 45], lam)
                    improved = cert['value'] > state['best'][domain][c]['value']
                    if improved:
                        state['best'][domain][c] = cert
                    out.log({'stage': 'finite_grid', 'domain': domain, 'context': c,
                        'modality': modality, 'grid_index': grid_index, 'lambda': list(map(pair, lam)),
                        'dual_cost_lower': pair(cert['value']), 'strictly_improved_bound': improved,
                        'original_sparse_dual_verified': True,
                        'abstract_witness_quality_feasible': cert['witness_satisfies_this_context_four_floors']})
                    state['finite_trials_completed'] += 1
    state['finite_menu_complete'] = True
    need(B.dp_calls == 1264 and state['finite_trials_completed'] == 1248, 'fixed full finite schedule')
    state['bounds']['public_history'] = cost_bound(core, log_two, mapping, saved_interval,
        [certificate['value'] for certificate in state['best']['public_history']], 'finite nonnegative multiplier grid')
    inherited = [max(state['best']['public_history'][c]['value'], state['best']['actor_feature'][c]['value'])
                 for c in range(8)]
    state['bounds']['actor_feature'] = cost_bound(core, log_two, mapping, saved_interval,
        inherited, 'per-root max of native feature and valid inherited public dual bounds')
    state['feature_bound_origins'] = ['public' if state['best']['public_history'][c]['value'] >
                                    state['best']['actor_feature'][c]['value'] else 'native_feature'
                                    for c in range(8)]
    state['final_bounds_complete'] = True
    state['status'] = 'BOUNDED_DUAL_MENU_COMPLETE'


def main():
    global B
    B = Budget()
    environment = configure()
    guard(len(sys.argv) == 6, 'SOURCE sourceSHA INPUT inputSHA DATA_ROOT OUT')
    source_raw = read_file(sys.argv[0], 65536, sys.argv[1])
    input_raw = read_file(sys.argv[2], 98304, sys.argv[3])
    spec = parsed(input_raw)
    guard(spec['source_sha256'] == sha(source_raw), 'fixed source/input pair')
    mapping_raw = read_file(Path(sys.argv[2]).parent / 'MAPPING.json', 327680, MAP_SHA)
    out = Output(sys.argv[5])
    state = {'schema': SCHEMA, 'status': 'UNKNOWN_NOT_STARTED', 'finite_menu_complete': False,
             'final_bounds_complete': False,
             'finite_trials_completed': 0, 'zero': {d: [] for d in DOMAINS},
             'best': {d: [] for d in DOMAINS}, 'bounds': {}, 'zero_bounds': {},
             'new_neural_policy_or_checkpoint': None, 'production_adopted': False,
             'model_codec_actor_optimizer_library_calls': 0, 'dev_selection': False,
             'global_continuous_optimum_computed': False, 'shared_NN_optimum_computed': False}
    exit_code = 0
    try:
        out.save('source.original.py', source_raw)
        out.save('input.original.json', input_raw)
        out.save('mapping.original.json', mapping_raw)
        out.open_search()
        out.log({'schema': SCHEMA + '.search', 'same_current_checkpoint': CURRENT,
                 'domains': list(DOMAINS), 'order': 'both8zero; domain/context/modality/grid'})
        run(source_raw, input_raw, spec, sys.argv[4], mapping_raw, out, state)
    except Limited as exc:
        state.update(status='UNKNOWN_RESOURCE_WITH_ONLY_COMPLETED_VERIFIED_BOUNDS', error=str(exc))
    except Exception as exc:
        exit_code = 1
        state.update(status='REJECTED_INPUT_OR_INTERNAL_ERROR', error=type(exc).__name__ + ': ' + str(exc))
    finally:
        signal.signal(signal.SIGALRM, lambda _s, _f: os._exit(124))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 175 - (time.monotonic() - B.wall0)))
        out.close_search()
        if 'ZERO_CERTIFICATES.json' not in out.sizes:
            out.save_json('ZERO_CERTIFICATES.json', json_value({'certificates': state['zero'],
                'bounds': state['zero_bounds'], 'partial': True}))
        out.save_json('FINAL_CERTIFICATES.json', json_value({'certificates': state['best'],
            'fully_verified_before_budget_stop': True,
            'feature_bound_origins': state.get('feature_bound_origins'),
            'certificate_is_not_a_neural_policy': True}))
        state['counters'] = B.record()
        report = {key: value for key, value in state.items() if key not in ('zero', 'best')}
        report['completed_zero_roots'] = {d: len(state['zero'][d]) for d in DOMAINS}
        report['strongest_completed_conditional_cost_bounds'] = {
            d: [pair(c['value']) for c in state['best'][d]] for d in DOMAINS}
        report['uncomputed_final_log_after_resource_stop'] = not state['final_bounds_complete']
        out.save_json('RESULT.json', report)
        out.save_json('RECEIPT.json', {'schema': SCHEMA + '.receipt', 'exit_code': exit_code,
            'status': state['status'], 'environment': environment, 'counters': B.record(),
            'source': identity(source_raw), 'input': identity(input_raw),
            'all8_roots_share_one_budget': True, 'private_data_visibility_changed': False,
            'self_hard_exit_seconds': 175, 'external_watchdog_enforced': False, 'complete_success_expected_files': len(CAPS),
            'actual_files_before_manifest': len(out.sizes) + 1,
            'cgroup_hard_limit_claim': False, 'new_model_or_policy_adopted': False})
        out.manifest()
        if state['status'] == 'BOUNDED_DUAL_MENU_COMPLETE':
            guard(set(out.sizes) == set(CAPS), 'complete14 original outputs')
        print(json.dumps({'status': state['status'], 'exit_code': exit_code,
                          'files': len(out.sizes), 'bytes': sum(out.sizes.values())}, sort_keys=True))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
