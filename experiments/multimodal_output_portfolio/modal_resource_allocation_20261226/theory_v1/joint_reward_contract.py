"""Exact quality combination only. No extraction, generation or target access.

The caller authenticates actual four-modal quality and the registered common
attribute extractor. A binding string is not proof of source authentication.
All arithmetic here is declared-real Fraction arithmetic, not a floating codec.
"""
from fractions import Fraction

INPUT_BITS = 128
RESULT_BITS = 2048
MAX_ATTRIBUTES = 16
PAIR_INDICES = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))


class RetentionFailed(RuntimeError):
    def __init__(self, cause, returned_prefix):
        super().__init__("retainer failure; see original cause")
        self.returned_prefix = tuple(returned_prefix)
        self.original_cause = cause


class Rejected(ValueError):
    def __init__(self, reason, returned_prefix=()):
        super().__init__(reason)
        self.returned_prefix = tuple(returned_prefix)


def _q(x, lo, hi):
    if type(x) is not Fraction or not lo <= x <= hi:
        raise Rejected("exact input domain")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > INPUT_BITS:
        raise Rejected("input bit cap")
    return x


def joint_quality(qualities, *, mix, attributes=None, pair_weights=None,
                  extractor_binding=None, retain):
    """Return old bottleneck quality and a separately identified new score.

    mix=0 requires no attributes and gives exactly the existing sum/8+min/2.
    mix>0 requires four registered common-attribute vectors, never independent
    target marginals manufactured to imitate a joint law.
    """
    prefix = []

    def returned(name, value):
        record = {"name": name, "value": value}
        prefix.append(record)
        try:
            retain(record)
        except Exception as exc:
            raise RetentionFailed(exc, prefix) from exc
        return value

    def exact(name, value):
        returned(name, value)
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > RESULT_BITS:
            raise Rejected("result bit cap")
        return value

    try:
        if not callable(retain):
            raise Rejected("retainer required")
        if type(qualities) is not tuple or len(qualities) != 4:
            raise Rejected("four actual qualities required")
        q = tuple(_q(x, 0, 1) for x in qualities)
        lam = _q(mix, 0, 1)
        total = Fraction(0)
        for j, value in enumerate(q):
            total = exact("quality_sum_" + str(j), total + value)
        old = exact("old_joint_quality", total / 8 + min(q) / 2)
        if lam == 0:
            if attributes is not None or pair_weights is not None or extractor_binding is not None:
                raise Rejected("old-score mode must not claim a new consistency score")
            output = {"old_joint_quality": old, "consistency": None,
                      "new_joint_quality": old, "mix": lam,
                      "extractor_binding": None, "status": "score_only"}
            returned("joint_quality_return", output)
            return output
        if type(extractor_binding) is not str or not 1 <= len(extractor_binding) <= 256:
            raise Rejected("frozen attribute/schema/source binding required")
        if type(attributes) is not tuple or len(attributes) != 4:
            raise Rejected("four attribute vectors required")
        if any(type(row) is not tuple for row in attributes):
            raise Rejected("attribute tuples required")
        rank = len(attributes[0])
        if not 1 <= rank <= MAX_ATTRIBUTES or any(len(row) != rank for row in attributes):
            raise Rejected("common attribute dimension")
        for row in attributes:
            for value in row:
                _q(value, -1, 1)
        if type(pair_weights) is not tuple or len(pair_weights) != 6:
            raise Rejected("six frozen pair weights required")
        weights = tuple(_q(x, 0, 1) for x in pair_weights)
        weight_sum = Fraction(0)
        penalty = Fraction(0)
        for pair_index, ((left, right), weight) in enumerate(zip(PAIR_INDICES, weights)):
            weight_sum = exact("weight_sum_" + str(pair_index), weight_sum + weight)
            distance = Fraction(0)
            for coordinate in range(rank):
                label = str(pair_index) + "_" + str(coordinate)
                difference = exact("attribute_difference_" + label,
                                   attributes[left][coordinate] - attributes[right][coordinate])
                square = exact("attribute_square_" + label, difference * difference)
                distance = exact("distance_sum_" + label, distance + square)
            weighted = exact("weighted_distance_" + str(pair_index), weight * distance)
            penalty = exact("penalty_sum_" + str(pair_index), penalty + weighted)
        if weight_sum <= 0:
            raise Rejected("at least one positive consistency pair")
        consistency = exact("consistency", 1 - penalty / (4 * rank * weight_sum))
        new = exact("new_joint_quality", (1 - lam) * old + lam * consistency)
        output = {"old_joint_quality": old, "consistency": consistency,
                  "new_joint_quality": new, "mix": lam,
                  "extractor_binding": extractor_binding, "attribute_dimension": rank,
                  "status": "new_score_contract_only"}
        returned("joint_quality_return", output)
        if not 0 <= consistency <= 1 or not 0 <= new <= 1:
            raise Rejected("quality invariant")
        return output
    except Rejected as exc:
        raise Rejected(str(exc), prefix) from exc
