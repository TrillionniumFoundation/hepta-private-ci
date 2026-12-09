"""Exact coefficients prove a content-summary collision for ANY embeddings."""

from fractions import Fraction
import json


def coefficients(sequence):
    total = sum(range(1, len(sequence) + 1))
    return {token: sum((Fraction(position, total) for position, item in
                       enumerate(sequence, 1) if item == token), Fraction())
            for token in sorted(set(sequence))}


left, right = "ABBA", "BAAB"
assert left != right
assert coefficients(left) == coefficients(right) == {"A": Fraction(1, 2), "B": Fraction(1, 2)}
print(json.dumps({"left": left, "right": right, "coefficients": {
    key: str(value) for key, value in coefficients(left).items()},
    "claim": "linear-position content summary collides for arbitrary embeddings",
    "full_public_controller_state_equality_claimed": False, "neural_calls": 0}))
