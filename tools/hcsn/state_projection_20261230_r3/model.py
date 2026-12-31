"""Fixed 12-case grid definitions; exact-step probabilities, never Euler paths."""
from fractions import Fraction
import math
import numpy as np
import mpmath as mp

from .primitive import (FirstPassage, RESET, REFRACTORY, TMAX,
                        fraction_interval, float_bounds, probability_interval)

DENOMINATOR = 1 << 48
RADIUS = Fraction(4)
GRIDS = {"coarse": (32, 4, Fraction(1, 50)), "fine": (64, 8, Fraction(1, 100))}
ANCHORS = (Fraction(1, 4), Fraction(9, 20), RESET, Fraction(5, 4))


def dyadic(value):
    return Fraction.from_float(float(value))


def outward(value, upward):
    number = float(value)
    if not math.isfinite(number):
        raise ArithmeticError("Nonfinite rational display")
    if (upward and dyadic(number) < value) or (not upward and dyadic(number) > value):
        number = math.nextafter(number, math.inf if upward else -math.inf)
    return number


class GridModel:
    def __init__(self, mu, grid, gaussian, budget, record):
        if grid not in GRIDS:
            raise ValueError("Only the two frozen grids")
        base, self.L, self.tolerance = GRIDS[grid]
        self.x = sorted(set([(2*i+1)*RADIUS/(2*base) for i in range(base)]+list(ANCHORS)))
        self.A, self.dt = len(self.x), REFRACTORY/self.L
        self.N = int(TMAX/self.dt)
        assert self.N*self.dt == TMAX
        self.m, self.tail, self.r0 = self.A+self.L+1, self.A+self.L, self.A
        self.a_index = self.x.index(RESET)
        self.edges = [Fraction(0)]+[(a+b)/2 for a,b in zip(self.x,self.x[1:])]+[RADIUS]
        self.fp = FirstPassage(mu, gaussian, budget)
        self.gaussian, self.budget, self.record = gaussian, budget, record
        self.mu, self.grid = mu, grid
        self.p_low = np.full((self.m,self.m), np.nan, dtype="<f8")
        self.p_high = np.full_like(self.p_low, np.nan)
        self.counts = np.zeros((self.m,self.m), dtype="<u8")
        self.v_low = np.full((self.N+1,self.m), np.nan, dtype="<f8")
        self.v_high = np.full_like(self.v_low, np.nan)
        self.edge_low = np.full((self.N+1,self.A+1), np.nan, dtype="<f8")
        self.edge_high = np.full_like(self.edge_low, np.nan)
        self.v_low[0], self.v_high[0] = 0., 0.
        self.edge_low[0], self.edge_high[0] = 0., 0.
        self.record.update(status="initialized", mu=str(mu), grid=grid, A=self.A, L=self.L,
            dimension=self.m, dt=str(self.dt), N=self.N, tolerance=str(self.tolerance),
            activity_nodes=[str(x) for x in self.x], activity_edges=[str(x) for x in self.edges],
            matrix_rows_completed=0, reference_times_completed=0, partial_row=None)

    def _store_row(self, index, intervals):
        lower, upper = zip(*(float_bounds(value) for value in intervals))
        if any(not math.isfinite(x) for x in lower+upper):
            raise ArithmeticError("Finite probability bounds required")
        if any(lo < 0 or hi > 1 or lo > hi for lo,hi in zip(lower,upper)):
            raise ArithmeticError("Invalid probability bounds")
        if sum(map(dyadic,lower)) > 1 or sum(map(dyadic,upper)) < 1:
            raise ArithmeticError("Probability intervals fail mass containment")
        self.p_low[index], self.p_high[index] = lower, upper
        integers = [int(dyadic(lo)*DENOMINATOR) if j != self.tail else 0
                    for j,lo in enumerate(lower)]
        integers[self.tail] = DENOMINATOR-sum(integers)
        if min(integers) < 0 or sum(integers) != DENOMINATOR:
            raise ArithmeticError("Exact dyadic row normalization failed")
        self.counts[index] = integers
        self.record["matrix_rows_completed"] += 1

    def build_matrix(self):
        t, drift = fraction_interval(self.dt), self.fp.drift
        scale = self.fp.sigma*mp.iv.sqrt(t)
        for i, distance in enumerate(self.x):
            partial = {"index": i, "positive_boundaries": [], "image_boundaries": []}
            self.record["partial_row"] = partial
            with self.budget.scope("matrix_row", grid=self.grid, mu=str(self.mu), row=i):
                x = fraction_interval(distance)
                positive, image = [], []
                for edge in self.edges:
                    y = fraction_interval(edge)
                    value = self.gaussian.cdf((y-x-drift*t)/scale)
                    positive.append(value)
                    partial["positive_boundaries"].append(list(float_bounds(value)))
                    value = self.gaussian.cdf((y+x-drift*t)/scale)
                    image.append(value)
                    partial["image_boundaries"].append(list(float_bounds(value)))
                factor = mp.iv.exp(-2*drift*x/self.fp.sigma**2)
                intervals = [mp.iv.mpf(0) for _ in range(self.m)]
                for j in range(self.A):
                    intervals[j] = probability_interval(positive[j+1]-positive[j]
                                             -factor*(image[j+1]-image[j]))
                intervals[self.r0] = probability_interval(positive[0]+factor*(1-image[0]))
                intervals[self.tail] = probability_interval((1-positive[-1])-factor*(1-image[-1]))
                self._store_row(i, intervals)
        for j in range(self.L):
            with self.budget.scope("matrix_age_row", grid=self.grid, age=j):
                row = [mp.iv.mpf(0) for _ in range(self.m)]
                row[self.r0+j+1 if j+1 < self.L else self.a_index] = mp.iv.mpf(1)
                self._store_row(self.r0+j, row)
        row = [mp.iv.mpf(0) for _ in range(self.m)]
        row[self.tail] = mp.iv.mpf(1)
        self._store_row(self.tail, row)
        self.record["partial_row"] = None

    def build_reference(self):
        for n in range(1, self.N+1):
            partial = {"time_index": n, "node_values_completed": 0, "edges_completed": 0}
            self.record["partial_reference"] = partial
            with self.budget.scope("reference_time", grid=self.grid, mu=str(self.mu), n=n):
                duration = n*self.dt
                for i, point in enumerate(self.x):
                    lo, hi = float_bounds(self.fp.value(point, duration))
                    self.v_low[n,i], self.v_high[n,i] = lo, hi
                    partial["node_values_completed"] += 1
                for j in range(self.L):
                    previous = max(0, n-self.L+j)
                    self.v_low[n,self.A+j] = self.v_low[previous,self.a_index]
                    self.v_high[n,self.A+j] = self.v_high[previous,self.a_index]
                self.v_low[n,self.tail] = self.v_high[n,self.tail] = 0.
                for i, point in enumerate(self.edges):
                    lo, hi = float_bounds(self.fp.value(point, duration, boundary_limit=(point == 0)))
                    self.edge_low[n,i], self.edge_high[n,i] = lo, hi
                    partial["edges_completed"] += 1
                self.record["reference_times_completed"] += 1
        self.record["partial_reference"] = None

    def complete(self):
        with self.budget.scope("model_complete", grid=self.grid, mu=str(self.mu)):
            arrays = (self.p_low, self.p_high, self.v_low, self.v_high,
                      self.edge_low, self.edge_high)
            if not all(np.isfinite(a).all() for a in arrays):
                raise ArithmeticError("Incomplete or nonfinite model table")
            self.matrix = self.counts.astype(np.float64)*2.**-48
            self.reward_counts = self.counts[:,self.r0].copy()
            self.reward = self.reward_counts.astype(np.float64)*2.**-48
            if any(dyadic(x)*DENOMINATOR != int(n)
                   for x,n in zip(self.matrix.flat,self.counts.flat)):
                raise ArithmeticError("Dyadic to binary64 conversion not exact")
            self.epsilon_p = max(
                2*sum(dyadic(self.p_high[i,j])-Fraction(int(self.counts[i,j]),DENOMINATOR)
                      for j in range(self.m) if j != self.tail)
                for i in range(self.m))
            self.epsilon_r = max(dyadic(self.p_high[i,self.r0])
                    -Fraction(int(self.reward_counts[i]),DENOMINATOR) for i in range(self.m))
            if self.epsilon_p < 0 or self.epsilon_r < 0:
                raise ArithmeticError("Negative coefficient-error bound")
            self.sparse = [[(j,int(v)) for j,v in enumerate(row) if v]
                           for row in self.counts]
            self.record.update(status="completed", epsilon_p_fraction=str(self.epsilon_p),
                epsilon_r_fraction=str(self.epsilon_r),
                epsilon_p_upper=outward(self.epsilon_p,True),
                epsilon_r_upper=outward(self.epsilon_r,True),
                matrix_integer_denominator=DENOMINATOR,
                matrix_nonzeros=sum(map(len,self.sparse)),
                matrix_integer_bytes=int(self.counts.nbytes),
                matrix_float_bytes=int(self.matrix.nbytes),
                single_state_float_bytes=self.m*8,
                saved_model_array_bytes=sum(int(a.nbytes) for a in arrays)
                    +int(self.counts.nbytes+self.matrix.nbytes+self.reward.nbytes),
                live_model_numeric_array_bytes=sum(int(a.nbytes) for a in arrays)
                    +int(self.counts.nbytes+self.matrix.nbytes+self.reward.nbytes+self.reward_counts.nbytes),
                floating_dense_dot_terms_per_step=self.m*self.m+self.m,
                storage_note="Dense arrays; Python sparse rows, interval caches and integers additionally enter peak RSS",
                exact_integer_row_sums=all(sum(map(int,row))==DENOMINATOR for row in self.counts),
                reference_is_untruncated_process=True)

    def build_backward(self):
        """A separate binary64 backward recurrence shared by the two initial laws."""
        self.backward = np.full((self.N+1,self.m),np.nan,dtype="<f8")
        self.backward[0] = 0.
        self.backward_error = [Fraction(0)]
        unit, underflow = Fraction(1,1<<53), Fraction(4*self.m+8,1<<1074)
        gamma = (2*self.m+3)*unit/(1-(2*self.m+3)*unit)
        self.record.update(backward_steps_completed=0,backward_dense_dot_terms=0)
        for n in range(1,self.N+1):
            with self.budget.scope("backward_step",grid=self.grid,mu=str(self.mu),n=n):
                old = self.backward[n-1]
                self.backward[n] = self.matrix@old+self.reward
                if not np.isfinite(self.backward[n]).all() or np.min(self.backward[n])<0:
                    raise ArithmeticError("Invalid backward floating value")
                eta = gamma*(max(map(dyadic,abs(old)))+max(map(dyadic,abs(self.reward))))+underflow
                self.backward_error.append(self.backward_error[-1]+eta)
                self.record["backward_steps_completed"] = n
                self.record["backward_dense_dot_terms"] += self.m*self.m+self.m
        self.record["backward_state_bytes"] = int(self.backward.nbytes)

    def build(self):
        self.record["status"] = "building_matrix"
        self.build_matrix()
        self.record["status"] = "building_reference"
        self.build_reference()
        self.complete()
        self.record["status"] = "building_backward"
        self.build_backward()
        self.record["status"] = "completed"

    def initial(self, kind):
        numerators = [0]*self.m
        if kind == "fresh":
            numerators[self.x.index(Fraction(9,20))] = 4
        elif kind == "mixed":
            numerators[self.x.index(Fraction(1,4))] = 2
            numerators[self.x.index(Fraction(5,4))] = 1
            age_index = int(Fraction(1,10)/self.dt)
            if age_index*self.dt != Fraction(1,10):
                raise ArithmeticError("Mixed initial atom is not an age node")
            numerators[self.A+age_index] = 1
        else:
            raise ValueError("Only two frozen initial distributions")
        return numerators, 4

    def saved_arrays(self):
        result = dict(probability_low=self.p_low, probability_high=self.p_high,
            probability_counts=self.counts, reference_low=self.v_low, reference_high=self.v_high,
            edge_low=self.edge_low, edge_high=self.edge_high)
        if hasattr(self,"matrix"):
            result.update(probabilities=self.matrix,rewards=self.reward)
        if hasattr(self,"backward"):
            result["backward_values"] = self.backward
        return result
