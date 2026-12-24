"""Online ten millisecond progress decisions feeding a boundary-only eight-step classifier."""

import numpy as np
import torch


class ProgressStream:
    """Process a single stream. Each push returns only permanently closed frames."""

    def __init__(self, weights):
        w = np.asarray(weights, dtype=np.float64)
        if w.shape not in ((140, 4), (140, 25)) or not np.isfinite(w).all():
            raise ValueError("expected 140 finite time regressions")
        self.weights = w.copy()
        self.index = 0
        self.total = np.zeros(7, dtype=np.float64)
        self.last = np.zeros_like(self.total)
        self.ring = np.zeros((5, 7), dtype=np.float64)
        self.partial = np.zeros(70, dtype=np.int64)
        self.frame = 0
        self.progress = 0.0
        self.closed = False

    def push(self, counts):
        v = np.asarray(counts)
        if self.closed or self.index >= 140:
            raise ValueError("window complete")
        if v.shape != (70,) or v.dtype.kind not in "iu" or v.min() < 0 or v.max() > 65535:
            raise ValueError("expected 70 nonnegative 16 bit counts")
        delta = v.astype(np.int64)
        u = delta.reshape(7, 10).sum(1).astype(float)
        j = self.index
        last = self.last + u - self.ring[j % 5]
        total = self.total + u
        a = self.weights[j]
        scalar = np.array([total.sum(), last.sum(), u.sum()])
        features = scalar if len(a) == 4 else np.concatenate((scalar, total, last, u))
        prediction = float(np.log1p(features) @ a[:-1] + a[-1])
        if not np.isfinite(prediction):
            raise ArithmeticError("nonfinite progress")
        p = max(self.progress, min(1.0, prediction))
        k = min(7, int(8 * p))
        closed = []
        while self.frame < k:
            closed.append(self.partial.copy())
            self.partial.fill(0)
            self.frame += 1
        self.partial += delta
        self.ring[j % 5] = u
        self.last = last
        self.total = total
        self.progress = p
        self.index += 1
        if self.index == 140:
            closed.append(self.partial.copy())
            closed.extend(np.zeros_like(self.partial) for _ in range(7 - self.frame))
            self.closed = True
        return closed


class SpikeClassifier:
    """Call push once per bin including silence. Fixed weights throughout the stream."""

    def __init__(self, clock, net, center, scale):
        self.clock = ProgressStream(clock)
        self.net = net
        self.center = torch.as_tensor(center).to(net.head.weight).detach().clone()
        self.scale = torch.as_tensor(scale).to(net.head.weight).detach().clone()
        if (
            net.blocks[0].in_features != 70
            or self.center.shape != (70,)
            or self.scale.shape != (70,)
            or not self.center.isfinite().all()
            or not self.scale.isfinite().all()
            or not (self.scale > 0).all()
        ):
            raise ValueError("incompatible normalization")
        self.states = None
        self.messages = []

    @torch.no_grad()
    def push(self, counts):
        frames = self.clock.push(counts)
        if frames:
            raw = torch.as_tensor(np.stack(frames)).to(self.center)
            x = (raw.log1p() - self.center) / self.scale
            traces = self.net.stream(x[None], self.states)
            self.states = tuple(t.state for t in traces)
            self.messages.append(traces[-1].message)
        if self.clock.closed:
            return self.net.head(torch.cat(self.messages, 1).flatten(1))
        return None
