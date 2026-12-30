"""Versioned source-filter edits. This module has no reader or sample dependency."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
from voice_output import synthesis as base

TARGETS = (2, 7, 9)
PARENT = (-1, -1, -1)
DIRECT = (0, 0, 0)
NORMAL = (1., 1., 0)


def check(ok):
    if not ok:
        raise ValueError('speech edit integrity or domain failure')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def parameters():
    b = (HERE / 'CANDIDATES.json').read_bytes()
    check(sha256(b).hexdigest() == '88565b38100841bb29ee9f7f6608fb44c7bf4c2e78ce367ad80c90ec426f15f8')
    check(digest(ENGINE / 'voice_output/synthesis.py') ==
          'd8034b1b8d654cf7f812fb56da5d696076e4fc5eaf2f0e502c3b51a5f2c5b8ab')
    return json.loads(b)


def blend(a, b, proportion):
    return [u+(v-u)*proportion for u,v in zip(a,b)]


def recipe(digit, index):
    check(type(digit) is int and digit in TARGETS and type(index) is int and 0<=index<36)
    cfg = base._parameters()
    candidate = parameters()[str(digit)]
    ms = candidate['ms'][index//6]
    check(len(ms)==len(candidate['phones']) and all(t>0 and t%cfg['tick_ms']==0 for t in ms))
    check(sum(ms)==sum(t for _,t in cfg['segments_ms'][digit]))
    cfg['segments_ms'][digit] = list(zip(candidate['phones'],ms))
    shape = candidate['shapes'][index%6]
    p = cfg['phones']
    notch = None
    if digit==2:
        mix,burst,breath,f2 = shape
        p['T'][5],p['HH'][5],p['UW'][1] = burst,breath,f2
        p['ON'] = blend(p['UW'],p['T'],mix)
        p['ON'][4:6] = [.60,breath*.25]
    else:
        f,width,wet,level,mix,tail = shape
        notch = f,width,wet
        p['N'][4] = level
        if digit==7:
            p['EH'][:4] = blend(p['EH'],p['AH'],mix)[:4]
            p['S'][5] = tail
        else:
            p['AA'][:4] = blend(p['AA'],p['AH'],mix)[:4]
            p['IH'][:4] = blend(p['IH'],p['IY'],tail)[:4]
    # Carry one extra nasal-control channel through the same cosine crossfades.
    for symbol,row in p.items():
        row.append(float(symbol=='N'))
    return cfg,notch


def coefficients(f,width):
    check(0<f<base.RATE/2 and width>0)
    r = np.exp(-np.pi*width/base.RATE)
    c = 2*np.cos(2*np.pi*f/base.RATE)
    gain = (1-r*c+r*r)/(2-c)
    return r,c,gain


def nasal_filter(x,mask,f,width,wet):
    r,c,gain = coefficients(f,width)
    check(0<r<1 and 0<=wet<=1 and np.all((mask>=0)&(mask<=1)))
    # Entire continuous word drives a stable notch, blended only at /n/.
    out = np.empty_like(x)
    x1 = x2 = y1 = y2 = 0.
    for i,u in enumerate(x):
        y = gain*(u-c*x1+x2)+r*c*y1-r*r*y2
        out[i] = y
        x2,x1,y2,y1 = x1,u,y1,y
    return x+(out-x)*mask*wet


def render(digit, version=PARENT, condition=NORMAL):
    check(type(digit) is int and 0<=digit<=9)
    check(type(version) is tuple and len(version)==3 and
          all(type(j) is int and -1<=j<36 for j in version))
    cfg0 = parameters()
    check(type(condition) is tuple and list(condition) in cfg0['development']+cfg0['crossed'])
    pitch,tract,offset = condition
    index = version[TARGETS.index(digit)] if digit in TARGETS else -1
    if index<0:
        return base._render(digit,pitch_scale=pitch,tract_scale=tract,seed_offset=offset)
    cfg,notch = recipe(digit,index)
    edge = ('sil',cfg['edge_ms'])
    traj = base._trajectory([edge,*cfg['segments_ms'][digit],edge],cfg)
    clock = np.linspace(0,1,len(traj),endpoint=False)
    amp = base._envelope(traj[:,4:6],cfg)
    voice = base._voiced(clock,traj[:,:4]*tract,cfg,pitch)
    noise = base._turbulence(traj[:,6]*tract,traj[:,7],cfg['seed']+offset)
    x = voice*amp[:,0]+noise*amp[:,1]
    if notch is not None:
        f,width,wet = notch
        x = nasal_filter(x,traj[:,8],f*tract,width*tract,wet)
    length = cfg['edge_ms']*base.RATE//1000
    fade = np.sin(np.linspace(0,np.pi/2,length))**2
    x[:length] *= fade
    x[-length:] *= fade[::-1]
    x = np.diff(x,prepend=0.)*.15+x
    x[-1] = 0
    peak = np.max(abs(x))
    check(200<=len(x)<=4096 and np.isfinite(peak) and peak>1e-9)
    return np.rint(x/peak*cfg['pcm_peak']).astype('<i2')
