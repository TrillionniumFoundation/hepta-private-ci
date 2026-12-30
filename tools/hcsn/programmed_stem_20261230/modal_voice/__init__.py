"""Local, synthetic English spelling voice. No speaker, recording or ASR I/O."""
import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import wave
import zlib

import numpy as np

from hia_theta import _native_lerp
from stem_capacity import bank
from .source import RATE, NAMES, render

WIDTH, DEPTH, SLOTS, BITS = 1024, 24, 8, 12


def need(ok):
    if not ok:
        raise ValueError('voice profile')


def symbols(text):
    need(type(text) is str and 1 <= len(text) <= 40 and text == text.strip()
         and '  ' not in text and re.fullmatch(r'[a-zA-Z0-9 -]+', text))
    return tuple(map(ord, text.upper()))


def score(weights, addresses, reset=False):
    x, y = bank.events(SLOTS)
    layout = bank.compile_layout(WIDTH, DEPTH, SLOTS)
    b, gate, scale = bank.physical(layout, WIDTH, x, y[list(addresses)], reset=reset)
    flat = weights.reshape(BITS, WIDTH).T
    return np.array([scale * ((b*g) @ flat) for g in gate])


def parse(scores):
    need(np.isfinite(scores).all() and .94 < abs(scores).min() and abs(scores).max() < 1.06)
    programs = []
    for row in (scores > 0) @ (1 << np.arange(BITS)):
        seq = []
        for i, word in enumerate(map(int, row)):
            if word:
                duration, phone = divmod(word, 64)
                need(i == len(seq) and 0 < duration <= 63 and phone < len(NAMES))
                seq.append((phone, duration*5))
        need(1 <= len(seq) <= SLOTS and sum(n for _, n in seq) <= 700)
        need(all(NAMES[i] != 'gap' or len(seq) == 1 for i, n in seq))
        programs.append(tuple(seq))
    return tuple(programs)


def wav(pcm):
    buf = BytesIO()
    with wave.open(buf, 'wb') as writer:
        writer.setparams((1, 2, RATE, 0, 'NONE', ''))
        writer.writeframes(pcm.astype('<i2').tobytes())
    return buf.getvalue()


class Voice:
    def __init__(self):
        if not __debug__:
            raise RuntimeError('assertions required by stem')
        data = json.loads(Path(__file__).with_name('HEAD.json').read_bytes())
        need(data['schema'] == 'Hepta.Spoken.1')
        raw = zlib.decompress(base64.b64decode(data['f32le_zlib'], validate=True))
        self.head = sha256(raw).hexdigest()
        need(self.head == data['sha256'])
        self._weights = np.frombuffer(raw, '<f4').reshape(BITS, SLOTS, 128)
        self._lerp = _native_lerp()

    def spell(self, text):
        """Produce one anonymous spelling WAV. A space makes a longer pause."""
        programs = parse(score(self._weights, symbols(text)))
        pcm, calls = render(programs, self._lerp)
        need(calls > 0)
        return wav(pcm)

    def from_answer(self, record, payload=False):
        need(type(record) is dict and record.get('status') == 'hypothesis'
             and record.get('authority') == 'DENY_ALL'
             and type(record.get('external_actions')) is int
             and record['external_actions'] == 0 and type(payload) is bool)
        raw = self.spell(record.get('answer'))
        result = dict(status='synthesized', authority='DENY_ALL', external_actions=0,
                      format='wav_pcm16_mono', rate=RATE, bytes=len(raw),
                      digest=sha256(raw).hexdigest(), head=self.head)
        if payload:
            result['base64'] = base64.b64encode(raw).decode('ascii')
        return result
