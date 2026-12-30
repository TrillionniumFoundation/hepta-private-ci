"""Optional integration with the original CPU HCSN, theta and media functions."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from modal_spelling import _score, _commands, _media
from hia_theta import ThetaMemory

SOURCE = 'c91b14faef82438767d59d89ff3a9485beb371d3215afec0180aef0e3835c63c'
PATCH = '6b12860dd91bcf918ccb772db6fa4e3b47282181e0cb04ce792fc2d96fbd7a4a'
TARGET = '578d074874169a945cf4fe51dbca0bcc4321656a0b9c42d593c758d222025014'
MOTORS = '748e51fcbee7507c59ce55deb8dac15459f78375ab184f7ee7f76ce8f44e3944'
STATES = ('hypothesis', 'rejected', 'withdrawn')
EXTRA = '青贝宁知松ÉáéøćėŠš'


def require(ok):
    if not ok:
        raise ValueError('invalid state or weight image')


def digest(b):
    return sha256(b).hexdigest()


def load():
    child = json.loads((D.parent / 'modal_family' / 'CHILD.json').read_bytes())
    edit = json.loads((D / 'COLUMNS.json').read_bytes())
    raw = zlib.decompress(base64.b64decode(child['f32le_zlib'], validate=True))
    delta = base64.b64decode(edit['f32le'], validate=True)
    require(child['schema'] == 'Hepta.Name.1' and edit['schema'] == 'Hepta.StateColumns.1')
    require(digest(raw) == child['sha256'] == edit['source'] == SOURCE)
    require(digest(delta) == edit['columns_sha256'] == PATCH)
    require(edit['shape'] == [6, 10, 20] and edit['start'] == 14)
    head = np.frombuffer(raw, '<f4').reshape(10, 20, 128).copy()
    head[:, :, 14:20] = np.frombuffer(delta, '<f4').reshape(6, 10, 20).transpose(1, 2, 0)
    require(digest(head.tobytes()) == edit['result'] == TARGET)
    head.flags.writeable = False
    return head


def query(record):
    require(type(record) is dict and record.get('authority') == 'DENY_ALL' and
            type(record.get('external_actions')) is int and record['external_actions'] == 0)
    i = STATES.index(record.get('status'))
    s = record.get('answer') if i == 0 else ' '
    require(type(s) is str and 1 <= len(s) <= 38 and (i != 0 or s == s.strip()))
    require(all(c in EXTRA or 32 <= ord(c) <= 126 for c in s))
    body = [EXTRA.index(c)+1 if c in EXTRA else ord(c) for c in s]
    return [14+i, *body, 17+i]


def open_output(backend='q24'):
    require(__debug__ and backend in ('q24', 'hia'))
    head = load()

    def drive(ids):
        scores = _score(head, ids)
        return tuple(_commands(ThetaMemory(backend=backend), scores))

    witness = json.dumps(drive(list(range(14, 20))), separators=(',', ':')).encode('ascii')
    require(digest(witness) == MOTORS)

    def emit(record):
        return _media(drive(query(record)))
    return emit


if __name__ == '__main__':
    output = open_output(sys.argv[1] if len(sys.argv) > 1 else 'q24')
    for label in STATES:
        tracks = output(dict(status=label, authority='DENY_ALL', external_actions=0,
                             answer='Mira Lake'))
        print(label, {k: len(v) for k, v in tracks.items()})
