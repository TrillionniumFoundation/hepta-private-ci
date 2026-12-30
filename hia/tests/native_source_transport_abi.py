"""Execute all opaque source transport edges; preserve original package oracle."""
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys
import time
if sys.flags.optimize:
    raise RuntimeError('source transport qualification refuses Python optimization')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ident(path):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('source transport result must be an independent regular file')
    data = path.read_bytes()
    after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if any((getattr(before, key) != getattr(after, key) for key in fields)):
        raise ValueError('source transport result changed while being captured')
    return dict(path=str(path), bytes=len(data), sha256=sha(data), mode=stat.S_IMODE(before.st_mode))

def run_edges(output, library, invoke, package, expected_plan, transport_driver, started,
              raw_cases, native_cases):
    output, library = (Path(output), Path(library))
    transport_root = output / 'extra-complete-transport'
    transport_root.mkdir(mode=448)
    image_digest = sha(library.read_bytes())
    r = dict(raw_transport_cases=raw_cases, native_transport_cases=native_cases)
    initial_raw, initial_native = len(raw_cases), len(native_cases)
    raw_dir = output / 'raw-transport'
    raw_dir.mkdir(mode=448)
    used = set()

    def raw_check(label, frame, *, expected=None, code=4294967295, capacity=None, workspace=0):
        assert time.monotonic() - started < 600
        assert label not in used
        used.add(label)
        target = len(expected) if expected is not None else code
        if capacity is None:
            capacity = len(expected) + 13 if expected is not None else 32
        result, output = invoke(raw_dir, label, library, frame, image_format='flat-x86-64', capacity=capacity, workspace_size=workspace)
        assert result.get('status') == 'returned' and type(result.get('abi_status')) is int and (result['abi_status'] == 0), (label, result)
        assert type(result.get('core_u32')) is int and result['core_u32'] == result['result_u64'] == target, (label, target, result)
        assert result['source_unchanged'] is True and result['forbidden_compiler_modules_loaded'] == []
        assert result['limits'] == dict(cpu_seconds=10, address_bytes=256 << 20, stack_bytes=8 << 20, core_dumpable=False, output_capacity=capacity, workspace_bytes=workspace)
        if expected is None:
            assert output == b'\xa5' * capacity and result['output_unchanged'] is True, label
        else:
            assert output == expected + b'\xa5' * (capacity - len(expected)), label
        r['raw_transport_cases'].append(dict(label=label, input_sha256=sha(frame), input_bytes=len(frame), expected_return=target, output_capacity=capacity, workspace_bytes=workspace, output_sha256=sha(output), input_unchanged=True, output_tail_or_failure_unchanged=True, original_invocation=ident(raw_dir / (label + '.receipt.json'))))
    base_sources = {'alpha': bytes(range(256)) * 4 + b'\xff', 'b': b'\x00\xffopaque'}
    base_wire = package(base_sources)
    base_plan = expected_plan(base_wire)
    opaque = b''.join(base_sources.values())
    offsets = {0, 1, 7, 8, 23, 24, len(base_wire) - 1}
    for i in range(len(base_sources)):
        at, start, size, _ = struct.unpack_from('<4Q', base_plan, 32 + 192 * i)
        offsets.update((x for x in (at - 1, at, at + 1, start - 1, start, start + 1, start + size - 1) if 0 <= x < len(base_wire)))
    for off in sorted(offsets):
        for count in sorted({min(n, len(base_wire) - off) for n in (1, 7, 8, 9, 23, 24, 31, 32, 33, 147, len(base_wire))}):
            frame = transport_driver.frame(opaque, base_plan, off, count)
            raw_check('valid-window-%d-%d' % (off, count), frame, expected=base_wire[off:off + count])
    full = transport_driver.frame(opaque, base_plan, 0, len(base_wire))
    raw_check('valid-exact-capacity', full, expected=base_wire, capacity=len(base_wire))
    raw_check('valid-zero-capacity', full, code=4294967294, capacity=0)
    raw_check('valid-short-capacity', full, code=4294967294, capacity=len(base_wire) - 1)
    raw_check('nonzero-workspace', full, workspace=1)
    for n in (0, 1, 7, 8, 31, 63, 64, 87, 95, 223, 287, len(full) - 1):
        raw_check('truncated-%d' % n, full[:n])
    raw_check('trailing-byte', full + b'\x00')
    mutations = {0: (0, 3, (1 << 64) - 1), 8: (0, 1, len(base_plan) - 1, len(base_plan) + 1, (1 << 64) - 1), 16: (0, len(opaque) - 1, len(opaque) + 1, (1 << 64) - 1), 24: (1, len(base_wire), (1 << 64) - 1), 32: (0, 1, len(base_wire) + 1, (1 << 64) - 1), 40: (1, (1 << 64) - 1), 48: (0, len(opaque) - 1, len(opaque) + 1, (1 << 64) - 1), 56: (1, (1 << 64) - 1), 64: (0, (1 << 64) - 1), 72: (0, 1, 129, (1 << 64) - 1), 80: (1, (1 << 64) - 1), 88: (0, 23, len(base_wire) - 1, len(base_wire) + 1, (1 << 64) - 1)}
    for offset, values in mutations.items():
        for value in values:
            bad = bytearray(full)
            struct.pack_into('<Q', bad, offset, value)
            raw_check('field-%d-%d' % (offset, value), bytes(bad))
    bad = bytearray(full)
    struct.pack_into('<Q', bad, 0, 1)
    raw_check('legacy-version-dispatch', bytes(bad), code=4294967295)
    for index in range(len(base_sources)):
        at = 96 + 192 * index
        label = struct.unpack_from('<Q', full, at + 24)[0]
        for offset, values in ((0, (0, (1 << 64) - 1)), (8, (0, (1 << 64) - 1)), (16, (0, (1 << 20) + 1, (1 << 64) - 1)), (24, (6, 124, (1 << 64) - 1)), (32, (0, label + 1)), (40, (0, 257)), (48, (0, (1 << 64) - 1))):
            for value in values:
                bad = bytearray(full)
                struct.pack_into('<Q', bad, at + offset, value)
                raw_check('member-%d-field-%d-%d' % (index, offset, value), bytes(bad))
        bad = bytearray(full)
        bad[at + 56] = 65
        raw_check('member-%d-first-uppercase' % index, bytes(bad))
        for sfx in range(6):
            bad = bytearray(full)
            bad[at + 56 + label - 6 + sfx] = 0
            raw_check('member-%d-suffix-%d' % (index, sfx), bytes(bad))
        for pad in (56 + label, 191):
            bad = bytearray(full)
            bad[at + pad] = 1
            raw_check('member-%d-padding-%d' % (index, pad), bytes(bad))
    bad = bytearray(full)
    struct.pack_into('<Q', bad, 56, 1)
    raw_check('invalid-before-short', bytes(bad), capacity=0)
    for index, source in enumerate(({'one': bytes(range(256)) * 4096}, {'m%03d' % i + 'x' * 113: bytes([i]) * 8193 for i in range(128)})):
        wire = package(source)
        plan = expected_plan(wire)
        body = b''.join(source.values())
        record, actual = transport_driver.invoke(library, image_digest, body, plan, transport_root / ('joint-bound-%d' % index))
        assert actual == wire
        inv = json.loads((transport_root / ('joint-bound-%d' % index) / 'invocation.json').read_bytes())
        r['native_transport_cases'].append(dict(label='joint-bound-%d' % index, wire_bytes=len(wire), wire_sha256=sha(wire), windows=len(inv['chunks']), cpu_seconds=inv['cpu_user_seconds'] + inv['cpu_system_seconds'], elapsed_seconds=record['elapsed_seconds'], complete_original_bytes_equal=True, complete_output=ident(transport_root / ('joint-bound-%d' % index) / 'output.partial.bin'), driver=ident(transport_root / ('joint-bound-%d' % index) / 'driver.json'), invocation=ident(transport_root / ('joint-bound-%d' % index) / 'invocation.json')))
        for off in sorted({0, 7, 23, 24, transport_driver.WINDOW - 1, len(wire) - 9, len(wire) - 1}):
            if off >= len(wire):
                continue
            n = min(transport_driver.WINDOW, len(wire) - off)
            raw_check('joint-bound-%d-window-%d' % (index, off), transport_driver.frame(body, plan, off, n), expected=wire[off:off + n])
    if len(r['raw_transport_cases']) - initial_raw != 273 or len(r['native_transport_cases']) - initial_native != 2:
        raise AssertionError('the complete opaque edge population changed')
    return r
