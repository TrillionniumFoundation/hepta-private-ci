"""Absolute finite-state continuation probabilities from public masks only."""
import hashlib
import io
import math

from mask_fsa import require, matches

ASCII = "".join(chr(value) for value in range(32, 127) if value != 95)


def normalized_log_probabilities(logits):
    import numpy as np
    require(isinstance(logits, np.ndarray) and logits.ndim == 2
            and logits.dtype == np.float64 and bool(np.isfinite(logits).all()),
            "finite float64 guide logits required")
    shifted = logits - logits.max(axis=1, keepdims=True)
    result = shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))
    require(bool(np.isfinite(result).all()), "nonfinite normalized guide log probabilities")
    result.setflags(write=False)
    return result


def load_fixed_guide(raw, identity):
    import numpy as np
    require(len(raw) == identity["bytes"]
            and hashlib.sha256(raw).hexdigest() == identity["sha256"],
            "fixed guide NPZ identity differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        require(data.files == ["logits"], "unexpected guide arrays")
        logits = data["logits"]
    require(logits.shape == (95**2, 94) and logits.dtype == np.float64,
            "fixed guide dimensions or dtype differ")
    payload = logits.astype("<f8", copy=False).tobytes(order="C")
    array_sha = hashlib.sha256(payload).hexdigest()
    require(array_sha == identity["logits_float64_le_sha256"], "fixed guide array identity differs")
    return normalized_log_probabilities(logits), {
        "npz_bytes": len(raw), "npz_sha256": identity["sha256"],
        "logits_shape": list(logits.shape), "logits_dtype": "float64",
        "logits_float64_le_sha256": array_sha, "trained_in_this_actor": False,
    }


class BackwardLookahead:
    """Sparse reachable contexts, with absolute log h at every byte position.

    No per-position normalization is used. Known bytes contribute their actual
    guide transition probability. A hole accepts printable nonspace nonunderscore
    characters, matching the original mask language.
    """

    def __init__(self, log_prob, mask, alphabet=ASCII):
        import numpy as np
        require(type(mask) is str and mask.isascii() and 0 <= len(mask) <= 63, "invalid mask")
        require(type(alphabet) is str and alphabet.isascii()
                and len(set(alphabet)) == len(alphabet) and "_" not in alphabet,
                "invalid guide alphabet")
        require(all(char == "_" or char in alphabet for char in mask), "mask outside guide alphabet")
        self.alphabet, self.mask = alphabet, mask.encode("ascii")
        self.k, self.s = len(alphabet), len(alphabet)+1
        require(self.k > 1 and log_prob.shape == (self.s**2, self.k)
                and bool(np.isfinite(log_prob).all()), "guide probability dimensions differ")
        require(bool(np.allclose(np.exp(log_prob).sum(axis=1), 1.0, atol=2e-12, rtol=0)),
                "guide probabilities are not normalized")
        self.byte_index = {ord(char): index for index, char in enumerate(alphabet)}
        contexts, layers = [np.array([self.k*self.s+self.k], dtype=np.int64)], []
        for char in mask:
            allowed = np.array([index for index, value in enumerate(alphabet)
                                if value != " "] if char == "_" else [alphabet.index(char)],
                               dtype=np.int64)
            require(allowed.size > 0, "empty guide transition set")
            source = np.repeat(np.arange(len(contexts[-1]), dtype=np.int64), len(allowed))
            token = np.tile(allowed, len(contexts[-1]))
            next_ids = (contexts[-1][source] % self.s)*self.s+token
            next_contexts, destination = np.unique(next_ids, return_inverse=True)
            log_edge = log_prob[contexts[-1][source], token]
            layers.append((source, destination, log_edge))
            contexts.append(next_contexts)
        log_h = [None]*(len(mask)+1)
        log_h[-1] = np.zeros(len(contexts[-1]), dtype=np.float64)
        for position in range(len(mask)-1, -1, -1):
            source, destination, log_edge = layers[position]
            terms = log_edge + log_h[position+1][destination]
            maximum = np.full(len(contexts[position]), -np.inf, dtype=np.float64)
            np.maximum.at(maximum, source, terms)
            mass = np.bincount(source, weights=np.exp(terms-maximum[source]),
                               minlength=len(contexts[position]))
            current = maximum + np.log(mass)
            require(bool(np.isfinite(current).all()) and bool((current <= 2e-12).all()),
                    "absolute backward probability lost its finite probability scale")
            current.setflags(write=False)
            log_h[position] = current
        self.contexts = tuple(contexts)
        self.log_h = tuple(log_h)
        self.indices = tuple({int(context): index for index, context in enumerate(row)}
                             for row in contexts)
        self.receipt = {
            "absolute_log_scale": True, "per_position_normalization": False,
            "mask_log_probability": float(log_h[0][0]), "byte_positions": len(mask),
            "maximum_reachable_contexts": max(len(row) for row in contexts),
            "backward_edges": sum(len(layer[0]) for layer in layers),
            "terminal_log_h": 0.0,
        }

    def context(self, prefix):
        require(type(prefix) is bytes and len(prefix) <= len(self.mask), "invalid raw prefix")
        require(all(matches(byte, known) for byte, known in zip(prefix, self.mask)),
                "raw prefix violates known bytes or hole convention")
        require(all(byte in self.byte_index for byte in prefix), "prefix outside guide alphabet")
        last = [self.k, self.k]
        for byte in prefix:
            last = [last[1], self.byte_index[byte]]
        return last[0]*self.s+last[1]

    def value(self, position, context):
        require(type(position) is int and 0 <= position <= len(self.mask), "invalid byte position")
        require(context in self.indices[position], "unreachable guide context at byte position")
        return float(self.log_h[position][self.indices[position][context]])

    def after(self, prefix, payload):
        require(type(payload) is bytes, "candidate payload must be raw bytes")
        combined = prefix+payload
        context = self.context(combined)
        return self.value(len(combined), context)

    def terminal(self, prefix):
        require(len(prefix) == len(self.mask), "EOS before final byte")
        value = self.after(prefix, b"")
        require(value == 0.0, "terminal continuation probability must be one")
        return value
