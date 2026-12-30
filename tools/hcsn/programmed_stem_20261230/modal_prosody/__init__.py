"""Pitch, timing and join edits of exactly one physically addressed word."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from modal_words import Speaker, BITS, WIDTH, ROWS, DEPTH, bank, NAMES, need, scores, read

PARENT = 'c92f48a53327ceb6bf505b373b8c7caaa4a6203e687e26e777f51f650d5a02e7'

# Hand-specified control words. The original plan in modal_words is
# M:80:11 EY:105:33 IH:60:23 sil:30:00 B:25:10 IY:105:12.
# Only phonetic and time edits, no audio or listener state.
PLANS = {
    'rest': 'M:80:11 EY:105:33 IH:60:23 sil:30:00 B:25:10 IY:105:12 sil:125:00',
    'nasal': 'M:140:31 EY:125:33 IH:55:23 sil:35:00 B:35:20 IY:125:22 sil:90:00',
    'release': 'M:95:21 EY:115:33 IH:55:23 sil:60:00 B:45:20 IY:175:32 sil:115:00',
    'both': 'M:125:31 EY:130:33 IH:75:23 sil:55:00 B:45:20 IY:175:32 sil:155:00',
    'compact': 'M:110:21 EY:105:32 IH:35:23 sil:25:00 B:40:21 IY:135:23 sil:55:00',
    'front': 'M:135:21 EY:155:33 IY:55:23 sil:45:00 B:25:10 IY:155:12 sil:130:00',
    'slow': 'M:145:22 EY:140:33 IH:85:23 sil:55:00 B:35:10 IY:175:22 sil:210:00',
}


def program(name):
    need(name in PLANS)
    result = []
    for token in PLANS[name].split():
        phone, ms, levels = token.split(':')
        stress, join = map(int, levels)
        result.append((NAMES.index(phone), int(ms), stress, join))
    return tuple(result)


def column(seq, j):
    words = np.zeros(ROWS, dtype=np.int64)
    for i, (phoneme, ms, stress, join) in enumerate(seq):
        need(0 <= phoneme < 64 and 0 < ms <= 315 and ms%5 == 0
             and 0 <= stress <= 3 and 0 <= join <= 3)
        words[i] = phoneme | ((ms//5)<<6) | (stress<<12) | (join<<14)
    bits = 2.*((words[None, :] >> np.arange(BITS)[:, None]) & 1) - 1.
    a, g = bank.compiler(WIDTH, DEPTH, ROWS, 'local')
    return (bits @ a.T * g[j,j]).astype('<f4')


class Trial(Speaker):
    """An isolated child image. Reversion returns another pristine parent."""
    def __init__(self, variant):
        super().__init__()
        need(self.head == PARENT)
        if variant == 'parent':
            return
        j = self._ids['maybe']
        replacement = program(variant)
        changed = self._weights.copy()
        changed[:, :, j] = column(replacement, j)
        if read(scores(changed, [j])) != (replacement,):
            raise ValueError('failed to deploy pronunciation')
        self._weights = np.frombuffer(changed.tobytes(), '<f4').reshape(changed.shape)
        vocabulary = (' '.join(self._ids)+'\n').encode('ascii')
        self.head = sha256(vocabulary + self._weights.tobytes()).hexdigest()

    def rollback(self):
        return Trial('parent')
