"""Boundary cases for the existing ordered eligibility and routing predicates."""
import itertools
import struct

ONE = 1 << 32


def frame(rows, minimum=ONE // 2, maximum=ONE // 2, risk=0, routing=0):
    words = [1, len(rows), minimum, maximum, risk, routing, 0, 0]
    words.extend(value for row in rows for value in row)
    return struct.pack("<" + "Q" * len(words), *words)


def cases():
    values = []
    for minimum, maximum in ((0, 0), (1, ONE - 1), (ONE // 2, ONE // 2), (ONE, ONE)):
        confidences = sorted({0, ONE, minimum, max(0, minimum - 1), min(ONE, minimum + 1)})
        scores = sorted({0, ONE, maximum, max(0, maximum - 1), min(ONE, maximum + 1)})
        for legal, veto, confidence, score, risk, routing in itertools.product(
                (0, 1), (0, 1), confidences, scores, range(3), range(2)):
            values.append(frame([(legal, veto, confidence, score)], minimum, maximum, risk, routing))
    categories = ((0, 0, ONE, 0), (1, 1, ONE, 0),
                  (1, 0, ONE, ONE), (1, 0, 0, 0), (1, 0, ONE, 0))
    for left, right, risk, routing in itertools.product(categories, categories, range(3), range(2)):
        values.append(frame([left, right], risk=risk, routing=routing))
    for count, offset, risk, routing in itertools.product((3, 127, 128), range(5), range(3), range(2)):
        values.append(frame([categories[(index + offset) % 5] for index in range(count)],
                            risk=risk, routing=routing))
    for count, category, risk, routing in itertools.product((1, 128), categories, range(3), range(2)):
        values.append(frame([category] * count, risk=risk, routing=routing))
    return list(dict.fromkeys(values))


def malformed():
    original = frame([(1, 0, ONE, 0)])
    values = [original[:size] for size in range(len(original))]
    values += [original + b"\0", original + b"\0" * 8]
    for index, candidates in ((0, (0, 2, (1 << 64) - 1)),
                              (1, (0, 129, (1 << 64) - 1)),
                              (2, (ONE + 1, (1 << 64) - 1)),
                              (3, (ONE + 1, (1 << 64) - 1)),
                              (4, (3, (1 << 64) - 1)),
                              (5, (2, (1 << 64) - 1)),
                              (6, (1, (1 << 64) - 1)),
                              (7, (1, (1 << 64) - 1)),
                              (8, (2, (1 << 64) - 1)),
                              (9, (2, (1 << 64) - 1)),
                              (10, (ONE + 1, (1 << 64) - 1)),
                              (11, (ONE + 1, (1 << 64) - 1))):
        for value in candidates:
            changed = bytearray(original)
            struct.pack_into("<Q", changed, index * 8, value)
            values.append(bytes(changed))
    maximum = frame([(1, 0, ONE, 0)] * 128)
    for column in range(4):
        changed = bytearray(maximum)
        struct.pack_into("<Q", changed, 64 + 127 * 32 + column * 8, (1 << 64) - 1)
        values.append(bytes(changed))
    return values
