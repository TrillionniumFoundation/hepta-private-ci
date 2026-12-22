"""Confidence validation, calibrated thresholds, and abstention gating helpers (#361).

Pure Python: safe to import without PyTorch so that Router and structured
decisions stay lightweight and free of torch import overhead.
"""
import math
from typing import Any, Dict, List, Optional


def answer_confidence_value(answer: Dict[str, Any]) -> Optional[float]:
    """The `answer_confidence` of `answer`, or None if it did not report a usable one.

    `answer_confidence` is `max(p)` -- the probability mass on the answer being reported. It is
    the quantity temperature scaling fits, the quantity every calibration figure in this
    repository is computed on, and the quantity the `min_confidence` gate is defined against
    (#361). That makes it the right number for a threshold a caller compares against; it is
    not on its own a claim that the number is right. Reading it as "about c of the answers
    returned at c are correct" holds only after temperatures have been fitted and validated on
    held-out data for that checkpoint and question shape -- the shipped checkpoints are
    over-confident as shipped, and `laya-multilingual` ships with no fitted temperatures at all
    (README, Calibration). `common.answer_confidence` states the quantity; this states when it
    carries that property.

    `confidence` is a different quantity on a different scale -- normalized entropy, which
    `common.confidence_from_probs` calls "not calibrated" and #394 says does not transfer across
    option counts. So this deliberately does **not** fall back to it: reporting the entropy
    number under the `answer_confidence` name would be worse than reporting nothing, because the
    name is what a caller filters on.

    A `bool` is not a confidence and a NaN is not a decision, so both give None rather than 0.0.
    """
    conf = answer.get("answer_confidence")
    if isinstance(conf, (int, float)) and not isinstance(conf, bool) and math.isfinite(conf):
        return float(conf)
    return None


def _gate_confidence(answer: Dict[str, Any]) -> Optional[float]:
    """The number the abstention gate compares against `min_confidence`, or None if there is none.

    `answer_confidence` first, falling back to the entropy `confidence` so an answer that carries
    only the older field is still gated rather than silently passed.

    None means *no usable number*, never an unusable one. An earlier version returned whatever
    `confidence` held when the validity test failed, so an answer with no `answer_confidence` and a
    NaN `confidence` returned NaN. `flag_low_confidence` was indifferent to that -- `NaN < x` is
    False and `None is not None` is also False, so it flagged either way -- but a caller that
    *reads* the number could not tell "nothing to gate on" from "a gate ran on a NaN", and
    :func:`apply_confidence_gate` reports those two differently on purpose.
    """
    conf = answer_confidence_value(answer)
    if conf is not None:
        return conf
    fallback = answer.get("confidence")
    if isinstance(fallback, (int, float)) and not isinstance(fallback, bool) and math.isfinite(fallback):
        return float(fallback)
    return None

