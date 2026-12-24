"""Finite binary64 proposal accounting; never an exact-feasibility oracle."""
import time
import numpy as np
from vertex_lp_work import need

FLOAT_UPPER_CAP = 2000000000
PIVOT_CAP, ROUND_CAP, ACTIVE_CAP = 4096, 32, 256
TOL = 2.0**-40


class NumericalUnresolved(RuntimeError):
    pass


class FloatWork:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.reserved_element_upper = 0
        self.completed_pivots = self.initializations = self.full_scans = 0
        self.conversions = self.underflowed_coefficients = self.rhs_clips = 0
        self.dual_conversions_attempted = self.dual_conversions_returned = 0
        self.events = []
        self.started_wall, self.started_cpu = time.perf_counter_ns(), time.process_time_ns()

    def reserve(self, kind, upper, details=None):
        self.checkpoint()
        need(type(upper) is int and upper >= 0, "finite_float_reservation")
        if self.reserved_element_upper + upper > FLOAT_UPPER_CAP:
            raise NumericalUnresolved("float_element_reservation_cap")
        item = dict(kind=kind, upper=upper, returned=False, details=details)
        self.events.append(item)
        self.reserved_element_upper += upper
        return item

    def finish(self, item):
        item["returned"] = True
        self.checkpoint()

    def finite(self, *arrays):
        if not all(np.isfinite(a).all() for a in arrays):
            raise NumericalUnresolved("nonfinite_numeric_proposal_state")

    def report(self):
        return dict(reserved_float_element_upper=self.reserved_element_upper,
            float_element_upper_cap=FLOAT_UPPER_CAP, completed_pivots=self.completed_pivots,
            dictionary_initializations=self.initializations, full_scans=self.full_scans,
            coefficient_conversions=self.conversions,
            underflowed_coefficients=self.underflowed_coefficients,
            small_negative_rhs_clips=self.rhs_clips, reservations=list(self.events),
            dual_conversions_attempted=self.dual_conversions_attempted,
            dual_conversions_returned=self.dual_conversions_returned,
            wall_ns=time.perf_counter_ns()-self.started_wall,
            cpu_ns=time.process_time_ns()-self.started_cpu,
            scope="Declared dense element-operation upper reservations, including failed work; "
                  "not measured hardware FLOPs, BLAS instructions, or exact arithmetic fees.")


def solve(coefficients, rhs, objective, work, state):
    m, n = coefficients.shape
    need(rhs.shape == (m,) and objective.shape == (n,) and n <= 193 and m <= 449,
         "fixed_small_numeric_dictionary")
    width = n+m
    ticket = work.reserve("initialize_dictionary", 8*m*width+8*width+8*m,
                          dict(rows=m, variables=n))
    tableau = np.zeros((m,width),dtype=np.float64)
    tableau[:,:n] = coefficients
    b, reduced = rhs.copy(), np.zeros(width,dtype=np.float64)
    reduced[:n] = objective
    basic, value = np.arange(n,n+m,dtype=np.int64), 0.0
    work.finite(tableau,b,reduced)
    need(bool((b >= 0.0).all()),"origin_feasible_numeric_subproblem")
    work.initializations += 1
    work.finish(ticket)
    state.update(complete=False, numerical_status="initialized", pivots=0)
    while True:
        ticket = work.reserve("reduced_cost_selection",8*width+8*m)
        eligible = np.flatnonzero(reduced > TOL)
        work.finish(ticket)
        if not len(eligible):
            break
        if work.completed_pivots >= PIVOT_CAP:
            raise NumericalUnresolved("numeric_pivot_cap")
        ticket = work.reserve("numeric_pivot",10*m*width+20*width+20*m+64,
                              dict(pivot=work.completed_pivots))
        # This selection is a proposal heuristic, not an exact Bland proof.
        entering = int(eligible[int(np.argmax(reduced[eligible]))])
        column = tableau[:,entering]
        options = np.flatnonzero(column > TOL)
        if not len(options):
            raise NumericalUnresolved("numeric_no_positive_ratio_pivot")
        ratios = b[options]/column[options]
        smallest = float(np.min(ratios))
        tied = options[ratios <= smallest + TOL*max(1.0,abs(smallest))]
        selected = int(tied[int(np.argmax(column[tied]))])
        leaving, divisor = int(basic[selected]), float(column[selected])
        ticket["details"].update(entering=entering,leaving=leaving)
        replacement = tableau[selected].copy()/divisor
        replacement[entering] = 0.0
        replacement[leaving] = 1.0/divisor
        new_rhs = float(b[selected]/divisor)
        multipliers = tableau[:,entering].copy()
        tableau -= np.outer(multipliers,replacement)
        b -= multipliers*new_rhs
        tableau[:,entering] = 0.0
        tableau[selected] = replacement
        b[selected] = new_rhs
        coefficient = float(reduced[entering])
        reduced -= coefficient*replacement
        reduced[entering] = 0.0
        value += coefficient*new_rhs
        basic[selected] = entering
        tableau[:,basic] = 0.0
        reduced[basic] = 0.0
        work.finite(tableau,b,reduced,np.asarray([value]))
        if float(np.min(b)) < -64*TOL:
            raise NumericalUnresolved("negative_numeric_basic_value")
        clipped = (b < 0.0)
        work.rhs_clips += int(np.count_nonzero(clipped))
        b[clipped] = 0.0
        work.completed_pivots += 1
        state.update(numerical_status="pivot_complete",
                     pivots=state["pivots"]+1,last_entering=entering,last_leaving=leaving,
                     objective_hex=value.hex())
        work.finish(ticket)
    ticket = work.reserve("dictionary_point_readout",8*width+8*m)
    solution = np.zeros(width,dtype=np.float64)
    solution[basic] = b
    point, dual = solution[:n].copy(), -reduced[n:].copy()
    work.finite(point,dual)
    state.update(complete=True,numerical_status="reduced_cost_tolerance_stop")
    work.finish(ticket)
    return point, dual
