"""Small spoken phrase port for hypotheses, evidence limits and prompts."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import zlib
import numpy as np

from hia_theta import _native_lerp
from stem_capacity import bank
from modal_voice import wav
from .tract import NAMES, RATE, speech

WIDTH, DEPTH, ROWS, BITS = 2048, 30, 12, 16
NAMES_EN = ('Mira Lake', 'Amber Crown', 'Silver Mark', 'Lark City', 'Cedar Centre',
            'Lumen Works', 'North Harbor', 'Aurora Republic', 'Amber Mill',
            'Silver Port', 'Cedar Union', 'Opal Handbook', 'Cloud Recorder', 'Pine Works')
MESSAGES = {'declined': 'Not enough evidence.', 'unwitnessed': 'Not enough evidence.',
            'conflict': 'Conflicting answers.', 'budget': 'Too many paths.',
            'signature': 'Please repeat.'}


def need(ok):
    if not ok:
        raise ValueError('unsupported spoken phrase')


def text_units(text):
    need(type(text) is str and 1 <= len(text) <= 80
         and re.fullmatch(r'[A-Za-z]+(?: [A-Za-z]+){0,4}[.?]?', text))
    return text.rstrip('.?').lower().split(), text.endswith('?')


def scores(head, addresses, reset=False):
    x, y = bank.events(ROWS)
    b, g, s = bank.physical(bank.compile_layout(WIDTH, DEPTH, ROWS),
                            WIDTH, x, y[list(addresses)], reset=reset)
    return np.stack([s*((b*gate) @ head.reshape(BITS, -1).T) for gate in g])


def read(values):
    need(np.isfinite(values).all() and np.min(abs(values)) > .94 and np.max(abs(values)) < 1.06)
    programs = []
    for commands in (values > 0) @ (1 << np.arange(BITS)):
        plan = []
        for i, word in enumerate(map(int, commands)):
            if not word:
                continue
            phone, ticks = word & 63, (word >> 6) & 63
            need(i == len(plan) and 0 <= phone < len(NAMES) and ticks > 0 and NAMES[phone] != 'gap')
            plan.append((phone, 5*ticks, (word >> 12) & 3, word >> 14))
        need(1 <= len(plan) <= ROWS and sum(d for _, d, _, _ in plan) <= 1050)
        programs.append(tuple(plan))
    return tuple(programs)


class Speaker:
    def __init__(self):
        if not __debug__:
            raise RuntimeError('assertions required by stem')
        packed = json.loads(Path(__file__).with_name('HEAD.json').read_bytes())
        need(packed['schema'] == 'Hepta.Words.1')
        raw = zlib.decompress(base64.b64decode(packed['f32le_zlib'], validate=True))
        words = packed['words']
        need(1 <= len(words) <= 128 and sorted(set(words)) == words)
        self.head = sha256((' '.join(words)+'\n').encode('ascii')+raw).hexdigest()
        need(self.head == packed['sha256'])
        self._weights = np.frombuffer(raw, '<f4').reshape(BITS, ROWS, 128)
        self._ids = {key: j for j, key in enumerate(words)}
        self._lerp = _native_lerp()

    def _plan(self, text):
        units, question = text_units(text)
        need(all(key in self._ids for key in units))
        return read(scores(self._weights, [self._ids[x] for x in units])), question

    def say(self, text):
        programs, question = self._plan(text)
        pcm, calls = speech(programs, question, self._lerp)
        need(calls > 0)
        return wav(pcm)

    def from_answer(self, record, payload=False):
        need(type(record) is dict and record.get('authority') == 'DENY_ALL' and
             type(record.get('external_actions')) is int and record['external_actions'] == 0
             and type(record.get('status')) is str and 'answer' in record and type(payload) is bool)
        status, label = record['status'], record['answer']
        if status == 'hypothesis':
            need(type(label) is str and label in NAMES_EN)
            text = 'Maybe ' + label + '.'
        else:
            need(status in MESSAGES and label is None)
            text = MESSAGES[status]
        raw = self.say(text)
        result = dict(status='synthesized', spoken=text, authority='DENY_ALL',
                      external_actions=0, rate=RATE, bytes=len(raw), format='wav_pcm16_mono',
                      digest=sha256(raw).hexdigest(), head=self.head)
        if payload:
            result['base64'] = base64.b64encode(raw).decode('ascii')
        return result
