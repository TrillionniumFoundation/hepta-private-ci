"""An offline multichannel output cell. No I/O to displays, speakers or actuators."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from struct import pack
from typing import NamedTuple
import wave

import numpy as np
from PIL import Image, ImageDraw

from voice_output import synthesize

# Fixed design. Native units are milliseconds and 0..100 coordinates, y up.
# Each disjoint group of eight waypoints is one pen-down interval.
START = (120,760,1600,2240)
LENGTH = 2880
COLUMNS = (0,120,280,400)
STROKES = (
    [[42,100],[12,82],[0,42],[18,5],[60,0],[93,35],[92,82],[42,100]],
    [[20,77],[42,94],[57,100],[57,80],[55,60],[53,40],[50,20],[47,0]],
    [[0,78],[23,99],[76,91],[75,57],[40,34],[2,0],[49,3],[100,8]],
    [[0,93],[43,100],[94,96],[48,58],[83,52],[92,23],[55,3],[8,0]],
    [[62,100],[30,77],[0,50],[40,50],[98,51],[71,79],[70,40],[68,0]],
    [[91,100],[30,95],[17,60],[57,65],[91,49],[91,17],[54,0],[9,10]],
    [[80,100],[38,79],[8,44],[11,11],[48,0],[88,21],[65,47],[16,41]],
    [[0,98],[30,100],[65,100],[100,99],[81,73],[63,50],[47,25],[30,0]],
    [[50,50],[7,74],[44,100],[92,85],[50,51],[8,17],[63,0],[87,29]],
    [[90,74],[58,100],[8,76],[9,48],[50,47],[89,90],[66,47],[44,0]],
)
SEGMENTS = ('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
TONES = ((941,1336),(697,1209),(697,1336),(697,1477),(770,1209),
         (770,1336),(770,1477),(852,1209),(852,1336),(852,1477))


class Cue(NamedTuple):
    key: bytes            # host association only
    which: str
    body: bytes


def ink(digits):
    return b''.join(pack('<HHB',t+60*j,shift+x,y)
                    for d,t,shift in zip(digits,START,COLUMNS)
                    for j,(x,y) in enumerate(STROKES[d]))


def wave_bytes(samples):
    f=BytesIO()
    with wave.open(f,'wb') as w:
        w.setparams((1,2,8000,0,'NONE',''))
        w.writeframes(samples.astype('<i2').tobytes())
    return f.getvalue()


def tones(digits):
    a=np.zeros(8*LENGTH)
    grid=np.arange(2400)/8000
    fade=np.clip(np.minimum(grid,.3-grid)/.01,0,1)
    for t,d in zip(START,digits):
        lo,hi=TONES[d]
        a[t*8:t*8+2400]=11800*fade*(np.sin(2*np.pi*lo*grid)+np.sin(2*np.pi*hi*grid))
    return wave_bytes(np.rint(a))


def touch(digits):
    # Waveform sampled at 1 kHz. Four big-endian BCD pulses and one even parity pulse.
    a=bytearray(LENGTH)
    for t,d in zip(START,digits):
        bits=[(d>>b)&1 for b in (3,2,1,0)]
        bits.append(sum(bits)%2)
        for bit in bits:
            width=28+40*bit
            a[t:t+width]=bytes([192])*width
            t+=width+28
    return bytes(a)


def face(digits):
    # One-bit information in a fixed-size luminance PNG. No tags or text layer.
    im=Image.new('L',(220,92),12)
    dr=ImageDraw.Draw(im)
    for y in (33,59):
        dr.ellipse([106,y-4,114,y+4],fill=245)
    for x,d in zip((8,56,120,168),digits):
        lines=[((x+4,8),(x+36,8)),((x+40,12),(x+40,42)),
               ((x+40,50),(x+40,80)),((x+4,84),(x+36,84)),
               ((x,50),(x,80)),((x,12),(x,42)),((x+4,46),(x+36,46))]
        for mark,pair in zip('abcdefg',lines):
            if mark in SEGMENTS[d]:
                dr.line(pair,fill=245,width=6)
    out=BytesIO()
    im.save(out,'PNG',compress_level=3)
    return out.getvalue()


@lru_cache(maxsize=10)
def utterance(d):
    # Unchanged, anonymous source-filter synthesizer. Distinct from the tone track.
    return wave_bytes(synthesize(d))


def speech(digits):
    # Timed, length-framed PCM clips with no digit labels.
    chunks=[]
    for t,d in zip(START,digits):
        data=utterance(d)
        chunks.extend([pack('<HH',t,len(data)),data])
    return b''.join(chunks)


def render(key,digits,with_speech=False):
    if not (type(key) is bytes and len(key)==16 and type(digits) is tuple and len(digits)==4
            and all(type(i) is int and 0<=i<=9 for i in digits)
            and 10*digits[0]+digits[1]<24 and digits[2]<6):
        raise ValueError('invalid time cue')
    h,H,m,M=digits
    clock=f'{h}{H}:{m}{M}'
    parts={'ink':ink(digits),'tone':tones(digits),'touch':touch(digits),'face':face(digits),
           'zh':('设置闹钟 2027-02-01 '+clock).encode(),
           'en':('set an alarm 2027-02-01 '+clock).encode()}
    if with_speech:
        parts['speech']=speech(digits)
    return tuple(Cue(key,n,b) for n,b in parts.items())


def fingerprint(track):
    # Length framed to distinguish adjacent variable-size channels.
    code=sha256()
    for c in track:
        name=c.which.encode()
        code.update(c.key+pack('>II',len(name),len(c.body))+name+c.body)
    return code.digest()
