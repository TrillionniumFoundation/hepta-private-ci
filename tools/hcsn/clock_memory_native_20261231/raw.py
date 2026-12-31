"""Canonical byte codec for the new bounded HIA clock-memory ABI."""
import hashlib
import struct
from tools.hcsn.clock_memory_20261231.model import (
    Gene, Memory, Sample, canonical, digest_label, integer,
)


def domain(gene):
    if type(gene) is not Gene or not (2 <= gene.slots <= 33 and 1 <= gene.channels <= 8):
        raise ValueError("native clock-memory domain requires 2..33 slots, 1..8 channels")
    return gene


def clock_tag(gene):
    domain(gene)
    return hashlib.sha256(canonical(dict(clock=gene.clock,
        step=[gene.step_numerator, gene.step_denominator]))).digest()


def config_bytes(gene):
    domain(gene)
    s, c = gene.slots, gene.channels
    n, r = s*c, 4*c+32
    data = bytearray(128+16*n)
    data[:4] = b"MCV1"
    struct.pack_into("<7I", data, 4, 1, s, c, n, r, len(data), 96+s*r)
    data[32:64] = bytes.fromhex(gene.identity)
    data[64:96] = clock_tag(gene)
    struct.pack_into("<4I", data, 96, gene.step_numerator, gene.step_denominator, 128+r, n)
    # F/G entries are obtained from the actual authored Gene, not a second
    # independently maintained set of constants.
    doc = gene.document()
    entries = [(row, source, 0, weight) for row, source, weight in doc["state_weights"]["entries"]]
    entries += [(row, source, 1, weight) for row, source, weight in doc["input_weights"]["entries"]]
    for index, entry in enumerate(sorted(entries)):
        struct.pack_into("<4I", data, 128+16*index, *entry)
    return bytes(data)


def state_bytes(memory):
    if type(memory) is not Memory:
        raise ValueError("typed memory required")
    gene = domain(memory.gene)
    s, c = gene.slots, gene.channels
    r = 4*c+32
    data = bytearray(96+s*r)
    data[:4] = b"MSV1"
    struct.pack_into("<4I", data, 4, 1, s, c, len(memory.rows))
    struct.pack_into("<Q", data, 24, memory.cursor if memory.rows else 0)
    data[32:64] = bytes.fromhex(gene.identity)
    data[64:96] = clock_tag(gene)
    for i, row in enumerate(memory.rows):
        struct.pack_into("<"+"i"*c, data, 96+i*r, *row.values)
        data[96+i*r+4*c:96+(i+1)*r] = bytes.fromhex(row.event)
    return bytes(data)


def input_bytes(memory, tick, values, event, *, expected_state):
    if type(memory) is not Memory or expected_state != memory.identity:
        raise ValueError("external canonical state frontier required")
    gene = domain(memory.gene)
    integer(tick, 0, 2**63-1)
    if type(values) is not tuple or len(values) != gene.channels:
        raise ValueError("typed exact channel vector required")
    for value in values:
        integer(value, -(2**31), 2**31-1)
    digest_label(event)
    c = gene.channels
    data = bytearray(128+4*c+32)
    data[:4] = b"MIV1"
    struct.pack_into("<2I", data, 4, 1, c)
    struct.pack_into("<Q", data, 16, tick)
    struct.pack_into("<I", data, 24, len(memory.rows))
    struct.pack_into("<Q", data, 32, memory.cursor if memory.rows else 0)
    data[48:80] = bytes.fromhex(gene.identity)
    data[80:112] = clock_tag(gene)
    struct.pack_into("<"+"i"*c, data, 128, *values)
    data[128+4*c:] = bytes.fromhex(event)
    return bytes(data)


def decode_state(gene, data):
    domain(gene)
    if type(data) is not bytes:
        raise ValueError("immutable state bytes required")
    c, s = gene.channels, gene.slots
    r = 4*c+32
    if len(data) != 96+s*r or data[:4] != b"MSV1":
        raise ValueError("state extent or magic")
    version, slots, channels, count = struct.unpack_from("<4I", data, 4)
    if (version, slots, channels) != (1, s, c) or count > s:
        raise ValueError("state header")
    tick = struct.unpack_from("<Q", data, 24)[0]
    integer(tick, 0, 2**63-1)
    if not count and tick != 0:
        raise ValueError("empty state cursor")
    if any(data[20:24]) or data[32:64] != bytes.fromhex(gene.identity) or data[64:96] != clock_tag(gene):
        raise ValueError("state contract identity")
    if any(data[96+count*r:]):
        raise ValueError("unavailable slots must be canonical zero")
    rows = []
    for i in range(count):
        values = struct.unpack_from("<"+"i"*c, data, 96+i*r)
        event = data[96+i*r+4*c:96+(i+1)*r].hex()
        rows.append(Sample(tick-i, values, event))
    memory = Memory(gene, tuple(rows))
    if state_bytes(memory) != data:
        raise ValueError("noncanonical state bytes")
    return memory

