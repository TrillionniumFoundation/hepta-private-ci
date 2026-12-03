"""Read-only, bounded streaming audit of the pinned actual Laya base file.

NumPy is used solely for exact bounded integer bit histograms. No torch import,
model load, neural forward, floating weight reduction, optimization or GPU use.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import resource
import signal
import stat
import struct
import sys
import time


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(path):
    digest = hashlib.sha256()
    total = 0
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            digest.update(chunk)
    return {'bytes': total, 'sha256': digest.hexdigest()}


def file_version(info):
    return f'{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}'


def exact_integer(value):
    return format(int(value), 'x')


def components(word, width):
    mantissa_bits, exponent_bits = (10, 5) if width == 16 else (23, 8)
    sign = -1 if word >> (width - 1) else 1
    exponent = (word >> mantissa_bits) & ((1 << exponent_bits) - 1)
    mantissa = word & ((1 << mantissa_bits) - 1)
    if exponent == (1 << exponent_bits) - 1:
        return ('nan' if mantissa else 'infinity'), sign, exponent, None
    magnitude = mantissa if exponent == 0 else ((1 << mantissa_bits) + mantissa) << (exponent - 1)
    return 'finite', sign, exponent, magnitude


def summary_from_histogram(items, width, expected_count):
    count = finite = positive_zero = negative_zero = subnormal = nan = positive_inf = negative_inf = 0
    signed_sum = absolute_sum = squares = 0
    minimum = maximum = None
    exponents = [0] * (32 if width == 16 else 256)
    for raw_word, raw_count in items:
        word, amount = int(raw_word), int(raw_count)
        need(amount >= 0, 'nonnegative exact histogram count')
        if amount == 0:
            continue
        count += amount
        category, sign, exponent, magnitude = components(word, width)
        exponents[exponent] += amount
        if category == 'nan':
            nan += amount
        elif category == 'infinity':
            if sign > 0:
                positive_inf += amount
            else:
                negative_inf += amount
        else:
            finite += amount
            value = sign * magnitude
            signed_sum += amount * value
            absolute_sum += amount * magnitude
            squares += amount * magnitude * magnitude
            minimum = value if minimum is None else min(minimum, value)
            maximum = value if maximum is None else max(maximum, value)
            if magnitude == 0:
                if sign > 0:
                    positive_zero += amount
                else:
                    negative_zero += amount
            elif exponent == 0:
                subnormal += amount
    need(count == expected_count, 'every tensor element accounted for')
    grid = -24 if width == 16 else -149
    # These are exact sums of finite values only. NaN/Inf counts stay separate;
    # no zero substitution and no claim about downstream activation behavior.
    result = {'count': count, 'finite_count': finite, 'nan_count': nan,
              'positive_infinity_count': positive_inf, 'negative_infinity_count': negative_inf,
              'positive_zero_count': positive_zero, 'negative_zero_count': negative_zero,
              'subnormal_nonzero_count': subnormal, 'exponent_counts': exponents,
              'finite_signed_sum': {'coefficient_hex': exact_integer(signed_sum), 'exponent2': grid},
              'finite_absolute_sum': {'coefficient_hex': exact_integer(absolute_sum), 'exponent2': grid},
              'finite_squared_sum': {'coefficient_hex': exact_integer(squares), 'exponent2': 2 * grid},
              'finite_minimum': None if minimum is None else {'coefficient_hex': exact_integer(minimum), 'exponent2': grid},
              'finite_maximum': None if maximum is None else {'coefficient_hex': exact_integer(maximum), 'exponent2': grid}}
    if finite:
        variance_numerator = finite * squares - signed_sum * signed_sum
        need(variance_numerator >= 0, 'exact finite population variance numerator')
        result['finite_population_variance'] = {'numerator_hex': exact_integer(variance_numerator),
                                               'denominator_hex': exact_integer(finite * finite),
                                               'exponent2': 2 * grid}
    return result


def exact_group(words):
    return summary_from_histogram(Counter(int(x) for x in words).items(), 16, len(words))


def actual_act_row_groups(raw, np):
    words = np.frombuffer(raw, dtype='<u2').reshape(256, 772)
    return [{'row': row,
             'pooled_768': exact_group(words[row, :768]),
             'confidence_4': exact_group(words[row, 768:])}
            for row in range(256)]


def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(Path(path).read_bytes() == raw, 'complete result readback')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    args = parser.parse_args()
    wall_start = time.monotonic()
    initial_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(180)
    protocol_path = Path(args.protocol)
    protocol_raw = protocol_path.read_bytes()
    protocol_pin = {'bytes': len(protocol_raw), 'sha256': hashlib.sha256(protocol_raw).hexdigest()}
    protocol = json.loads(protocol_raw)
    need(protocol['status'] == 'FROZEN_BEFORE_WEIGHT_PAYLOAD_SCAN', 'frozen read-only scan')
    need(pin(__file__) == protocol['source'], 'exact scan source bytes')
    output = Path(protocol['output_directory'])
    output.mkdir(parents=False, exist_ok=False)
    space = os.statvfs(output)
    need(space.f_bavail * space.f_frsize >= 2 * 1024**3, 'live output capacity')
    reserve = output / 'receipt-reserve.bin'
    reserve_data = hashlib.shake_256(b'hepta-actual-laya-stream-audit-v1').digest(1024**2)
    with reserve.open('xb') as stream:
        stream.write(reserve_data)
        stream.flush()
        os.fsync(stream.fileno())
    need(reserve.stat().st_blocks * 512 >= len(reserve_data) and reserve.read_bytes() == reserve_data,
         'physical receipt reserve')
    import numpy as np
    need(np.__version__ == '2.4.1', 'observed installed NumPy integer histogram implementation')
    need(components(0x3c00, 16)[3] == 2**24 and components(0x0001, 16)[3] == 1,
         'literal normal/subnormal bit-decoder identities')
    need(components(0x7bff, 16)[3] == 65504 * 2**24 and components(0xbc00, 16)[1:] == (-1, 15, 2**24),
         'literal maximum/negative bit-decoder identities')
    need(components(0x3f800000, 32)[3] == 2**149, 'literal F32 identity')
    package = {'version': np.__version__, 'package': str(Path(np.__file__).parent),
               'multiarray_extension': pin(np._core._multiarray_umath.__file__)}
    journal_path = output / 'TENSORS.jsonl'
    results, act_rows = [], None
    total_numel = histogram_chunks = 0
    whole = hashlib.sha256()
    descriptor = os.open(protocol['checkpoint_path'], os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream, journal_path.open('xb') as journal:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and file_version(before) == protocol['checkpoint_version'],
             'original actual file version')
        prefix = stream.read(8)
        header_bytes = struct.unpack('<Q', prefix)[0]
        need(header_bytes == 17504, 'fixed original header size')
        raw_header = stream.read(header_bytes)
        need(hashlib.sha256(raw_header).hexdigest() == protocol['header_sha256'], 'complete original header')
        whole.update(prefix)
        whole.update(raw_header)
        header = json.loads(raw_header)
        need('__metadata__' not in header and len(header) == 170, 'fixed full170-tensor directory')
        layout = sorted((value['data_offsets'][0], value['data_offsets'][1], name, value)
                        for name, value in header.items())
        offset = 0
        for start, end, name, entry in layout:
            need(start == offset and end >= start, 'complete nonoverlapping no-hole tensor layout')
            width = 16 if entry['dtype'] == 'F16' else 32 if entry['dtype'] == 'F32' else 0
            need(width != 0 and (width == 16 or name == 'temperature'), 'original exact dtype whitelist')
            count = math.prod(entry['shape'])
            need(end - start == count * (width // 8), 'shape and byte extent agree')
            tensor_hash = hashlib.sha256()
            histogram = np.zeros(65536, dtype=np.int64) if width == 16 else None
            f32_words, act_bytes = [], bytearray()
            remaining = end - start
            while remaining:
                chunk = stream.read(min(1024**2, remaining))
                need(chunk and len(chunk) % (width // 8) == 0, 'complete aligned tensor chunk')
                whole.update(chunk)
                tensor_hash.update(chunk)
                remaining -= len(chunk)
                if width == 16:
                    words = np.frombuffer(chunk, dtype='<u2')
                    histogram += np.bincount(words, minlength=65536)
                    histogram_chunks += 1
                else:
                    f32_words.extend(struct.unpack('<' + 'I' * (len(chunk) // 4), chunk))
                if name == 'act_head.0.weight':
                    act_bytes.extend(chunk)
            if width == 16:
                indices = np.flatnonzero(histogram)
                items = ((int(index), int(histogram[index])) for index in indices)
            else:
                items = Counter(f32_words).items()
            statistics = summary_from_histogram(items, width, count)
            row = {'tensor': name, 'dtype': entry['dtype'], 'shape': entry['shape'],
                   'data_offsets': [start, end], 'payload_sha256': tensor_hash.hexdigest(),
                   'statistics': statistics}
            if width == 32:
                row['original_word_hex'] = [f'{word:08x}' for word in f32_words]
            if name == 'act_head.0.weight':
                need(entry['shape'] == [256, 772] and len(act_bytes) == 395264,
                     'actual original ACT input split shape')
                act_rows = actual_act_row_groups(bytes(act_bytes), np)
            results.append(row)
            journal.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n').encode())
            journal.flush()
            os.fsync(journal.fileno())
            total_numel += count
            offset = end
        need(stream.read(1) == b'', 'complete checkpoint EOF')
        after = os.fstat(stream.fileno())
        need(file_version(after) == file_version(before), 'checkpoint unchanged during stream')
    need(whole.hexdigest() == protocol['checkpoint_sha256'], 'full actual checkpoint SHA256')
    need(total_numel == 321908998 and len(results) == 170 and act_rows is not None,
         'all actual tensors and ACT rows accounted for')
    need(pin(protocol_path) == protocol_pin and pin(__file__) == protocol['source'], 'frozen source and protocol after scan')
    act_pin = write_json(output / 'ACT_FIRST_LAYER_GROUPS.json', {'rows': act_rows,
        'scope': 'Exact parameter norms for pooled768/confidence4 groups; not activation attribution or evidence of a defective row.'})
    reserve.unlink()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    own_cpu = usage.ru_utime + usage.ru_stime
    children_start = initial_children.ru_utime + initial_children.ru_stime
    children_finish = children.ru_utime + children.ru_stime
    elapsed = time.monotonic() - wall_start
    budget_ok = own_cpu <= 25 and elapsed <= 150 and children_finish == children_start
    result = {'schema': 'hepta.laya.actual-base.streaming-integer-weight-audit.v1',
              'status': 'COMPLETE_ALL170_TENSORS' if budget_ok else 'COMPLETE_SCAN_RESOURCE_GATE_FAILED',
              'checkpoint': {'bytes': before.st_size, 'sha256': whole.hexdigest(),
                             'version_before': file_version(before), 'version_after': file_version(after)},
              'header_sha256': protocol['header_sha256'], 'source': protocol['source'], 'protocol': protocol_pin,
              'numpy_integer_histogram_profile': package, 'total_parameters': total_numel,
              'all_tensor_statistics': results, 'ACT_row_groups': act_pin,
              'work': {'tensor_count': 170, 'F16_integer_histogram_chunks': histogram_chunks,
                       'actual_tensor_bytes_streamed': offset, 'model_forwards': 0, 'GPU_calls': 0,
                       'torch_imports': 0, 'training_steps': 0, 'weight_writes': 0},
              'successful_cost_gate_passed': budget_ok, 'own_CPU_seconds_through_snapshot': own_cpu,
              'children_CPU_initial': children_start, 'children_CPU_final': children_finish,
              'main_wall_seconds_through_snapshot': elapsed, 'max_RSS_kib': usage.ru_maxrss,
              'cost_scope': 'Whole self CPU includes imports and full scan; main-entry wall excludes startup; final bounded RESULT serialization/readback/fsync/stdout excluded. No foreign child or GPU is controlled.',
              'scope_limits': ['Original base weights only; current small trained adapter has its separate prior complete audit.',
                               'Exact raw-parameter statistics are not activation attribution, prediction quality or economic gain.',
                               'A matching published hash is identity evidence, not a vendor signature.']}
    result_pin = write_json(output / 'RESULT.json', result)
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(directory)
    os.close(directory)
    signal.alarm(0)
    print(json.dumps({'status': result['status'], 'result': result_pin,
                      'own_CPU_seconds_through_snapshot': own_cpu, 'main_wall_seconds_through_snapshot': elapsed,
                      'max_RSS_kib': usage.ru_maxrss, 'work': result['work']}), flush=True)
    need(budget_ok, 'fixed resource snapshot gate failed; complete results retained')


if __name__ == '__main__':
    main()
