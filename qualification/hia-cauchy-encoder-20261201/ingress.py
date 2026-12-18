"""Immutable research ingress for canonical encoder bytes and exact Q24 lattice."""
from dataclasses import dataclass
import hashlib
import json
import struct

Q, GRID, FACTOR, D, CENTERS = 1 << 24, 1 << 20, 1 << 40, 64, 64
GENERATION = 2
LAYOUT = {"schema": "hepta.hia.cauchy-pixel-byte-layout.v1", "input_width": 64,
    "centers": 64, "pixel_bytes": "u8-row-major", "q24_grid": GRID,
    "output": "i64-le-row-major", "generation": GENERATION}
LAYOUT_SHA256 = hashlib.sha256(json.dumps(LAYOUT, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
FIELDS = ("profile", "normalization", "selection", "rounding", "input_width",
    "feature_width", "training_rows", "training_input_digest", "scale_squared_q48", "centers")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(items):
    value = {}
    for key, item in items:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def digest_vector(values, feature=False):
    domain = b"hepta.neuron.shared-encoder." + (b"feature" if feature else b"input") + b".q24.v1"
    return hashlib.sha256(domain + len(values).to_bytes(8, "big") +
        b"".join(struct.pack(">q", v) for v in values)).digest()


def pixels(values):
    require(type(values) is list and len(values) == D and all(type(v) is int
        and 0 <= v <= Q and v % GRID == 0 for v in values), "canonical pixel Q24 lattice")
    return bytes(v // GRID for v in values)


@dataclass(frozen=True)
class BoundEncoder:
    encoder_digest: str
    training_input_digest: str
    centers: bytes
    scale: int


def admit_encoder(raw, expected_sha256):
    require(type(raw) is bytes and 0 < len(raw) <= 128 * 1024
        and sha(raw) == expected_sha256, "fixed encoder artifact")
    obj = json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    require(tuple(obj) == FIELDS and json.dumps(obj, separators=(",", ":")).encode() == raw,
        "canonical encoder bytes")
    require(obj["profile"] == "hepta.digits-router.cauchy-fps64.q24.v1"
        and obj["normalization"] == "hepta.public-digits.pixel-over-16.identity.v1"
        and obj["selection"] == "input-sha256-index-order.farthest64.lower-median2016.v1"
        and obj["rounding"] == "positive-integer-floor.v1"
        and all(type(obj[k]) is int for k in ("input_width", "feature_width", "training_rows"))
        and (obj["input_width"], obj["feature_width"], obj["training_rows"]) == (D, CENTERS, 160),
        "encoder profile")
    training = obj["training_input_digest"]
    require(type(training) is list and len(training) == 32
        and all(type(v) is int and 0 <= v <= 255 for v in training) and any(training), "training commitment")
    centers = obj["centers"]
    require(type(centers) is list and len(centers) == CENTERS, "exact 64 centers")
    ids, digests, packed = set(), set(), []
    for center in centers:
        require(tuple(center) == ("index", "input_digest", "features_q24")
            and type(center["index"]) is int and 0 <= center["index"] < 1 << 64, "center identity")
        words = center["features_q24"]
        packed.append(pixels(words))
        digest = digest_vector(words)
        require(center["input_digest"] == list(digest)
            and all(type(v) is int for v in center["input_digest"])
            and center["index"] not in ids and digest not in digests, "center input binding")
        ids.add(center["index"]); digests.add(digest)
    distances = sorted(sum((a - b) ** 2 for a, b in zip(packed[i], packed[j], strict=True))
        for j in range(CENTERS) for i in range(j))
    scale = obj["scale_squared_q48"]
    require(len(distances) == 2016 and distances[0] > 0 and type(scale) is int
        and 0 < scale <= 1 << 54 and scale % FACTOR == 0
        and scale // FACTOR == distances[1007], "exact canonical lower median")
    return BoundEncoder(expected_sha256, bytes(training).hex(), b"".join(packed), scale // FACTOR)


def admit_input(encoder, request):
    require(request["encoder_digest"] == encoder.encoder_digest
        and type(request["generation"]) is int and request["generation"] == GENERATION
        and request["layout_sha256"] == LAYOUT_SHA256, "encoder generation/layout binding")
    raw = pixels(request["features_q24"])
    require(request["input_digest"] == digest_vector(request["features_q24"]).hex(), "input commitment")
    return raw


def request(encoder, words):
    return dict(encoder_digest=encoder.encoder_digest, generation=GENERATION,
        layout_sha256=LAYOUT_SHA256, input_digest=digest_vector(words).hex(), features_q24=words)

