"""Offline HCSN name output. No text, labels or file paths in the media."""
import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from struct import pack
import wave
import zlib

import numpy as np

from hia_theta import ThetaMemory
from stem_capacity import bank
from .alphabet import addresses
from .receiver import receive

WIDTH, DEPTH, ROWS, HEADS = 2560, 38, 20, 10
CHANNELS = ('ink', 'svg', 'wav', 'touch')
SLOT = 360
# Eight frequencies in 100 Hz steps. One note spans an integer number of periods.
_t = np.arange(640)
_fade = np.clip(np.minimum(_t, 639 - _t) / 40, 0, 1)
_NOTES = np.rint(12000 * _fade * np.sin(np.outer(
    2 * np.pi * np.arange(4, 12) / 80, _t))).astype('<i2')


def _check(ok):
    if not ok:
        raise ValueError('invalid name output')


def _score(weights, symbols, *, skip_source=False):
    """Dynamic pair inference, with twenty independent source events in parallel."""
    x, y = bank.events(ROWS)
    layout = bank.compile_layout(WIDTH, DEPTH, ROWS)
    boundary, gate, scale = bank.physical(
        layout, WIDTH, x, y[list(symbols)], reset=skip_source)
    # Dot products run over all 2,560 cells, without indexing an output table.
    rows = weights.reshape(HEADS, WIDTH).T
    return np.array([scale * ((boundary * g) @ rows) for g in gate])


def _commands(memory, scores, dt=4.):
    """The same 200 theta channels persist across consecutive characters."""
    memory.reset()
    powers = 1 << np.arange(HEADS)
    for score in scores:
        _check(np.isfinite(score).all() and .94 < np.abs(score).min()
               and np.abs(score).max() < 1.06)
        state = memory.step(np.clip((1. + score) * .5, 0., 1.), dt)
        _check(np.isfinite(state).all() and np.min(np.abs(state - .5)) > .18)
        yield tuple(map(int, (state > .5) @ powers))


def _media(commands):
    """Host transducers consume only motor controls, with no access to input."""
    n = len(commands)
    pen = bytearray()
    path = []
    pcm = np.zeros(n * SLOT * 8, dtype='<i2')
    touch = bytearray(n * SLOT)
    for i, row in enumerate(commands):
        onset = SLOT * i + 16
        ended = False
        for j, word in enumerate(row[:18]):
            if word == 0:
                x = y = flag = 0
                ended = True
            else:
                _check(not ended and word & 512 and (j or not word & 256))
                flag = 1 + ((word >> 8) & 1)
                x = 18 * i + 1 + ((word >> 4) & 15)
                y = 2 + (word & 15)
                path.append(f'{"M" if flag == 1 else "L"}{x},{y}')
            pen.extend(pack('<HHBB', onset + 16 * j, x, y, flag))
        sound, pulse = row[18:]
        _check(sound >> 9 == 1 and pulse >> 8 == 3)
        for j in range(3):
            t = 8 * (onset + 104 * j)
            pcm[t:t+640] = _NOTES[(sound >> (3 * j)) & 7]
        for j in range(8):
            t = onset + 38 * j
            width = 11 + 16 * ((pulse >> j) & 1)
            touch[t:t+width] = bytes([180]) * width
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n*108}" height="120" '
           f'viewBox="0 0 {n*18} 20"><rect width="100%" height="100%" fill="white"/>'
           f'<path d="{"".join(path)}" fill="none" stroke="#102a43" stroke-width="1.24" '
           'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    buf = BytesIO()
    with wave.open(buf, 'wb') as out:
        out.setparams((1, 2, 8000, 0, 'NONE', ''))
        out.writeframes(pcm.tobytes())
    return dict(ink=bytes(pen), svg=svg.encode('ascii'),
                wav=buf.getvalue(), touch=bytes(touch))


class Organ:
    """One immutable output head. Each call owns its theta trajectory."""

    def __init__(self):
        if not __debug__:
            raise RuntimeError('assertions required by stem')
        data = json.loads(Path(__file__).with_name('HEAD.json').read_bytes())
        _check(data['schema'] == 'Hepta.Name.1')
        raw = zlib.decompress(base64.b64decode(data['f32le_zlib'], validate=True))
        self.head = sha256(raw).hexdigest()
        _check(self.head == data['sha256'])
        self._weights = np.frombuffer(raw, '<f4').reshape(HEADS, ROWS, 128)
        self._theta = ThetaMemory(backend='hia')

    def spell(self, text):
        """Return verified bytes on all four tracks, or raise ValueError."""
        from copy import copy
        symbols = addresses(text)
        scores = _score(self._weights, symbols)
        # Reset the shallow copy before use. The native function is stateless.
        commands = tuple(_commands(copy(self._theta), scores))
        out = _media(commands)
        receive(out, text)
        return out

    @staticmethod
    def digest(tracks):
        _check(type(tracks) is dict and set(tracks) == set(CHANNELS))
        h = sha256(b'Hepta.Name.1\0')
        for k in CHANNELS:
            data = tracks[k]
            _check(type(data) is bytes)
            h.update(k.encode('ascii') + pack('>I', len(data)) + data)
        return h.hexdigest()

    def from_answer(self, record, payload=False):
        """Accept a fact_port hypothesis. Return JSON-compatible values only."""
        _check(type(record) is dict and record.get('status') == 'hypothesis'
               and record.get('authority') == 'DENY_ALL'
               and type(record.get('external_actions')) is int
               and record['external_actions'] == 0 and type(payload) is bool)
        tracks = self.spell(record.get('answer'))
        items = {}
        for key, raw in tracks.items():
            item = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
            if payload:
                item['base64'] = base64.b64encode(raw).decode('ascii')
            items[key] = item
        return dict(status='spelled', authority='DENY_ALL', external_actions=0,
                    digest=self.digest(tracks), head=self.head, tracks=items)
