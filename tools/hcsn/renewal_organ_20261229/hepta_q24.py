"""Pure Q24 research adapter targeting hepta-private-ci@b5b4cf1fe2305c1c620dc2a8c77754936e439fae.

Mirrors the bounded arithmetic and byte framing in hepta-neuron's
multimodal_stem, cell_head, runtime_types, shared_encoder and cell_update,
plus hepta-infer-core's stem_feature_binding. It does not create an
authenticated receipt, dispatch a command, or alter an admitted generation.
All outward-facing digests are lowercase hex strings. All Q24 words are
plain Python int, including when data originates in a tensor (.tolist()).
"""
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import re
from struct import pack

Q = 1 << 24
LIMIT = 8 * Q


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _id(name):
    _check(type(name) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", name),
           "invalid StableId")
    return name.encode("ascii")


def _generation(g):
    _check(type(g) is int and 1 <= g < 1 << 64, "invalid generation")
    return pack(">Q", g)


def _digest(value):
    _check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
           and value != "0" * 64, "invalid Digest32")
    return bytes.fromhex(value)


def _q(values, maximum):
    _check(1 <= len(values) <= maximum, "invalid feature width")
    values = tuple(values)
    _check(all(type(x) is int and -LIMIT <= x <= LIMIT for x in values),
           "invalid Q24 word")
    return values


def quantize(values, maximum=512):
    """Real -> Q24 uses nearest, ties to even. Out of range inputs fail."""
    _check(1 <= len(values) <= maximum, "invalid width")
    _check(all(type(x) in (float, int) and -8 <= x <= 8 and isfinite(x)
               for x in values), "invalid real word")
    return tuple(round(x * Q) for x in values)


def _vector(v, count="Q"):
    return pack(f">{count}{len(v)}q", len(v), *v)


def _key(name):
    raw = _id(name)
    return pack(">Q", len(raw)) + raw


def feature_digests(features_q24):
    """Separate V1 domain strings and u32/u64 lengths matter on re-entry."""
    v = _q(features_q24, 512)
    return {
        "stem_feature_digest": sha256(
            b"hepta.inference.stem-feature-vector.v1" + _vector(v, "I")).hexdigest(),
        "neuron_input_digest": sha256(
            b"hepta.neuron.input-features.q24.v1" + _vector(v)).hexdigest(),
        "shared_feature_digest": sha256(
            b"hepta.neuron.shared-encoder.feature.q24.v1" + _vector(v)).hexdigest(),
    }


def pipeline_digest(model_id, generation, width, weights, tokenizer, preprocessor, projection):
    name = _id(model_id)
    _check(type(width) is int and 1 <= width <= 512, "invalid feature width")
    return sha256(b"hepta.inference.stem-encoder-pipeline.v1" +
                  pack(">I", len(name)) + name + _generation(generation) +
                  pack(">I", width) + b"".join(map(
                      _digest, (weights, tokenizer, preprocessor, projection)))).hexdigest()


def representation(drive_q24, prediction_q24, *, runtime_semantic_digest=None):
    """Only calculate the model-output digest when the runtime supplies its part."""
    d, p = _q(drive_q24, 256), _q(prediction_q24, 256)
    _check(len(d) == len(p), "readout width mismatch")
    result = {"drive_q24": d, "prediction_q24": p}
    if runtime_semantic_digest is not None:
        result["output_digest"] = sha256(
            b"hepta.neuron.model-output.q24.v1" + _digest(runtime_semantic_digest)
            + _vector(d) + _vector(p)).hexdigest()
    return result


def mask_digest(parameter_ids):
    """Digest the ordered editable component list for CellUpdateRequestV1."""
    _check(not isinstance(parameter_ids, (str, bytes)) and 1 <= len(parameter_ids) <= 1024,
           "invalid mask size")
    raw = tuple(map(_id, parameter_ids))
    _check(len(set(raw)) == len(raw), "duplicate parameter")
    return sha256(b"hepta.cell.trainable-mask.v1" +
                  b"".join(pack(">I", len(x)) + x for x in raw)).hexdigest()


@dataclass(frozen=True)
class Projector:
    """Manifest entry, row-major weights and explicit biases."""
    name: str
    width: int
    weights_q24: tuple[int, ...]
    bias_q24: tuple[int, ...]

    def __post_init__(self):
        _id(self.name)
        _check(type(self.width) is int and 1 <= self.width <= 4096, "invalid input width")
        w, b = _q(self.weights_q24, 262144), _q(self.bias_q24, 1024)
        _check(len(w) == len(b) * self.width, "weight shape mismatch")
        object.__setattr__(self, "weights_q24", w)
        object.__setattr__(self, "bias_q24", b)

    def _descriptor(self, gen):
        shape = pack(">QQ", self.width, len(self.bias_q24))
        prefix = _key(self.name) + gen
        digest = sha256(b"hepta.neuron.multimodal.projector.v1" + prefix + shape +
                        _vector(self.weights_q24) + _vector(self.bias_q24)).digest()
        return prefix + digest + shape

    def evaluate(self, x):
        _check(len(x) == self.width, "input width mismatch")
        x = _q(x, self.width)
        rows = []
        for row, bias in enumerate(self.bias_q24):
            start = row * self.width
            total = bias * Q + sum(z * self.weights_q24[start + i] for i, z in enumerate(x))
            # Rust i128.checked_div truncates toward zero, including for negative rows.
            rows.append(total // Q if total >= 0 else -((-total) // Q))
        return _q(rows, 1024)


def project(generation, projectors, inputs, *, expected_manifest=None, expected_source=None):
    """Project a list of (modality_id, Q24 vector) pairs. Missing = 1 in Q24."""
    gen = _generation(generation)
    _check(1 <= len(projectors) <= 32, "invalid modality count")
    _check(1 <= len(inputs) <= len(projectors), "invalid input count")
    by_name = {p.name: p for p in projectors}
    _check(len(by_name) == len(projectors), "duplicate projector")
    _check(sum(len(p.bias_q24) + 1 for p in projectors) <= 4096, "projected width")
    manifest = sha256(b"hepta.neuron.multimodal.manifest.v1" + gen +
                      pack(">Q", len(projectors)) +
                      b"".join(p._descriptor(gen) for p in projectors)).digest()
    if expected_manifest is not None:
        _check(_digest(expected_manifest) == manifest, "manifest changed")
    present = {}
    for key, words in inputs:
        _id(key)
        _check(key in by_name and key not in present, "unknown or repeated input")
        _check(len(words) == by_name[key].width, "input width mismatch")
        present[key] = _q(words, 4096)
    source = sha256(b"hepta.neuron.multimodal.source.v1" + pack(">Q", len(present)) +
                    b"".join(_key(k) + _vector(present[k]) for k in sorted(present))).digest()
    if expected_source is not None:
        _check(_digest(expected_source) == source, "input source changed")
    features, missing = [], []
    for p in projectors:
        absent = p.name not in present
        missing.append(int(absent))
        features.extend((0,) * len(p.bias_q24) if absent else p.evaluate(present[p.name]))
    mask = sum(flag << i for i, flag in enumerate(missing))
    features.extend(flag * Q for flag in missing)
    stem = sha256(b"hepta.neuron.multimodal.stem.v1" + gen + source + manifest +
                  pack(">Q", mask) + _vector(features)).hexdigest()
    return {"generation": generation, "missing_mask": mask, "feature_vector_q24": tuple(features),
            "source_digest": source.hex(), "modality_manifest_digest": manifest.hex(),
            "stem_digest": stem}


def cell_head(generation, encoder_digest, linear, features_q24, threshold_q24,
              *, expected_head=None):
    """Pure arithmetic substep of CellHeadV1. No SharedFeatureBatch admission implied."""
    gen, encoder = _generation(generation), _digest(encoder_digest)
    actions = len(linear.bias_q24) - 2
    _check(1 <= actions <= 16, "invalid action width")
    _check(type(threshold_q24) is int and 0 <= threshold_q24 <= LIMIT, "invalid threshold")
    head = sha256(b"hepta.neuron.cell-head.v1" + _key(linear.name) + gen + encoder +
                  pack(">QQq", linear.width, actions, threshold_q24) +
                  _vector(linear.weights_q24) + _vector(linear.bias_q24)).hexdigest()
    if expected_head is not None:
        _check(head == expected_head, "head changed")
    scores = linear.evaluate(features_q24)
    _check(scores[-1] >= 0, "negative uncertainty")
    return {"head_digest": head, "action_logits_q24": scores[:-2],
            "value_q24": scores[-2], "uncertainty_q24": scores[-1],
            "abstain": scores[-1] > threshold_q24}
