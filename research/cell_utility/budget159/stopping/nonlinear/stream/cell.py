"""Frozen binary projection, terminal-only updates and deletion by contribution group."""
import numpy as np


def need(ok):
    if not ok:
        raise ValueError("invalid stream transition")


def moments(a, y, q):
    return a.T@a, a.T@np.eye(q)[y]


def solve(gram, cross):
    return np.linalg.solve(gram+4*np.eye(len(gram)), cross)


def quantized(b):
    need(np.isfinite(b).all() and np.max(np.abs(b)) <= 8)
    return np.rint(b*(1<<24)).astype("<i8")


class Cell:
    """No access to simulator rewards or labels while making predictions."""

    def __init__(self, base_x, base_y, q, u, memory):
        self.u = u.copy()
        self.memory = memory
        self.q = q
        self.base_g, self.base_b = moments(base_x, base_y, q)
        self.g, self.b = self.base_g.copy(), self.base_b.copy()
        self.beta = solve(self.g, self.b)
        self.inv = np.linalg.inv(self.g+4*np.eye(len(self.g)))
        self.rls = self.beta.copy()
        self.old = quantized(self.beta)
        self.active = None
        self.seen = set()
        self.banned = set()
        self.contributions = {}
        self.pending = []
        self.last = None

    def begin(self, key, allow):
        need(self.active is None and type(key) is tuple and len(key)==2)
        need(all(type(n) is int and n >= 0 for n in key) and type(allow) is bool)
        need(key not in self.seen and (not allow or key[0] not in self.banned))
        self.active = key
        self.allow = allow
        self.last = np.zeros(65, dtype=np.uint8)
        self.num = 0
        self.current = quantized(self.beta)
        self.pending = []

    def predict(self, x):
        need(self.active is not None and x.dtype == np.uint8 and x.shape == (65,))
        need(x.max() <= 1 and x[-1] == 1)
        h = np.maximum(0, x@self.u)
        need(np.all((h==0)|(h==1)))
        row = np.concatenate([x, self.last, h] if self.memory else [x,h]).astype(np.int64)
        outcomes = []
        for b in (self.old, self.current):
            values = row@b
            need(np.max(np.abs(values)) <= 8*(1<<24))
            outcomes.append(int(np.argmax(values)))
        self.num += 1
        if self.allow:
            self.pending.append(row)
        if self.memory:
            self.last = x.copy()
        return tuple(outcomes)

    def settle(self, key, success, labels=None):
        need(self.active is not None and self.active == key and self.num > 0 and type(success) is bool)
        permitted = self.allow and success
        need(permitted == (labels is not None))
        errors = None
        if permitted:
            need(isinstance(labels,np.ndarray) and np.issubdtype(labels.dtype,np.integer))
            need(labels.shape==(self.num,) and labels.min()>=0 and labels.max()<self.q)
            z = np.array(self.pending,dtype=float)
            delta_g, delta_b = moments(z, labels, self.q)
            g, b = self.g+delta_g, self.b+delta_b
            beta = solve(g, b)
            # Compare a genuinely recursive inverse and readout, without resetting to the direct fit.
            v = z@self.inv
            gain = np.linalg.solve(np.eye(len(z))+v@z.T, v).T
            inv = self.inv-gain@v
            rls = self.rls+gain@(np.eye(self.q)[labels]-z@self.rls)
            errors = (float(np.max(np.abs(beta-rls))),
                      int(np.count_nonzero(quantized(beta)!=quantized(rls))))
            self.g, self.b, self.beta = g, b, beta
            self.inv, self.rls = (inv+inv.T)/2, rls
            task = key[0]
            if task in self.contributions:
                a, c = self.contributions[task]
                delta_g += a
                delta_b += c
            self.contributions[task] = (delta_g, delta_b)
        self.seen.add(key)
        self.active = self.last = self.current = None
        self.pending.clear()
        self.num = 0
        return errors

    def withdraw(self, task):
        need(self.active is None and task in self.contributions)
        dg, db = self.contributions.pop(task)
        self.g -= dg
        self.b -= db
        self.beta = solve(self.g, self.b)
        self.inv = np.linalg.inv(self.g+4*np.eye(len(self.g)))
        self.rls = self.beta.copy()
        self.banned.add(task)
