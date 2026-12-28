"""Shared wire representation and bounded integer sufficient statistics."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct

import numpy as np
from scipy.linalg import qr, solve_triangular

import hybrid as h
from ..hidden_federated import wire as w
from ..hidden_kernel import kernel as k

CONFIG = Struct("!HBdd")
RECEIPT = Struct("!ddIIIIIII32s")
SHIFT = 32
WIDTHS = (48, 96, 144, 192)
CANDIDATES = tuple((m, bits) for m in WIDTHS for bits in (12, 16) if m < 192 or bits == 12)
LIMIT = 2_000_000


def center_packet(centers):
    if not np.isfinite(centers).all() or (np.abs(centers) > 1.).any():
        raise ValueError("invalid centers")
    return np.rint(127*centers).astype(np.int8).tobytes()


@dataclass(frozen=True)
class Config:
    m: int
    bits: int
    sigma2: float
    ridge: float

    def __post_init__(self):
        if (self.m not in (0, *WIDTHS) or self.bits not in (8, 12, 16)
                or not np.isfinite(self.sigma2) or self.sigma2 <= 0.
                or self.ridge != (.1 if self.m else 10.)):
            raise ValueError("invalid settings")

    @property
    def d(self):
        return k.D+1+self.m

    @property
    def n(self):
        return self.d*(self.d+1)//2

    @property
    def task_bytes(self):
        return 1+4*self.d+(self.n*self.bits+7)//8

    def serialize(self, dictionary):
        if len(dictionary) != k.D*self.m:
            raise ValueError("wrong dictionary size")
        return CONFIG.pack(self.m, self.bits, self.sigma2, self.ridge)+dictionary

    @classmethod
    def read(cls, packet):
        if len(packet) < CONFIG.size:
            raise ValueError("missing configuration")
        obj = cls(*CONFIG.unpack_from(packet))
        end = CONFIG.size+obj.m*k.D
        if len(packet) < end:
            raise ValueError("short dictionary")
        return obj, packet[CONFIG.size:end], packet[end:]

    def budget(self, deleted=5):
        # Includes control for fixture delivery. The feature rows themselves are counted separately.
        config = CONFIG.size+self.m*k.D
        boot = 5*2*w.HEAD.size+config
        phase_control = 6*(2*w.HEAD.size+RECEIPT.size+self.d*w.K*8)+27*3
        inputs = 6*4*2*w.HEAD.size+27*4+deleted
        transport = 5*4*2*w.HEAD.size+27*(1+self.task_bytes)+4*config
        return boot+phase_control+inputs+transport


class Map:
    def __init__(self, config, dictionary):
        self.cfg = config
        if config.m:
            if dictionary.shape != (config.m, k.D):
                raise ValueError("bad width")
            self.centers = dictionary
            self.factor = np.linalg.cholesky(k.gaussian(dictionary, dictionary, config.sigma2)
                                             +k.JITTER*np.eye(config.m))

    @classmethod
    def restore(cls, cfg, packet):
        if len(packet) != cfg.m*k.D:
            raise ValueError("wrong prototype length")
        raw = np.frombuffer(packet, np.int8)
        if (raw == -128).any():
            raise ValueError("reserved code")
        return cls(cfg, k.unit(raw.reshape(cfg.m, k.D)/127.))

    def transform(self, x):
        if x.ndim != 2 or x.shape[1] != k.D+1 or not np.all(x[:, -1] == 1.):
            raise ValueError("bad intercept")
        u = k.unit(x[:, :-1])
        if not self.cfg.m:
            return h.augment(u)
        block = k.gaussian(u, self.centers, self.cfg.sigma2)
        v = solve_triangular(self.factor, block.T, lower=True).T
        return h.augment(np.column_stack((u, v))/np.sqrt(2.))


def pack(values, bits):
    if bits not in (8, 12, 16) or values.ndim != 1 or values.dtype.kind != "u":
        raise ValueError("unsigned vector required")
    if np.any(values >= (1 << bits)-1):
        raise ValueError("reserved code")
    if bits != 12:
        return values.astype("<u1" if bits == 8 else "<u2").tobytes()
    pairs = np.pad(values.astype(np.uint16), (0, len(values) % 2)).reshape(-1, 2)
    raw = np.empty((len(pairs), 3), np.uint8)
    raw[:, 0] = pairs[:, 0] & 255
    raw[:, 1] = (pairs[:, 0] >> 8) | ((pairs[:, 1] & 15) << 4)
    raw[:, 2] = pairs[:, 1] >> 4
    return raw.tobytes()[:(12*len(values)+7)//8]


def unpack(raw, count, bits):
    if bits not in (8, 12, 16) or len(raw) != (bits*count+7)//8:
        raise ValueError("bad packing length")
    if bits != 12:
        codes = np.frombuffer(raw, "<u1" if bits == 8 else "<u2")
    else:
        if count % 2 and raw[-1] & 240:
            raise ValueError("noncanonical padding")
        v = np.frombuffer(raw+b"\0"*(count % 2), np.uint8).astype(np.uint16).reshape(-1, 3)
        codes = np.column_stack((v[:, 0] | ((v[:, 1] & 15) << 8),
                                 (v[:, 1] >> 4) | (v[:, 2] << 4))).ravel()[:count]
    if np.any(codes >= (1 << bits)-1):
        raise ValueError("invalid packed value")
    return codes.astype(float)


def encode(z, label, cfg):
    if (z.shape[1] != cfg.d or not 0 <= label < w.K or not np.isfinite(z).all()
            or not (z[:, -1] == 1.).all() or not len(z)):
        raise ValueError("bad task")
    thin = qr(z, mode="r", check_finite=False)[0][:cfg.d]
    r = np.zeros((cfg.d, cfg.d))
    r[:len(thin)] = thin
    scales = np.max(np.abs(r), axis=0).astype("<f4")
    if not np.isfinite(scales).all():
        raise ValueError("bad scale")
    top = (1 << (cfg.bits-1))-1
    corr = r/np.where(scales > 0, scales.astype(float), 1.)
    codes = np.rint(np.clip(corr[np.triu_indices(cfg.d)], -1, 1)*top)+top
    return bytes([label])+scales.tobytes()+pack(codes.astype(np.uint16), cfg.bits)


def decode(packet, count, cfg):
    if len(packet) != cfg.task_bytes or packet[0] >= w.K or not 1 <= count <= 65535:
        raise ValueError("invalid factor packet")
    scales = np.frombuffer(packet, "<f4", offset=1, count=cfg.d).astype(float)
    if (not np.isfinite(scales).all() or np.any(scales < 0)
            or np.max(scales) > np.sqrt(count)*(1+1e-5)):
        raise ValueError("invalid column scales")
    top = (1 << (cfg.bits-1))-1
    codes = unpack(packet[1+4*cfg.d:], cfg.n, cfg.bits)-top
    r = np.zeros((cfg.d, cfg.d))
    r[np.triu_indices(cfg.d)] = codes/top
    r *= scales
    g = (r.T @ r)*(336.9/count)
    if np.abs(g).max() > 512.:
        raise ValueError("task exceeds fixed point envelope")
    return packet[0], np.rint(np.ldexp(g, SHIFT)).astype(np.int64)


class Sum:
    def __init__(self, cfg):
        self.cfg = cfg
        self.upper = np.zeros(cfg.n, np.int64)
        self.rhs = np.zeros((cfg.d, w.K), np.int64)
        self.cache = {}

    def update(self, idx, value=None):
        remove = value is None
        if idx not in range(27) or (idx in self.cache) != remove or (remove and idx < 10):
            raise ValueError("invalid membership change")
        packet, rows = self.cache[idx] if remove else value
        domain, gram = decode(packet, rows, self.cfg)
        if remove:
            del self.cache[idx]
            gram = -gram
        else:
            self.cache[idx] = (packet, rows)
        self.upper += gram[np.triu_indices(self.cfg.d)]
        self.rhs[:, domain] += gram[:, -1]

    def arrays(self):
        q = np.empty((self.cfg.d, self.cfg.d))
        i, j = np.triu_indices(self.cfg.d)
        q[i, j] = q[j, i] = np.ldexp(self.upper.astype(float), -SHIFT)
        return q, np.ldexp(self.rhs.astype(float), -SHIFT)

    def solve(self):
        g, rhs = self.arrays()
        return np.linalg.solve(g+self.cfg.ridge*np.eye(self.cfg.d), rhs)

    def checksum(self):
        return sha256(self.upper.tobytes()+self.rhs.tobytes()).digest()
