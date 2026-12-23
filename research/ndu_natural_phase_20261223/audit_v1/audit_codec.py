"""Independent standard-library reader for the frozen typed-v2 media contract."""
from fractions import Fraction as F
import hashlib
import math
import struct
import zlib

UPSTREAM_COMMIT = '0da0c244afc878464e9e68d2667eeb763213cf32'
UPSTREAM_CODEC_SHA256 = '434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f'
MODES = ('text', 'image', 'audio', 'video')
LENGTHS = (64, 3072, 16000, 12288)
CAPS = (64, 3172, 32044, 12616)
EXTENSIONS = ('.txt', '.png', '.wav', '.avi')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def rational(value):
    need(type(value) is list and len(value) == 2
         and all(type(v) is str for v in value), 'Canonical rational pair')
    numerator, denominator = map(int, value)
    need(denominator > 0 and [str(numerator), str(denominator)] == value,
         'Canonical integer rational words')
    result = F(numerator, denominator)
    need(pair(result) == value, 'Reduced canonical rational pair')
    return result


def _riff(raw):
    """Parse bounded RIFF subchunks without accepting trailing/padding garbage."""
    result, offset = [], 0
    while offset < len(raw):
        need(len(result) < 8 and offset+8 <= len(raw), 'RIFF subchunk count/header')
        size = int.from_bytes(raw[offset+4:offset+8], 'little')
        end = offset+8+size
        need(end+(size & 1) <= len(raw), 'RIFF subchunk length')
        need(not size & 1 or raw[end] == 0, 'RIFF zero alignment byte')
        result.append((raw[offset:offset+4], raw[offset+8:end]))
        offset = end+(size & 1)
    need(offset == len(raw), 'Complete RIFF subchunk consumption')
    return result


def _png(raw):
    need(raw[:8] == b'\x89PNG\r\n\x1a\n', 'PNG signature')
    offset, pieces = 8, []
    while offset < len(raw):
        need(offset+12 <= len(raw) and len(pieces) < 3, 'PNG header/count')
        size = int.from_bytes(raw[offset:offset+4], 'big')
        end = offset+8+size
        need(end+4 <= len(raw), 'PNG chunk length')
        tag, body = raw[offset+4:offset+8], raw[offset+8:end]
        need(zlib.crc32(tag+body) == int.from_bytes(raw[end:end+4], 'big'), 'PNG CRC')
        pieces.append((tag, body))
        offset = end+4
    need([p[0] for p in pieces] == [b'IHDR', b'IDAT', b'IEND'], 'PNG fixed chunk order')
    need(len(pieces[0][1]) == 13 and struct.unpack('>IIBBBBB', pieces[0][1])
         == (32, 32, 8, 2, 0, 0, 0) and pieces[2][1] == b'', 'PNG RGB8 format')
    inflater = zlib.decompressobj()
    scan = inflater.decompress(pieces[1][1], 3105)
    need(len(scan) == 3104 and inflater.eof and not inflater.unused_data
         and not inflater.unconsumed_tail, 'PNG bounded complete deflate stream')
    need(all(scan[row*97] == 0 for row in range(32)), 'PNG filter-zero rows')
    return tuple(scan[row*97+column] for row in range(32) for column in range(1, 97))


def _avi(sections):
    need([tag for tag, _ in sections] == [b'LIST', b'LIST', b'idx1'], 'AVI fixed sections')
    header, movie, index = (body for _, body in sections)
    need(header[:4] == b'hdrl', 'AVI header list kind')
    hdrl = _riff(header[4:])
    need([tag for tag, _ in hdrl] == [b'avih', b'LIST'], 'AVI main/header stream lists')
    need(len(hdrl[0][1]) == 56 and struct.unpack('<14I', hdrl[0][1])
         == (250000, 12288, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0), 'AVI main fields')
    need(hdrl[1][1][:4] == b'strl', 'AVI stream list kind')
    stream = _riff(hdrl[1][1][4:])
    need([tag for tag, _ in stream] == [b'strh', b'strf'], 'AVI stream subchunks')
    need(len(stream[0][1]) == 56 and struct.unpack('<4s4sIHHIIIIIIIIhhhh', stream[0][1])
         == (b'vids', b'DIB ', 0, 0, 0, 0, 1, 4, 0, 4, 3072, 0xffffffff, 0,
             0, 0, 32, 32), 'AVI stream fields')
    need(len(stream[1][1]) == 40 and struct.unpack('<IiiHHIIiiII', stream[1][1])
         == (40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0), 'AVI bitmap fields')
    need(movie[:4] == b'movi' and len(index) == 64, 'AVI movie/index framing')
    for frame in range(4):
        need(struct.unpack_from('<4sIII', index, frame*16)
             == (b'00db', 16, 4+3080*frame, 3072), 'AVI index flags/offset/length')
    packets = _riff(movie[4:])
    need(len(packets) == 4 and all(tag == b'00db' and len(body) == 3072
                                 for tag, body in packets), 'AVI four uncompressed frames')
    # DIB stores bottom-up BGR; expose top-down RGB in the original frame order.
    result = []
    for _, frame in packets:
        for row in range(31, -1, -1):
            for column in range(32):
                start = row*96+column*3
                result.extend((frame[start+2], frame[start+1], frame[start]))
    return tuple(result)


def decode(mode, raw):
    """Return the original (valid, integer samples, status) semantic record."""
    need(type(mode) is int and 0 <= mode < 4 and type(raw) is bytes
         and len(raw) <= 32768, 'Bounded typed media bytes')
    if mode == 0:
        if len(raw) > 63:
            return False, (), 'missing EOS within 64 positions'
        try:
            raw.decode('utf-8', errors='strict')
        except UnicodeDecodeError:
            return False, (), 'invalid UTF8'
        return True, tuple(raw), 'ok'
    if mode == 1:
        return True, _png(raw), 'ok'
    need(len(raw) >= 12 and raw[:4] == b'RIFF'
         and int.from_bytes(raw[4:8], 'little')+8 == len(raw), 'Exact RIFF outer length')
    sections = _riff(raw[12:])
    if mode == 2:
        need(raw[8:12] == b'WAVE' and [tag for tag, _ in sections] == [b'fmt ', b'data'],
             'WAV fixed section order')
        need(len(sections[0][1]) == 16 and struct.unpack('<HHIIHH', sections[0][1])
             == (1, 1, 16000, 32000, 2, 16) and len(sections[1][1]) == 32000,
             'WAV mono PCM16/16000 format and samples')
        return True, tuple(v[0] for v in struct.iter_unpack('<h', sections[1][1])), 'ok'
    need(raw[8:12] == b'AVI ', 'AVI RIFF type')
    return True, _avi(sections), 'ok'


def _compensated_sum(values):
    """Explicit finite binary64 Neumaier sum used by CPython 3.12+ float sum."""
    high, low = 0.0, 0.0
    for value in values:
        total = high+value
        correction = (high-total)+value if abs(high) >= abs(value) else (value-total)+high
        low = low+correction
        high = total
    return high+low if low else high


def feedback_words(mode, decoded):
    """Reconstruct all 16 little-endian F64 feedback words, without the producer."""
    need(type(mode) is int and 0 <= mode < 4, 'Feedback modality')
    valid, values, _ = decoded
    if not valid:
        return struct.pack('<16d', *([0.0]*15+[-1.0]))
    if not values:
        return struct.pack('<16d', *([0.0]*15+[1.0]))
    scale, shift = (32768.0, 0.0) if mode == 2 else (127.5, -1.0)
    output = []
    for bucket in range(15):
        part = values[len(values)*bucket//15:len(values)*(bucket+1)//15]
        output.append(_compensated_sum(v/scale+shift for v in part)/len(part) if part else 0.0)
    need(all(math.isfinite(v) for v in output), 'Finite feedback')
    return struct.pack('<16d', *(output+[1.0]))


def quality(mode, decoded, target):
    need(type(mode) is int and 0 <= mode < 4 and target[0] is True, 'Valid typed target')
    if not decoded[0]:
        return F(0)
    actual, expected = decoded[1], target[1]
    if mode == 0:
        # Wagner-Fischer with columns along actual bytes; independent orientation.
        row = list(range(len(actual)+1))
        for j, wanted in enumerate(expected, 1):
            following = [j]
            for i, observed in enumerate(actual, 1):
                following.append(min(following[-1]+1, row[i]+1, row[i-1]+(observed != wanted)))
            row = following
        return 1-F(row[-1], max(1, len(actual), len(expected)))
    need(len(actual) == len(expected) == LENGTHS[mode], 'Exact decoded quality shape')
    squared_error = sum((int(a)-int(b))**2 for a, b in zip(actual, expected))
    span = 65535 if mode == 2 else 255
    return 1-F(squared_error, LENGTHS[mode]*span**2)


def verify_payload(read_file, mode, record, target):
    need(type(mode) is int and 0 <= mode < 4 and record['mode'] == MODES[mode],
         'Payload modality and position')
    descriptor = record['original_file']
    need(set(descriptor) == {'name', 'bytes', 'sha256'}, 'Exact original-file descriptor')
    digest = record['sha256']
    need(type(digest) is str and len(digest) == 64
         and all(c in '0123456789abcdef' for c in digest), 'Canonical payload digest')
    need(descriptor['name'] == 'objects/%d/' % mode + digest + EXTENSIONS[mode]
         and descriptor['sha256'] == digest
         and type(descriptor['bytes']) is int and type(record['bytes']) is int
         and descriptor['bytes'] == record['bytes']
         and 0 <= descriptor['bytes'] <= CAPS[mode], 'Content-addressed bounded original path')
    raw = read_file(descriptor['name'])
    need(type(raw) is bytes and len(raw) == descriptor['bytes'] and sha(raw) == digest,
         'Actual payload size and digest')
    decoded = decode(mode, raw)
    need(record['decoded_valid'] is decoded[0] and record['decode_status'] == decoded[2],
         'Independent actual media decode/status')
    need(type(record['feedback_f64_hex']) is str
         and record['feedback_f64_hex'] == feedback_words(mode, decoded).hex(),
         'Independent represented F64 feedback words')
    score = quality(mode, decoded, target)
    need(0 <= score <= 1 and rational(record['quality']) == score, 'Exact media target quality')
    head = record['head_f32_sha256']
    need(type(head) is str and len(head) == 64 and all(c in '0123456789abcdef' for c in head),
         'Recorded head digest layout; head tensor itself was not saved')
    return dict(raw=raw, decoded=decoded, quality=score, name=descriptor['name'])
