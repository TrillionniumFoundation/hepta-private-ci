"""Deterministic frozen numerical fixtures; no model or native execution."""
MAX64 = (1 << 64) - 1
FINITE_EDGE_WORDS = (
    0xff7fffff, 0xbf800001, 0xbf800000, 0xbf7fffff,
    0x80800000, 0x807fffff, 0x80000001, 0x80000000,
    0x00000000, 0x00000001, 0x007fffff, 0x00800000,
    0x3f7fffff, 0x3f800000, 0x3f800001, 0x7f7fffff,
)
NONFINITE_WORDS = (0x7f800000,0xff800000,0x7fc00000,0xffc00000,0x7f800001,0xff800001)

def padded(words):
    return list(words) + [0] * (16 - len(words))

def row_cases():
    for n in range(2,17):
        for winner in range(n):
            words = [0x40000000 if i == winner else 0x3f800000 for i in range(n)]
            for label in range(n):
                yield "winner_label_grid", n, label, padded(words)
    for left in FINITE_EDGE_WORDS:
        for right in FINITE_EDGE_WORDS:
            for label in [0,1]:
                yield "finite_order_boundary", 2, label, padded([left,right])
    for n in range(2,17):
        patterns = [
            [0x3f800000]*n,
            [0 if i%2 else 0x80000000 for i in range(n)],
            [0x40000000 if i in (n//2,n-1) else 0x3f800000 for i in range(n)],
        ]
        for words in patterns:
            for label in [0,n-1]:
                yield "first_tie", n, label, padded(words)
    for n in [2,7,8,9,16]:
        for index in sorted({0,n//2,n-1}):
            for invalid in NONFINITE_WORDS:
                words = [0]*n
                words[index] = invalid
                yield "nonfinite_active_logit", n, 0, padded(words)
    for n in [0,1,17,MAX64]:
        yield "invalid_n", n, 0, [0]*16
    for n in [2,7,16]:
        for label in [n,n+1,MAX64]:
            yield "invalid_label", n, label, [0]*16
    for n in [2,7,9,15]:
        for invalid_padding in [1,0x80000000,0x7f800000,0x7fc00000]:
            words = [0]*16
            words[n] = invalid_padding
            yield "noncanonical_padding", n, 0, words

def group_cases():
    for rows in [1,3,64]:
        pairs = sorted({(0,0),(0,1),(1,0),(rows,rows),(rows-1,rows),(rows,rows-1)})
        for n in [2,7,16]:
            for before,after in pairs:
                yield rows,n,before,after
