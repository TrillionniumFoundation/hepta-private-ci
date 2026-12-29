"""Compare both HIA anchor exports against complete original Rust result frames."""
from collections import Counter
from pathlib import Path
import ctypes
import hashlib
import json
import struct
import sys
import time
import traceback

CAP = 1048576
INVALID = 0xffffffff
SHORT = 0xfffffffe
MAX = (1 << 64) - 1
GUARD = bytes.fromhex('2e3088c43ac525079ff4c0409655abe8') * 2

def word(value, offset=0):
    return struct.unpack_from('<Q', value, offset)[0]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def records(path):
    with Path(path).open('rb') as stream:
        while header := stream.read(8):
            assert len(header) == 8
            size = word(header)
            value = stream.read(size)
            assert len(value) == size
            yield value

class Probe:
    def __init__(self, path, symbol, directory):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.directory = directory
        self.counts = Counter()
        self.transcript = hashlib.sha256()

    def call(self, source, capacity, workspace_size, label, *, expected=None, code=None, declared=None):
        values = [bytearray(GUARD + source + GUARD),
                  bytearray(GUARD + bytes([183]) * capacity + GUARD),
                  bytearray(GUARD + bytes([163]) * workspace_size + GUARD)]
        before = [bytes(value) for value in values]
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in values]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        extents = declared if declared is not None else (len(source), capacity, workspace_size)
        returned = self.function(pointers[0], extents[0], pointers[1], extents[1], pointers[2], extents[2])
        self.counts['calls'] += 1
        self.counts[label.split('/')[0]] += 1
        try:
            assert values[0] == before[0], 'source changed'
            assert values[2] == before[2], 'workspace changed'
            assert values[1][:len(GUARD)] == GUARD and values[1][-len(GUARD):] == GUARD, 'output guard changed'
            if code is not None:
                assert expected is None
                assert returned == code, (returned, code)
                assert values[1] == before[1], 'rejected request changed output'
                output = b''
            else:
                assert returned == 432 and capacity >= 432
                output = bytes(values[1][len(GUARD):len(GUARD) + 432])
                assert output == expected, 'complete original result differs'
                assert values[1][len(GUARD) + 432:] == before[1][len(GUARD) + 432:], 'output tail changed'
            label_bytes = label.encode()
            self.transcript.update(struct.pack('<Q', len(label_bytes)) + label_bytes)
            self.transcript.update(struct.pack('<4Q', *extents, returned))
            self.transcript.update(hashlib.sha256(source).digest())
            self.transcript.update(hashlib.sha256(bytes(values[1])).digest())
            self.transcript.update(hashlib.sha256(bytes(values[2])).digest())
            return output
        except BaseException as error:
            failure = self.directory / 'failure'
            failure.mkdir(exist_ok=True)
            for name, raw in [('source.bin', source), ('output.bin', bytes(values[1])),
                              ('workspace.bin', bytes(values[2])), ('expected.bin', expected or b'')]:
                (failure / name).write_bytes(raw)
            row = dict(label=label, symbol=self.symbol, returned=returned, expected_code=code,
                       actual_extents=[len(source), capacity, workspace_size], declared_extents=list(extents),
                       error=repr(error), counts=dict(self.counts))
            (failure / 'receipt.json').write_text(json.dumps(row, indent=2) + '\n')
            raise

def boundaries(probe, sources, expected):
    representatives = {}
    for source, result in zip(sources, expected, strict=True):
        mode = word(source, 8)
        if word(result, 16) == 0 and mode not in representatives:
            representatives[mode] = source, result
    assert set(representatives) == set(range(4))
    base, base_result = representatives[0]
    for length in range(208):
        probe.call(base[:length], 449, 17, f'short-request/{length}', code=INVALID)
    for length in (209, 216, CAP, CAP + 1):
        probe.call(base + bytes(length - len(base)), 449, 17, f'long-request/{length}', code=INVALID)
    for offset in range(8):
        for bit in range(8):
            changed = bytearray(base)
            changed[offset] ^= 1 << bit
            for capacity in (0, 449):
                probe.call(bytes(changed), capacity, 17, f'invalid-version/{offset}/{bit}/{capacity}', code=INVALID)
    for mode in (4, 5, 255, 256, 1 << 32, 1 << 63, MAX):
        changed = bytearray(base)
        struct.pack_into('<Q', changed, 8, mode)
        probe.call(bytes(changed), 449, 17, f'invalid-mode/{mode}', code=INVALID)
    for mode, (source, result) in sorted(representatives.items()):
        unused = list(range(144, 160))
        if mode == 0:
            unused += list(range(56, 144)) + list(range(160, 208))
        elif mode == 1:
            unused += list(range(16, 136))
        elif mode == 2:
            unused += list(range(56, 96)) + list(range(136, 144)) + list(range(160, 208))
        else:
            unused += list(range(136, 144)) + list(range(160, 208))
        assert len(unused) == len(set(unused))
        for offset in unused:
            assert source[offset] == 0
            changed = bytearray(source)
            changed[offset] = 1
            for capacity in (0, 449):
                probe.call(bytes(changed), capacity, 17, f'unused-field/{mode}/{offset}/{capacity}', code=INVALID)
        for capacity in range(432):
            probe.call(source, capacity, 17, f'all-short-output/{mode}/{capacity}', code=SHORT)
        for size in (0, 1, 7, 8, 31, 32, 607, 608, 4095, 4096, CAP - 1, CAP):
            probe.call(source, 449, size, f'workspace-size/{mode}/{size}', expected=result)
        for size in (432, 433, 440, 4096, CAP - 1, CAP):
            probe.call(source, size, 17, f'output-tail-size/{mode}/{size}', expected=result)
    wrong_length = next(source for source in sources if word(source, 8) == 1 and word(source, 136) != 48)
    for offset in range(160, 208):
        changed = bytearray(wrong_length)
        assert changed[offset] == 0
        changed[offset] = 1
        probe.call(bytes(changed), 449, 17, f'unused-non48-wire/{offset}', code=INVALID)
    for which in range(3):
        for length in (CAP + 1, 1 << 63, MAX):
            extents = [208, 449, 17]
            extents[which] = length
            probe.call(base, 449, 17, f'declared-extent/{which}/{length}', code=INVALID, declared=extents)
    probe.call(base, CAP + 1, 17, 'actual-extent/output', code=INVALID)
    probe.call(base, 449, CAP + 1, 'actual-extent/workspace', code=INVALID)

def main():
    spec_path = Path(sys.argv[1])
    spec = json.loads(spec_path.read_bytes())
    directory = Path(spec['work'])
    directory.mkdir(mode=0o700)
    report = dict(schema='hia.control-journal-anchor.native-probe.v1', passed=False,
                  python_semantic_oracle=False, original_execution_timeout_seconds=60,
                  whole_owner_qualified=False, file_io_qualified=False,
                  declared_extents_are_not_huge_object_execution=True)
    sources = list(records(spec['requests']))
    results = list(records(spec['results']))
    labels = [json.loads(line) for line in Path(spec['cases']).read_text().splitlines()]
    assert len(sources) == len(results) == len(labels) == 38822
    assert all(len(value) == 208 for value in sources) and all(len(value) == 432 for value in results)
    probes, streams = [], []
    started = time.monotonic()
    try:
        for item in spec['libraries']:
            assert sha(item['path']) == item['sha256']
            probe = Probe(item['path'], item['symbol'], directory)
            probes.append(probe)
            path = directory / (item['symbol'] + '-full-results.bin')
            with path.open('xb') as stream:
                for index, (source, result, label) in enumerate(zip(sources, results, labels, strict=True)):
                    assert label['index'] == index
                    name = str(index) + '/' + label['group']
                    output = probe.call(source, 432, 0, 'original-exact/' + name, expected=result)
                    stream.write(struct.pack('<Q', len(output)) + output)
                    probe.call(source, 449, 17, 'original-tails/' + name, expected=result)
                    probe.call(source, 431, 17, 'all-case-short-output/' + name, code=SHORT)
            assert path.read_bytes() == Path(spec['results']).read_bytes()
            streams.append(dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path)))
            boundaries(probe, sources, results)
        report['passed'] = True
    except BaseException as error:
        report.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        report['elapsed_seconds'] = time.monotonic() - started
        report['exports'] = [dict(symbol=probe.symbol, counts=dict(probe.counts),
                                  ordered_call_transcript_sha256=probe.transcript.hexdigest()) for probe in probes]
        report['native_result_streams'] = streams
        report['calls'] = sum(probe.counts['calls'] for probe in probes)
        path = directory / 'receipt.json'
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        print(json.dumps(dict(passed=report['passed'], calls=report['calls'], receipt=str(path),
                              elapsed_seconds=report['elapsed_seconds'], error=report.get('error'))), flush=True)
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
