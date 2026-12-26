"""Control variables are indexed only by observable nodes. Continuation is fixed before the next bit."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix
from debit import PRICES
from rebalance_price import ROUTES
from resource_opt import require

MODES = ("shared", "initial", "adaptive")
PRICE = np.array(PRICES)


class Domain:
    def __init__(self, mode):
        require(mode in MODES, "observations")
        self.mode = mode
        widths = np.array({"shared": [1]*4, "initial": [2]*4, "adaptive": [2, 4, 8, 16]}[mode])
        nodes = np.cumsum(widths)-widths
        self.size = int(sum(widths))
        self.address = nodes+ROUTES//(2**np.arange(1, 5)//widths)
        d = self.size*6
        self.dimension = d
        eye = np.eye(d).reshape(self.size, 6, d)
        low, high = np.zeros(d), np.ones(d)
        low[5:6*widths[0]:6] = 1.
        self.low, self.high = low, high
        valid = {}
        def add(vector, b=0.):
            valid[tuple(vector)] = b
        for path in np.unique(self.address, axis=0):
            root = eye[path[0], 4]
            total = eye[path, :4].sum(0)
            for allocation in total:
                add(allocation+root, 1.)
            add(PRICE @ total+15.*root, 15.)
            for t, node in enumerate(path):
                a, fraction, live = eye[node, :4], eye[node, 4], eye[node, 5]
                for head in a:
                    add(head-live)
                add(fraction-live)
                if t:
                    parent = eye[path[t-1], 5]
                    add(live-parent)
                    add(fraction-root)
                    add(root+live-fraction, 1.)
        for t in range(1, 4):
            for node in np.unique(self.address[:, t-1]):
                child = np.unique(self.address[self.address[:, t-1] == node, t])
                for v in child[1:]:
                    diff = eye[child[0], 5]-eye[v, 5]
                    add(diff)
                    add(-diff)
        self.a = np.array(list(valid))
        self.b = np.array(list(valid.values()))

    def parse(self, x):
        require(x.shape == (self.dimension,) and np.isfinite(x).all(), "controls")
        return x.reshape(-1, 6)[self.address]

    def validate(self, x, eps=1.e-10):
        z = self.parse(x)
        require(max((self.a @ x-self.b).max(), (self.low-x).max(), (x-self.high).max(),
                    abs(z[:, :, 5]-np.rint(z[:, :, 5])).max()) < eps, "budget or stopping")
        return z

    def recover(self, point):
        z = point.reshape(-1, 6).clip(0., 1.)
        z[:, 5] = np.rint(z[:, 5])
        # The same fraction of the original strategy follows every live descendant.
        for j in np.unique(self.address[:, 0]):
            paths = self.address[self.address[:, 0] == j]
            active = np.unique(paths)
            z[active, 4] = z[j, 4]*z[active, 5]
            z[active, :4] *= z[active, 5:6]
            amounts = z[paths, :4].sum(1)
            worst = max(amounts.max(), (amounts @ PRICE).max()/15.)
            if worst > 1.-z[j, 4]:
                z[active, :4] *= (1.-z[j, 4])/worst
        self.validate(z.ravel())
        return z.ravel()

    def original(self, end=3):
        z = np.zeros((self.size, 6))
        z[self.address[:, :end+1], 4:6] = 1.
        return z.ravel()

    def pack(self, slope):
        g = np.zeros((len(slope), self.size, 6))
        g[np.arange(len(g))[:, None], self.address] = slope
        return g.reshape(len(g), -1)

    def price(self, gradients, intercepts, ref):
        """Mixed integer master with one epigraph per observed complete evaluator history."""
        m = 16
        d = self.dimension
        cuts = np.concatenate(gradients)
        scale = 1.e4
        g = np.vstack((np.pad(self.a, ((0, 0), (0, m))),
                       np.column_stack((cuts*scale, -np.tile(np.eye(m), (len(gradients), 1))))))
        b = np.r_[self.b, (np.tile(ref, len(gradients))-np.concatenate(intercepts))*scale]
        lower = np.r_[self.low, np.full(m, -np.inf)]
        upper = np.r_[self.high, np.full(m, np.inf)]
        integer = np.zeros(d+m, int)
        integer[5:d:6] = 1
        model = milp(np.r_[np.zeros(d), np.ones(m)], integrality=integer, bounds=Bounds(lower, upper),
                     constraints=LinearConstraint(csr_matrix(g), -np.inf, b),
                     options=dict(mip_rel_gap=1.e-8, time_limit=30.))
        require(model.x is not None and model.status in (0, 1), "outer approximation")
        x = self.recover(model.x[:d])
        lower = float(ref.sum()+model.mip_dual_bound/scale)
        return x, lower, int(model.mip_node_count)
