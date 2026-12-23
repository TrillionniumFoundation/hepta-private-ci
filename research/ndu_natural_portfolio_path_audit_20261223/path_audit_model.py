"""Independent standard-library decoding of saved finite public graphs."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

ACTIONS = ('text', 'image', 'audio', 'video', 'STOP')
NATURAL = 'a237-uniform8-public-history-terminal-eta1-v1'
SYNTHETIC = 'explicit-synthetic-floor-count-v1'
PREFIXES = ('train_initial', 'round_01/actual', 'round_02/actual',
            'round_03/actual', 'round_04/actual')
SOURCE_PINS = {
    'posterior_source_manifest': 'a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889',
    'typed_source_manifest': '5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0',
    'original_reader': 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665',
}
FEES = (Fraction(10, 64), Fraction(15, 64), Fraction(19, 64))
MAX_FRACTION_BITS = 4096


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def sha(raw):
    need(type(raw) is bytes, 'Hash the original bytes')
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def parse(raw, cap):
    need(type(raw) is bytes and 0 < len(raw) <= cap, 'Bounded complete JSON input')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate JSON member')
            result[key] = value
        return result
    def reject(value):
        raise ValueError('No floating or nonfinite JSON numbers: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def keys(value, expected, label):
    need(type(value) is dict and set(value) == set(expected), 'Exact ' + label + ' fields')


def bounded(value):
    need(type(value) is Fraction and abs(value.numerator).bit_length() <= MAX_FRACTION_BITS
         and value.denominator.bit_length() <= MAX_FRACTION_BITS, 'Exact rational arithmetic size bound')
    return value


def rational(value, low=None, high=None):
    need(type(value) is list and len(value) == 2
         and all(type(s) is str and 0 < len(s) <= 2048 for s in value), 'Bounded rational word pair')
    answer = bounded(Fraction(int(value[0]), int(value[1])))
    need([str(answer.numerator), str(answer.denominator)] == value, 'Canonical reduced rational words')
    need((low is None or answer >= low) and (high is None or answer <= high), 'Rational range')
    return answer


def pair(value):
    bounded(value)
    return [str(value.numerator), str(value.denominator)]


def locator(value):
    return type(value) is str and value.isascii() and 0 < len(value) <= 128


def byte_words(value):
    keys(value, ('exact_bytes_hex',), 'public input byte')
    text = value['exact_bytes_hex']
    need(type(text) is str and 0 < len(text) <= 32768 and len(text) % 2 == 0
         and all(c in '0123456789abcdef' for c in text), 'Complete lowercase public input hex')
    return bytes.fromhex(text)


@dataclass(frozen=True)
class Node:
    key: str
    public: bytes
    remaining: int


@dataclass(frozen=True)
class Leaf:
    key: str
    quality: tuple
    completed: bool
    reward: Fraction
    fee: Fraction
    depth: int
    targets: tuple
    payloads: tuple


@dataclass(frozen=True)
class Atom:
    probability: Fraction
    successor: str | None
    terminal: str | None


@dataclass(frozen=True)
class Kernel:
    state: str
    action: str
    original_units: int
    atoms: tuple


@dataclass(frozen=True)
class Model:
    identity: str
    profile: str
    original_identity: str
    checkpoint: str
    prefix: str
    bindings: tuple
    nodes: tuple
    roots: tuple
    kernels: tuple
    terminals: tuple
    original_projection: tuple


def read_model(raw, expected_sha256, *, allow_synthetic=False):
    need(type(allow_synthetic) is bool and digest(expected_sha256)
         and sha(raw) == expected_sha256, 'Externally bound complete model bytes')
    value = parse(raw, 4 * 1024**2)
    keys(value, ('profile', 'original_model_identity', 'checkpoint_sha256', 'batch_prefix',
                 'source_bindings', 'nodes', 'roots', 'kernels', 'terminals', 'original_projection'), 'model')
    need(canonical(value) == raw, 'Original solver canonical model including final newline')
    profile = value['profile']
    need(profile == NATURAL or allow_synthetic and profile == SYNTHETIC, 'Explicit natural or synthetic-only scope')
    need(digest(value['original_model_identity']) and digest(value['checkpoint_sha256'])
         and (value['batch_prefix'] in PREFIXES or profile == SYNTHETIC and value['batch_prefix'] == 'synthetic'),
         'Fixed original model/checkpoint and training-only prefix')
    bindings = value['source_bindings']
    need(type(bindings) is list and 1 <= len(bindings) <= 32
         and all(type(row) is list and len(row) == 2 and type(row[0]) is str and digest(row[1]) for row in bindings)
         and len({row[0] for row in bindings}) == len(bindings), 'Unique immutable source bindings')
    if profile == NATURAL:
        wanted = set(SOURCE_PINS) | {'original_audit', 'original_archive', 'generator_entry', 'generator_core_snapshot', 'cohort'}
        need(set(dict(bindings)) == wanted and all(dict(bindings)[key] == pin for key, pin in SOURCE_PINS.items()),
             'Original posterior, typed law and reader source profile')
    need(type(value['nodes']) is list and 1 <= len(value['nodes']) <= 72, 'Bounded complete nodes')
    nodes = []
    for row in value['nodes']:
        keys(row, ('state_id', 'public_inputs', 'remaining'), 'node')
        need(digest(row['state_id']) and type(row['remaining']) is int and row['remaining'] in (1, 2),
             'Public state locator and exact physical budget')
        nodes.append(Node(row['state_id'], byte_words(row['public_inputs']), row['remaining']))
    by_node = {node.key: node for node in nodes}
    need(len(by_node) == len(nodes) and len({node.public for node in nodes}) == len(nodes),
         'No duplicate state or private split of identical public input')
    roots = value['roots']
    need(type(roots) is list and 1 <= len(roots) <= 8, 'Bounded complete root prior')
    decoded_roots = []
    for row in roots:
        need(type(row) is list and len(row) == 2 and row[0] in by_node, 'Known root state')
        mass = rational(row[1], 0, 1)
        need(mass > 0, 'Positive root mass')
        decoded_roots.append((row[0], mass))
    need(len({key for key, _mass in decoded_roots}) == len(roots)
         and sum(mass for _key, mass in decoded_roots) == 1, 'Unique normalized root distribution')
    need(type(value['terminals']) is list and 1 <= len(value['terminals']) <= 584, 'Complete bounded terminals')
    terminals = []
    for row in value['terminals']:
        keys(row, ('key', 'quality', 'completed', 'reward', 'fee', 'depth', 'target_hashes', 'payload_hashes'), 'terminal')
        need(locator(row['key']) and type(row['completed']) is bool and type(row['depth']) is int
             and row['depth'] in (0, 1, 2) and type(row['quality']) is list and len(row['quality']) == 4,
             'Terminal locator, completion, depth and four qualities')
        quality = tuple(rational(q, 0, 1) for q in row['quality'])
        reward, fee = rational(row['reward'], -1, 1), rational(row['fee'], 0, 1)
        need(fee == FEES[row['depth']] and reward == sum(quality)/8 + min(quality)/2 - fee,
             'Saved exact content quality and one full terminal fee')
        for field in ('target_hashes', 'payload_hashes'):
            need(type(row[field]) is list and len(row[field]) == 4 and all(digest(v) for v in row[field]),
                 'Complete private provenance hashes, not re-decoded media')
        terminals.append(Leaf(row['key'], quality, row['completed'], reward, fee, row['depth'],
                              tuple(row['target_hashes']), tuple(row['payload_hashes'])))
    by_leaf = {leaf.key: leaf for leaf in terminals}
    need(len(by_leaf) == len(terminals), 'Unique terminal sources')
    need(type(value['kernels']) is list and len(value['kernels']) == 5 * len(nodes), 'Complete five-action menus')
    kernels, covered, incoming = [], [], set()
    for row in value['kernels']:
        keys(row, ('state_id', 'action', 'original_units', 'atoms'), 'kernel')
        sid, action = row['state_id'], row['action']
        need(sid in by_node and action in ACTIONS and type(row['original_units']) is int
             and 1 <= row['original_units'] <= 12 and type(row['atoms']) is list and 1 <= len(row['atoms']) <= 32,
             'Known public action and complete conditional atoms')
        terminal_step = action == 'STOP' or by_node[sid].remaining == 1
        atoms = []
        for entry in row['atoms']:
            keys(entry, ('mass', 'successor', 'terminal'), 'conditional atom')
            mass = rational(entry['mass'], 0, 1)
            need(mass > 0 and (entry['successor'] is None) != (entry['terminal'] is None),
                 'Positive paired conditional probability')
            if terminal_step:
                need(entry['successor'] is None and entry['terminal'] in by_leaf, 'Exactly terminal STOP/last refinement')
                depth = 2 - by_node[sid].remaining if action == 'STOP' else 2
                need(by_leaf[entry['terminal']].depth == depth, 'Path depth agrees with terminal fee')
                covered.append(entry['terminal'])
            else:
                need(entry['terminal'] is None and entry['successor'] in by_node
                     and by_node[entry['successor']].remaining == by_node[sid].remaining - 1,
                     'Acyclic physical budget decrement')
                incoming.add(entry['successor'])
            atoms.append(Atom(mass, entry['successor'], entry['terminal']))
        need(sum(atom.probability for atom in atoms) == 1, 'Each complete physical kernel is normalized')
        kernels.append(Kernel(sid, action, row['original_units'], tuple(atoms)))
    menu = {(row.state, row.action): row for row in kernels}
    need(len(menu) == len(kernels) and set(menu) == {(key, action) for key in by_node for action in ACTIONS},
         'Every state/action appears exactly once')
    need(all(sum(menu[key, action].original_units for action in ACTIONS) == 16 for key in by_node),
         'Original actor count16 format')
    root_keys = {key for key, _mass in decoded_roots}
    need(not incoming & root_keys and incoming | root_keys == set(by_node), 'Complete reachable node coverage')
    need(len(covered) == len(set(covered)) == len(terminals) and set(covered) == set(by_leaf),
         'Each saved source terminal occurs in exactly one conditional kernel')
    projection = value['original_projection']
    need(type(projection) is list and len(projection) == len(terminals), 'Complete original projection')
    decoded_projection = []
    for row in projection:
        need(type(row) is list and len(row) == 2 and row[0] in by_leaf, 'Known original terminal')
        mass = rational(row[1], 0, 1)
        need(mass > 0, 'Original terminal is positive')
        decoded_projection.append((row[0], mass))
    need(len({key for key, _mass in decoded_projection}) == len(terminals)
         and sum(mass for _key, mass in decoded_projection) == 1, 'Unique normalized original terminal table')
    if profile == NATURAL:
        need(len(terminals) == 584 and sum(len(row.atoms) for row in kernels) == 648
             and all(by_node[key].remaining == 2 for key in root_keys), 'Full fixed natural graph coverage')
    return Model(expected_sha256, profile, value['original_model_identity'], value['checkpoint_sha256'],
                 value['batch_prefix'], tuple(tuple(row) for row in bindings), tuple(nodes),
                 tuple(decoded_roots), tuple(kernels), tuple(terminals), tuple(decoded_projection))
