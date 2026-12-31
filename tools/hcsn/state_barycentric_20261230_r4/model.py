"""Positive hat projection with exact-step killed Brownian transitions."""
from fractions import Fraction as F
import numpy as np
import mpmath as mp

from ..state_projection_20261230_r3.model import (
    GridModel as OldGridModel, DENOMINATOR, dyadic, outward, ANCHORS)
from .primitive import (Ranges, fraction_interval, float_bounds, nonnegative,
    probability_interval, ends, RESET, REFRACTORY, TMAX)

RADIUS = F(4)
GRIDS = {"coarse": (32,4,F(1,50)), "fine": (64,8,F(1,100))}


class GridModel(OldGridModel):
    """Reuse only audited row storage, initial atoms, and backward arithmetic."""

    def __init__(self, mu, grid, gaussian, budget, record):
        if grid not in GRIDS:
            raise ValueError("Only the frozen paired grids")
        base, self.L, self.tolerance = GRIDS[grid]
        self.x = sorted(set([(2*i+1)*RADIUS/(2*base) for i in range(base)]
                            +list(ANCHORS)+[RADIUS]))
        self.A, self.dt = len(self.x), REFRACTORY/self.L
        self.N = int(TMAX/self.dt)
        if self.N*self.dt != TMAX or self.L < 2:
            raise ValueError("Frozen aligned positive time grid")
        self.m, self.tail, self.r0 = self.A+self.L+1, self.A+self.L, self.A
        self.a_index = self.x.index(RESET)
        self.nodes = [F(0)]+self.x
        self.ranges = Ranges(mu,gaussian,budget)
        self.gaussian, self.budget, self.record = gaussian,budget,record
        self.mu,self.grid = mu,grid
        self.p_low = np.full((self.m,self.m),np.nan,dtype="<f8")
        self.p_high = np.full_like(self.p_low,np.nan)
        self.counts = np.zeros((self.m,self.m),dtype="<u8")
        self.moment_low = np.full((3,self.A,self.A),np.nan,dtype="<f8")
        self.moment_high = np.full_like(self.moment_low,np.nan)
        self.lambda_low = np.full(self.A,np.nan,dtype="<f8")
        self.lambda_high = np.full_like(self.lambda_low,np.nan)
        self.variance_low = np.full((self.A,self.A-1),np.nan,dtype="<f8")
        self.variance_high = np.full_like(self.variance_low,np.nan)
        self.hit_low = np.full(self.A,np.nan,dtype="<f8")
        self.hit_high = np.full_like(self.hit_low,np.nan)
        self.hit_moment_low = np.full_like(self.hit_low,np.nan)
        self.hit_moment_high = np.full_like(self.hit_low,np.nan)
        self.first_upper = np.full(self.N,np.nan,dtype="<f8")
        self.curvature_upper = np.full((self.N,self.A-1),np.nan,dtype="<f8")
        self.age_upper = np.full(self.N,np.nan,dtype="<f8")
        self.first_upper[0] = self.curvature_upper[0] = self.age_upper[0] = 0.
        record.update(status="initialized",mu=str(mu),grid=grid,A=self.A,L=self.L,
            dimension=self.m,dt=str(self.dt),N=self.N,tolerance=str(self.tolerance),
            activity_nodes=[str(x) for x in self.x],positive_minimum=str(self.x[0]),
            real_active_R_node=True,matrix_rows_completed=0,partial_row=None,
            curvature_times_completed=0,partial_curvature=None)

    def build_matrix(self):
        t = fraction_interval(self.dt)
        drift, sigma = self.ranges.drift, self.ranges.sigma
        scale = sigma*mp.iv.sqrt(t)
        for i, distance in enumerate(self.x):
            partial = {"index":i,"endpoints_completed":0,"moments_completed":0}
            self.record["partial_row"] = partial
            with self.budget.scope("matrix_row",grid=self.grid,mu=str(self.mu),row=i):
                x = fraction_interval(distance)
                means = x+drift*t, -x+drift*t
                factor = mp.iv.exp(-2*drift*x/sigma**2)
                positive,image = [],[]
                for edge in self.nodes:
                    positive.append(self.ranges.endpoint(edge,means[0],scale))
                    image.append(self.ranges.endpoint(edge,means[1],scale))
                    partial["endpoints_completed"] += 1
                intervals = [mp.iv.mpf(0) for _ in range(self.m)]
                for j,(left,right) in enumerate(zip(self.nodes,self.nodes[1:])):
                    h0,h1,h2 = self.ranges.moments(left,right,means,scale,factor,
                        (positive[j],positive[j+1]),(image[j],image[j+1]))
                    for power,value in enumerate((h0,h1,h2)):
                        self.moment_low[power,i,j],self.moment_high[power,i,j] = float_bounds(value)
                    l,r = fraction_interval(left),fraction_interval(right)
                    if j == 0:
                        intervals[0] += h0
                        weight = nonnegative(r*h0-h1,r*h0)
                        self.lambda_low[i],self.lambda_high[i] = float_bounds(weight)
                    else:
                        width = r-l
                        wl = nonnegative((r*h0-h1)/width,h0)
                        wr = nonnegative((h1-l*h0)/width,h0)
                        check_mass = wl+wr-h0
                        check_mean = l*wl+r*wr-h1
                        if not ends(check_mass)[0] <= 0 <= ends(check_mass)[1] or not ends(check_mean)[0] <= 0 <= ends(check_mean)[1]:
                            raise ArithmeticError("Hat moment identity not enclosed")
                        intervals[j-1] += wl
                        intervals[j] += wr
                        weight = nonnegative(-h2+(l+r)*h1-l*r*h0,width*width*h0/4)
                        self.variance_low[i,j-1],self.variance_high[i,j-1] = float_bounds(weight)
                    partial["moments_completed"] += 1
                A = positive[0]["cdf"]
                B = factor*(1-image[0]["cdf"])
                hit,hit_moment,w0,w1 = self.ranges.hit_moment(distance,self.dt,A,B,positive[0]["density"])
                self.hit_low[i],self.hit_high[i] = float_bounds(hit)
                self.hit_moment_low[i],self.hit_moment_high[i] = float_bounds(hit_moment)
                intervals[self.r0],intervals[self.r0+1] = w0,w1
                intervals[self.tail] = probability_interval(
                    (1-positive[-1]["cdf"])-factor*(1-image[-1]["cdf"]))
                self._store_row(i,[probability_interval(v) for v in intervals])
        for j in range(self.L):
            with self.budget.scope("matrix_age_row",grid=self.grid,age=j):
                row = [mp.iv.mpf(0) for _ in range(self.m)]
                row[self.r0+j+1 if j+1<self.L else self.a_index] = mp.iv.mpf(1)
                self._store_row(self.r0+j,row)
        row = [mp.iv.mpf(0) for _ in range(self.m)]
        row[self.tail] = mp.iv.mpf(1)
        self._store_row(self.tail,row)
        self.record["partial_row"] = None

    def complete(self):
        with self.budget.scope("matrix_complete",grid=self.grid,mu=str(self.mu)):
            arrays = (self.p_low,self.p_high,self.moment_low,self.moment_high,
                self.lambda_low,self.lambda_high,self.variance_low,self.variance_high,
                self.hit_low,self.hit_high,self.hit_moment_low,self.hit_moment_high)
            if not all(np.isfinite(a).all() for a in arrays):
                raise ArithmeticError("Incomplete or nonfinite matrix/moment table")
            self.matrix = self.counts.astype(np.float64)*2.**-48
            self.reward_counts = np.zeros(self.m,dtype="<u8")
            self.reward_counts[:self.A] = (self.counts[:self.A,self.r0]
                                          +self.counts[:self.A,self.r0+1])
            if any(int(v)>DENOMINATOR for v in self.reward_counts):
                raise ArithmeticError("Reward exceeds one hit per step")
            self.reward = self.reward_counts.astype(np.float64)*2.**-48
            if any(dyadic(x)*DENOMINATOR!=int(n)
                   for x,n in zip(self.matrix.flat,self.counts.flat)):
                raise ArithmeticError("Non-exact dyadic matrix conversion")
            self.epsilon_p = max(
                2*sum(dyadic(self.p_high[i,j])-F(int(self.counts[i,j]),DENOMINATOR)
                      for j in range(self.m) if j!=self.tail)
                for i in range(self.m))
            self.epsilon_r = max(
                sum(dyadic(self.p_high[i,j])-F(int(self.counts[i,j]),DENOMINATOR)
                    for j in (self.r0,self.r0+1)) for i in range(self.A))
            if self.epsilon_p<0 or self.epsilon_r<0:
                raise ArithmeticError("Negative coefficient bound")
            self.sparse = [[(j,int(v)) for j,v in enumerate(row) if v] for row in self.counts]
            for j in range(self.L):
                i = self.A+j
                destination = i+1 if j+1<self.L else self.a_index
                if self.sparse[i]!=[(destination,DENOMINATOR)] or self.reward_counts[i]:
                    raise ArithmeticError("Age return or reward identity changed")
            if self.sparse[self.tail]!=[(self.tail,DENOMINATOR)] or self.reward_counts[self.tail]:
                raise ArithmeticError("Absorbing tail identity changed")
            self.record.update(epsilon_p_fraction=str(self.epsilon_p),
                epsilon_r_fraction=str(self.epsilon_r),
                epsilon_p_upper=outward(self.epsilon_p,True),
                epsilon_r_upper=outward(self.epsilon_r,True),
                matrix_integer_denominator=DENOMINATOR,
                matrix_nonzeros=sum(map(len,self.sparse)),
                exact_integer_row_sums=all(sum(map(int,row))==DENOMINATOR for row in self.counts),
                hit_reward_columns=[self.r0,self.r0+1],
                zero_age_and_tail_rewards=not bool(np.any(self.reward_counts[self.A:])),
                matrix_integer_bytes=int(self.counts.nbytes),matrix_float_bytes=int(self.matrix.nbytes),
                single_state_float_bytes=8*self.m,
                floating_dense_dot_terms_per_step=self.m*self.m+self.m)

    def build_curvature(self):
        for k in range(1,self.N):
            partial = {"time_index":k,"activity_cells_completed":0,"boundary_completed":False}
            self.record["partial_curvature"] = partial
            with self.budget.scope("curvature_time",grid=self.grid,mu=str(self.mu),k=k):
                duration = k*self.dt
                first,_ = self.ranges.activity(F(0),self.x[0],duration)
                self.first_upper[k] = float_bounds(first)[1]
                partial["boundary_completed"] = True
                for j,(left,right) in enumerate(zip(self.x,self.x[1:])):
                    _,second = self.ranges.activity(left,right,duration)
                    self.curvature_upper[k,j] = float_bounds(second)[1]
                    partial["activity_cells_completed"] += 1
                self.age_upper[k] = float_bounds(self.ranges.age(duration,self.dt))[1]
                self.record["curvature_times_completed"] = k
        if not all(np.isfinite(a).all() and np.min(a)>=0
                   for a in (self.first_upper,self.curvature_upper,self.age_upper)):
            raise ArithmeticError("Incomplete or negative curvature bounds")
        self.record.update(partial_curvature=None,k_zero_defect_exact=True,
                           curvature_times_completed=self.N)

    def build(self):
        self.record["status"] = "building_matrix"
        self.build_matrix()
        self.complete()
        self.record["status"] = "building_curvature"
        self.build_curvature()
        self.record["status"] = "building_backward"
        self.build_backward()
        self.record.update(status="completed",density=self.ranges.receipt(),
            live_array_payload_bytes=sum(int(a.nbytes) for a in self.saved_arrays().values()),
            storage_note="Dense arrays; Python interval caches, integer histories, and logs additionally enter peak RSS")

    def saved_arrays(self):
        names = ("p_low","p_high","counts","moment_low","moment_high","lambda_low","lambda_high",
                 "variance_low","variance_high","hit_low","hit_high","hit_moment_low","hit_moment_high",
                 "first_upper","curvature_upper","age_upper","matrix","reward","reward_counts","backward")
        return {name:getattr(self,name) for name in names if hasattr(self,name)}
