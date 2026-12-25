"""A fixed visible joint target law, never the realized unknown target."""
from dataclasses import dataclass, field
import hashlib
import numpy as np
from conditional_dependencies import model

CONTRACTS = ("general_score_snapshot", "masked_completion")


def digest_arrays(domain, arrays):
    digest = hashlib.sha256(domain.encode("ascii"))
    for value in arrays:
        array = np.ascontiguousarray(value)
        digest.update(str((array.dtype.str, array.shape)).encode("ascii"))
        digest.update(array.tobytes())
    return digest.hexdigest()


def visible_input(observed):
    observed = np.asarray(observed, dtype=np.float64)
    if (observed.ndim != 2 or observed.shape[1] != 64 or not len(observed)
            or not np.isfinite(observed).all() or np.any(observed < 0) or np.any(observed > 1)
            or np.any(observed[:, model.MISSING] != 0)):
        raise ValueError("only finite masked input pixels may bind a target law")
    return observed


def input_identity(observed):
    return digest_arrays("hepta.conditional-target.input.v1", (visible_input(observed),))


@dataclass(frozen=True)
class JointTargetLaw:
    probabilities: np.ndarray
    labels: np.ndarray
    images: np.ndarray
    observed_digest: str
    law_source_id: str
    contract: str = "general_score_snapshot"
    content_digest: str = field(init=False)

    def __post_init__(self):
        probability = np.asarray(self.probabilities, dtype=np.float64)
        labels, images = np.asarray(self.labels), np.asarray(self.images, dtype=np.float64)
        if (probability.ndim != 2 or 0 in probability.shape or labels.shape != probability.shape
                or labels.dtype.kind not in "iu" or np.any(labels < 0) or np.any(labels > 9)
                or images.shape != (*probability.shape, 64) or not np.isfinite(images).all()
                or np.any(images < 0) or np.any(images > 1)
                or not np.isfinite(probability).all() or np.any(probability <= 0)
                or np.any(np.abs(probability.sum(axis=1)-1) > 2e-14)
                or self.contract not in CONTRACTS
                or any(not isinstance(s, str) or len(s) != 64 or any(c not in "0123456789abcdef" for c in s)
                       for s in (self.observed_digest, self.law_source_id))):
            raise ValueError("a normalized positive complete joint target law is required")
        for name, array in (("probabilities", probability), ("labels", labels.astype(np.int64)), ("images", images)):
            array = array.copy()
            array.flags.writeable = False
            object.__setattr__(self, name, array)
        object.__setattr__(self, "content_digest", self.identity())

    def identity(self):
        return digest_arrays("hepta.conditional-target.law.v1."+self.contract+"."+self.law_source_id
                             +"."+self.observed_digest, (self.probabilities, self.labels, self.images))

    def validate_for(self, observed):
        observed = visible_input(observed)
        if (len(observed) != len(self.probabilities) or input_identity(observed) != self.observed_digest
                or self.identity() != self.content_digest):
            raise ValueError("target law is bound to different input words or changed contents")
        if (self.contract == "masked_completion"
                and not np.array_equal(self.images[:, :, model.VISIBLE],
                    np.broadcast_to(observed[:, None, model.VISIBLE], self.images[:, :, model.VISIBLE].shape))):
            raise ValueError("completion-law support must copy every actually visible pixel")
        return self

    @classmethod
    def bind(cls, observed, probability, labels, images, *, source_id, contract="general_score_snapshot"):
        return cls(probability, labels, images, input_identity(observed), source_id, contract).validate_for(observed)


@dataclass(frozen=True)
class FrozenAffineLawMap:
    """Declared synthetic conditional law. Its weights are not optimizer blocks."""
    weight: np.ndarray
    bias: np.ndarray
    labels: np.ndarray
    missing_templates: np.ndarray
    source_id: str = field(init=False)

    def __post_init__(self):
        weight, bias = np.asarray(self.weight, dtype=np.float64), np.asarray(self.bias, dtype=np.float64)
        labels, templates = np.asarray(self.labels), np.asarray(self.missing_templates, dtype=np.float64)
        if (bias.ndim != 1 or not len(bias) or weight.shape != (64, len(bias))
                or labels.shape != bias.shape or labels.dtype.kind not in "iu"
                or np.any(labels < 0) or np.any(labels > 9) or templates.shape != (len(bias), 32)
                or not all(np.isfinite(a).all() for a in (weight, bias, templates))
                or np.any(templates < 0) or np.any(templates > 1)
                or np.any(weight[model.MISSING] != 0)):
            raise ValueError("frozen law-map parameters must read only visible input")
        for name, array in (("weight", weight), ("bias", bias), ("labels", labels.astype(np.int64)),
                            ("missing_templates", templates)):
            value = array.copy()
            value.flags.writeable = False
            object.__setattr__(self, name, value)
        object.__setattr__(self, "source_id", self.identity())

    def identity(self):
        return digest_arrays("hepta.conditional-target.affine-map.v1",
                             (self.weight, self.bias, self.labels, self.missing_templates))

    def bind(self, observed):
        observed = visible_input(observed)
        if self.identity() != self.source_id:
            raise ValueError("frozen external target law changed")
        raw = observed @ self.weight+self.bias
        if not np.isfinite(raw).all():
            raise FloatingPointError("nonfinite external target logits")
        _, probability = model.log_softmax(raw)
        n, k = probability.shape
        images = np.broadcast_to(observed[:, None, :], (n, k, 64)).copy()
        images[:, :, model.MISSING] = self.missing_templates
        labels = np.broadcast_to(self.labels, (n, k))
        return JointTargetLaw.bind(observed, probability, labels, images,
                                   source_id=self.source_id, contract="masked_completion")

    def pullback(self, observed, law, logit_bar, support_image_bar):
        law.validate_for(observed)
        if law.law_source_id != self.source_id or self.bind(observed).content_digest != law.content_digest:
            raise ValueError("a different law map cannot supply this input derivative")
        if (logit_bar.shape != law.probabilities.shape or support_image_bar.shape != law.images.shape
                or not np.isfinite(logit_bar).all() or not np.isfinite(support_image_bar).all()):
            raise ValueError("finite complete law cotangents are required")
        result = logit_bar @ self.weight.T
        result[:, model.VISIBLE] += support_image_bar[:, :, model.VISIBLE].sum(axis=1)
        result[:, model.MISSING] = 0.
        if not np.isfinite(result).all():
            raise FloatingPointError("nonfinite external law-map input cotangent")
        return result
