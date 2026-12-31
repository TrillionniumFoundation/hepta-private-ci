"""Canonical streaming identities; no file or external endpoint is written."""

from hashlib import sha256

from .contract import CanonicalWire, EVIDENCE_WIRE_CAP, SOURCE_WIRE_CAP, Ratio, WireIdentity


class Sink:
    def __init__(self, work, cap: int, domain: bytes):
        self.work, self.cap = work, cap
        self.bytes = 0
        self.hash = sha256()
        self.chunks = []
        self.blob(domain)

    def put(self, data: bytes) -> None:
        self.work.require(type(data) is bytes and self.bytes + len(data) <= self.cap,
                          "WIRE_CAP")
        self.work.effect("hash_update", lambda: self.hash.update(data))
        self.chunks.append(data)
        self.bytes += len(data)

    def u32(self, value: int) -> None:
        self.work.bound(value, 32)
        self.work.require(value >= 0, "WIRE_UNSIGNED")
        data = self.work.effect("integer_encode", lambda: value.to_bytes(4, "big"))
        self.put(data)

    def blob(self, data: bytes) -> None:
        self.work.require(type(data) is bytes and len(data) < 1 << 32, "WIRE_BYTES")
        self.u32(len(data))
        self.put(data)

    def text(self, value: str) -> None:
        data = self.work.effect("text_encode", lambda: value.encode("ascii"))
        self.blob(data)

    def integer(self, value: int) -> None:
        self.work.bound(value)
        size = max(1, (value.bit_length() + 7) // 8)
        self.work.require(self.bytes + 5 + size <= self.cap, "WIRE_CAP")
        self.put(b"\x01" if value < 0 else b"\x00")
        self.u32(size)
        magnitude = self.work.isub(0, value) if value < 0 else value
        data = self.work.effect("integer_encode", lambda: magnitude.to_bytes(size, "big"))
        self.put(data)

    def ratio(self, value: Ratio) -> None:
        self.work.require(value.denominator > 0, "WIRE_DENOMINATOR")
        self.integer(value.numerator)
        self.integer(value.denominator)

    def finish(self) -> CanonicalWire:
        digest = self.work.effect("hash_finalize", self.hash.hexdigest)
        self.work.clock()
        result = CanonicalWire(WireIdentity(self.bytes, digest), tuple(self.chunks))
        self.work.clock()
        return result


def flat(endpoint):
    yield from endpoint.belief
    for matrix in endpoint.kernel:
        for row in matrix:
            yield from row
    for matrix in endpoint.critics:
        for row in matrix:
            yield from row


def binding(sink, value) -> None:
    sink.text(value.innovation_id)
    sink.blob(value.output_semantics_digest)
    for pair in (value.encoder_generations, value.generator_generations,
                 value.emission_generations, value.critic_generations):
        for digest in pair:
            sink.blob(digest)
    if value.upstream_error_wire is None:
        sink.put(b"\x00")
    else:
        sink.put(b"\x01")
        sink.blob(value.upstream_error_wire)


def header(sink, spec, n: int, y: int) -> None:
    for value in (n, y, spec.q, spec.r):
        sink.u32(value)
    for name in spec.outcome_ids:
        sink.text(name)
    binding(sink, spec.binding)


def source_identity(spec, base, end, step, work) -> CanonicalWire:
    sink = Sink(work, SOURCE_WIRE_CAP, b"hepta.dyadic.endpoint-source.v1")
    header(sink, spec, len(base.belief), len(spec.outcome_ids))
    sink.ratio(step)
    for endpoint in (base, end):
        for value in flat(endpoint):
            sink.ratio(value)
    return sink.finish()


def error_endpoint(sink, errors) -> None:
    for value in flat(errors):
        sink.ratio(value)
    sink.ratio(errors.belief_l1)
    for value in errors.kernel_row_l1:
        sink.ratio(value)
    sink.ratio(errors.critic_max_abs)
    sink.u32(len(errors.dropped_belief))
    for index in errors.dropped_belief:
        sink.u32(index)
    sink.u32(len(errors.dropped_kernel))
    for coordinate in errors.dropped_kernel:
        for index in coordinate:
            sink.u32(index)


def evidence_identity(spec, grids, errors, bounds, backend, source, work) -> CanonicalWire:
    sink = Sink(work, EVIDENCE_WIRE_CAP, b"hepta.dyadic.endpoint-evidence.v1")
    header(sink, spec, len(backend.belief), len(backend.outcome_ids))
    sink.u32(source.bytes)
    sink.text(source.sha256)
    for grid in grids:
        for value in flat(grid):
            sink.integer(value)
    for record in errors:
        error_endpoint(sink, record)
    for value in (bounds.belief_endpoint_l1, bounds.kernel_endpoint_row_l1,
                  bounds.belief_secant_l1, bounds.kernel_secant_row_l1,
                  bounds.critic_endpoint_max, bounds.critic_secant_max):
        sink.ratio(value)
    for vector in (backend.belief, backend.belief_direction):
        for value in vector:
            sink.ratio(Ratio(value.numerator, value.denominator))
    for cube in (backend.kernel, backend.kernel_direction,
                 backend.critics, backend.critic_direction):
        for matrix in cube:
            for row in matrix:
                for value in row:
                    sink.ratio(Ratio(value.numerator, value.denominator))
    value = backend.feasible_radius
    sink.ratio(Ratio(value.numerator, value.denominator))
    sink.text("DENY_ALL")
    sink.text("UNVERIFIED_UPSTREAM_ERROR_EVIDENCE")
    # Work/time are separate runtime observations, not this numerical identity.
    return sink.finish()
