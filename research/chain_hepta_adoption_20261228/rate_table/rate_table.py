"""Lossless, self-describing sidecar for a frozen anchored trace configuration."""
from hashlib import sha256
from itertools import groupby
from struct import Struct

MAGIC = b"HRQ1"
HEADER = Struct(">4sBB32s32s32sQ32s")
DOMAIN = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"
LIMIT = (1 << 128) - 1
MODES = ("raw", "constant", "runs", "dictionary", "packed", "geometric")


def require(value, label):
    if not value:
        raise ValueError(label)


def raw(rates):
    require(1 <= len(rates) <= 256, "width")
    require(all(type(r) is int and 0 <= r <= LIMIT for r in rates), "rates")
    return b"".join(r.to_bytes(16, "big") for r in rates)


def configuration(context, rates):
    model, norm, weights, generation = context
    require(all(type(d) is bytes and len(d) == 32 and any(d)
                for d in (model, norm, weights)), "metadata")
    require(type(generation) is int and 0 < generation < 1 << 64, "generation")
    return sha256(DOMAIN + model + norm + weights + generation.to_bytes(8, "big")
                  + len(rates).to_bytes(8, "big") + raw(rates)).digest()


def pack(values, bits):
    n = 0
    for v in values:
        require(0 <= v < 1 << bits, "bit width")
        n = (n << bits) | v
    return n.to_bytes((len(values)*bits + 7)//8, "big")


def predictor(previous):
    if len(previous) < 2 or not previous[-2]:
        return previous[-1] if previous else 0
    return min(LIMIT, previous[-1]**2 // previous[-2])


def residuals(rates):
    seen = []
    for value in rates:
        delta = value - predictor(seen)
        yield 2*delta if delta >= 0 else -2*delta-1
        seen.append(value)


def segments(values):
    # Exact optimum for contiguous variable-width groups. Scan shortest
    # suffix first, so ties give the shortest final group recursively.
    costs = [0]
    parent = [None]
    for end in range(1, len(values)+1):
        best, bits = 10**9, 0
        for start in range(end-1, -1, -1):
            bits = max(bits, values[start].bit_length())
            cost = costs[start] + 2 + ((end-start)*bits + 7)//8
            if cost < best:
                best, pick = cost, (start, bits)
        costs.append(best)
        parent.append(pick)
    chunks = []
    end = len(values)
    while end:
        start, bits = parent[end]
        chunks.append(bytes((end-start-1, bits)) + pack(values[start:end], bits))
        end = start
    return b"".join(reversed(chunks))


def alternatives(context, rates, expected):
    rates = tuple(rates)
    require(configuration(context, rates) == expected, "expected original identity")
    words = raw(rates)
    dictionary = sorted(set(rates))
    index = {v:i for i,v in enumerate(dictionary)}
    entries = [index[v] for v in rates]
    k = len(dictionary)
    payloads = {
        "raw": words,
        "runs": b"".join(bytes((len(list(g))-1,))+v.to_bytes(16,"big") for v,g in groupby(rates)),
        "dictionary": bytes((k-1,)) + raw(dictionary) + pack(entries,(k-1).bit_length()),
        "packed": segments(rates),
        "geometric": segments(tuple(residuals(rates))),
    }
    if k == 1:
        payloads["constant"] = words[:16]
    return {name:HEADER.pack(MAGIC,i,len(rates)-1,*context,expected)+payloads[name]
            for i,name in enumerate(MODES) if name in payloads}


def encode(context, rates, expected):
    return min(alternatives(context, rates, expected).values(), key=len)


def decode(data, expected):
    """Require a separately retained original config digest, not just the header copy."""
    magic, mode, count, model, norm, weights, generation, identity = HEADER.unpack_from(data)
    require(magic == MAGIC and mode < len(MODES) and identity == expected, "descriptor")
    name, width = MODES[mode], count+1
    context = (model, norm, weights, generation)
    cursor = HEADER.size

    def read(n):
        nonlocal cursor
        require(cursor+n <= len(data), "incomplete field")
        cursor += n
        return int.from_bytes(data[cursor-n:cursor], "big")

    def unpack(n, bits):
        v = read((n*bits+7)//8)
        require(v.bit_length() <= n*bits, "padding")
        mask = (1 << bits)-1
        return [(v >> (i*bits)) & mask for i in reversed(range(n))]

    rates = []
    if name == "raw":
        rates = [read(16) for _ in range(width)]
    elif name == "constant":
        rates = [read(16)] * width
    elif name == "runs":
        while len(rates) < width:
            n = read(1)+1
            require(len(rates)+n <= width, "run")
            rates.extend([read(16)]*n)
    elif name == "dictionary":
        k = read(1)+1
        require(k <= width, "dictionary")
        words = [read(16) for _ in range(k)]
        indexes = unpack(width, (k-1).bit_length())
        require(max(indexes) < k, "index")
        rates = [words[i] for i in indexes]
    else:
        while len(rates) < width:
            n,bits = read(1)+1,read(1)
            require(len(rates)+n <= width and bits <= 128+(name=="geometric"), "group")
            for v in unpack(n,bits):
                if name == "geometric":
                    v = predictor(rates) + (v//2 if v%2==0 else -(v//2)-1)
                require(0 <= v <= LIMIT, "rate")
                rates.append(v)
    require(cursor == len(data) and configuration(context,rates) == expected, "restored identity")
    return context,tuple(rates)
