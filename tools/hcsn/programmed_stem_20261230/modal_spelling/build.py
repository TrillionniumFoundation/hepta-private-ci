"""Compile authored control signs offline. No examples, search or gradient."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modal_spelling import WIDTH, DEPTH, ROWS, HEADS, bank
from modal_spelling.alphabet import ADDRESS, GLYPHS, addresses


def controls(letter):
    """This small direct program is also the comparison baseline."""
    code = ADDRESS[letter]
    points = []
    for part in GLYPHS[letter].split():
        assert len(part) >= 4 and len(part) % 2 == 0
        for i in range(0, len(part), 2):
            points.append(512 + 256 * (i > 0) + int(part[i:i+2], 16))
    assert len(points) <= 18
    sound = (512 | code | ((code & 0x55).bit_count() % 2 << 7)
             | ((code & 0x2a).bit_count() % 2 << 8))
    gray = code ^ (code >> 1)
    pulse = 768 | gray | (gray.bit_count() % 2 << 7)
    return tuple(points + [0] * (18-len(points)) + [sound, pulse])


def direct(text):
    addresses(text)
    return tuple(map(controls, text))


def targets():
    assert set(GLYPHS) == set(ADDRESS)
    words = np.zeros((ROWS, 128), np.int64)
    for letter, col in ADDRESS.items():
        words[:, col] = controls(letter)
    return 2. * ((words[None, :, :] >> np.arange(HEADS)[:, None, None]) & 1) - 1.


def compile_head(signs):
    a, q = bank.compiler(WIDTH, DEPTH, ROWS, 'local')
    return np.stack([bank.assign(a, plane, q) for plane in signs])


if __name__ == '__main__':
    raw = compile_head(targets()).tobytes()
    head = dict(schema='Hepta.Name.1', sha256=sha256(raw).hexdigest(),
                f32le_zlib=base64.b64encode(zlib.compress(raw, 9)).decode('ascii'))
    print(json.dumps(head, sort_keys=True, indent=2))
