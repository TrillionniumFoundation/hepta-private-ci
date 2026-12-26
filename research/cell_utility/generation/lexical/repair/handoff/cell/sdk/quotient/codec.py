"""Lossless quotient tables and canonical prefix codes for a fixed local predictor."""
from collections import Counter

REASONS = (1, 2, 3)
MAPS = ("shared", "blind", "sender", "prefix")
STREAMS = MAPS+("raw", "ur")
ARMS = STREAMS+("deny",)


def width(n):
    if not 1 <= n <= 24:
        raise ValueError("symbol count")
    return (n-1).bit_length()


def binary(n, w):
    if not 0 <= n < (1 << w):
        raise ValueError("width")
    return format(n, "0%db" % w) if w else ""


def pack(s):
    return int(s+"0"*((-len(s)) % 8) or "0", 2).to_bytes((len(s)+7)//8, "big")


class Bits:
    def __init__(self, data):
        self.s = "".join(binary(v, 8) for v in data)
        self.pos = 0

    def get(self, n):
        start = self.pos
        self.pos += n
        if self.pos > len(self.s):
            raise ValueError("truncated")
        return self.s[start:self.pos]

    def take(self, n):
        return int(self.get(n) or "0", 2)

    def end(self):
        tail = self.s[self.pos:]
        if len(tail) > 7 or "1" in tail:
            raise ValueError("padding")


def lengths(weights):
    """Include zero-frequency symbols in the supported alphabet."""
    nodes = [(v, (i,)) for i, v in enumerate(weights)]
    depth = [0]*len(weights)
    while len(nodes) > 1:
        nodes.sort()
        (w, a), (v, b) = nodes[:2]
        nodes = nodes[2:]+[(w+v, a+b)]
        for j in a+b:
            depth[j] += 1
    return depth


def words(depth):
    code = previous = 0
    table = {}
    for n, i in sorted((n, i) for i, n in enumerate(depth)):
        code <<= n-previous
        table[i] = binary(code, n)
        previous = n
        code += 1
    return table


def rank(values):
    distinct = sorted(set(values))
    return [distinct.index(x) for x in values], distinct


class Quotient:
    """Compute all maps on the entire domain, without access to evaluation frequencies."""
    def __init__(self, matrix, counts):
        self.matrix = matrix
        self.codes = {k: {} for k in MAPS}
        self.decode = {k: {} for k in MAPS}
        self.encoder, self.decoder = {}, {}
        self.structure = {}
        for kind in MAPS:
            tx, rx = "", ""
            for r in REASONS:
                ranks, labels = rank(matrix[r])
                k = len(labels)
                if kind in ("shared", "prefix"):
                    if kind == "shared":
                        table = {i: binary(i, width(k)) for i in range(k)}
                    else:
                        freq = Counter()
                        for i, mass in zip(ranks, counts[r], strict=True):
                            freq[i] += mass
                        depth = lengths([freq[j] for j in range(k)])
                        table = words(depth)
                    self.codes[kind][r] = [table[i] for i in ranks]
                    self.decode[kind][r] = {table[i]: label for i, label in enumerate(labels)}
                    tag = binary(k-1, 3)
                    if kind == "prefix":
                        lens = "".join(binary(n, 3) for n in depth)
                        self.structure.setdefault("train_prefix_bits", 0)
                        self.structure["train_prefix_bits"] += sum(n*freq[i] for i, n in enumerate(depth))
                    else:
                        lens = ""
                        self.structure.setdefault("sizes", []).append(k)
                    tx += tag+lens+"".join(binary(i, width(k)) for i in ranks)
                    rx += tag+lens+"".join(binary(y, 5) for y in labels)
            if kind == "blind":
                columns = list(zip(*(matrix[r] for r in REASONS), strict=True))
                indexes, vectors = rank(columns)
                size = len(vectors)
                self.structure[kind] = size
                self.codes[kind][None] = [binary(i, width(size)) for i in indexes]
                self.decode[kind] = {r: {binary(i, width(size)): v[r-1] for i, v in enumerate(vectors)}
                                     for r in REASONS}
                tx = binary(size-1, 3)+"".join(self.codes[kind][None])
                rx = binary(size-1, 3)+"".join(binary(y, 5) for v in vectors for y in v)
            if kind == "sender":
                indexes, labels = rank([y for r in REASONS for y in matrix[r]])
                size = len(labels)
                self.structure[kind] = size
                self.codes[kind] = {r: [binary(i, width(size)) for i in indexes[(r-1)*8:r*8]]
                                    for r in REASONS}
                self.decode[kind][None] = {binary(i, width(size)): y for i, y in enumerate(labels)}
                tx = binary(size-1, 5)+"".join(binary(i, width(size)) for i in indexes)
                rx = binary(size-1, 5)+"".join(binary(y, 5) for y in labels)
            self.encoder[kind] = pack(tx)
            self.decoder[kind] = pack(rx)

    def answer(self, kind, reason, word):
        return self.decode[kind][None if kind == "sender" else reason][word]

    def table(self, kind, reason):
        return self.decode[kind][None if kind == "sender" else reason]

    def recover(self, kind, reason, token):
        if kind == "prefix":
            code = format(token, "b")[1:]
        else:
            code = binary(token, len(next(iter(self.table(kind, reason)))))
        return self.answer(kind, reason, code), code


def unpack_map(kind, payload):
    """Parse only an encoder, with no decoder, reference labels or task data."""
    bits = Bits(payload)
    table = {}
    if kind == "blind":
        w = width(bits.take(3)+1)
        table[None] = [bits.get(w) for _ in range(8)]
    elif kind == "sender":
        w = width(bits.take(5)+1)
        for r in REASONS:
            table[r] = [bits.get(w) for _ in range(8)]
    else:
        for r in REASONS:
            size = bits.take(3)+1
            ranks = (words([bits.take(3) for _ in range(size)]) if kind == "prefix" else
                     {i: binary(i, width(size)) for i in range(size)})
            table[r] = [ranks[bits.take(width(size))] for _ in range(8)]
    bits.end()
    return table


def token(kind, code):
    return int(("1" if kind == "prefix" else "")+code or "0", 2)


def encode(table, kind, r, x):
    return table[None if kind == "blind" else r][x]


def decode_stream(q, kind, contexts, payload):
    bits = Bits(payload)
    out = []
    for r in contexts:
        if kind in ("raw", "ur"):
            out.append(bits.get(3 if kind == "raw" else 2))
        else:
            known = q.table(kind, r)
            word = ""
            while word not in known:
                word += bits.get(1)
            out.append(word)
    bits.end()
    return out
