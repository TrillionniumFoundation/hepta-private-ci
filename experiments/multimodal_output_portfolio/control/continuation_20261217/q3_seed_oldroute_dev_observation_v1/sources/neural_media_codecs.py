"""Finite canonical codecs for neural head outputs; no label/prototype lookup."""
import hashlib
import math
import struct
import zlib
from fractions import Fraction as F

MODES = ("text", "image", "audio", "video")
LENGTHS = (64, 3072, 16000, 12288)
PAYLOAD_CAP = 32768


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def chunk(tag, body):
    return tag + struct.pack("<I", len(body)) + body + b"\0" * (len(body) % 2)


def png_chunk(tag, body):
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))


def avi_header():
    avih = struct.pack("<14I", 250000, 12288, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0)
    strh = struct.pack("<4s4sIHHIIIIIIIIhhhh", b"vids", b"DIB ", 0, 0, 0, 0,
                       1, 4, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32)
    strf = struct.pack("<IiiHHIIiiII", 40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0)
    return chunk(b"LIST", b"hdrl" + chunk(b"avih", avih)
                 + chunk(b"LIST", b"strl" + chunk(b"strh", strh) + chunk(b"strf", strf)))


def avi_index():
    return b"".join(struct.pack("<4sIII", b"00db", 16, 4 + i * 3080, 3072)
                    for i in range(4))


def riff_parts(raw):
    at, out = 0, []
    while at < len(raw):
        need(len(out) < 8 and at + 8 <= len(raw), "RIFF header/count")
        n = struct.unpack_from("<I", raw, at + 4)[0]
        end = at + 8 + n
        need(end + n % 2 <= len(raw), "RIFF bound")
        need(not n % 2 or raw[end] == 0, "RIFF padding")
        out.append((raw[at:at + 4], raw[at + 8:end]))
        at = end + n % 2
    return out


def utf8_allowed(position, state):
    """Target-free UTF-8 scalar-prefix grammar with one reserved EOS slot."""
    need(type(position) is int and 0 <= position <= 63, "text position")
    states = ((0, 0, 0), (1, 128, 191), (2, 128, 191), (2, 160, 191),
              (2, 128, 159), (3, 128, 191), (3, 144, 191), (3, 128, 143))
    need(type(state) is tuple and all(type(v) is int for v in state)
         and state in states, "UTF-8 prefix state")
    pending, low, high = state
    need(position > 0 or pending == 0, "no prefix before first byte")
    if position == 63:
        need(pending == 0, "reserved EOS requires a complete scalar")
        return (256,)
    slots = 63 - position
    if pending:
        need(pending <= slots, "continuation must fit before EOS")
        return tuple(range(low, high + 1))
    allowed = list(range(128))
    if slots >= 2:
        allowed.extend(range(194, 224))
    if slots >= 3:
        allowed.extend(range(224, 240))
    if slots >= 4:
        allowed.extend(range(240, 245))
    if position > 0:
        allowed.append(256)
    return tuple(allowed)


def utf8_step(state, word):
    """Advance one already-admissible byte, excluding EOS."""
    need(type(word) is int and 0 <= word <= 255, "UTF-8 byte")
    need(type(state) is tuple and len(state) == 3
         and all(type(v) is int for v in state), "UTF-8 transition state")
    pending, low, high = state
    if pending:
        need(low <= word <= high, "UTF-8 continuation")
        return (pending - 1, 128, 191) if pending > 1 else (0, 0, 0)
    if word < 128:
        return (0, 0, 0)
    if 194 <= word <= 223:
        return (1, 128, 191)
    if word == 224:
        return (2, 160, 191)
    if word == 237:
        return (2, 128, 159)
    if 225 <= word <= 239:
        return (2, 128, 191)
    if word == 240:
        return (3, 144, 191)
    if word == 244:
        return (3, 128, 143)
    if 241 <= word <= 243:
        return (3, 128, 191)
    raise ValueError("invalid UTF-8 leading byte")


def utf8_tokens(rows):
    """Greedy constrained argmax; ties choose the smallest token ID.
    Rows are supplied lazily from a globally finite 64x257 F32 head.
    No target, label, RNG or prototype is an input to this decoder.
    """
    rows, tokens, state = iter(rows), [], (0, 0, 0)
    for position in range(64):
        allowed = utf8_allowed(position, state)
        if position == 63:
            word = 256
        else:
            try:
                row = next(rows)
            except StopIteration as error:
                raise ValueError("missing visited text-logit row") from error
            need(type(row) is list and len(row) == 257
                 and all(type(v) is float and math.isfinite(v) for v in row),
                 "finite visited text-logit row")
            word = min(allowed, key=lambda j: (-row[j], j))
        if word == 256:
            tokens.extend([256] * (64 - position))
            need(len(tokens) == 64 and tokens[0] != 256 and state == (0, 0, 0),
                 "nonempty UTF-8 with EOS")
            return tokens
        tokens.append(word)
        state = utf8_step(state, word)
    raise ValueError("reserved EOS was not reached")


def output_complete(mode, decoded):
    """Structural completion only, on this module's actual decode result."""
    need(type(mode) is int and 0 <= mode < 4, "completion modality")
    need(type(decoded) is tuple and len(decoded) == 3
         and type(decoded[0]) is bool and type(decoded[1]) is tuple,
         "actual decoded tuple")
    if not decoded[0]:
        return False
    if mode == 0:
        return 1 <= len(decoded[1]) <= 63
    return len(decoded[1]) == LENGTHS[mode]


def emit(mode, values):
    need(type(mode) is int and 0 <= mode < 4, "mode")
    need(type(values) is list and len(values) == LENGTHS[mode], "head shape")
    if mode == 0:
        need(all(type(v) is int and 0 <= v <= 256 for v in values), "text tokens")
        end = values.index(256) if 256 in values else 64
        raw = bytes(values[:end])
    else:
        need(all(type(v) is float and math.isfinite(v) and -1 <= v <= 1
                 for v in values), "bounded represented head")
        if mode == 2:
            pcm = b"".join(struct.pack("<h", int(round(32767 * v))) for v in values)
            fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
            raw = chunk(b"RIFF", b"WAVE" + chunk(b"fmt ", fmt) + chunk(b"data", pcm))
        else:
            # Represented F64 arithmetic after receiving actual F32 head values.
            rgb = bytes(max(0, min(255, int(round(127.5 * (v + 1))))) for v in values)
            if mode == 1:
                scan = b"".join(b"\0" + rgb[96*y:96*(y+1)] for y in range(32))
                header = struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0)
                raw = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header)
                       + png_chunk(b"IDAT", zlib.compress(scan, 0)) + png_chunk(b"IEND", b""))
            else:
                frames = [rgb[3072*i:3072*(i+1)] for i in range(4)]
                bgr = [bytes(f[(31-y)*96+x*3+c] for y in range(32)
                             for x in range(32) for c in (2, 1, 0)) for f in frames]
                movi = chunk(b"LIST", b"movi" + b"".join(chunk(b"00db", f) for f in bgr))
                raw = chunk(b"RIFF", b"AVI " + avi_header() + movi + chunk(b"idx1", avi_index()))
    need(len(raw) <= PAYLOAD_CAP, "payload cap")
    return raw


def decode(mode, raw):
    need(type(mode) is int and 0 <= mode < 4, "mode")
    need(type(raw) is bytes and len(raw) <= PAYLOAD_CAP, "payload bytes")
    if mode == 0:
        if len(raw) > 63:
            return False, (), "missing EOS within 64 positions"
        try:
            raw.decode("utf-8", "strict")
        except UnicodeError:
            return False, (), "invalid UTF8"
        return True, tuple(raw), "ok"
    if mode == 1:
        need(raw[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
        at, parts = 8, []
        while at < len(raw):
            need(at + 12 <= len(raw) and len(parts) < 3, "PNG framing")
            n = struct.unpack_from(">I", raw, at)[0]
            need(at + 12 + n <= len(raw), "PNG chunk bound")
            tag, body = raw[at+4:at+8], raw[at+8:at+8+n]
            need(zlib.crc32(tag + body) == struct.unpack_from(">I", raw, at+8+n)[0], "PNG CRC")
            parts.append((tag, body))
            at += 12 + n
        need([t for t, _ in parts] == [b"IHDR", b"IDAT", b"IEND"], "PNG chunks")
        need(parts[0][1] == struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0)
             and parts[2][1] == b"", "PNG format")
        d = zlib.decompressobj()
        rows = d.decompress(parts[1][1], 3105)
        need(len(rows) == 3104 and d.eof and not d.unused_data
             and not d.unconsumed_tail, "PNG bounded stream")
        need(all(rows[y*97] == 0 for y in range(32)), "PNG filter")
        return True, tuple(v for y in range(32) for v in rows[y*97+1:y*97+97]), "ok"
    need(raw[:4] == b"RIFF" and len(raw) >= 12
         and struct.unpack_from("<I", raw, 4)[0] + 8 == len(raw), "RIFF outer")
    sections = riff_parts(raw[12:])
    if mode == 2:
        need(raw[8:12] == b"WAVE" and [t for t, _ in sections] == [b"fmt ", b"data"],
             "WAV sections")
        need(sections[0][1] == struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
             and len(sections[1][1]) == 32000, "WAV PCM format")
        return True, struct.unpack("<16000h", sections[1][1]), "ok"
    need(raw[8:12] == b"AVI " and [t for t, _ in sections] == [b"LIST", b"LIST", b"idx1"],
         "AVI sections")
    need(chunk(sections[0][0], sections[0][1]) == avi_header(), "AVI actual header")
    need(sections[1][1][:4] == b"movi" and sections[2][1] == avi_index(), "AVI index")
    packets = riff_parts(sections[1][1][4:])
    need(len(packets) == 4 and all(t == b"00db" and len(b) == 3072 for t, b in packets),
         "AVI frame bodies")
    rgb = tuple(b[(31-y)*96+x*3+c] for _, b in packets for y in range(32)
                for x in range(32) for c in (2, 1, 0))
    return True, rgb, "ok"


def feedback(mode, decoded):
    valid, values, _ = decoded
    if not valid:
        return [0.0] * 15 + [-1.0]
    if not values:
        return [0.0] * 15 + [1.0]
    scale, shift = (32768.0, 0.0) if mode == 2 else (127.5, -1.0)
    out = []
    for k in range(15):
        part = values[len(values)*k//15:len(values)*(k+1)//15]
        out.append(sum(v/scale + shift for v in part)/len(part) if part else 0.0)
    return out + [1.0]


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1]+1, previous[j]+1, previous[j-1]+(x != y)))
        previous = row
    return previous[-1]


def quality(mode, decoded, target):
    valid, values, _ = decoded
    need(target[0], "valid fixed target")
    expected = target[1]
    if not valid:
        return F(0)
    if mode == 0:
        return 1 - F(edit_distance(values, expected), max(1, len(values), len(expected)))
    need(len(values) == len(expected) == LENGTHS[mode], "quality shape")
    span = 65535 if mode == 2 else 255
    return 1 - F(sum((a-b)**2 for a, b in zip(values, expected)),
                 len(values) * span * span)


def joint_quality(values):
    need(len(values) == 4 and all(F(0) <= q <= 1 for q in values), "quality range")
    return sum(values, F(0))/8 + min(values)/2


def fee(depth):
    need(type(depth) is int and depth in (0, 1, 2), "completed refine count")
    return F(8 + 5*depth + 1 + (depth < 2), 64)


def q32(reward):
    need(-1 <= reward <= 1, "reward range")
    raw = round(reward * (1 << 32))
    need(abs(reward - F(raw, 1 << 32)) <= F(1, 1 << 33), "Q32 error")
    return raw

