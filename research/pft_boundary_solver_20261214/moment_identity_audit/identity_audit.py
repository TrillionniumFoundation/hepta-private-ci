"""Bounded integer identity check against supplied owner rows.

The arithmetic result does not establish source authority, commitment timing,
challenge independence, or model adoption. See THEORY.zh-CN.md.
"""

import hashlib
import json

Q = 1 << 24
ROW_LIMIT = 8 * Q
CHALLENGE_LIMIT = 1 << 47
I128_MIN = -(1 << 127)
I128_MAX = (1 << 127) - 1


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(label)


def validate_data(data):
    if not isinstance(data, dict):
        raise ValueError("data object")
    width, actions = data.get("feature_width"), data.get("action_width")
    integer(width, 1, 64, "feature width")
    integer(actions, 1, 16, "action width")
    rows = data.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 65536:
        raise ValueError("row count")
    identifiers = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("row object")
        identifier = row.get("sample_id")
        if (not isinstance(identifier, str) or len(identifier) != 64
                or any(c not in "0123456789abcdef" for c in identifier)
                or identifier == "0"*64 or identifier in identifiers):
            raise ValueError("sample identity")
        identifiers.add(identifier)
        for key, size in [("features_q24", width), ("targets_q24", actions)]:
            values = row.get(key)
            if not isinstance(values, list) or len(values) != size:
                raise ValueError("row shape")
            for value in values:
                integer(value, -ROW_LIMIT, ROW_LIMIT, "row word")
    dimension = width + 1
    bound = len(rows) * ROW_LIMIT * ROW_LIMIT
    for key, columns in [("gram", dimension), ("rhs", actions)]:
        matrix = data.get(key)
        if (not isinstance(matrix, list) or len(matrix) != dimension
                or any(not isinstance(row, list) or len(row) != columns for row in matrix)):
            raise ValueError("moment shape")
        for row in matrix:
            for value in row:
                integer(value, -bound, bound, "moment word")
    return width, actions, rows


def validate_challenges(challenges, size):
    if not isinstance(challenges, list) or not 1 <= len(challenges) <= 8:
        raise ValueError("challenge count")
    for challenge in challenges:
        if not isinstance(challenge, list) or len(challenge) != size:
            raise ValueError("challenge shape")
        for value in challenge:
            integer(value, -CHALLENGE_LIMIT, CHALLENGE_LIMIT-1, "challenge word")


class Arithmetic:
    def __init__(self):
        self.maximum_absolute_intermediate = 0
        self.multiplications = 0
        self.additions = 0

    def track(self, value):
        if not I128_MIN <= value <= I128_MAX:
            raise OverflowError("i128")
        self.maximum_absolute_intermediate = max(self.maximum_absolute_intermediate, abs(value))
        return value

    def multiply(self, a, b):
        self.multiplications += 1
        return self.track(a*b)

    def add(self, a, b):
        self.additions += 1
        return self.track(a+b)

    def dot(self, left, right):
        total = 0
        for a, b in zip(left, right):
            total = self.add(total, self.multiply(a, b))
        return total


def audit(data, challenges):
    """Check all integer operations; never form raw-row Gram/RHS products."""
    width, actions, rows = validate_data(data)
    dimension = width + 1
    validate_challenges(challenges, dimension+actions)
    per_round = []
    for challenge in challenges:
        arithmetic = Arithmetic()
        claimed = [arithmetic.dot(g+b, challenge) for g, b in zip(data["gram"], data["rhs"])]
        streamed = [0]*dimension
        for row in rows:
            x = row["features_q24"]+[Q]
            a = arithmetic.dot(x+row["targets_q24"], challenge)
            for j, value in enumerate(x):
                streamed[j] = arithmetic.add(streamed[j], arithmetic.multiply(value, a))
        residual = [arithmetic.add(a, -b) for a, b in zip(claimed, streamed)]
        expected_products = len(rows)*(2*dimension+actions)+dimension*(dimension+actions)
        if arithmetic.multiplications != expected_products:
            raise AssertionError("operation accounting")
        per_round.append({"accepted":not any(residual),
                          "claimed":[str(v) for v in claimed],
                          "streamed":[str(v) for v in streamed],
                          "residual":[str(v) for v in residual],
                          "multiplications":arithmetic.multiplications,
                          "additions":arithmetic.additions,
                          "maximum_absolute_intermediate":str(arithmetic.maximum_absolute_intermediate)})
    return {"schema":"hepta.owner-row-moment-identity.result.v1",
            "data_digest":digest(data),"challenge_digest":digest(challenges),
            "accepted":all(r["accepted"] for r in per_round),"rounds":per_round,
            "full_gram_reconstructed":False,"weights_solved":False,
            "external_source_authority_checked":False,
            "external_commitment_timing_checked":False}
