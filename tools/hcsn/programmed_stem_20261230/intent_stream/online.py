"""Bounded online evaluation of the frozen intent/route.py HIA48 path."""
import copy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "intent/WEIGHTS.json": "0f74b312abc037021a09467631b76da092ae8a18e849d666534cb23a9910a1a1",
    "intent/route.py": "5f7313f10f5f618a679fd2c503087ba3fb7f9ae72dbb0001655411eb913ceddd",
    "intent/weights.py": "e415b412f47019e3c9e01579f0bdd7a30d1f78d3b688c08efd25a366d0d8b682",
    "stem.py": "ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25",
    "hia_theta.py": "f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7",
}
for filename, digest in PINS.items():
    if sha256((ROOT/filename).read_bytes()).hexdigest() != digest:
        raise ValueError("unexpected frozen source "+filename)
sys.path.insert(0, str(ROOT))
from intent.route import select
from intent.weights import load, TASKS
from stem import advance
from hia_theta import ThetaMemory

MODEL = load()
W = np.array(MODEL["readout"], dtype=float)
W /= W.sum()
W.setflags(write=False)
DT = MODEL["dt"]
N = len(TASKS)
TOKEN = re.compile(r"[a-z]+|[0-9]+")
WORD_IDS = {w: j for j, w in enumerate(sorted({w for p in MODEL["lexicon"] for w in p.split()}), 1)}
LEX = {tuple(WORD_IDS[w] for w in p.split()): np.asarray(a, dtype=float)
       for p, a in MODEL["lexicon"].items()}
if max(map(len, LEX)) > 4:
    raise ValueError("unsupported address length")
# States of the normalized token prefix automaton. -1 means unknown.
TRIE = [{}]
END = [0]
KIND = [0]
for word, identifier in WORD_IDS.items():
    node = 0
    for char in word:
        if char not in TRIE[node]:
            TRIE[node][char] = len(TRIE)
            TRIE.append({})
            END.append(0)
            KIND.append(1 if char.isalpha() else 2)
        node = TRIE[node][char]
    END[node] = identifier

MAGIC = b"HIA7EV01"
HEADER = struct.Struct("<8s32sBBIIQ3HiB")
NONE, WORD, TEXT, NUMERIC = range(4)
MAX_WORDS = (512, 65535)
MAX_CHARS = (16384, 1 << 22)


@lru_cache(maxsize=1)
def _template():
    # The shared native operator and grid are immutable. Episode data are per instance.
    t = ThetaMemory(backend="hia48")
    if t._fn is None or t.scale != 1 << 48:
        raise RuntimeError("missing native HIA48 backend")
    return t


@lru_cache(maxsize=1)
def _identity():
    t = _template()
    h = sha256(Path(__file__).read_bytes())
    h.update(json.dumps(PINS, sort_keys=True).encode())
    h.update(t.rates.astype("<f8").tobytes()+t.weights.astype("<f8").tobytes())
    h.update((np.__version__+"|"+unicodedata.unidata_version).encode())
    return h.digest()


def numeric(row):
    a = np.asarray(row)
    if (a.shape != (N,) or a.dtype.kind not in "fiu" or not np.isfinite(a).all()
            or a.min() < 0 or a.max() > 16):
        raise ValueError("expected a finite seven-way score in [0,16]")
    return a.astype(float, copy=False)


def _position(i):
    return 1+MODEL["early"]*np.exp(-i/4.)


class FlatStream:
    """Direct numeric comparator, with the same position and pooling as the flat arm."""
    def __init__(self):
        self.n = 0
        self.peak = np.zeros(N)
        self.total = np.zeros(N)

    def _pool(self, evidence):
        f = evidence*_position(self.n)
        if self.n == 0:
            self.peak[:] = f
        else:
            np.maximum(self.peak, f, out=self.peak)
        self.total += f
        self.n += 1

    def feed_score(self, row):
        if self.n >= MAX_WORDS[1]:
            raise ValueError("numeric length")
        self._pool(numeric(row)/16)

    def feed_scores(self, rows):
        for row in rows:
            self.feed_score(row)
        return self

    def scores(self):
        if not self.n:
            raise ValueError("no completed events")
        return MODEL["peak"]*self.peak + MODEL["total"]*self.total


class IntentStream(FlatStream):
    """One episode, one input modality. Raw text is not retained.

    Word mode accepts normalized tokens. Text mode accepts arbitrary Python str
    fragments, including fragments inside a token. Call finish() before result()
    in text mode. scores() reads only the completed prefix.
    """
    def __init__(self, *, extended=False):
        super().__init__()
        if type(extended) is not bool:
            raise ValueError("extended must be bool")
        self.extended = extended
        self.mode = NONE
        self.closed = False
        self.chars = 0
        self.history = (0, 0, 0)
        self.node = self.kind = 0
        self.b = np.full((2, N), .375)
        self.a = np.ones((2, N))
        self.theta = copy.copy(_template())
        self.theta.reset()
        self.theta._state = np.zeros((2, N, len(self.theta.rates)), dtype=np.int64)

    def _require(self, mode):
        if self.closed or self.mode not in (NONE, mode):
            raise ValueError("closed stream or incompatible input type")

    def _step(self, row):
        if self.n >= MAX_WORDS[self.extended]:
            raise ValueError("too many events")
        x = np.stack([row, -row])*MODEL["scale"]
        b, a = advance(x, self.b, self.a, DT)
        if not (0 <= b.min() <= b.max() <= 1 and 0 <= a.min() <= a.max() <= 1):
            raise ArithmeticError("state invariant")
        mem = self.theta.step(b, DT)
        self.b, self.a = b, a
        yes, no = np.stack((4*(b-.375), 2*(.75-a), 3*(mem-.375)), axis=1)
        evidence = (W[:, None]*(yes-no)).sum(0)
        self._pool(evidence)

    def feed_score(self, row):
        self._require(NUMERIC)
        self._step(numeric(row))
        self.mode = NUMERIC

    def _word(self, code):
        suffix = self.history + (code,)
        event = np.zeros(N)
        for j in range(4):
            row = LEX.get(suffix[j:])
            if row is not None:
                np.maximum(event, row, out=event)
        self._step(event)
        self.history = suffix[-3:]
        return event

    def feed_word(self, word):
        self._require(WORD)
        if type(word) is not str or TOKEN.fullmatch(word) is None:
            raise ValueError("one normalized token required")
        row = self._word(WORD_IDS.get(word, 0))
        self.mode = WORD
        return row

    def feed_words(self, words):
        if isinstance(words, (str, bytes)):
            raise ValueError("pass an iterable of normalized words")
        for word in words:
            self.feed_word(word)
        return self

    def _emit(self):
        if self.kind:
            self._word(END[self.node] if self.node >= 0 else 0)
            self.kind = self.node = 0

    def feed_text(self, chunk):
        self._require(TEXT)
        if type(chunk) is not str or self.chars+len(chunk) > MAX_CHARS[self.extended]:
            raise ValueError("invalid text fragment or character count")
        self.mode = TEXT
        for raw in chunk:
            # NFKD reorderings of combining marks do not retain any ASCII mark.
            # A dropped non-ASCII code point must not split an in-progress token.
            for c in unicodedata.normalize("NFKD", raw.casefold()):
                if ord(c) > 127:
                    continue
                kind = 1 if "a" <= c <= "z" else 2 if "0" <= c <= "9" else 0
                if kind != self.kind:
                    self._emit()
                if kind:
                    if self.n >= MAX_WORDS[self.extended]:
                        raise ValueError("too many text tokens")
                    self.kind = kind
                    if self.node != -1:
                        self.node = TRIE[self.node].get(c, -1)
            self.chars += 1
        return self

    def finish(self):
        if self.mode == TEXT:
            self._emit()
        if not self.n:
            raise ValueError("no valid events")
        self.closed = True
        return self

    def result(self):
        if self.mode == TEXT and not self.closed:
            raise ValueError("finish the text stream before result")
        scores = self.scores()
        idx = select(scores)
        return dict(intent=TASKS[idx] if idx >= 0 else None, scores=scores.tolist(),
                    hia_theta_calls=self.theta.native_calls, authority="DENY_ALL", executed=False)

    def _arrays(self):
        return (self.b, self.a, self.peak, self.total, self.theta._state, self.theta.mode_error)

    @property
    def array_bytes(self):
        return sum(a.nbytes for a in self._arrays())

    def snapshot(self):
        payload = HEADER.pack(MAGIC, _identity(), self.mode, int(self.extended)+2*int(self.closed),
                              self.n, self.chars, self.theta.native_calls, *self.history, self.node, self.kind)
        payload += b"".join(a.astype(a.dtype.newbyteorder("<"), copy=False).tobytes()
                            for a in self._arrays())
        return payload + sha256(payload).digest()

    @classmethod
    def restore(cls, raw):
        obj = cls()
        if type(raw) is not bytes or len(raw) != HEADER.size+obj.array_bytes+32:
            raise ValueError("invalid snapshot size")
        body = raw[:-32]
        if sha256(body).digest() != raw[-32:]:
            raise ValueError("snapshot checksum")
        magic, ident, mode, flags, n, chars, calls, x, y, z, node, kind = HEADER.unpack_from(body)
        if magic != MAGIC or ident != _identity() or mode not in range(4) or flags not in range(4):
            raise ValueError("snapshot identity")
        extended, closed = bool(flags & 1), bool(flags & 2)
        hist = (x, y, z)
        if (n > MAX_WORDS[extended] or chars > MAX_CHARS[extended] or (closed and not n)
                or calls != n*obj.theta._state.size or mode == NONE and n
                or mode in (WORD, NUMERIC) and not n or mode != TEXT and chars
                # One code point can normalize to multiple tokens, e.g. ℀ -> a/c.
                or mode == TEXT and not chars and (n or kind)
                or any(i > len(WORD_IDS) for i in hist)
                or any(hist[:max(0, 3-n)]) or mode not in (WORD, TEXT) and any(hist)
                or kind not in (0, 1, 2) or not -1 <= node < len(TRIE)
                or kind and (mode != TEXT or closed or n == MAX_WORDS[extended])
                or node == -1 and not kind or node >= 0 and KIND[node] != kind):
            raise ValueError("snapshot counters or address")
        pos = HEADER.size
        for arr in obj._arrays():
            arr[:] = np.frombuffer(body, dtype=arr.dtype.newbyteorder("<"),
                                   count=arr.size, offset=pos).reshape(arr.shape)
            pos += arr.nbytes
        if (not all(np.isfinite(a).all() for a in obj._arrays())
                or not all(0 <= a.min() <= a.max() <= 1
                           for a in (obj.b, obj.a, obj.theta.mode_error))
                or not 0 <= obj.theta._state.min() <= obj.theta._state.max() <= obj.theta.scale
                or abs(obj.peak).max() > 4.33 or abs(obj.total).max() > 4.33*n
                or not n and (np.any(obj.b != .375) or np.any(obj.a != 1)
                              or any(np.any(a) for a in obj._arrays()[2:]))):
            raise ValueError("snapshot state bounds")
        obj.mode, obj.extended, obj.closed = mode, extended, closed
        obj.n, obj.chars, obj.history, obj.node, obj.kind = n, chars, hist, node, kind
        obj.theta.native_calls = calls
        return obj
