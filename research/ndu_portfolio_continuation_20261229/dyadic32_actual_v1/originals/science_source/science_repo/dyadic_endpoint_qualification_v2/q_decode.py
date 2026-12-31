"""Independent strict raw-byte reader, imported only after candidate sealing."""

from hashlib import sha256
from math import gcd
from .q_contract import SNAPSHOT_BIT_LIMIT, WIRE_LIMIT
from .q_io import read_bytes, require


class Cursor:
    def __init__(self, raw, check):
        require(type(raw) is bytes and len(raw) <= WIRE_LIMIT, "DECODE_CAP")
        self.raw, self.offset, self.check = raw, 0, check

    def take(self, size):
        self.check(type(size) is int and 0 <= size <= len(self.raw) - self.offset, "wire.frame")
        answer = self.raw[self.offset:self.offset + size]
        self.offset += size
        return answer

    def u32(self):
        return int.from_bytes(self.take(4), "big")

    def blob(self):
        return self.take(self.u32())

    def integer(self):
        sign, size = self.take(1), self.u32()
        self.check(sign in (b"\x00", b"\x01") and 1 <= size <= (SNAPSHOT_BIT_LIMIT + 7) // 8,
                   "wire.integer_header")
        raw = self.take(size)
        self.check(size == 1 or raw[0] != 0, "wire.integer_minimal")
        magnitude = int.from_bytes(raw, "big")
        self.check(magnitude != 0 or sign == b"\x00", "wire.negative_zero")
        self.check(magnitude.bit_length() <= SNAPSHOT_BIT_LIMIT, "wire.integer_bits")
        return -magnitude if sign == b"\x01" else magnitude

    def ratio(self, expected):
        numerator, denominator = self.integer(), self.integer()
        self.check(denominator > 0, "wire.denominator")
        self.check(gcd(abs(numerator), denominator) == 1, "wire.canonical_ratio")
        self.check((numerator, denominator) == (expected.numerator, expected.denominator), "wire.ratio_value")

    def exact_u32(self, expected):
        self.check(self.u32() == expected, "wire.u32_value")

    def exact_blob(self, expected):
        self.check(self.blob() == expected, "wire.blob_value")

    def exact_text(self, expected):
        self.exact_blob(expected.encode("ascii"))

    def end(self):
        self.check(self.offset == len(self.raw), "wire.no_trailing_bytes")


def header(cursor, domain, request):
    cursor.exact_blob(domain)
    for number in (len(request.base.belief), len(request.outcome_ids), request.q, request.r):
        cursor.exact_u32(number)
    for name in request.outcome_ids:
        cursor.exact_text(name)
    binding = request.binding
    cursor.exact_text(binding.innovation_id)
    cursor.exact_blob(binding.output_semantics_digest)
    for pair in (binding.encoder_generations, binding.generator_generations,
                 binding.emission_generations, binding.critic_generations):
        for digest in pair:
            cursor.exact_blob(digest)
    cursor.check(cursor.take(1) == (b"\x00" if binding.upstream_error_wire is None else b"\x01"),
                 "wire.opaque_presence")
    if binding.upstream_error_wire is not None:
        cursor.exact_blob(binding.upstream_error_wire)


def endpoint_values(endpoint):
    values = list(endpoint.belief)
    for cube in (endpoint.kernel, endpoint.critics):
        for matrix in cube:
            for row in matrix:
                values.extend(row)
    return tuple(values)


def read_source(raw, request, check):
    cursor = Cursor(raw, check)
    header(cursor, b"hepta.dyadic.endpoint-source.v1", request)
    cursor.ratio(request.parameter_step)
    for endpoint in (request.base, request.end):
        for value in endpoint_values(endpoint):
            cursor.ratio(value)
    cursor.end()


def read_evidence(raw, request, result, check):
    cursor = Cursor(raw, check)
    header(cursor, b"hepta.dyadic.endpoint-evidence.v1", request)
    cursor.exact_u32(result.source_identity.bytes)
    cursor.exact_text(result.source_identity.sha256)
    for endpoint in (result.base_grid, result.end_grid):
        for value in endpoint_values(endpoint):
            check(cursor.integer() == value, "wire.grid_value")
    for error in (result.base_errors, result.end_errors):
        for value in endpoint_values(error):
            cursor.ratio(value)
        cursor.ratio(error.belief_l1)
        for value in error.kernel_row_l1:
            cursor.ratio(value)
        cursor.ratio(error.critic_max_abs)
        cursor.exact_u32(len(error.dropped_belief))
        for index in error.dropped_belief:
            cursor.exact_u32(index)
        cursor.exact_u32(len(error.dropped_kernel))
        for coordinate in error.dropped_kernel:
            for index in coordinate:
                cursor.exact_u32(index)
    bounds = result.bounds
    for field in ("belief_endpoint_l1", "kernel_endpoint_row_l1", "belief_secant_l1",
                  "kernel_secant_row_l1", "critic_endpoint_max", "critic_secant_max"):
        cursor.ratio(getattr(bounds, field))
    b = result.backend
    for vector in (b.belief, b.belief_direction):
        for value in vector:
            cursor.ratio(value)
    for cube in (b.kernel, b.kernel_direction, b.critics, b.critic_direction):
        for matrix in cube:
            for row in matrix:
                for value in row:
                    cursor.ratio(value)
    cursor.ratio(b.feasible_radius)
    cursor.exact_text("DENY_ALL")
    cursor.exact_text("UNVERIFIED_UPSTREAM_ERROR_EVIDENCE")
    cursor.end()


def check_wires(name, request, result, record, writer, check):
    for kind, reader in (("source", read_source), ("evidence", read_evidence)):
        pin = record["raw"][kind]
        raw = read_bytes(writer.root / pin["path"])
        check((len(raw), sha256(raw).hexdigest()) == (pin["bytes"], pin["sha256"]), "wire.file_identity")
        check([len(x) for x in getattr(result, kind + "_wire")] == pin["chunk_lengths"], "wire.chunk_lengths")
        check(raw == b"".join(getattr(result, kind + "_wire")), "wire.original_chunks")
        if kind == "source":
            reader(raw, request, check)
        else:
            reader(raw, request, result, check)
