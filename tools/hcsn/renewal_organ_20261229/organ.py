"""A small differentiated organ for a closed image + tone + text task.

The only task-specific knowledge is explicit weights and vocabulary. No arbitrary
device commands are generated. The native HIA recurrence is also testable using
its fixed source interpreter.
"""
from dataclasses import dataclass
from hashlib import sha256
import numpy as np
from hia_q38 import Q, S


# Dial-tone dual frequencies, in hertz. Each digit activates a row and column.
HZ = np.array([697.,770.,852.,941.,1209.,1336.,1477.])
PAIRS = [(3,5)] + [(k//3,4+k%3) for k in range(9)]
F = np.eye(7)[np.array(PAIRS)].sum(axis=1)
TIME = np.arange(800)/8000
ANG = 2*np.pi*HZ[:,None]*TIME
ANALYSIS = np.stack((np.sin(ANG),np.cos(ANG)))/400
SYNTH = F @ np.sin(ANG)*.45
# Illuminated segments for 0..9 in order top, right pair, bottom, left pair, middle.
SEG = np.array([[int(c) for c in row] for row in
                ('1111110','0110000','1101101','1111001','0110011','1011011',
                 '1011111','1110000','1111111','1111011')])
OPS = ('sum','difference','加','减')
LEX = np.eye(2,dtype=int)[[0,1,0,1]]
TRUTH = np.zeros((2,10,10,10),dtype=int)
for op, sign in enumerate([1,-1]):
    for i in range(10):
        for j in range(10):
            TRUTH[op,i,j,(i+sign*j)%10] = 1


def acoustic(wave):
    x = np.asarray(wave,dtype=float)
    if x.shape != TIME.shape or not np.isfinite(x).all() or abs(x).max()>1:
        raise ValueError('bounded sample sequence required')
    power = ((ANALYSIS@x)**2).sum(axis=0)
    scores = F@power
    if scores.max()<.02 or np.partition(scores,-2)[-2] >= .86*scores.max():
        raise ValueError('weak or ambiguous tone')
    return scores/scores.max()


def read_op(text):
    if text not in OPS:
        raise ValueError('unrecognized instruction')
    return LEX[OPS.index(text)]


@dataclass(frozen=True)
class Memory:
    state: tuple = (0,)*20
    carry: tuple = (0,)*20

    def observe(self, engine, values, lane):
        # Unit-DC spectral channels in two private banks. Missing lane is held,
        # not overwritten with evidence of zero. The other 10 rows copy exactly.
        x = np.asarray(values,dtype=float)
        if lane not in (0,1) or x.shape != (10,) or not ((x >= 0)&(x <= 1)).all():
            raise ValueError('invalid typed observation')
        rows = []
        for i in range(20):
            gain = 3*S//4 if i//10==lane else 0
            rows.append((i,20+i%10,S-gain,gain,0))
        inputs = self.state + tuple(np.rint(Q*x).astype(int)) + (0,0)
        return Memory(*engine.step(inputs,rows,self.carry))


def compose(mem, op):
    # Read one-hot decisions from memory and form a fixed multilinear circuit.
    evidence = np.asarray(mem.state).reshape(2,10)
    if np.any(np.diff(np.sort(evidence,axis=1)[:,-2:],axis=1)<=0):
        raise ValueError('evidence missing or tied')
    left, right = np.eye(10,dtype=int)[evidence.argmax(axis=1)]
    return np.einsum('s,i,j,sijk->k',op,left,right,TRUTH)


def decide(engine, scores, wave, prompt, reverse=False):
    x = np.asarray(scores,dtype=float)
    if x.shape!=(10,) or not np.isfinite(x).all() or np.ptp(x) <= 1e-8:
        raise ValueError('empty or invalid image readout')
    beliefs = [(x-x.min())/np.ptp(x), acoustic(wave)]
    memory = Memory()
    for lane in ((1,0) if reverse else (0,1)):
        memory = memory.observe(engine,beliefs[lane],lane)
    return compose(memory,read_op(prompt))


def emit(one_hot):
    if not np.array_equal(np.sort(one_hot),[0]*9+[1]):
        raise ValueError('one discrete choice required')
    segments = one_hot @ SEG
    # Exact display coordinates for a diagnostic instrument, no free-form generator.
    mask = np.zeros((7,9,5),np.uint8)
    for i,(r,c) in enumerate(((0,1),(1,4),(5,4),(8,1),(5,0),(1,0),(4,1))):
        if i in (0,3,6):
            mask[i,r,c:c+3] = 1
        else:
            mask[i,r:r+3,c] = 1
    display = np.einsum('i,ijk->jk',segments,mask).astype('u1')
    frames = np.stack([np.where(np.arange(9)[:,None]<=r,display,0)
                       for r in range(9)]).astype('u1')
    audio = np.rint(32767*(one_hot@SYNTH)).astype('<i2')
    return dict(text=str(int(one_hot.argmax())), pcm=audio, display=display, frames=frames)


def signature():
    return sha256(b''.join(a.astype('<f8').tobytes() for a in
        (F,ANALYSIS,SYNTH,SEG,LEX,TRUTH))).hexdigest()
