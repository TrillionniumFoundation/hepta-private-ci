"""Directly specified, anonymous source-filter output. No samples or learned speaker model."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from stem import recurrent

WEIGHTS = HERE/'WEIGHTS.json'
PIN = '7050469a43f02c0bd22ddf3035505bd586731fe685eb96cf180c9911d7fe9a2c'
RATE = 8000


def _parameters():
    raw = WEIGHTS.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('changed digit synthesis weights')
    return json.loads(raw)


def _trajectory(segments, cfg):
    n = [int(ms*RATE//1000) for _,ms in segments]
    targets = np.array([cfg['phones'][symbol] for symbol,_ in segments],float)
    trajectory = np.repeat(targets,n,axis=0)
    for i,boundary in enumerate(np.cumsum(n)[:-1]):
        width = min(cfg['transition_ms']*RATE//1000,n[i]//2,n[i+1]//2)
        blend = .5-.5*np.cos(np.pi*(np.arange(2*width)+.5)/(2*width))
        trajectory[boundary-width:boundary+width] = (
            targets[i]+blend[:,None]*(targets[i+1]-targets[i]))
    return trajectory


def _envelope(targets, cfg):
    # State time is explicit. One constant event per 4 ms. The third channel
    # is a unit-drive reference, independent of the word identity.
    size = cfg['tick_ms']*RATE//1000
    a = targets.reshape(-1,size,2).mean(1)
    x = np.column_stack([a,np.ones(len(a))])*cfg['drive']
    values, _ = recurrent(np.stack([x,-x]),backend='f64',dt=cfg['dt'])
    paired = (values[0]-values[1]).reshape(len(a),3,3)
    ref = paired[:,:,-1:]
    if np.any(ref<=0):
        raise ArithmeticError('nonpositive state normalization')
    b,ready,theta = np.split(np.clip(paired[:,:,:2]/ref,0,1),3,axis=1)
    mix = cfg['envelope_mix']
    smoothed = sum(w*z[:,0] for w,z in zip(mix[1:],(b,ready,theta)))
    ticks = np.arange(len(a))*size+(size-1)/2
    held = np.column_stack([np.interp(np.arange(len(targets)),ticks,v)
                            for v in smoothed.T])
    return np.clip(mix[0]*targets+held,0,1)


def _voiced(clock, centers, cfg, pitch_scale):
    # A common source phase excites the moving resonances for every digit.
    t = np.arange(len(clock))/RATE
    base,arch,fall = cfg['pitch_hz']
    depth,speed = cfg['pitch_wobble_hz']
    f0 = pitch_scale*(base+arch*np.sin(np.pi*clock)+fall*clock+depth*np.sin(2*np.pi*speed*t))
    phase = np.cumsum(2*np.pi*f0/RATE)
    order = np.arange(1,cfg['harmonics']+1)[None,:]
    hz = f0[:,None]*order
    low,stop = cfg['harmonic_fade_hz']
    fade = .5+.5*np.cos(np.pi*np.clip((hz-low)/(stop-low),0,1))
    shape = np.full_like(hz,cfg['source_floor'])
    for fc,bw,gain in zip(centers.T,cfg['bandwidth_hz'],cfg['peak_gain']):
        shape += gain / (1 + ((hz-fc[:,None])/(.5*bw))**2)
    amplitude = shape*fade/order**cfg['source_tilt']
    norm = np.sqrt(.5*np.sum(amplitude**2,axis=1))
    return np.sum(amplitude*np.sin(phase[:,None]*order),axis=1)/norm


def _turbulence(center, width, seed):
    # Same deterministic noise stream for every digit, independent of its ID.
    raw = np.random.Generator(np.random.PCG64(seed)).standard_normal(len(center))
    grid = np.fft.rfftfreq(len(raw),1/RATE)
    spectrum = np.fft.rfft(raw)
    anchors = np.arange(500,4001,250)
    # A fixed filter bank and normalized nonnegative transitions between bands.
    shape = np.exp(-.5*((grid[None,:]-anchors[:,None])/210)**2)
    shape[:,0] = 0
    waves = np.fft.irfft(shape*spectrum[None,:],n=len(raw),axis=1)
    gain = np.exp(-.5*((anchors[:,None]-center[None,:])/width[None,:])**2)
    combined = (waves*gain).sum(0)
    return combined/max(1e-12,np.sqrt(np.mean(combined**2)))


def _render(digit, *, stateful=True, reverse_phones=False, neutral=False,
            pitch_scale=1., tract_scale=1., seed_offset=0):
    if type(digit) is not int or not 0 <= digit <= 9:
        raise ValueError('expected one integer digit in 0..9')
    cfg = _parameters()
    parts = cfg['segments_ms'][digit]
    if reverse_phones:
        parts = parts[::-1]
    if neutral:
        parts = [['AX',sum(ms for _,ms in parts)]]
    edge = ['sil',cfg['edge_ms']]
    traj = _trajectory([edge,*parts,edge], cfg)
    clock = np.linspace(0,1,len(traj),endpoint=False)
    amp = _envelope(traj[:,4:6],cfg) if stateful else traj[:,4:6]
    v = _voiced(clock,traj[:,:4]*tract_scale,cfg,pitch_scale)
    n = _turbulence(traj[:,6]*tract_scale,traj[:,7],cfg['seed']+seed_offset)
    x = v*amp[:,0] + n*amp[:,1]
    length = cfg['edge_ms']*RATE//1000
    fade = np.sin(np.linspace(0,np.pi/2,length))**2
    x[:length] *= fade
    x[-length:] *= fade[::-1]
    x = np.diff(x,prepend=0.)*.15+x
    x[-1] = 0
    peak = np.max(abs(x))
    if not 200<=len(x)<=4096 or not np.isfinite(peak) or peak<=1e-9:
        raise ArithmeticError('invalid synthesized output')
    return np.rint(x/peak*cfg['pcm_peak']).astype('<i2')


def synthesize(digit):
    """Return a new one-dimensional little-endian int16 array, mono, 8 kHz."""
    return _render(digit)
