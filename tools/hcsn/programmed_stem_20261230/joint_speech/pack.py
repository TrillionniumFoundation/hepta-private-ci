"""Offline-only. Compile version 11 from explicitly written articulatory coefficients."""
from hashlib import sha256
import json
import struct
from cards import organ
from craft import held_trial


def build():
    old_raw=organ.checked(organ.encode())
    old=organ.Head(old_raw)
    h=organ.Head(old_raw)
    held_trial(h,11)
    used=sorted({0}|{p for order in h.phones for p,_ in order})
    raw=bytearray(old_raw[:80])
    # The first 30 words denote acoustic settings. Preserve the nominal rate and screen.
    raw[4+33*2:4+35*2]=struct.pack('<hh',h.word_gap,h.gap)
    raw+=bytes([len(used)])
    for k in used:
        row=h.cfg['phones'][k]
        raw+=struct.pack('<8H',*(round(v*1000) if j in (4,5) else v for j,v in enumerate(row)))
    for word,sequence in zip(old.words,h.phones,strict=True):
        raw+=bytes([len(word)])+word.encode('ascii')+bytes([len(sequence)])
        for p,ms in sequence:
            if ms%4:
                raise ValueError('unaligned duration')
            raw+=bytes([used.index(p),ms//4])
    raw+=old_raw[-201:]  # state routing, palette, glyphs
    # Own output version: bounded aspiration floor amplitude, saturation and common seed.
    raw+=struct.pack('<4sBBH',b'AFE1',36,2,2758)
    return bytes(raw)


def report():
    payload=build()
    return dict(nbits=8*len(payload),sha256=sha256(payload).hexdigest(),hex=payload.hex())


if __name__=='__main__':
    print(json.dumps(report(),indent=1,sort_keys=True))
