"""Exact bounded cache transport for unique data S/g/c, no prior or solve.

This is a separate host cache format, not a 224-dimensional Typed message.
The additional 1024-bit numerator transport gate guarantees a file below 4 MiB.
"""
from fractions import Fraction
import hashlib
import io
import json
import struct

from limits_work import MAX_BITS
from stream_composition import (need, validate_assembled, MAX_CACHE_BYTES,
                                TRANSPORT_NUMERATOR_BITS, PROFILE)

MAGIC = b"PFTSGC3\x00"
HEADER_LIMIT = 32768
FORMAT = "pft.exact-data-cache.dyadic-binary.v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def header_for(contract):
    return {"schema": FORMAT, "composition_profile": PROFILE,
            "contract_sha256": hashlib.sha256(canonical(contract)).hexdigest(),
            "source_metadata_sha256": contract["source_metadata_sha256"],
            "projection_array_ids": contract["projection_array_ids"],
            "group_widths": [len(x) for x in contract["groups"]],
            "pair_order": [list(x) for x in contract["pair_order"]],
            "source_records_verified": contract["record_count"],
            "physical_prior_applied": False, "full_physical_L2_solved": False,
            "physical_prior_status": "PENDING_INDEPENDENT_SOURCE_VERIFICATION",
            "maximum_numerator_bits": TRANSPORT_NUMERATOR_BITS,
            "maximum_denominator_bits": MAX_BITS}


def _encode_q(value):
    need(type(value) is Fraction, "Exact Fraction cache value required")
    numerator, denominator = value.numerator, value.denominator
    need(denominator > 0 and denominator & (denominator - 1) == 0,
         "Non-dyadic cache denominator")
    exponent = denominator.bit_length() - 1
    need(exponent < MAX_BITS and numerator.bit_length() <= TRANSPORT_NUMERATOR_BITS,
         "Cache transport rational budget")
    magnitude = abs(numerator)
    raw = magnitude.to_bytes((magnitude.bit_length() + 7) // 8, "big")
    return struct.pack(">BHH", int(numerator < 0), len(raw), exponent) + raw


def encode_cache(assembled, contract):
    validate_assembled(assembled)
    header = header_for(contract)
    need(assembled["contract_sha256"] == header["contract_sha256"]
         and assembled["records_verified"] == contract["record_count"]
         and not assembled["physical_prior_applied"], "Cache does not cover admitted data")
    raw_header = canonical(header)
    need(len(raw_header) <= HEADER_LIMIT, "Cache header budget")
    out = io.BytesIO()
    out.write(MAGIC); out.write(struct.pack(">I", len(raw_header))); out.write(raw_header)
    count, max_n, max_d = 0, 0, 0
    def write_q(value):
        nonlocal count, max_n, max_d
        out.write(_encode_q(value))
        count += 1
        max_n = max(max_n, value.numerator.bit_length())
        max_d = max(max_d, value.denominator.bit_length())
        need(out.tell() <= MAX_CACHE_BYTES, "Cache file budget")
    for pair in assembled["pair_order"]:
        for row in assembled["blocks"][pair]:
            for value in row:
                write_q(value)
    for i in range(len(assembled["groups"])):
        for value in assembled["linear"][i]:
            write_q(value)
    write_q(assembled["constant"])
    raw = out.getvalue()
    need(len(raw) <= MAX_CACHE_BYTES, "Cache final file budget")
    return raw, {"schema": FORMAT, "bytes": len(raw),
                 "sha256": hashlib.sha256(raw).hexdigest(),
                 "exact_values": count, "maximum_numerator_bits": max_n,
                 "maximum_denominator_bits": max_d,
                 "host_cache_not_a_typed_global_record": True}


def decode_cache(raw, expected_sha256, contract):
    need(type(raw) is bytes and len(raw) <= MAX_CACHE_BYTES
         and hashlib.sha256(raw).hexdigest() == expected_sha256, "Cache byte identity")
    stream = io.BytesIO(raw)
    def read(size):
        value = stream.read(size)
        need(len(value) == size, "Truncated exact cache")
        return value
    need(read(len(MAGIC)) == MAGIC, "Cache magic")
    length = struct.unpack(">I", read(4))[0]
    need(length <= HEADER_LIMIT, "Cache header budget")
    header_raw = read(length)
    wanted = header_for(contract)
    need(header_raw == canonical(wanted), "Full cache context/source header differs")
    def read_q():
        sign, size, exponent = struct.unpack(">BHH", read(5))
        need(sign in (0, 1) and 0 <= size <= (TRANSPORT_NUMERATOR_BITS + 7) // 8
             and exponent < MAX_BITS, "Malformed bounded cache fraction")
        number = read(size)
        need(not number or number[0] != 0, "Nonminimal cache integer")
        numerator = int.from_bytes(number, "big")
        if numerator == 0:
            need(size == 0 and sign == 0 and exponent == 0, "Noncanonical zero cache fraction")
        elif exponent:
            need(numerator & 1 == 1, "Unreduced cache fraction")
        return Fraction(-numerator if sign else numerator, 1 << exponent)
    groups = tuple(tuple(x) for x in contract["groups"])
    pairs = tuple(tuple(x) for x in contract["pair_order"])
    result = {"groups": groups, "pair_order": pairs, "blocks": {}, "linear": {},
              "constant": None, "contract_sha256": wanted["contract_sha256"],
              "records_verified": contract["record_count"], "physical_prior_applied": False}
    for i, j in pairs:
        result["blocks"][(i, j)] = tuple(tuple(read_q() for _ in groups[j]) for _ in groups[i])
    for i, group in enumerate(groups):
        result["linear"][i] = tuple(read_q() for _ in group)
    result["constant"] = read_q()
    need(stream.read(1) == b"", "Trailing exact cache bytes")
    validate_assembled(result)
    return result

