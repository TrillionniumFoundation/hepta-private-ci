"""Exact nominal ray from a fixed original direction; no IO/model/AD/optimizer."""
from fractions import Fraction as F
from types import MappingProxyType
from vertex_lp_work import ZERO, ONE, need, record, Incomplete
from vertex_lp_fields import ORDER, D, N, HARD
from vertex_lp_check import same
from dyadic_vertex_check import scan, pair_record
from robust_word_slot import WordWork
from pure_interior_witness import PINS

GRID_BITS, ALPHA_BITS, T_BITS = 160, 20, 2220
CAPS = dict(scalar=60000000, integer_operations=16000000,
            integer_checks=40000000, fraction_checks=100000000)


class Account:
    def __init__(self, checkpoint, caps=None):
        need(callable(checkpoint), "ray_checkpoint")
        caps = dict(CAPS) if caps is None else caps
        need(type(caps) is dict and set(caps) == set(CAPS)
             and all(type(v) is int and 0 < v <= CAPS[k] for k,v in caps.items()),
             "only_explicit_bounded_ray_account_profile")
        self.caps, self.checkpoint, self.works = dict(caps), checkpoint, []
        self.attempted, self.returned = (dict.fromkeys(CAPS, 0) for unused in range(2))
        self.first_failure = None

    def new(self, role):
        need(type(role) is str and role and len(self.works) < 64
             and role not in [w.ray_role for w in self.works], "bounded_unique_ray_work")
        value = Work(self, role)
        self.works.append(value)
        return value

    def report(self):
        return dict(caps=dict(self.caps), attempted=dict(self.attempted),
            returned=dict(self.returned), first_account_cap_failure=self.first_failure,
            inherited_directed_work={key:sum(getattr(w,key) for w in self.works)
                for key in ("term_products","integer_shifts","floor_divisions")},
            works=[dict(role=w.ray_role, arithmetic=w.bound_report(),
                        word_calls=dict(w.word_calls)) for w in self.works],
            scope="New ray/T/word Work instances only. integer_operations counts the new "
                  "iop kernels; inherited directed shifts/divmod are separately aggregated above. "
                  "Unchanged matrix preparation, original pure-interior checker and lineage "
                  "Work are separately retained; these are not CPU/GCD/allocation counts.")


class Work(WordWork):
    def __init__(self, account, role):
        self.account, self.ray_role = account, role
        self.local_attempted, self.local_returned = (dict.fromkeys(CAPS, 0) for unused in range(2))
        super().__init__(account.checkpoint)

    def begin(self, kind):
        self.local_attempted[kind] += 1
        self.account.attempted[kind] += 1
        if self.account.attempted[kind] > self.account.caps[kind]:
            if self.account.first_failure is None:
                self.account.first_failure = dict(role=self.ray_role, kind=kind)
            raise Incomplete("whole_ray_" + kind + "_cap")
        if self.account.attempted[kind] & 4095 == 0:
            self.checkpoint()

    def done(self, kind, value):
        self.local_returned[kind] += 1
        self.account.returned[kind] += 1
        return value

    def operation(self, name, a, b):
        self.begin("scalar")
        return self.done("scalar", super().operation(name, a, b))

    def checked(self, value):
        self.begin("fraction_checks")
        return self.done("fraction_checks", super().checked(value))

    def integer(self, value):
        self.begin("integer_checks")
        need(type(value) is int, "ray_integer_type")
        return self.done("integer_checks", super().integer(value))

    def iop(self, name, a, b):
        self.begin("integer_operations")
        need(type(a) is type(b) is int, "ray_integer_operands")
        if name == "add":
            answer = a + b
        elif name == "mul":
            answer = a * b
        elif name == "shift":
            need(0 <= b <= 8192, "ray_bounded_integer_shift")
            answer = a << b
        elif name == "floor":
            need(b > 0, "ray_positive_integer_divisor")
            answer = a // b
        else:
            raise ValueError("ray_registered_integer_operation")
        return self.done("integer_operations", self.integer(answer))

    def report(self):
        return dict(super().report(), ray_role=self.ray_role,
            ray_attempted=dict(self.local_attempted), ray_returned=dict(self.local_returned))


def prepared(matrix):
    need(type(matrix) is MappingProxyType and matrix["seed"] in PINS
         and tuple(matrix["coordinate_order"]) == ORDER
         and len(matrix["g"]) == D and len(matrix["H"]) == HARD
         and len(matrix["R"]) == N and len(matrix["identifiers"]) == N,
         "same_prepared_96_matrix")


def point(checked, matrix, work):
    prepared(matrix)
    fixed = dict(schema="hepta.robust-vertex.dyadic-bounds.v1", complete=True,
        seed=matrix["seed"], positive_direction_verified=True,
        verified_witness_all_2048_original_rows=True,
        proposal_policy="predeclared_pure_interior_alpha_zero",
        primary_proposal_used=False, full_candidate_scans_completed=1,
        selection="interior_certified_only", epsilon=[1, 512], eta=5,
        box_norm="infinity", direction_radius=[1, 1], future_physical_radius=[1, 16],
        future_t_k=list(range(8)), alpha=record(ZERO),
        source_interior_proposal=PINS[matrix["seed"]])
    need(type(checked) is dict and all(k in checked and same(checked[k], v)
         for k, v in fixed.items()), "same_fixed_pure_interior_check_header")
    need(type(checked.get("point")) is list and len(checked["point"]) == D,
         "complete_original_z0")
    values = tuple(work.read(v) for v in checked["point"])
    need(any(values) and max(abs(v) for v in values) <= ONE
         and all(v.denominator & (v.denominator-1) == 0
                 and v.denominator.bit_length() <= 1075 for v in values),
         "original_binary64_dyadic_direction_box")
    return values


def prepare_T(records, matrix, work, observation):
    prepared(matrix)
    need(type(observation) is dict and not observation, "fresh_T_preparation")
    observation.update(complete=False, admitted_vertices=0)
    try:
        result, iterator = [], iter(records)
        keys = {"schema", "seed", "input_index", "id", "epsilon", "same_weight_vertex",
                "delta", "machine_difference_bound", "grid_bits", "coordinate_order",
                "diagonal_upper_hex"}
        for index in range(N):
            work.checkpoint()
            raw = next(iterator)
            need(type(raw) is dict and set(raw) == keys
                 and raw["schema"] == "hepta.e96.pixel-T.vertex.v1"
                 and type(raw["seed"]) is int and raw["seed"] == matrix["seed"]
                 and type(raw["input_index"]) is int and raw["input_index"] == index
                 and type(raw["id"]) is int and raw["id"] == matrix["identifiers"][index]
                 and same(raw["epsilon"], [1, 512]) and raw["same_weight_vertex"] is True
                 and raw["delta"] is raw["machine_difference_bound"] is None
                 and type(raw["grid_bits"]) is int and raw["grid_bits"] == GRID_BITS
                 and same(raw["coordinate_order"], list(ORDER)),
                 "same_fixed_pixel_T_vertex_domain")
            texts = raw["diagonal_upper_hex"]
            need(type(texts) is list and len(texts) == D, "all_96_T_diagonal_entries")
            values = []
            for text in texts:
                need(type(text) is str and len(text) <= 2 + (T_BITS+3)//4,
                     "bounded_nonnegative_T_hex")
                value = work.integer(int(text, 16))
                need(value >= 0 and value.bit_length() <= T_BITS and hex(value) == text,
                     "canonical_nonnegative_T_coefficient")
                values.append(value)
            result.append(tuple(values))
            observation["admitted_vertices"] = index+1
        sentinel = object()
        need(next(iterator, sentinel) is sentinel, "no_extra_T_vertex")
        observation["complete"] = True
        return MappingProxyType(dict(seed=matrix["seed"], identifiers=matrix["identifiers"],
                                     grid_bits=GRID_BITS, diagonal=tuple(result)))

    except BaseException as error:
        observation.update(complete=False, failure=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        observation["arithmetic"] = work.bound_report()


def vector_grid(values, work, exponent_cap):
    need(len(values) == D and all(type(v) is F and abs(v) <= ONE and
         v.denominator & (v.denominator-1) == 0 for v in values), "dyadic_96_vector")
    exponent = max(v.denominator.bit_length()-1 for v in values)
    need(exponent <= exponent_cap, "ray_vector_denominator_profile")
    integers = tuple(work.iop("shift", v.numerator,
        exponent-v.denominator.bit_length()+1) for v in values)
    squares = tuple(work.iop("mul", v, v) for v in integers)
    return exponent, integers, squares


def exact_pixel_dot(row, vector, exponent, work):
    need(type(exponent) is int and 0 <= exponent <= 1074 and len(vector) == D
         and all(type(v) is int and abs(v).bit_length() <= 1075 for v in vector),
         "bounded_original_or_actual_dyadic_vector")
    need(len(row) == D and all(type(v) is F and
         max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 4096
         and v.denominator & (v.denominator-1) == 0 for v in row),
         "original_pixel_coefficients_dyadic_4096_profile")
    shift = max(v.denominator.bit_length()-1 for v in row)
    total = 0
    for value, direction in zip(row, vector, strict=True):
        scaled = work.iop("shift", value.numerator, shift-value.denominator.bit_length()+1)
        total = work.iop("add", total, work.iop("mul", scaled, direction))
    return work.checked(F(total, work.iop("shift", 1, shift+exponent)))


def quadratic(diagonal, squares, exponent, work):
    need(len(diagonal) == len(squares) == D and type(exponent) is int
         and 0 <= exponent <= 1074, "same_diagonal_quadratic_dimension")
    total = 0
    for coefficient, square in zip(diagonal, squares, strict=True):
        need(type(coefficient) is int and 0 <= coefficient
             and coefficient.bit_length() <= T_BITS and type(square) is int
             and 0 <= square and square.bit_length() <= 2149,
             "nonnegative_diagonal_and_square")
        total = work.iop("add", total, work.iop("mul", coefficient, square))
    return work.checked(F(total, work.iop("shift", 1, GRID_BITS+2*exponent)))


def limit(linears, quadratics, work):
    need(len(linears) == len(quadratics) == N, "complete_512_exact_ray_pairs")
    cap, limiting = ONE, []
    for index, (linear, square) in enumerate(zip(linears, quadratics, strict=True)):
        need(type(linear) is type(square) is F and linear <= 0 and square >= 0,
             "admitted_exact_ray_signs")
        bound = None if square == 0 else work.div(work.mul(work.checked(F(-32)), linear), square)
        if bound is not None and bound < cap:
            cap, limiting = bound, [index]
        elif bound is not None and bound == cap:
            limiting.append(index)
    scaled = work.mul(cap, work.checked(F(1 << ALPHA_BITS)))
    numerator = work.iop("floor", scaled.numerator, scaled.denominator)
    alpha = work.checked(F(numerator, 1 << ALPHA_BITS))
    need(ZERO <= alpha <= cap <= ONE, "fixed_downward_ray_grid")
    return cap, alpha, limiting


def construct(matrix, checked, T, account, role, observation, emit, saved=None):
    need(type(observation) is dict and not observation and callable(emit), "fresh_ray_API")
    work = account.new(role)
    try:
        z0 = point(checked, matrix, work)
        need(type(T) is MappingProxyType and T["seed"] == matrix["seed"]
             and same(list(T["identifiers"]), list(matrix["identifiers"]))
             and T["grid_bits"] == GRID_BITS and len(T["diagonal"]) == N,
             "same_T_prepared_for_this_matrix")
        found = scan(matrix, z0, work)
        observation["z0_reference_scan_complete"] = True
        need(found["qualified"], "fixed_original_z0_recheck_not_certified")
        for index, value in enumerate(found["hard"] + found["roots"] + [found["g"]]):
            emit(dict(group="z0_reference", index=index, value=pair_record(value)))
        exponent, vector, squares = vector_grid(z0, work, 1074)
        linears, quadratics = [], []
        for index in range(N):
            work.checkpoint()
            linear = exact_pixel_dot(matrix["H"][N+index], vector, exponent, work)
            square = quadratic(T["diagonal"][index], squares, exponent, work)
            need(found["hard"][N+index][0] <= linear <= found["hard"][N+index][1],
                 "exact_pixel_dot_in_original_160bit_enclosure")
            linears.append(linear)
            quadratics.append(square)
            observation["completed_exact_pixel_pairs"] = index+1
        cap, alpha, limiting = limit(linears, quadratics, work)
        factor = work.div(alpha, work.checked(F(16)))
        half_square = work.div(work.mul(factor, factor), work.checked(F(2)))
        for index, (linear, square) in enumerate(zip(linears, quadratics, strict=True)):
            bound = work.add(work.mul(factor, linear), work.mul(half_square, square))
            need(bound <= 0, "exact_nominal_full_radius_pixel_certificate")
            emit(dict(group="nominal_pixel", index=index, linear=record(linear),
                      quadratic=record(square), full_radius_bound=record(bound)))
        direction = None if alpha == 0 else tuple(work.mul(alpha, v) for v in z0)
        if direction is not None:
            need(any(direction) and max(abs(v) for v in direction) <= ONE
                 and all(v.denominator.bit_length() <= 1095 for v in direction),
                 "scaled_direction_remains_original_word_profile")
        lower = work.mul(alpha, found["g"][0])
        status = ("positive_nominal_ray" if alpha > 0 else "no_positive_nominal_ray"
                  if cap == 0 else "positive_ray_below_fixed_alpha_grid")
        answer = dict(schema="hepta.e96.nominal-PSD-ray.v1", seed=matrix["seed"], complete=True,
            status=status, positive_direction_verified=alpha > 0,
            original_z0=[record(v) for v in z0], point=None if direction is None
            else [record(v) for v in direction], alpha_cap=record(cap), alpha=record(alpha),
            alpha_grid_bits=ALPHA_BITS, limiting_pixel_vertices=limiting,
            uniform_root_lower=record(lower), original_root_lower=record(found["g"][0]),
            constraints_rechecked=2048, exact_pixel_pairs=512, emitted_proof_records=2561,
            coordinate_order=list(ORDER), epsilon=[1, 512], eta=5, radius=[1, 16],
            fixed_k=list(range(8)), source_interior_proposal=dict(PINS[matrix["seed"]]),
            no_holdout_direction_selection=True, global_optimality_claimed=False,
            delta=None, machine_difference_bound=None, actual_endpoint_feasibility=None,
            new_model_calls=0, new_AD_calls=0, new_LP_solves=0)
        if saved is not None:
            need(same(answer, saved), "independently_reconstructed_saved_ray_fields")
        observation.update(complete=True, status="formed" if saved is None else "verified",
                           ray_status=status)
        return answer
    except BaseException as error:
        observation.update(complete=False, failure=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        observation["arithmetic"] = work.bound_report()
