"""Load only the pinned, verified HIA operators in a temporary private directory."""
import base64
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

if __package__:
    from .posterior import Q, S, require
else:
    from posterior import Q, S, require


HERE = Path(__file__).resolve().parent
PINS = {
    'mass_q24': ('bc4f8687d59b4c513f906f32d2367875d8c3f4d66c4f9a7642feb8d9945ac2c0', '7e78b8850b40a370271308debc0567762d6ef724866e2d04b05cdc0b5af3820c', '469c32b0f57273186366cff876b1e82004c5ef1ac4f84f9c47a79cfac9bb6edd'),
    'gate_q48': ('a6ab529fdaa4df68552ea986c78dcad0547923e1de84410741f69dae7cc05e26', '11a606705dcc34e865225cd5d7e99ec87ef0e16178e1b129f3a2712203308aa8', '99256a13f9e47e555754237ac6c16f97b28a304660f9cd0dc0de5b2b6d3c0a39'),
}


def _load(name, arity):
    require(platform.system() == 'Linux' and platform.machine() in ('x86_64', 'AMD64'))
    source = (HERE / f'{name}.core.json').read_bytes()
    canonical = json.dumps(json.loads(source), sort_keys=True, separators=(',', ':')).encode()
    data = base64.b64decode((HERE / f'{name}.so.base64').read_text('ascii').strip(), validate=True)
    require(tuple(sha256(x).hexdigest() for x in (source, canonical, data)) == PINS[name])
    with TemporaryDirectory(prefix='hia-feedback-') as temp:
        path = Path(temp) / f'{name}.so'
        path.write_bytes(data)
        fn = getattr(ctypes.CDLL(str(path)), name)
        fn.argtypes = [ctypes.c_uint64] * arity
        fn.restype = ctypes.c_uint64
        return fn


def _word(x, maximum):
    require(type(x) is int and 0 <= x <= maximum)


class Native:
    def __init__(self):
        self._mass = _load('mass_q24', 3)
        self._gate = _load('gate_q48', 2)
        self.calls = {'mass': 0, 'gate': 0}

    def mass(self, w, p, y, acc):
        _word(w, Q)
        _word(p, Q)
        _word(y, 1)
        _word(acc, S)
        self.calls['mass'] += 1
        likelihood = p if y else self.gate(Q, p)
        return self._mass(w, likelihood, acc)

    def gate(self, score, threshold):
        _word(score, S)
        _word(threshold, S)
        self.calls['gate'] += 1
        return self._gate(score, threshold)
