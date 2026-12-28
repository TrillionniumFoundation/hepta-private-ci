"""Fixed width frozen forecasts, compatible with archive_cold without importing NumPy."""
from hashlib import sha256

from lineage_source import check

LENGTH=192*13//8


def packed(seq):
    check(len(seq)==192 and all(type(v) is int and 0<=v<=6144 for v in seq))
    return sum(v<<(13*i) for i,v in enumerate(seq)).to_bytes(LENGTH,"little")


def restore(buf):
    check(len(buf)==LENGTH)
    word=int.from_bytes(buf,"little")
    result=tuple((word>>(13*i))&8191 for i in range(192))
    check(max(result)<=6144)
    return result


def seal(row):
    buf=packed(row)
    return sha256(buf).hexdigest(),buf


def lookup(item):
    root,data=item
    check(sha256(data).hexdigest()==root)
    return restore(data)
