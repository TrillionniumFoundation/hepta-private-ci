"""Explicit derived-anchor snapshot; never label it recovered original weights."""
import hashlib
import io
import numpy as np
from checked_io import write_bytes
from hq_contracts import anchor
from hq_dependencies import FrozenChannel, FrozenPrior, ScoreSupport, SHAPES

EXTRA = ("observed", "mean", "prior_weight", "prior_bias", "channel_weight",
         "channel_bias", "score_images", "score_labels", "hard_reference_ce")


def snapshot_arrays(values, observed, mean, prior, channel, support):
    return {**values, "observed": observed, "mean": mean, "prior_weight": prior.weight,
        "prior_bias": prior.bias, "channel_weight": channel.weight, "channel_bias": channel.bias,
        "score_images": support.missing_images, "score_labels": np.array(support.labels, dtype=np.int64)}


def derive_once(store, reference_root, reference_index):
    # This is a new, explicitly identified initialization on the locked host.
    # The prior run did not separately retain all 847 parameter words.
    from qualification_fixture import fixture
    fixed = fixture()
    from hq_reference import old_fixed
    observed, labels, images, hard_reference = old_fixed(reference_root, reference_index)
    values, formula_observed, mean, prior, channel, _ = fixed
    support = ScoreSupport(labels, images)
    arrays = snapshot_arrays(values, observed, mean, prior, channel, support)
    arrays["hard_reference_ce"] = hard_reference
    store.arrays("old_visible_vs_formula", {"original_observed": observed,
                                          "derived_formula_observed": formula_observed})
    store.arrays("derived_anchor", arrays)
    raw = io.BytesIO()
    np.savez_compressed(raw, **arrays)
    data = raw.getvalue()
    path = store.root / "ANCHOR.npz"
    write_bytes(path, data)
    store.bytes_written += len(data)
    store.event("derived_anchor_saved", path=path.name, bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(), model_words=847,
        provenance="same frozen formula; new host words, not recovered original 847 words")
    return unpack(arrays), {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def unpack(arrays):
    if set(arrays) != set(SHAPES) | set(EXTRA):
        raise ValueError("The complete derived model/input/score snapshot layout differs")
    labels = arrays["score_labels"]
    if labels.dtype != np.int64 or labels.shape != (3,):
        raise ValueError("The retained score-label layout differs")
    prior = FrozenPrior(arrays["prior_weight"], arrays["prior_bias"])
    channel = FrozenChannel(arrays["channel_weight"], arrays["channel_bias"])
    support = ScoreSupport(tuple(int(x) for x in labels), arrays["score_images"])
    owner = anchor({k: arrays[k] for k in SHAPES}, arrays["mean"], prior, channel)
    hard = arrays["hard_reference_ce"]
    if hard.dtype != np.float64 or hard.shape != (1,) or not np.isfinite(hard).all():
        raise ValueError("The hard reference is the original scored F64 baseline")
    return owner, arrays["observed"], support, float(hard[0])


def restore(path, expected):
    raw = path.read_bytes()
    if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != expected:
        raise ValueError("The qualified derived-anchor snapshot bytes differ")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    return unpack(arrays)
