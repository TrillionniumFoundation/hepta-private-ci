"""Audited event counters, enabled only while scoring the chosen test state."""
_OBSERVER = None


class Events:
    def __init__(self, tag):
        self.enabled = tag == "lif"
        self.calls = 0
        self.windows = [0]*N
        self.cells = np.zeros((N,D), dtype=np.int64)
        self.quarters = np.zeros((N,4), dtype=np.int64)
        self.repeats = np.zeros(N, dtype=np.int64)

    def __enter__(self):
        global _OBSERVER
        assert _OBSERVER is None
        if self.enabled:
            _OBSERVER = self
        return self

    def __exit__(self, *args):
        global _OBSERVER
        _OBSERVER = None

    def observe(self, wire):
        # Host copies are outside optimization time, no extra CUDA reduction scratch.
        x = wire.detach().cpu().numpy()
        if x.shape[1:] != (T,D) or not ((x == 0) | (x == 1)).all():
            raise ValueError("invalid spike")
        i = self.calls % N
        self.calls += 1
        self.windows[i] += len(x)
        self.cells[i] += x.sum((0,1),dtype=np.int64)
        self.quarters[i] += x.reshape(len(x),4,T//4,D).sum((0,2,3),dtype=np.int64)
        self.repeats[i] += (x[:,1:]*x[:,:-1]).sum(dtype=np.int64)

    def record(self):
        if not self.enabled:
            return {}
        if self.windows != [435]*N or not np.array_equal(self.cells.sum(1), self.quarters.sum(1)):
            raise ValueError("spike denominator")
        total = self.windows[0]*T*D
        return dict(events=dict(per_layer=total, by_quarter=self.quarters.tolist(),
            adjacent=self.repeats.tolist(), silent=(self.cells==0).sum(1).tolist(),
            rates=(self.cells.sum(1)/total).tolist()))


def transmit(tag, drive, recurrent, table):
    if tag != "lif":
        return Boundary.apply(drive, recurrent, table)
    z = cuda_lif.LIF.apply(drive, recurrent)
    if _OBSERVER is not None:
        _OBSERVER.observe(z)
    return z
