"""Source-only adapter for the already fixed Native176 geometry.

No module-level calls, model imports, HIA invocations, or candidate construction.
The original 24 coefficient bytes per record remain opaque provenance bytes.
Call only under a separately reviewed one-time packing admission.
"""
import hashlib
import re

GEOMETRY_BYTES = 6528
GEOMETRY_SHA256 = "031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d"
CANDIDATE_BYTES = 18432
CANDIDATE_SHA256 = "b7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a"
PARENT_ROWS_BYTES = 1536
PARENT_ROWS_SHA256 = "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"
RADII = (748308861141, 886419935919, 325714761185, 828238748242,
         546405637321, 530532589187, 754577015430, 886419935919,
         530532589187, 748308861141, 546405637321, 325714761185)
COUNT, DIMENSION, PACKED_BYTES = 12, 128, 6272


class GeometryRejected(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise GeometryRejected(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def generation_u64(text):
    need(type(text) is str and re.fullmatch(r"0|[1-9][0-9]{0,19}", text) is not None,
         "GENERATION_CANONICAL_U64")
    value = int(text)
    need(value <= (1 << 64) - 1, "GENERATION_U64_RANGE")
    return value


def _q16(word):
    # Exact common 2^-149 units, followed by one ties-to-even division.
    magnitude = word & 0x7fffffff
    exponent, fraction = magnitude >> 23, magnitude & 0x7fffff
    need(exponent != 255 and magnitude <= 0x43800000, "CENTER_DOMAIN")
    units = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    q, rem = divmod(units, 1 << 133)
    half = 1 << 132
    if rem > half or rem == half and q & 1:
        q += 1
    if word & 0x80000000:
        q = -q
    need(-(1 << 24) <= q <= (1 << 24), "CENTER_Q16_RANGE")
    return q


def verify_stored_weights(candidate, parent_rows):
    """Identity only; the model loader must still check finite F32 and shape."""
    need(type(candidate) is bytes and len(candidate) == CANDIDATE_BYTES and
         hashlib.sha256(candidate).hexdigest() == CANDIDATE_SHA256,
         "NATIVE176_CANDIDATE_IDENTITY")
    need(type(parent_rows) is bytes and len(parent_rows) == PARENT_ROWS_BYTES and
         hashlib.sha256(parent_rows).hexdigest() == PARENT_ROWS_SHA256,
         "PARENT_ROWS_IDENTITY")
    return {"candidate": identity(candidate), "parent_rows": identity(parent_rows)}


def pack_geometry(raw, generation, trace):
    """Return (6272 immutable bytes, metadata); not a gate query.

    trace must be a fresh caller-owned dict and remains available on rejection.
    The new body SHA is deliberately not precomputed or asserted in this source.
    The caller must freeze the actual returned bytes before any native request.
    """
    need(type(trace) is dict and not trace, "FRESH_TRACE_REQUIRED")
    trace.update(schema="pft.native176.variable-index.geometry-pack.v1",
                 status="started", words_returned=0, coordinates_returned=0,
                 pairs_returned=0, packed_centers_returned=0,
                 pair_certificates=[], model_calls=0, HIA_calls=0,
                 candidate_constructions=0, candidate_RNE_calls=0)
    try:
        need(type(raw) is bytes and len(raw) == GEOMETRY_BYTES, "GEOMETRY_EXTENT")
        trace["input"] = identity(raw)
        need(trace["input"]["sha256"] == GEOMETRY_SHA256, "GEOMETRY_SHA256")
        gen = generation_u64(generation)
        centers, radii = [], []
        for cell in range(COUNT):
            base = cell * 544
            q = []
            for j in range(DIMENSION):
                word = int.from_bytes(raw[base + 4*j:base + 4*j + 4], "little")
                q.append(_q16(word))
                trace["words_returned"] += 1
            centers.append(tuple(q))
            radius = int.from_bytes(raw[base + 536:base + 544], "little")
            need(radius == RADII[cell] and 0 < radius <= 1 << 55, "RADIUS_IDENTITY")
            radii.append(radius)
        # First-hit Core and the old all-hit/reject-overlap router agree only
        # after this property is bound. It is not a claim about arbitrary rosters.
        for left in range(COUNT):
            for right in range(left + 1, COUNT):
                distance = 0
                for a, b in zip(centers[left], centers[right]):
                    difference = a - b
                    distance += difference * difference
                    trace["coordinates_returned"] += 1
                need(0 <= distance <= 1 << 57, "CENTER_DISTANCE_RANGE")
                separation = distance - radii[left] - radii[right]
                lhs = separation * separation
                rhs = 4 * radii[left] * radii[right]
                row = {"left": left + 1, "right": right + 1,
                       "distance_squared": str(distance),
                       "separation": str(separation), "lhs": str(lhs), "rhs": str(rhs),
                       "strictly_disjoint": separation > 0 and lhs > rhs}
                trace["pair_certificates"].append(row)
                need(row["strictly_disjoint"], "FIRST_HIT_EQUIVALENCE_NOT_ESTABLISHED")
                trace["pairs_returned"] += 1
        packed = bytearray(PACKED_BYTES)
        packed[:8] = b"PFTGIV2\0"
        packed[8:12] = (2).to_bytes(4, "little")
        packed[12:16] = COUNT.to_bytes(4, "little")
        packed[16:24] = gen.to_bytes(8, "little")
        packed[24:28] = DIMENSION.to_bytes(4, "little")
        # Bytes 28..31 stay zero.
        for cell, (q, radius) in enumerate(zip(centers, radii)):
            base = 32 + 520 * cell
            for j, coordinate in enumerate(q):
                biased = coordinate + (1 << 24)
                need(0 <= biased <= 1 << 25, "BIASED_CENTER_RANGE")
                packed[base + 4*j:base + 4*j + 4] = biased.to_bytes(4, "little")
                trace["packed_centers_returned"] += 1
            packed[base + 512:base + 520] = radius.to_bytes(8, "little")
        result = bytes(packed)
        trace.update(status="packed_not_executed", output=identity(result),
                     generation=generation, expected_generation_lo=gen & 0xffffffff,
                     expected_generation_hi=gen >> 32, ordered_cell_indices=list(range(1, 13)),
                     coefficient_bytes_interpreted=0, radius_changed=False,
                     scientific_candidate_identity={"bytes": CANDIDATE_BYTES,
                                                    "sha256": CANDIDATE_SHA256})
        return result, trace
    except BaseException as error:
        trace["status"] = "rejected_or_interrupted"
        trace["error_type"] = type(error).__name__
        if isinstance(error, GeometryRejected):
            trace["error_code"] = str(error)
        raise
