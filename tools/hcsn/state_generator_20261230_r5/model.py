"""Fixed uniform-grid CTMC with one shared six-hit uniformization sequence.

Deterministic refractory time is an argument shift. Upper killing never resets.
"""
from fractions import Fraction as F
import numpy as np
from .arithmetic import (DEN, D, H, RESET, RADIUS, MU_VALUES, DISTANCES,
    GRID_DATA, NUMERIC_GATE, UNIT, TINY, require, real_fraction, floor_scaled,
    dyadic, arithmetic_envelope, exact_float_dot)

HITS = 6


class Cascade:
    def __init__(self, mu, grid, budget, record):
        real_fraction(mu)
        require(mu in MU_VALUES and grid in GRID_DATA, "Frozen drift and grid")
        self.mu, self.grid, self.budget, self.record = mu, grid, budget, record
        settings = GRID_DATA[grid]
        self.delta, self.K = settings["delta"], settings["K"]
        self.N = settings["intervals"]-1
        self.dimension = HITS*self.N+2
        self.success, self.failure = HITS*self.N, HITS*self.N+1
        self.nu = 2*D/self.delta**2
        self.minus = F(1,2)-mu*self.delta/(4*D)
        self.plus = F(1,2)+mu*self.delta/(4*D)
        require(self.N*self.delta == RADIUS-self.delta and self.minus > 0
                and self.plus > 0 and self.minus+self.plus == 1, "Positive rates")
        self.destinations = np.zeros((self.dimension,3),dtype="<i8")
        self.counts = np.zeros((self.dimension,3),dtype="<u8")
        self.powers = np.full((self.K+1,self.dimension),np.nan,dtype="<f8")
        self.initials = {x:self.project_once(x) for x in DISTANCES}
        self.epsilon_p = F(0)
        record.update(status="initialized",mu=mu,grid=grid,delta=self.delta,
            active_nodes=self.N,cascade_blocks=HITS,dimension=self.dimension,
            upper_boundary=RADIUS,lower_exit="reset or final success",
            upper_exit="absorbing failure; never reset",nu=self.nu,
            p_minus=self.minus,p_plus=self.plus,K=self.K,
            generator_rows_completed=0,powers_completed=0,rows=[],
            initial_projections={str(x):r for x,r in self.initials.items()},
            cdf_queries=[],component_counts=[],partial_row=None,
            per_step_projection=False,exact_deterministic_refractory_shift=True)

    def project_once(self,distance):
        real_fraction(distance)
        require(distance in DISTANCES and self.delta <= distance <= RADIUS-self.delta,
                "Frozen positive off-boundary initial/reset anchors")
        coordinate = distance/self.delta
        k = coordinate.numerator//coordinate.denominator
        if coordinate.denominator == 1:
            nodes,ideal = (k-1,k-1),(F(1),F(0))
        else:
            nodes,ideal = (k-1,k),(k+1-coordinate,coordinate-k)
        require(all(0 <= j < self.N for j in nodes)
                and all(p >= 0 for p in ideal) and sum(ideal) == 1,
                "No initial or reset boundary atom")
        first = floor_scaled(ideal[0],DEN)
        counts = (first,DEN-first)
        weights = tuple(F(v,DEN) for v in counts)
        intended = sum((p*(j+1)*self.delta for p,j in zip(ideal,nodes)),F(0))
        stored = sum((p*(j+1)*self.delta for p,j in zip(weights,nodes)),F(0))
        require(intended == distance and min(counts) >= 0,"Hat moment and positivity")
        return dict(nodes=nodes,ideal_weights=ideal,counts=counts,
            stored_weights=weights,epsilon=sum((abs(a-b) for a,b in zip(ideal,weights)),F(0)),
            intended_mean=intended,stored_mean=stored,stored_mean_error=abs(stored-distance))

    def _store_row(self,index,entries):
        self.record["partial_row"] = dict(index=index,phase="exact_entries")
        require(entries and len(entries) <= 3 and sum(entries.values(),F(0)) == 1
                and all(0 <= v <= 1 for v in entries.values()),"Exact row mass")
        ordered = sorted(entries.items())
        count = []
        for j,(_,value) in enumerate(ordered):
            count.append(floor_scaled(value,DEN) if j+1 < len(ordered) else DEN-sum(count))
        require(min(count) >= 0 and sum(count) == DEN,"Dyadic row mass")
        difference = F(0)
        for slot,((destination,ideal),integer) in enumerate(zip(ordered,count)):
            require(0 <= destination < self.dimension,"Destination")
            self.destinations[index,slot],self.counts[index,slot] = destination,integer
            difference += abs(ideal-F(integer,DEN))
        self.epsilon_p = max(self.epsilon_p,difference)
        self.record["rows"].append(dict(index=index,
            destinations=[j for j,_ in ordered],ideal=[p for _,p in ordered],
            stored_counts=count,row_l1_error=difference))
        self.record["generator_rows_completed"] = index+1

    def build(self):
        with self.budget.scope("generator",grid=self.grid,mu=str(self.mu)):
            self.record["status"] = "building_generator"
            reset = self.initials[RESET]
            for block in range(HITS):
                for i in range(self.N):
                    self.budget.tick("generator_row")
                    index,entries = block*self.N+i,{}
                    def add(destination,value):
                        entries[destination] = entries.get(destination,F(0))+value
                    add(block*self.N+i+1 if i+1 < self.N else self.failure,self.plus)
                    if i:
                        add(block*self.N+i-1,self.minus)
                    elif block+1 == HITS:
                        add(self.success,self.minus)
                    else:
                        for j,weight in zip(reset["nodes"],reset["ideal_weights"]):
                            if weight:
                                add((block+1)*self.N+j,self.minus*weight)
                    self._store_row(index,entries)
            for index in (self.success,self.failure):
                self.budget.tick("generator_row")
                self._store_row(index,{index:F(1)})
            self.probabilities = self.counts.astype(np.float64)*2.**-48
            require(all(dyadic(v) == F(int(n),DEN)
                        for v,n in zip(self.probabilities.flat,self.counts.flat)),
                    "Exact dyadic coefficient conversion")
            require(all(sum(map(int,row)) == DEN for row in self.counts),"Stored row mass")
            rplus,rminus = self.nu*self.plus,self.nu*self.minus
            require((rplus-rminus)*self.delta == self.mu
                    and (rplus+rminus)*self.delta**2 == 2*D,"Active generator moments")
            self.record.update(status="generator_completed",partial_row=None,
                epsilon_p=self.epsilon_p,exact_stored_row_mass=True,
                intended_first_moment=self.mu,intended_quadratic_variation=2*D,
                stored_integer_denominator=DEN,
                source_matrix_nonzeros=int(np.count_nonzero(self.counts)),
                three_slot_arithmetic_components=self.dimension,
                sparse_payload_bytes=int(self.destinations.nbytes+self.counts.nbytes
                                         +self.probabilities.nbytes))
        self.powers[0] = 0.
        self.powers[0,self.success] = 1.
        self.record["powers_completed"] = 1
        self.record["status"] = "building_powers"
        for j in range(1,self.K+1):
            with self.budget.scope("power_step",grid=self.grid,mu=str(self.mu),j=j):
                self.budget.tick("power_components",self.dimension)
                previous = self.powers[j-1]
                value = self.probabilities[:,0]*previous[self.destinations[:,0]]
                value = value+self.probabilities[:,1]*previous[self.destinations[:,1]]
                value = value+self.probabilities[:,2]*previous[self.destinations[:,2]]
                require(np.isfinite(value).all() and np.min(value) >= 0,"Positive finite power")
                require(dyadic(np.max(value)) <= 1+arithmetic_envelope(5*j),
                        "Power arithmetic envelope")
                self.powers[j] = value
                self.record["powers_completed"] = j+1
                self.record["maximum_power_value"] = float(np.max(value))
        self.record.update(status="completed",power_float_operations=5*self.K*self.dimension,
            power_payload_bytes=int(self.powers.nbytes),
            last_power_error_bound=arithmetic_envelope(5*self.K))
        return self

    def cdf(self,distance,remaining_hits,table):
        require(distance in self.initials and type(remaining_hits) is int
                and 1 <= remaining_hits <= HITS and table["grid"] == self.grid
                and table["K"] == self.K and table["nu"] == self.nu,
                "Bound shared sequence and weights")
        record = dict(status="started",distance=distance,remaining_hits=remaining_hits,
                      active_time=table["duration"],initial_block=HITS-remaining_hits)
        self.record["cdf_queries"].append(record)
        with self.budget.scope("cdf_query",grid=self.grid,mu=str(self.mu),
                distance=str(distance),remaining_hits=remaining_hits,
                active_time=str(table["duration"])):
            self.budget.tick("weighted_terms",self.K+1)
            initial = self.initials[distance]
            offset = (HITS-remaining_hits)*self.N
            i,j = initial["nodes"]
            a,b = (float(v) for v in initial["stored_weights"])
            values = a*self.powers[:,offset+i]+b*self.powers[:,offset+j]
            require(np.isfinite(values).all() and np.min(values) >= 0,
                    "Finite nonnegative initial observable")
            power_error = arithmetic_envelope(5*self.K+3)
            require(dyadic(np.max(values)) <= 1+power_error,"Initial observable envelope")
            value,exact_sum,actual_arithmetic = exact_float_dot(table["weights"],values)
            operations = 2*(self.K+1)
            gamma = operations*UNIT/(1-operations*UNIT)
            sum_bound = gamma*exact_sum+operations*TINY/(1-operations*UNIT)
            require(actual_arithmetic <= sum_bound,"Observed sum roundoff envelope")
            parts = dict(poisson_tail=table["tail"],weight_storage=table["epsilon"],
                power_and_initial_dot=table["mass"]*power_error,
                observed_weighted_sum_arithmetic=actual_arithmetic,
                initial_distribution_storage=initial["epsilon"],
                generator_storage=table["z"]*self.epsilon_p)
            error = sum(parts.values(),F(0))
            low,high = max(F(0),dyadic(value)-error),min(F(1),dyadic(value)+error)
            require(low <= high,"Nonempty CTMC CDF enclosure")
            record.update(status="completed",value=value,exact_weighted_sum=exact_sum,
                numeric_error=error,error_parts=parts,cdf_interval=(low,high),
                numeric_gate=error <= NUMERIC_GATE,weighted_terms=self.K+1,
                sample_float_operations=3*(self.K+1),
                weighted_sum_float_operations=2*(self.K+1),
                weighted_sum_arithmetic_bound=sum_bound,
                exact_float_dot_products=self.K+1,
                uniformization_pointwise_only=True)
            return value,error,record

    def cumulative(self,distance,duration,tables):
        real_fraction(distance)
        real_fraction(duration)
        require(distance in self.initials and F(0) < duration <= F(6,5),
                "Frozen count coordinate")
        record = dict(status="started",distance=distance,duration=duration,terms=[])
        self.record["component_counts"].append(record)
        with self.budget.scope("component_count",grid=self.grid,mu=str(self.mu),
                               distance=str(distance),duration=str(duration)):
            total,exact_total,error = 0.,F(0),F(0)
            for n in range(1,HITS+1):
                active = duration-(n-1)*H
                if active <= 0:
                    record["terms"].append(dict(n=n,active_time=active,exact_zero=True,
                        reason="Strictly positive first waiting time"))
                    break
                value,term_error,query = self.cdf(distance,n,tables[(self.grid,active)])
                record["terms"].append(dict(n=n,active_time=active,
                    cdf_query_index=len(self.record["cdf_queries"])-1))
                total = total+value
                exact_total += dyadic(value)
                error += term_error
            arithmetic = abs(dyadic(total)-exact_total)
            error += arithmetic
            record.update(status="completed",value=total,numeric_error=error,
                actual_count_sum_arithmetic=arithmetic,
                interval=(max(F(0),dyadic(total)-error),min(F(HITS),dyadic(total)+error)),
                numeric_gate=error <= NUMERIC_GATE)
            return total,error,record

    def saved_arrays(self):
        return {key:getattr(self,key) for key in
                ("destinations","counts","probabilities","powers") if hasattr(self,key)}
