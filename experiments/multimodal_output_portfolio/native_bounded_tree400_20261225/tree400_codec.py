"""Canonical finite root15 trees. No model, tensor or dataset imports."""
import math
import struct

BINDING_KEYS = ('checkpoint_digest', 'previous_checkpoint_digest',
                'run_identity_digest', 'output_model_digest')
FEATURE_PROFILE = 'hepta.hcsn.qvi.root15.v1.boundary8.encoded5.zero.remaining37over38'
ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))


def bits(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def number(word):
    return struct.unpack('<d', struct.pack('<Q', word))[0]


def chain(depth, route):
    nodes = []
    def visit(remaining):
        index = len(nodes)
        if remaining == 0:
            nodes.append(('leaf', route))
            return index
        nodes.append(None)
        if remaining % 2 == 0:
            left = visit(remaining-1)
            right = len(nodes)
            nodes.append(('leaf', 0))
            threshold = -0.0
        else:
            left = len(nodes)
            nodes.append(('leaf', 0))
            right = visit(remaining-1)
            threshold = -1.0
        nodes[index] = ('test', 13, bits(threshold), left, right)
        return index
    visit(depth)
    return nodes


def definitions():
    fixed = [chain(depth, route) for route, depth in enumerate((0, 1, 1, 2, 3, 4, 4))]
    fixed.append([('test', 0, bits(0.0), 1, 2), ('leaf', 1),
                  ('test', 8, bits(0.0), 3, 4), ('leaf', 6), ('leaf', 5)])
    return fixed


def validate(nodes):
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 31:
        raise ValueError('Tree must have one to 31 nodes')
    for node in nodes:
        if not isinstance(node, tuple) or not node:
            raise ValueError('Node must be an immutable tagged tuple')
        if node[0] == 'leaf':
            if len(node) != 2 or type(node[1]) is not int or not 0 <= node[1] < 7:
                raise ValueError('Invalid route leaf')
        elif node[0] == 'test':
            if (len(node) != 5 or any(type(value) is not int for value in node[1:])
                    or not 0 <= node[1] < 15 or not 0 <= node[2] < 2**64
                    or not math.isfinite(number(node[2]))
                    or any(not 0 <= child < len(nodes) for child in node[3:])
                    or node[3] == node[4]):
                raise ValueError('Invalid finite feature predicate')
        else:
            raise ValueError('Unknown node tag')
    seen = set()
    def visit(index, depth):
        if index in seen:
            raise ValueError('Cycle or shared subtree')
        seen.add(index)
        node = nodes[index]
        if node[0] == 'test':
            if depth >= 4:
                raise ValueError('More than four predicates on a path')
            visit(node[3], depth+1)
            visit(node[4], depth+1)
    visit(0, 0)
    if len(seen) != len(nodes):
        raise ValueError('Unreachable tree nodes')


def encode(nodes, control_digest, binding):
    validate(nodes)
    if set(binding) != set(BINDING_KEYS):
        raise ValueError('Exact model binding required')
    digests = [bytes.fromhex(control_digest)] + [bytes.fromhex(binding[key]) for key in BINDING_KEYS]
    if any(len(value) != 32 or not any(value) for value in digests):
        raise ValueError('All five digests must be nonzero 32-byte values')
    result = b'HCSNT400'+struct.pack('>II', 1, 1)+b''.join(digests)
    result += struct.pack('>II', len(nodes), 0)
    for node in nodes:
        if node[0] == 'leaf':
            result += bytes((0, node[1]))+bytes(22)
        else:
            _, feature, word, left, right = node
            result += bytes((1, feature))+bytes(2)+struct.pack('>II', left, right)+bytes(4)+struct.pack('<Q', word)
    return result


def decode(raw):
    if (len(raw) < 184 or raw[:16] != b'HCSNT400'+struct.pack('>II', 1, 1)
            or raw[180:184] != bytes(4)):
        raise ValueError('Noncanonical HCSNT400 header')
    count = struct.unpack('>I', raw[176:180])[0]
    if not 1 <= count <= 31 or len(raw) != 184+24*count:
        raise ValueError('Noncanonical tree size')
    control = raw[16:48].hex()
    binding = {key: raw[48+32*i:80+32*i].hex() for i, key in enumerate(BINDING_KEYS)}
    nodes = []
    for offset in range(184, len(raw), 24):
        record = raw[offset:offset+24]
        if record[2:4] != bytes(2) or record[12:16] != bytes(4):
            raise ValueError('Nonzero reserved node bytes')
        if record[0] == 0 and record[4:] == bytes(20):
            nodes.append(('leaf', record[1]))
        elif record[0] == 1:
            left, right = struct.unpack('>II', record[4:12])
            nodes.append(('test', record[1], struct.unpack('<Q', record[16:24])[0], left, right))
        else:
            raise ValueError('Noncanonical node')
    if encode(nodes, control, binding) != raw:
        raise ValueError('Tree word roundtrip differs')
    return nodes, control, binding
