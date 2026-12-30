"""Author-written motor plans. A token is phone, ms, stress, incoming glide."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modal_words import NAMES, WIDTH, DEPTH, ROWS, BITS, bank, text_units

# Last two digits are level (0..3), transition width index (0..3).
BOOK = {
    'mira':     'M:75:11 IH:140:33 R:75:23 AX:95:13',
    'lake':     'L:70:12 EY:135:33 IH:70:23 sil:55:00 K:30:20 HH:30:11',
    'amber':    'AE:165:32 M:85:13 sil:30:00 B:25:10 ER:130:12',
    'crown':    'K:40:20 R:80:12 AA:120:33 UW:90:23 N:95:12',
    'silver':   'S:115:11 IH:105:32 L:65:13 V:80:11 ER:125:12',
    'mark':     'M:95:12 AA:155:33 R:95:23 sil:50:00 K:35:10 HH:25:11',
    'lark':     'L:85:12 AA:150:33 R:100:23 sil:50:00 K:35:10 HH:25:11',
    'city':     'S:100:11 IH:110:32 DX:35:11 IY:145:12',
    'cedar':    'S:100:11 IY:140:32 sil:25:00 D:25:10 ER:120:12',
    'centre':   'S:105:11 EH:125:32 N:65:12 sil:25:00 T:20:10 ER:120:12',
    'lumen':    'L:65:11 UW:140:33 M:85:12 AX:65:13 N:80:12',
    'works':    'W:80:12 ER:165:33 sil:45:00 K:25:20 S:115:11',
    'north':    'N:75:11 AO:155:33 R:85:23 TH:120:11',
    'harbor':   'HH:75:11 AA:130:32 R:65:23 sil:30:00 B:25:10 ER:120:12',
    'aurora':   'ER:115:12 AO:155:33 R:80:23 AX:100:13',
    'republic': 'R:60:12 IH:60:13 sil:25:00 P:25:10 AH:125:32 sil:30:00 B:20:10 L:60:12 IH:75:13 sil:35:00 K:35:10',
    'mill':     'M:90:11 IH:140:33 L:140:13',
    'port':     'P:35:10 HH:45:11 AO:145:32 R:80:13 sil:55:00 T:30:10',
    'union':    'Y:85:12 UW:140:33 N:80:12 Y:55:12 AX:70:13 N:85:12',
    'opal':     'OW:115:32 UW:75:23 sil:40:00 P:30:10 AX:65:12 L:110:13',
    'handbook': 'HH:65:11 AE:120:32 N:75:13 D:20:10 sil:40:00 B:30:10 UH:115:22 sil:45:00 K:35:10',
    'cloud':    'K:35:10 L:70:12 AA:120:33 UW:90:23 sil:40:00 D:35:10',
    'recorder': 'R:65:12 IH:65:13 sil:35:00 K:40:10 AO:115:32 R:80:23 sil:30:00 D:25:10 ER:125:12',
    'pine':     'P:30:10 HH:45:11 AA:105:32 IH:85:23 N:100:12',
    'maybe':    'M:80:11 EY:105:33 IH:60:23 sil:30:00 B:25:10 IY:105:12',
    'what':     'W:65:12 AH:130:33 sil:40:00 T:25:10',
    'name':     'N:85:12 EY:130:33 IH:55:23 M:120:12',
    'not':      'N:70:11 AA:125:23 sil:35:00 T:25:10',
    'enough':   'IH:65:12 N:55:12 AH:125:33 F:100:11',
    'evidence': 'EH:130:32 V:80:11 AX:60:12 sil:25:00 D:25:10 AX:80:12 N:65:12 S:95:11',
    'conflicting':'K:35:10 AX:70:12 N:55:12 F:75:11 L:60:12 IH:100:33 sil:40:00 K:20:10 T:25:10 IH:80:12 NG:85:13',
    'answers':  'AE:130:32 N:75:13 S:100:11 ER:115:12 Z:90:11',
    'too':      'T:30:10 HH:40:11 UW:135:22',
    'many':     'M:60:11 EH:105:33 N:60:12 IY:95:13',
    'paths':    'P:30:10 HH:40:11 AE:150:32 TH:85:11 S:105:11',
    'please':   'P:30:10 L:70:12 IY:160:33 Z:90:11',
    'repeat':   'R:60:12 IH:75:13 sil:35:00 P:30:10 HH:35:11 IY:160:32 sil:45:00 T:25:10',
}
WORDS = sorted(BOOK)


def direct(word):
    entries = []
    for code in BOOK[word].split():
        phone, ms, attributes = code.split(':')
        level, attack = map(int, attributes)
        entries.append((NAMES.index(phone), int(ms), level, attack))
    assert 1 <= len(entries) <= ROWS
    return tuple(entries)


def targets():
    words = np.zeros((ROWS, 128), dtype=np.int64)
    for j, key in enumerate(WORDS):
        for i, (phone, ms, level, attack) in enumerate(direct(key)):
            assert ms%5 == 0 and 0 < ms <= 315 and 0 <= phone < 64
            assert 0 <= level <= 3 and 0 <= attack <= 3
            words[i,j] = phone | ((ms//5) << 6) | (level << 12) | (attack << 14)
    return 2.*((words[None,:,:] >> np.arange(BITS)[:,None,None]) & 1)-1.


def compile_head(table):
    a, g = bank.compiler(WIDTH, DEPTH, ROWS, 'local')
    return np.stack([bank.assign(a, layer, g) for layer in table])


if __name__ == '__main__':
    raw = compile_head(targets()).tobytes()
    head = dict(schema='Hepta.Words.1', words=WORDS,
                sha256=sha256((' '.join(WORDS)+'\n').encode('ascii')+raw).hexdigest(),
                f32le_zlib=base64.b64encode(zlib.compress(raw, 9)).decode('ascii'))
    print(json.dumps(head, indent=2, sort_keys=True))
