"""R1 numeric residual primitive: source-only, fixed known-damage restoration.
Not an unchanged J1/J2/J4 study and not a standalone trained generator.
No target, teacher label, sample ID or hidden innovation is accepted here.
"""
import struct
import zlib
from fractions import Fraction as F
import neural_media_codecs as codec

SCHEMA = "hepta.r1.byte-anchor-numeric-residual.v1"
TASK_KIND = "restoration_epic16_known_damage_v1"
BETAS = (F(0), F(1, 64), F(1, 32), F(1, 16), F(1, 8))


def need(ok, why):
    if not ok:
        raise ValueError(why)


def round_even_ratio(n,d):
    need(type(n) is int and type(d) is int and d>0,"integer coordinate ratio")
    q,r=divmod(n,d)
    return q+int(2*r>d or (2*r==d and q%2!=0))

def emit_native_coordinates(mode,values):
    need(mode in (1,2,3) and type(values) is tuple and len(values)==codec.LENGTHS[mode],
         "complete native numeric serializer")
    low,high=(-32768,32767) if mode==2 else (0,255)
    need(all(type(v) is int and low<=v<=high for v in values),"native coordinate range")
    if mode==2:
        pcm=struct.pack("<16000h",*values)
        fmt=struct.pack("<HHIIHH",1,1,16000,32000,2,16)
        raw=codec.chunk(b"RIFF",b"WAVE"+codec.chunk(b"fmt ",fmt)+codec.chunk(b"data",pcm))
    else:
        rgb=bytes(values)
        if mode==1:
            scan=b"".join(b"\0"+rgb[96*y:96*(y+1)] for y in range(32))
            header=struct.pack(">IIBBBBB",32,32,8,2,0,0,0)
            raw=b"\x89PNG\r\n\x1a\n"+codec.png_chunk(b"IHDR",header)+codec.png_chunk(b"IDAT",zlib.compress(scan,0))+codec.png_chunk(b"IEND",b"")
        else:
            frames=[rgb[3072*i:3072*(i+1)] for i in range(4)]
            bgr=[bytes(f[(31-y)*96+x*3+c] for y in range(32) for x in range(32) for c in (2,1,0)) for f in frames]
            movi=codec.chunk(b"LIST",b"movi"+b"".join(codec.chunk(b"00db",f) for f in bgr))
            raw=codec.chunk(b"RIFF",b"AVI "+codec.avi_header()+movi+codec.chunk(b"idx1",codec.avi_index()))
    need(len(raw)<=codec.PAYLOAD_CAP,"original finite codec payload cap")
    return raw


def damaged_coordinate(mode, index):
    need(type(mode) is int and mode in (1, 2, 3) and type(index) is int and
         0 <= index < codec.LENGTHS[mode], "fixed numeric damage-support coordinate")
    if mode == 1:
        pixel = index // 3
        return 8 <= pixel % 32 < 24 and 8 <= pixel // 32 < 24
    if mode == 2:
        return 4000 <= index < 12000
    return 3072 <= index < 9216


def validate_anchor(mode, raw, decoded, task_kind):
    need(task_kind == TASK_KIND and type(mode) is int and 0 <= mode < 4 and
         type(raw) is bytes and 0 <= len(raw) <= codec.PAYLOAD_CAP and (mode == 0 or len(raw) > 0),
         "restoration requires a complete existing original payload")
    need(codec.output_complete(mode, decoded), "existing actual codec decoded anchor")
    if mode:
        low, high = (-32768, 32767) if mode == 2 else (0, 255)
        need(all(type(x) is int and low <= x <= high for x in decoded[1]),
             "original full signed PCM or RGB coordinates")
    return decoded[1]


def copy_text(raw, decoded, task_kind=TASK_KIND):
    validate_anchor(0, raw, decoded, task_kind)
    return {"mode": 0, "raw": raw, "decoded": decoded, "reused_input_bytes": True,
            "head_word_sha256": None, "changed_integer_coordinates": 0,
            "primitive_emit_calls": 0, "primitive_decode_calls": 0,
            "scope": "text copy only; no learned text editing or first generation"}


def residual_update(mode, raw, decoded, head_words, beta, check, task_kind=TASK_KIND, *, call_event=None):
    """Caller must supply the actual decoded object tied to raw and, when beta>0,
    the complete actual little-endian F32 numeric head words. The primitive
    does not run or authenticate that head; the outer source/checkpoint ledger
    and independent raw-media receiver perform those bindings.
    """
    need(mode in (1, 2, 3) and type(beta) is F and beta in BETAS,
         "one fixed exact numeric gate and modality")
    current = validate_anchor(mode, raw, decoded, task_kind)
    if beta == 0:
        need(head_words is None, "zero gate bypasses the neural head before this primitive")
        return {"mode": mode, "raw": raw, "decoded": decoded, "beta": ["0", "1"],
                "reused_input_bytes": True, "head_word_sha256": None,
                "changed_integer_coordinates": 0, "integer_delta_square_sum": 0,
                "unmodified_outside_known_damage_support": True,
                "primitive_emit_calls": 0, "primitive_decode_calls": 0,
                "caller_head_calls_required": 0, "gradient_claimed_here": False}
    need(type(head_words) is bytes and len(head_words) == 4 * codec.LENGTHS[mode],
         "whole represented numeric head words")
    need(beta.numerator == 1 and beta.denominator & (beta.denominator-1) == 0,
         "registered positive dyadic gate")
    gate_shift = beta.denominator.bit_length()-1
    low, high = (-32768, 32767) if mode == 2 else (0, 255)
    out = []
    changed = 0
    delta_square = 0
    support_count = 0
    for index, (word,) in enumerate(struct.iter_unpack("<I", head_words)):
        if index % 512 == 0:
            check()
        magnitude = word & 0x7fffffff
        need(magnitude <= 0x3f800000, "every actual head word finite and within [-1,1]")
        value = current[index]
        selected = damaged_coordinate(mode, index)
        support_count += int(selected)
        if selected:
            exponent = (magnitude >> 23) & 255
            mantissa = (magnitude & 0x7fffff) | (0x800000 if exponent else 0)
            power = exponent - 150 if exponent else -149
            numerator = -mantissa if word >> 31 else mantissa
            if mode == 2:
                power += 15 - gate_shift
            else:
                numerator *= 255
                power -= 1 + gate_shift
            if power >= 0:
                numerator <<= power
                denominator = 1
            else:
                denominator = 1 << (-power)
            next_value = round_even_ratio(value * denominator + numerator, denominator)
            next_value = max(low, min(high, next_value))
        else:
            next_value = value
        delta = next_value - value
        changed += int(delta != 0)
        delta_square += delta * delta
        out.append(next_value)
    need(len(out) == codec.LENGTHS[mode] and support_count == {1: 768, 2: 8000, 3: 6144}[mode],
         "every actual head coordinate and fixed damage support consumed")
    coordinates = tuple(out)
    if changed == 0:
        result_raw, result_decoded, emits = raw, decoded, 0
    else:
        check()
        if call_event is not None:
            call_event("emit")
        result_raw = emit_native_coordinates(mode, coordinates)
        if call_event is not None:
            call_event("decode")
        result_decoded = codec.decode(mode, result_raw)
        need(codec.output_complete(mode, result_decoded) and result_decoded[1] == coordinates,
             "whole native integer serializer independently round-trips through original decoder")
        emits = 1
    return {"mode": mode, "raw": result_raw, "decoded": result_decoded,
            "beta": [str(beta.numerator), str(beta.denominator)],
            "reused_input_bytes": changed == 0, "head_word_sha256": codec.digest(head_words),
            "changed_integer_coordinates": changed, "integer_delta_square_sum": delta_square,
            "unmodified_outside_known_damage_support": True,
            "primitive_emit_calls": emits, "primitive_decode_calls": emits,
            "caller_head_calls_required": 1, "gradient_claimed_here": False}
