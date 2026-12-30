"""Five-slot synthetic watchdog. All parameters are analytic, with no fitted data."""
from pathlib import Path
import math
import sys

sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stem import advance
from hia_theta import ThetaMemory, positive_grid

N, TICKS, HB, PRESS = 5, 8, 12, 24
R, W, _ = positive_grid()
Q = 1 << N
DEN = Q*Q


def heartbeat_survival(t):
    # Closed-form constant input x=.825, initial b=a=0.
    a = 4/9*(1-math.exp(-9*t/8))
    b = (91-111*math.exp(-3*t/4)+20*math.exp(-9*t/8))/144
    return 1-.5*(b+a)


def pressure_survival(t):
    return float(W@np.exp(-R*t))


def cutoff(fn, width):
    return (fn(width/TICKS)+fn((width+1)/TICKS))/2


TH = cutoff(heartbeat_survival, HB)
TP = cutoff(pressure_survival, PRESS)


def compile_rows():
    """One-hot readouts, scaled by 32 for each child and by 1024 for the joint event."""
    stale = np.zeros((2, N+1), np.int64)
    clear = np.zeros((3, N+1), np.int64)
    for k in range(N+1):
        stale[0, k] = Q >> k
        clear[0, k] = (1+k)*(Q >> k)
        clear[1, k] = Q >> k
    risk = DEN - (Q-stale[:, :, None, None])*clear[None, None, :, :]
    for row in (stale, clear, risk):
        row.flags.writeable = False
    return stale, clear, risk


STALE, CLEAR, RISK = compile_rows()


def weight_table():
    return dict(version=1, slots=N, ticks_per_second=TICKS,
                heartbeat=dict(initial_ba=[0, 0], drive=.825, decay_weights=[-.5, -.5],
                               bias=1, threshold=TH, max_ticks=HB),
                pressure=dict(initial=0, drive=1, rates=R.tolist(), weights=W.tolist(),
                              decay_weight=-1, bias=1, threshold=TP, max_ticks=PRESS),
                stale_q32=STALE.tolist(), clear_q32=CLEAR.tolist(),
                risk_q1024=RISK.tolist(), risk_axes=["seen_h", "missing_h", "seen_p_sat2", "missing_p"],
                alarm_weight=4, alarm_bias=-DEN, positive_only=True)


class Slot:
    """Stores only local decays and a late-bound pair of marks. No timestamps."""
    def __init__(self, backend):
        self.b = np.zeros(1)
        self.a = np.zeros(1)
        self.theta = ThetaMemory(backend=backend)
        self.q = 0.
        self.payload = None

    def step(self, seconds):
        self.b, self.a = advance(np.array([.825]), self.b, self.a, seconds)
        self.q = float(self.theta.step(np.ones(1), seconds)[0])

    def survival(self):
        return float(1-.5*(self.a+self.b)[0]), 1-self.q

    def gates(self):
        # A late payload selects the precharged pulse of this slot.
        # Unknown slots supply missing-observation pulses instead.
        h, p = self.survival()
        if self.payload is None:
            return 0, int(h > TH), 0, int(p > TP)
        heartbeat, stress = self.payload
        return (h*heartbeat > TH).astype(np.int64), 0, (p*stress > TP).astype(np.int64), 0


class Organ:
    """Slot order can differ from delivery order. Ties query before delivery."""
    def __init__(self, batch, backend="f64"):
        if type(batch) != int or batch <= 0 or backend not in ("f64", "q24"):
            raise ValueError("invalid population")
        self.backend = backend
        self.batch = batch
        self.slots = {}
        self.last = None
        self.phase = 0

    def tick(self, now):
        if type(now) != int or now < 0 or (self.last is not None and now <= self.last):
            raise ValueError("strictly increasing nonnegative integer ticks required")
        if self.last is not None:
            seconds = (now-self.last)/TICKS
            if seconds > 1e6:
                raise ValueError("clock outside profile")
            for slot in self.slots.values():
                slot.step(seconds)
        self.phase = 0
        self.last = now

    def release(self, i):
        if (self.last is None or self.phase != 0 or type(i) != int or
                i != len(self.slots) or not 0 <= i < N):
            raise ValueError("invalid or duplicate release")
        self.slots[i] = Slot(self.backend)

    def receive(self, i, packet):
        if type(i) != int or i not in self.slots:
            raise ValueError("unknown slot")
        packet = np.asarray(packet)
        if (packet.shape != (2, self.batch) or packet.dtype.kind not in "iub" or
                not ((packet == 0) | (packet == 1)).all()):
            raise ValueError("invalid packet")
        s = self.slots[i]
        if s.payload is not None:
            if not np.array_equal(packet, s.payload):
                raise ValueError("conflicting duplicate")
            self.phase = 2
            return False
        s.payload = packet.astype(np.int64, copy=True)
        s.payload.flags.writeable = False
        self.phase = 2
        return True

    def query(self):
        if self.phase == 2 or not self.slots:
            raise ValueError("query before same-tick delivery and after release")
        self.phase = 1
        h = np.zeros(self.batch, np.int64)
        p = np.zeros(self.batch, np.int64)
        kh = kp = 0
        for s in self.slots.values():
            dh, mh, dp, mp = s.gates()
            h += dh
            p += dp
            kh += mh
            kp += mp
        risk = RISK[np.minimum(h, 1), kh, np.minimum(p, 2), kp]
        return risk, 4*risk > DEN
