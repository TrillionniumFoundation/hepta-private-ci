"""Enumerate stopping by initial group; certify linearized bounds using feasible dual weights."""
import numpy as np
from scipy.optimize import linprog
from exit_tree import rules
from rebalance_domain import Domain, PRICE
from resource_opt import require

SCALE = 1.e5


class Branch:
    def __init__(self, path, dates):
        selected = np.arange(4) <= np.asarray(dates)[:, None]
        active, ids = np.unique(path[selected], return_inverse=True)
        self.active = active
        n, m = len(active), len(path)
        self.columns = np.r_[np.array([6*node+np.arange(4) for node in active]).ravel()]
        self.old = active*6+4
        self.live = self.old+1
        self.ids = np.full((m, 4), -1, int)
        self.ids[selected] = ids
        size = 1+4*n
        self.m = m
        self.bound = -np.inf
        # y0 is the inherited neural fraction. Date increments consume the rest of the same budget.
        plans = np.eye(size)[1:].reshape(n, 4, size)
        limits = []
        for row in np.unique(self.ids, axis=0):
            alloc = plans[row[row >= 0]].sum(0)
            alloc[:, 0] = 1.
            budget = PRICE @ alloc
            budget[0] = 15.
            limits.append(np.vstack((alloc, budget/15.)))
        self.capacity = np.vstack(limits)
        self.objective = np.r_[np.zeros(size), np.ones(m)]

    def solve(self, slope, intercept, ref):
        n, m = len(slope), self.m
        lines = np.concatenate((slope[:, :, self.old].sum(2, keepdims=True), slope[:, :, self.columns]), 2)
        offset = intercept+slope[:, :, self.live].sum(2)-ref
        rows = np.column_stack((SCALE*lines.reshape(n*m, -1), -np.tile(np.eye(m), (n, 1))))
        lhs = np.vstack((np.pad(self.capacity, ((0, 0), (0, m))), rows))
        rhs = np.r_[np.ones(len(self.capacity)), -SCALE*offset.ravel()]
        bounds = [(0., 1.)]*self.capacity.shape[1]+[(None, None)]*m
        r = linprog(self.objective, A_ub=lhs, b_ub=rhs, bounds=bounds, method="highs-ds",
                    options=dict(primal_feasibility_tolerance=1.e-9, dual_feasibility_tolerance=1.e-9))
        require(r.success, "branch LP")
        # Any positive weights normalized within a leaf plus nonnegative capacity prices are admissible.
        dual = (-r.ineqlin.marginals).clip(0.)
        weights = dual[len(self.capacity):].reshape(n, m)
        require(weights.sum(0).min() > 0., "epigraph")
        weights /= weights.sum(0)
        fee = dual[:len(self.capacity)]/SCALE
        reduced = np.einsum("ij,ijk->k", weights, lines)+fee @ self.capacity
        lower = ref.sum()+(weights*offset).sum()-fee.sum()+np.minimum(reduced, 0.).sum()
        proposed = ref.sum()+r.fun/SCALE
        require(abs(lower-proposed) < 1.e-8, "checked support bound")
        self.bound = max(self.bound, float(lower))
        self.x = r.x[:-m]
        return abs(lower-proposed)

    def apply(self, x):
        x[self.live] = 1.
        x[self.old] = self.x[0]
        x[self.columns] = self.x[1:]


class Master:
    def __init__(self, mode):
        self.domain = d = Domain(mode)
        self.groups = []
        for root in np.unique(d.address[:, 0]):
            mask = d.address[:, 0] == root
            path = d.address[mask]
            if mode == "adaptive":
                stops = [np.repeat(t, 2) for t in rules()]
            else:
                stops = [np.full(len(path), t) for t in range(4)]
            self.groups.append((mask, [Branch(path, t) for t in stops]))
        self.slopes, self.intercepts, self.calls, self.error = [], [], 0, 0.
        self.upper = np.full(len(self.groups), np.inf)
        self.best = np.zeros(d.dimension)

    def cut(self, x, value, grad):
        if not self.slopes:
            self.reference = value.copy()
        plane = self.domain.pack(grad)
        self.slopes.append(plane)
        self.intercepts.append(value-plane @ x)

    def candidate(self, x, value, gap):
        # Viewer laws are independent across recordings. A bound for each group is supplied by
        # the group's primal plus the nonnegative full primal-dual gap.
        for i, (mask, _) in enumerate(self.groups):
            cost = float(value[mask].sum()+gap)
            if cost < self.upper[i]:
                self.upper[i] = cost
                index = np.unique(self.domain.address[mask])
                self.best.reshape(-1, 6)[index] = x.reshape(-1, 6)[index]

    def price(self):
        slopes = np.stack(self.slopes)
        intercepts = np.stack(self.intercepts)
        x = self.best.copy()
        bounds = []
        count = 0
        for i, (mask, menu) in enumerate(self.groups):
            s, h, r = slopes[:, mask], intercepts[:, mask], self.reference[mask]
            for branch in menu:
                if branch.bound < self.upper[i]-1.e-11:
                    self.error = max(self.error, branch.solve(s, h, r))
                    self.calls += 1
                    count += 1
            selected = min(menu, key=lambda v: v.bound)
            bounds.append(selected.bound)
            if selected.bound < self.upper[i]-1.e-11:
                x.reshape(-1, 6)[np.unique(self.domain.address[mask])] = 0.
                selected.apply(x)
        lower, upper = sum(bounds), self.upper.sum()
        require(lower <= upper+1.e-9, "global bounds")
        return self.domain.recover(x), float(lower), float(upper), count
