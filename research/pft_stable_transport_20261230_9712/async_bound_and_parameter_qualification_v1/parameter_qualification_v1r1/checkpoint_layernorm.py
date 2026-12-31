"""Bound one existing fixed checkpoint stream and retain only its two LN tensors.

Design source only until separately admitted. No model, NumPy, safetensors import,
network, file writes, or numeric decoding of any other tensor occurs here.
"""
import hashlib
import json
import os
import stat

CHECKPOINT_BYTES = 28143920
CHECKPOINT_SHA256 = '116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1'
HEADER_CAP = 65536
READ_CHUNK = 65536
TENSOR_COUNT = 76
TARGETS = {
    'gamma_f32': ('gpt_neox.final_layer_norm.weight', '049faa6b518c132c49aec911d2f29101873e93cb04de6fb990d38779a022bea3'),
    'beta_f32': ('gpt_neox.final_layer_norm.bias', '844534aaf486536ab1b4c8f8ad8e8d5006520e48c9d4e1d2147632dbd03f410b'),
}


class ParameterError(ValueError):
    pass


def require(value, code):
    if not value:
        raise ParameterError(code)


def new_trace(trace, operation):
    if trace is None:
        trace = {}
    require(type(trace) is dict and not trace, 'TRACE_MUST_BE_EMPTY_EXACT_DICT')
    trace.update(operation=operation, attempted=1, completed=0, status='entered',
                 phase='validation', error_type=None, error_code=None, errno=None)
    return trace


def failed(trace, error):
    trace.update(status='failed', error_type=type(error).__name__,
                 error_code=str(error) if isinstance(error, ParameterError) else 'ORDINARY_EXCEPTION',
                 errno=getattr(error, 'errno', None))


def increment(trace, name, amount=1):
    trace[name] = trace.get(name, 0) + amount


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    require(type(raw) is bytes and 0 < len(raw) <= HEADER_CAP, 'JSON_BYTE_CAP')
    def integer(text):
        require(len(text) <= 20, 'JSON_INTEGER_DIGIT_CAP')
        return int(text)
    def reject_float(_):
        raise ParameterError('JSON_FLOAT_OR_CONSTANT_NOT_ALLOWED')
    def pairs(items):
        out = {}
        for key, value in items:
            require(type(key) is str and key not in out, 'JSON_DUPLICATE_KEY')
            out[key] = value
        return out
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_int=integer,
                      parse_float=reject_float, parse_constant=reject_float)


def stamp(value):
    return tuple(getattr(value, key) for key in
                 ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_mtime_ns', 'st_ctime_ns'))


def open_regular(path, expected_size, trace):
    require(type(path) is str and path.startswith('/') and '\0' not in path and
            1 <= len(path) <= 4096, 'ABSOLUTE_INPUT_PATH')
    increment(trace, 'open_attempted')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    increment(trace, 'open_returned')
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == expected_size, 'FILE_KIND_OR_SIZE')
        require(stamp(os.stat(path, follow_symlinks=False)) == stamp(before), 'PATH_FD_IDENTITY')
        return fd, before
    except BaseException:
        increment(trace, 'close_attempted')
        try:
            os.close(fd)
            increment(trace, 'close_returned')
        except OSError as cleanup_error:
            trace['cleanup_close_errno'] = cleanup_error.errno
        raise


def read_piece(fd, maximum, trace):
    require(type(maximum) is int and 0 < maximum <= READ_CHUNK, 'READ_CHUNK_CAP')
    increment(trace, 'read_attempted')
    value = os.read(fd, maximum)
    increment(trace, 'read_returned')
    increment(trace, 'file_bytes_returned', len(value))
    return value


def read_exact(fd, size, hasher, trace):
    chunks = []
    left = size
    while left:
        value = read_piece(fd, min(left, READ_CHUNK), trace)
        require(bool(value), 'PREMATURE_EOF')
        hasher.update(value)
        increment(trace, 'bytes_hashed', len(value))
        chunks.append(value)
        left -= len(value)
    return b''.join(chunks)


def header_targets(raw, payload_bytes, trace):
    require(raw.startswith(b'{'), 'HEADER_MUST_BEGIN_OBJECT')
    # Safetensors permits a JSON object padded with ASCII spaces, not a second value.
    header = strict_json(raw.rstrip(b' '))
    require(type(header) is dict, 'HEADER_OBJECT')
    metadata = header.get('__metadata__', {})
    require(type(metadata) is dict and len(metadata) <= 16 and
            all(type(k) is str and type(v) is str and len(k.encode('utf-8')) <= 256
                and len(v.encode('utf-8')) <= 4096 for k, v in metadata.items()), 'HEADER_METADATA')
    tensors = {k: v for k, v in header.items() if k != '__metadata__'}
    require(len(tensors) == TENSOR_COUNT, 'EXACT_TENSOR_ROSTER_COUNT')
    regions = []
    for name, value in tensors.items():
        require(type(name) is str and 0 < len(name.encode('utf-8')) <= 256, 'TENSOR_NAME_CAP')
        require(type(value) is dict and set(value) == {'dtype', 'shape', 'data_offsets'}, 'TENSOR_FIELDS')
        dtype, shape, offsets = value['dtype'], value['shape'], value['data_offsets']
        require(type(dtype) is str and dtype in ('F16', 'F32'), 'FROZEN_DTYPE_SET')
        require(type(shape) is list and len(shape) <= 8, 'TENSOR_RANK_CAP')
        cells = 1
        for n in shape:
            require(type(n) is int and 0 < n <= CHECKPOINT_BYTES, 'TENSOR_DIMENSION')
            cells *= n
            require(cells <= CHECKPOINT_BYTES, 'TENSOR_ELEMENT_CAP')
        require(type(offsets) is list and len(offsets) == 2 and
                all(type(x) is int for x in offsets), 'TENSOR_OFFSETS')
        start, end = offsets
        require(0 <= start < end <= payload_bytes and end - start == cells * (2 if dtype == 'F16' else 4),
                'TENSOR_EXTENT_SIZE')
        regions.append((start, end, name))
        increment(trace, 'tensor_metadata_validated')
    cursor = 0
    for start, end, _ in sorted(regions):
        require(start == cursor, 'PAYLOAD_OVERLAP_OR_HOLE')
        cursor = end
    require(cursor == payload_bytes, 'PAYLOAD_TRAILING_BYTES')
    selected = {}
    for label, (name, _) in TARGETS.items():
        require(name in tensors and tensors[name]['shape'] == [128], 'LAYERNORM_TARGET_SHAPE')
        selected[label] = tensors[name]
    return selected


def promote_target(raw, dtype, trace):
    require(type(raw) is bytes and dtype in ('F16', 'F32') and
            len(raw) == 128 * (2 if dtype == 'F16' else 4), 'TARGET_RAW_EXTENT')
    result = bytearray()
    width = 2 if dtype == 'F16' else 4
    for offset in range(0, len(raw), width):
        word = int.from_bytes(raw[offset:offset+width], 'little')
        increment(trace, 'target_scalar_decode_attempted')
        if dtype == 'F32':
            require((word >> 23) & 255 != 255, 'NONFINITE_F32_TARGET')
            output = word
            increment(trace, 'f32_elements_preserved')
        else:
            sign, exponent, mantissa = word >> 15, (word >> 10) & 31, word & 1023
            require(exponent != 31, 'NONFINITE_F16_TARGET')
            if exponent:
                output = (sign << 31) | ((exponent + 112) << 23) | (mantissa << 13)
            elif mantissa:
                k = mantissa.bit_length() - 1
                output = (sign << 31) | ((k + 103) << 23) | ((mantissa - (1 << k)) << (23 - k))
            else:
                output = sign << 31
            increment(trace, 'f16_elements_exactly_promoted')
        result.extend(output.to_bytes(4, 'little'))
        increment(trace, 'target_scalar_decode_returned')
    return bytes(result)


def extract_layernorm(checkpoint_path, trace=None):
    trace = new_trace(trace, 'extract_two_fixed_layernorm_tensors')
    fd = None
    result = None
    try:
        fd, before = open_regular(checkpoint_path, CHECKPOINT_BYTES, trace)
        trace['phase'] = 'header'
        hasher = hashlib.sha256()
        increment(trace, 'full_file_hash_attempted')
        prefix = read_exact(fd, 8, hasher, trace)
        header_size = int.from_bytes(prefix, 'little')
        require(2 <= header_size <= HEADER_CAP and 8 + header_size < CHECKPOINT_BYTES, 'HEADER_LENGTH_CAP')
        raw_header = read_exact(fd, header_size, hasher, trace)
        start = 8 + header_size
        selected = header_targets(raw_header, CHECKPOINT_BYTES - start, trace)
        trace.update(header_bytes=header_size, header_sha256=digest(raw_header), phase='full_stream_hash')
        captures = {name: bytearray() for name in TARGETS}
        position = start
        while position < CHECKPOINT_BYTES:
            raw = read_piece(fd, min(READ_CHUNK, CHECKPOINT_BYTES-position), trace)
            require(bool(raw), 'PREMATURE_PAYLOAD_EOF')
            hasher.update(raw)
            increment(trace, 'bytes_hashed', len(raw))
            for name, entry in selected.items():
                low = max(position, start + entry['data_offsets'][0])
                high = min(position + len(raw), start + entry['data_offsets'][1])
                if low < high:
                    captures[name].extend(raw[low-position:high-position])
                    increment(trace, 'selected_source_tensor_bytes_retained', high-low)
            position += len(raw)
        require(read_piece(fd, 1, trace) == b'', 'FILE_GREW_OR_TRAILING_DATA')
        actual_sha = hasher.hexdigest()
        increment(trace, 'full_file_hash_returned')
        trace['observed_checkpoint_sha256'] = actual_sha
        require(actual_sha == CHECKPOINT_SHA256, 'CHECKPOINT_FULL_SHA256')
        increment(trace, 'full_file_hash_validated')
        require(stamp(os.fstat(fd)) == stamp(before) == stamp(os.stat(checkpoint_path, follow_symlinks=False)),
                'CHECKPOINT_CHANGED_DURING_CAPTURE')
        trace['metadata_before_after_equal'] = True
        trace['phase'] = 'two_target_promotions'
        result = {'buffers': {}, 'identities': {}, 'checkpoint_sha256': actual_sha,
                  'checkpoint_bytes': CHECKPOINT_BYTES, 'header_bytes': header_size,
                  'only_target_parameters_decoded': True, 'full_file_sha_passes': 1,
                  'model_instances': 0, 'other_tensor_numeric_decodes': 0}
        for label, (name, expected_sha) in TARGETS.items():
            source = bytes(captures[label])
            promoted = promote_target(source, selected[label]['dtype'], trace)
            require(len(promoted) == 512 and digest(promoted) == expected_sha, 'PROMOTED_TARGET_SHA256')
            result['buffers'][label] = promoted
            result['identities'][label] = {'key': name, 'source_dtype': selected[label]['dtype'],
                'source_bytes': len(source), 'source_sha256': digest(source),
                'data_offsets': selected[label]['data_offsets'], 'bytes': 512,
                'sha256': expected_sha, 'dtype': 'float32', 'shape': [128]}
        trace['phase'] = 'close'
        increment(trace, 'close_attempted')
        owned_fd = fd
        fd = None
        os.close(owned_fd)
        increment(trace, 'close_returned')
        trace.update(status='completed', completed=1, phase='returned', output_parameter_bytes=1024)
        return result
    except BaseException as error:
        failed(trace, error)
        raise
    finally:
        if fd is not None:
            increment(trace, 'close_attempted')
            try:
                os.close(fd)
                increment(trace, 'close_returned')
            except OSError as cleanup_error:
                trace['cleanup_close_errno'] = cleanup_error.errno
                trace['status'] = 'failed'
                trace['completed'] = 0
