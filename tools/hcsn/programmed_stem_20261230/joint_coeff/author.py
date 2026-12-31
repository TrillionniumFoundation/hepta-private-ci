"""Regenerate the short parameter block from explicit geometry and signed Q24 terms.
Only used during audit. Inference takes these parameters from the input bits.
"""
from hashlib import sha256
import json
import struct
import numpy as np


FORMS=(
('30 60 81 92 97 88 69 39 18 07 02 11 30',
 '40 60 81 93 96 88 69 39 18 06 03 21 40'),
('04 41 50 59',
 '03 61 70 79',
 '04 20 29',
 '05 40 49 / 19 89',
 '00 09'),
('02 11 30 60 81 92 93 84 09 99',
 '03 11 30 60 81 92 83 26 08 19 89 98',
 '01 30 70 91 93 84 17 09 99 / 26 76'),
('01 30 80 91 54 85 96 97 88 69 39 18 07',
 '02 11 30 60 81 82 73 45 75 96 97 88 69 39 18 08',
 '00 80 34 65 86 87 78 59 29 08'),
('50 06 96 / 73 79',
 '60 06 96 / 70 79',
 '20 06 96 / 73 79',
 '10 06 96 / 82 69'),
('90 20 14 44 74 85 96 97 88 69 29 08',
 '90 20 14 33 63 84 95 97 88 69 29 18 07',
 '80 20 04 24 64 85 86 78 49 19 08'),
('80 51 33 15 06 07 18 39 69 88 97 96 85 65 45 16',
 '81 60 30 11 02 07 18 39 69 88 97 96 85 64 34 05',
 '70 42 14 05 07 18 39 69 88 97 96 85 64 34 15'),
('00 90 39 / 25 85',
 '00 90 39',
 '02 00 90 29 / 15 85',
 '01 40 90 44 29'),
('45 13 12 21 40 70 81 82 73 45 16 07 18 39 69 88 97 86 45',
 '45 03 02 21 40 60 81 92 83 44 15 06 07 18 39 69 88 97 96 85 45'),
('85 54 24 13 02 11 30 60 81 92 85 68 49 19',
 '93 85 55 25 14 03 02 11 30 60 81 92 95 88 69 39 18',
 '95 65 35 14 03 02 11 30 60 81 92 95 59',
 '94 64 34 13 12 21 40 70 81 92 94 19'))
MAP=np.array([
  [ 15, -20, -15, -20, -20, -20, -10, -20, 115, -10],
  [110, -25, -15, -20, -15, -20,  10, -20,   0,  10],
  [  0, -20,  -5, -10,  12, -15, -20, -10,  10,  70],
  [  0, -20, -10, -10, -40,   0,  80, -10,  10, -20],
  [-45,   8,  10,   8,  20,  10, -18,   8, -30, -12],
  [  0,   0, -15, -18,   0,  33,   4,   0,   0,  -8],
  [  0,   0,  12,  15,   0, -28,  -8,   0,   0,   5],
  [  0,  12,   0,   0,   3,   0,   0,   0,   0,   0],
  [  0, -15,   0,   0,  35,   0,   0,   0,   0,  -4],
],float)


def build():
    out=bytearray(b'JC01')
    out+=bytes([72,80,48,16,15,8,7,2,16,3,8,6])
    # Crop, acceptance, tilt and topology coefficients in signed thousandths.
    params=[500,250,380,550,22,88,126,-240,0,240]
    params.extend([550 if i==1 else 760 for i in range(10)])
    params.extend([280,460,640,125,320,680,470,530,180,400,120,760,380,500,770,820,520])
    out+=struct.pack('<37h',*params)
    for group in FORMS:
        out.append(len(group))
        for path in group:
            tokens=path.split()
            out.append(len(tokens))
            out+=bytes(100 if t=='/' else int(t) for t in tokens)
    bias=np.rint(MAP*2**24/1000).astype('<i4')
    for k in bias.ravel():
        out+=int(k).to_bytes(3,'little',signed=True)
    return bytes(out)


if __name__=='__main__':
    buf=build()
    print(json.dumps(dict(hex=buf.hex(),nbits=len(buf)*8,sha256=sha256(buf).hexdigest()),
                     indent=1,sort_keys=True))
