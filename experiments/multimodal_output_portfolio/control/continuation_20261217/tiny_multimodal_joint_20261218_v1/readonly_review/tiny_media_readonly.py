"""Read only the eight frozen tiny fixtures; never emit a trajectory or run science."""
import hashlib
import struct
import zlib

MODES = ("text", "image", "audio", "video")
SUFFIXES = ("txt", "png", "wav", "avi")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def chunks(raw):
    result, at = [], 0
    while at < len(raw):
        need(len(result) < 16 and at + 8 <= len(raw), "RIFF chunk header/cap")
        size = int.from_bytes(raw[at + 4:at + 8], "little")
        end = at + 8 + size
        need(end + size % 2 <= len(raw), "RIFF chunk extent")
        result.append((raw[at:at + 4], raw[at + 8:end]))
        at = end + size % 2
    return result


def image_pixels(raw, left, bgr_bottom_up=False):
    need(len(raw) == 3072, "pixel extent")
    for row in range(32):
        y = 31 - row if bgr_bottom_up else row
        for x in range(32):
            red = left <= x < left + 8 and 12 <= y < 20
            expected = (255, 0, 0) if red else (0, 0, 255)
            if bgr_bottom_up:
                expected = expected[::-1]
            at = 3 * (32 * row + x)
            need(raw[at:at + 3] == bytes(expected), "finite fixture pixel")


def png(raw, bit):
    need(raw[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
    parts, at = [], 8
    while at < len(raw):
        need(len(parts) < 3 and at + 12 <= len(raw), "PNG header/cap")
        n = int.from_bytes(raw[at:at + 4], "big")
        end = at + 12 + n
        need(end <= len(raw), "PNG extent")
        tag, data = raw[at + 4:at + 8], raw[at + 8:at + 8 + n]
        need(zlib.crc32(tag + data) == int.from_bytes(raw[end - 4:end], "big"), "PNG CRC")
        parts.append((tag, data))
        at = end
    need([tag for tag, _ in parts] == [b"IHDR", b"IDAT", b"IEND"], "PNG chunk sequence")
    need(struct.unpack(">IIBBBBB", parts[0][1]) == (32, 32, 8, 2, 0, 0, 0), "PNG image contract")
    need(parts[2][1] == b"", "PNG IEND")
    decoder = zlib.decompressobj()
    rows = decoder.decompress(parts[1][1], 3105)
    need(len(rows) == 3104 and decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data,
         "bounded complete PNG inflate")
    need(all(rows[y * 97] == 0 for y in range(32)), "PNG filter")
    image_pixels(b"".join(rows[y * 97 + 1:(y + 1) * 97] for y in range(32)), 20 if bit else 2)


def wav(raw, bit):
    need(raw[:4] == b"RIFF" and raw[8:12] == b"WAVE" and int.from_bytes(raw[4:8], "little") + 8 == len(raw), "WAV RIFF")
    parts = chunks(raw[12:])
    need([tag for tag, _ in parts] == [b"fmt ", b"data"], "WAV chunks")
    need(struct.unpack("<HHIIHH", parts[0][1]) == (1, 1, 16000, 32000, 2, 16), "WAV PCM contract")
    pcm = parts[1][1]
    need(len(pcm) == 32000, "WAV duration")
    period = 16 if bit else 32
    for i, (value,) in enumerate(struct.iter_unpack("<h", pcm)):
        need(value == (8192 if i % period < period // 2 else -8192), "WAV finite waveform")


def avi(raw, bit):
    need(raw[:4] == b"RIFF" and raw[8:12] == b"AVI " and int.from_bytes(raw[4:8], "little") + 8 == len(raw), "AVI RIFF")
    parts = chunks(raw[12:])
    need([tag for tag, _ in parts] == [b"LIST", b"LIST", b"idx1"], "AVI sections")
    need(parts[0][1][:4] == b"hdrl" and parts[1][1][:4] == b"movi", "AVI list types")
    headers = chunks(parts[0][1][4:])
    need([tag for tag, _ in headers] == [b"avih", b"LIST"] and headers[1][1][:4] == b"strl", "AVI headers")
    need(struct.unpack("<14I", headers[0][1]) == (500000, 6144, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0), "AVI avih")
    stream = chunks(headers[1][1][4:])
    need([tag for tag, _ in stream] == [b"strh", b"strf"], "AVI stream sequence")
    need(struct.unpack("<4s4sIHHIIIIIIIIhhhh", stream[0][1]) ==
         (b"vids", b"DIB ", 0, 0, 0, 0, 1, 2, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32), "AVI strh")
    need(struct.unpack("<IiiHHIIiiII", stream[1][1]) == (40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0), "AVI DIB")
    packets = chunks(parts[1][1][4:])
    need(len(packets) == 4 and all(tag == b"00db" for tag, _ in packets), "AVI frame count")
    positions = (20, 14, 8, 2) if bit else (2, 8, 14, 20)
    for (_, frame), left in zip(packets, positions):
        image_pixels(frame, left, True)
    need(len(parts[2][1]) == 64, "AVI index extent")
    for i in range(4):
        need(struct.unpack_from("<4sIII", parts[2][1], 16 * i) == (b"00db", 16, 4 + 3080 * i, 3072), "AVI index")


def inspect_media(members):
    result = {}
    for bit in (0, 1):
        for mode, suffix in zip(MODES, SUFFIXES):
            name = f"{bit}.{suffix}"
            raw = members[name]
            if mode == "text":
                need(raw.decode("utf-8") == "A red square moves " + ("right to left." if bit else "left to right."), "text fixture")
            else:
                {"image": png, "audio": wav, "video": avi}[mode](raw, bit)
            result[(mode, bit)] = {"file": name, "bytes": len(raw), "sha256": digest(raw), "decoded_bit": bit}
    return result
