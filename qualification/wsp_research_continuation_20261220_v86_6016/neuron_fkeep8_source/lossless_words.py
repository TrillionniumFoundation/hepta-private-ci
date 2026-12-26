"""Fixed reversible byte-plane+gzip packing; no float decoding or selection."""
import gzip
import hashlib
import struct
import zlib

HEADER = struct.Struct("<8sQ32s")
MAGIC = b"HBP8G001"

def pack(raw):
    if type(raw) is not bytes or len(raw) % 8 or not 0 < len(raw) <= 65536:
        raise ValueError("fixed finite complete eight-byte words")
    planes = b"".join(raw[i::8] for i in range(8))
    return HEADER.pack(MAGIC, len(raw), hashlib.sha256(raw).digest())+gzip.compress(planes, mtime=0)

def unpack(packed):
    if type(packed) is not bytes or not HEADER.size < len(packed) <= 70000:
        raise ValueError("bounded retained block")
    magic, size, digest = HEADER.unpack_from(packed)
    if magic != MAGIC or not 0 < size <= 65536 or size % 8:
        raise ValueError("fixed byte-plane header")
    decoder = zlib.decompressobj(16+zlib.MAX_WBITS)
    plane = decoder.decompress(packed[HEADER.size:], size+1)
    if len(plane) != size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("one complete bounded lossless stream")
    width, raw = size//8, bytearray(size)
    for i in range(8): raw[i::8] = plane[i*width:(i+1)*width]
    value = bytes(raw)
    if hashlib.sha256(value).digest() != digest:
        raise ValueError("original full word bytes")
    return value
