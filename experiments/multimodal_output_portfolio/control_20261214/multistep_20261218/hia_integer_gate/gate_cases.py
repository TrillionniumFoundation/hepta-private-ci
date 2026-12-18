"""Independent reference and deterministic, result-independent finite corpus."""
import hashlib
import itertools
import json

INVALID = (1 << 32) - 1
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
BUDGETS = [I32_MIN, -1, 0, 1, 2, 6, I32_MAX]
HORIZONS = [0, 1, 5, (1 << 32) - 1]


def reference(arguments):
    budget, steps, *scores = arguments
    if budget < 1:
        return INVALID
    if steps == 0 or budget == 1:
        return 0
    return max(range(5), key=lambda index: scores[index])


def cases():
    for label, alphabet in (("ternary_ties", (-1, 0, 1)),
                            ("signed_extrema", (I32_MIN, I32_MAX))):
        for scores in itertools.product(alphabet, repeat=5):
            for budget in BUDGETS:
                for steps in HORIZONS:
                    yield label, [budget, steps, *scores]
    for i in range(4096):
        digest = hashlib.sha256(b"hia-actor-gate-20261218/v1/" + str(i).encode()).digest()
        scores = [int.from_bytes(digest[4*j:4*j+4], "little", signed=True) for j in range(5)]
        budget = BUDGETS[int.from_bytes(digest[20:24], "little") % len(BUDGETS)]
        steps = HORIZONS[int.from_bytes(digest[24:28], "little") % len(HORIZONS)]
        yield "sha256_full_width", [budget, steps, *scores]


def encode(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n").encode()


def corpus_identity():
    digest = hashlib.sha256()
    count = 0
    for label, arguments in cases():
        digest.update(encode({"group": label, "arguments": arguments}))
        count += 1
    return {"count": count, "sha256": digest.hexdigest()}
