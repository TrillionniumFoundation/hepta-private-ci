"""Already-exposed USPS test: original deterministic transform, no noise or model."""
import bz2
from fractions import Fraction
import hashlib
import re
import struct
from exact_cost import need


def old_usps_rows(raw, work, checkpoint):
    need(type(raw) is bytes and len(raw) == 1831726, "whole_old_USPS_raw")
    decoder = bz2.BZ2Decompressor()
    plain = decoder.decompress(raw, max_length=(32 << 20) + 1)
    work["USPS_decompressed_bytes"] += len(plain)
    need(len(plain) <= 32 << 20 and decoder.eof and decoder.unused_data == b"",
         "one_old_USPS_complete_stream")
    lines = plain.decode("ascii", errors="strict").splitlines()
    need(len(lines) == 2007, "whole_old_test_not_a_new_holdout")
    mask = tuple(float((r+c) % 2 == 0) for r in range(8) for c in range(8))
    for row_index, line in enumerate(lines):
        checkpoint()
        fields = line.split()
        need(len(fields) == 257 and fields[0] in tuple(str(k) for k in range(1, 11)),
             "old_USPS_label_and_width")
        pixels = []
        for index, token in enumerate(fields[1:], 1):
            pair = token.split(":")
            need(len(pair) == 2 and pair[0] == str(index) and len(pair[1]) <= 32
                 and re.fullmatch(r"[-+]?(?:[0-9]{1,16}(?:\.[0-9]{0,16})?|\.[0-9]{1,16})(?:[eE][+-]?[0-9]{1,2})?",
                                  pair[1]), "old_USPS_ordered_bounded_decimal")
            value = Fraction(pair[1])
            work["USPS_fraction_pixels"] += 1
            need(-1 <= value <= 1, "old_USPS_pixel_range")
            pixels.append(value)
        canonical = ",".join(str(v.numerator)+"/"+str(v.denominator) for v in pixels).encode("ascii")
        work["raw_rational_bytes_hashed"] += len(canonical)
        raw_hash = hashlib.sha256(canonical).hexdigest()
        work["raw_row_digest_calls"] += 1
        target = []
        for r in range(8):
            for c in range(8):
                total = sum((pixels[(2*r+dr)*16+2*c+dc] for dr in (0, 1)
                             for dc in (0, 1)), Fraction(0))
                target.append(float((total+4)/8))
                work["USPS_f64_targets"] += 1
        public = tuple(v if mask[i] else 0.0 for i, v in enumerate(target)) + mask
        yield row_index, 3000000+row_index, struct.pack("<64d", *target), struct.pack("<128d", *public), raw_hash
