"""Directly compile a pronunciation schedule, separate from runtime."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modal_voice import NAMES, WIDTH, DEPTH, SLOTS, BITS, bank, symbols

# Phone, duration in ms. US letter names. A dash is spoken explicitly.
SAY = {
    'A': 'EY 165 IY 115',
    'B': 'B 40 IY 245',
    'C': 'S 125 IY 225',
    'D': 'D 35 IY 240',
    'E': 'IY 285',
    'F': 'EH 175 F 140',
    'G': 'D 25 ZH 80 IY 235',
    'H': 'EY 145 IH 95 sil 40 T 15 SH 100',
    'I': 'AA 165 IH 95 IY 55',
    'J': 'D 25 ZH 85 EY 140 IY 105',
    'K': 'K 30 HH 55 EY 140 IY 100',
    'L': 'EH 175 L 145',
    'M': 'EH 165 M 160',
    'N': 'EH 165 N 155',
    'O': 'OW 160 UW 130',
    'P': 'P 25 HH 60 IY 240',
    'Q': 'K 25 HH 35 Y 100 UW 210',
    'R': 'AA 185 R 165',
    'S': 'EH 165 S 150',
    'T': 'T 25 HH 60 IY 235',
    'U': 'Y 110 UW 210',
    'V': 'V 120 IY 230',
    'W': 'D 30 AH 105 sil 35 B 25 AX 65 L 65 Y 65 UW 145',
    'X': 'EH 155 sil 40 K 25 S 125',
    'Y': 'W 105 AA 150 IH 115',
    'Z': 'Z 115 IY 230',
    '0': 'Z 85 IH 85 R 100 OW 90 UW 75',
    '1': 'W 90 AH 155 N 120',
    '2': 'T 30 HH 60 UW 245',
    '3': 'TH 115 R 90 IY 200',
    '4': 'F 115 AO 165 R 120',
    '5': 'F 105 AA 130 IH 120 V 105',
    '6': 'S 100 IH 140 sil 40 K 30 S 115',
    '7': 'S 90 EH 115 V 85 AX 85 N 95',
    '8': 'EY 150 IH 95 sil 60 T 25 HH 40',
    '9': 'N 90 AA 145 IH 105 N 115',
    '-': 'D 35 AE 195 SH 155',
    ' ': 'gap 195',
}


def pronunciation(c):
    pairs = SAY[c].split()
    return tuple((NAMES.index(a), int(b)) for a, b in zip(pairs[::2], pairs[1::2], strict=True))


def direct(text):
    return tuple(pronunciation(chr(j)) for j in symbols(text))


def targets():
    words = np.zeros((SLOTS, 128), dtype=np.int64)
    for key in SAY:
        for i, (phone, ms) in enumerate(pronunciation(key)):
            assert ms % 5 == 0 and 0 < ms <= 315 and 0 <= phone < 64
            words[i, ord(key)] = 64*(ms//5) + phone
    return ((words[None, :, :] >> np.arange(BITS)[:, None, None]) & 1)*2.-1.


def compile_head(table):
    a, v = bank.compiler(WIDTH, DEPTH, SLOTS, 'local')
    return np.stack([bank.assign(a, plane, v) for plane in table])


if __name__ == '__main__':
    raw = compile_head(targets()).tobytes()
    print(json.dumps(dict(schema='Hepta.Spoken.1', sha256=sha256(raw).hexdigest(),
          f32le_zlib=base64.b64encode(zlib.compress(raw, 9)).decode('ascii')),
          indent=2, sort_keys=True))
