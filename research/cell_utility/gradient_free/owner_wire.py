"""In-memory application messages. No network, signatures or source authentication."""
from collections import Counter
from dataclasses import dataclass
import json
import struct

import numpy as np
from scipy import sparse
from sklearn.preprocessing import normalize

from . import clinc as c, sparse_core as sc

NCLASS = 120
NOWNER = 12


def pack(kind, owner, epoch, space, pieces=(), **info):
    meta = dict(kind=kind, owner=owner, epoch=epoch, space=space, lengths=list(map(len, pieces)), **info)
    header = c.canonical(meta)
    return struct.pack("<I", len(header))+header+b"".join(pieces)


def unpack(blob):
    if len(blob) < 4:
        raise ValueError("incomplete prefix")
    limit = 4+struct.unpack("<I", blob[:4])[0]
    if limit > len(blob):
        raise ValueError("incomplete header")
    meta = json.loads(blob[4:limit])
    lengths = meta["lengths"]
    if any(type(n) is not int or n < 0 for n in lengths) or sum(lengths)+limit != len(blob):
        raise ValueError("envelope lengths")
    offset = limit
    pieces = []
    for length in lengths:
        pieces.append(memoryview(blob)[offset:offset+length])
        offset += length
    return meta, pieces


def ack(packet):
    meta, _ = unpack(packet)
    return pack("ack", meta["owner"], meta["epoch"], meta["space"], digest=c.digest(packet))


def df(rows):
    analyzer = sc.vectorizer(0).build_analyzer()
    terms = Counter()
    for line in rows:
        terms.update(set(analyzer(line)))
    return terms


def df_packet(owner, epoch, texts):
    return pack("df", owner, epoch, "lexicon", (c.canonical(df(texts)),), rows=len(texts))


@dataclass
class Space:
    rows: int
    terms: dict
    message: bytes
    identity: str

    @classmethod
    def fixed(cls):
        descriptor = c.canonical(dict(signed=True, ngram=[3, 5], analyzer="char_wb",
                                      width=sc.LARGE, scale="sqrt96", norm="l2"))
        return cls(0, {}, descriptor, c.digest(descriptor))

    @classmethod
    def shared(cls, rows, terms):
        if not rows or not terms or any(type(v) is not int or not 0 < v <= rows for v in terms.values()):
            raise ValueError("invalid frequency")
        packet = c.canonical(dict(documents=rows, df=terms))
        return cls(rows, json.loads(packet)["df"], packet, c.digest(packet))

    def width(self):
        return len(self.terms) or sc.LARGE

    def idf(self):
        return 1.+np.log((1.+self.rows)/(1.+np.fromiter(self.terms.values(), dtype=float)))

    def transform(self, texts):
        if not self.terms:
            return sc.features(sc.vectorizer(sc.LARGE), texts)
        vectorizer = sc.vectorizer(0).set_params(vocabulary={k: i for i, k in enumerate(self.terms)})
        counts = vectorizer.transform(texts)
        return sc.compact(normalize(counts.multiply(self.idf()))*np.sqrt(96.))


def merge_df(packets, owners, epoch):
    rows, totals = 0, Counter()
    if set(packets) != set(owners):
        raise ValueError("incomplete frequencies")
    for owner in sorted(owners):
        meta, pieces = unpack(packets[owner])
        if (meta["kind"] != "df" or meta["owner"] != owner or meta["space"] != "lexicon"
                or meta["epoch"] not in ((epoch,) if owner == 0 else (0, epoch)) or len(pieces) != 1):
            raise ValueError("unexpected frequency source")
        terms = json.loads(bytes(pieces[0]))
        if any(type(v) is not int or not 0 < v <= meta["rows"] for v in terms.values()):
            raise ValueError("invalid source frequency")
        rows += meta["rows"]
        totals.update(terms)
    return Space.shared(rows, totals)


def matrix_packet(mode, owner, epoch, identity, x, labels):
    pieces = (np.asarray(labels, dtype="<u4").tobytes(), np.asarray(x.indptr, dtype="<u4").tobytes(),
              np.asarray(x.indices, dtype="<u4").tobytes(), np.asarray(x.data, dtype="<f8").tobytes())
    return pack(mode, owner, epoch, identity, pieces, rows=x.shape[0], width=x.shape[1])


def contribution(mode, owner, epoch, identity, x, labels):
    if mode == "sums":
        stats = sc.Stats.build(x, labels)
        if not np.array_equal(stats.ids, np.arange(NCLASS)):
            raise ValueError("each simulated owner must cover every class")
        return matrix_packet(mode, owner, epoch, identity, stats.sums, stats.counts)
    if mode != "rows":
        raise ValueError("unexpected representation")
    return matrix_packet(mode, owner, epoch, identity, x, labels)


def decode(packet, mode, space):
    meta, pieces = unpack(packet)
    if (meta["kind"] != mode or meta["space"] != space.identity or meta["width"] != space.width()
            or len(pieces) != 4 or type(meta["rows"]) is not int or meta["rows"] < 1):
        raise ValueError("representation mismatch")
    labels, indptr, indices, values = (np.frombuffer(buf, dtype) for buf, dtype in
                                       zip(pieces, ("<u4", "<u4", "<u4", "<f8"), strict=True))
    if (len(labels) != meta["rows"] or len(indptr) != len(labels)+1 or indptr[0] != 0
            or np.any(indptr[1:] < indptr[:-1]) or indptr[-1] != len(indices)
            or len(indices) != len(values) or np.any(indices >= space.width())
            or not np.isfinite(values).all()):
        raise ValueError("invalid sparse arrays")
    x = sparse.csr_matrix((values, indices, indptr), shape=(len(labels), space.width()))
    if not x.has_canonical_format:
        raise ValueError("noncanonical sparse structure")
    if mode == "rows":
        if np.any(labels >= NCLASS):
            raise ValueError("label outside vocabulary")
        stats = sc.Stats.build(x, labels)
        if len(stats.ids) != NCLASS:
            raise ValueError("incomplete owner")
        return stats.counts, stats.sums
    if mode not in ("sums", "model") or len(labels) != NCLASS or labels.min() < 1:
        raise ValueError("invalid counts")
    return labels.astype(np.int64), x


class Receiver:
    """A trusted local coordinator accepts exactly one message per expected source."""
    def __init__(self, mode, epoch, space, owners, retained=None):
        if mode not in ("rows", "sums"):
            raise ValueError("unknown method")
        self.mode = mode
        self.epoch = epoch
        self.space = space
        self.expected = set(owners)
        self.messages = {}
        self.retired = False
        if retained is not None:
            if retained.mode != mode or retained.space.identity != space.identity or not retained.retired:
                raise ValueError("prior generation not reusable")
            self.messages.update({k: retained.messages[k] for k in self.expected if k != 0})

    def accept(self, packet):
        meta, _ = unpack(packet)
        owner = meta["owner"]
        if (self.retired or type(owner) is not int or owner not in self.expected
                or owner in self.messages or meta["epoch"] != self.epoch):
            raise ValueError("unknown, stale or duplicate")
        decode(packet, self.mode, self.space)
        self.messages[owner] = packet
        return ack(packet)

    def publish(self):
        if self.retired or set(self.messages) != self.expected:
            raise ValueError("inactive or incomplete model")
        count = np.zeros(NCLASS, dtype=np.int64)
        accumulated = sparse.csr_matrix((NCLASS, self.space.width()))
        for owner in sorted(self.expected):
            n, a = decode(self.messages[owner], self.mode, self.space)
            count += n
            accumulated = accumulated+a
        return count, sc.compact(normalize(accumulated))

    def revoke(self, request):
        meta, pieces = unpack(request)
        if (self.retired or set(self.messages) != self.expected or meta["kind"] != "withdraw"
                or meta["owner"] != 0 or meta["space"] != self.space.identity or pieces
                or meta["epoch"] != self.epoch or meta["prior"] != c.digest(self.messages[0])
                or meta["scope"] not in ("row", "owner")):
            raise ValueError("invalid withdrawal")
        self.retired = True
        del self.messages[0]
        return ack(request)
