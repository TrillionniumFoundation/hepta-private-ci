"""Finite synthetic ray arithmetic/parser/word oracles; never reads actual artifacts."""
from fractions import Fraction as F
from types import MappingProxyType
from vertex_lp_work import ZERO, ONE, need, record, Incomplete
from vertex_lp_fields import D, N, HARD, ORDER
from vertex_lp_check import same
from robust_word_slot import build_words
from ray_math import Account, limit, prepare_T, vector_grid, exact_pixel_dot

QUAL_CAPS = dict(scalar=20000, integer_operations=20000,
                 integer_checks=250000, fraction_checks=100000)
LIMIT_PLAN = (
    ("R01_no_quadratic", (), (1,1), (1,1), [], None),
    ("R02_zero_row", ((0,0,1,0,1),), (1,1), (1,1), [], None),
    ("R03_zero_slack", ((0,0,1,1,1),), (0,1), (0,1), [0], None),
    ("R04_half", ((0,-1,64,1,1),), (1,2), (1,2), [0], None),
    ("R05_three_quarters", ((0,-3,128,1,1),), (3,4), (3,4), [0], None),
    ("R06_one_third", ((0,-1,96,1,1),), (1,3), (349525,1048576), [0], None),
    ("R07_below_grid", ((0,-1,67108864,1,1),), (1,2097152), (0,1), [0], None),
    ("R08_two_ties", ((0,-1,64,1,1),(511,-1,64,1,1)), (1,2), (1,2), [0,511], None),
    ("R09_negative_q", ((0,-1,1,-1,1),), None, None, None, "admitted_exact_ray_signs"),
    ("R10_positive_l", ((0,1,1,1,1),), None, None, None, "admitted_exact_ray_signs"),
    ("R11_short", (), None, None, None, "complete_512_exact_ray_pairs"),
    ("R12_integer_l", (), None, None, None, "admitted_exact_ray_signs"),
)
EXTRA_PLAN = (
    ("B01_pixel_4096", None),
    ("B02_pixel_4097", "original_pixel_coefficients_dyadic_4096_profile"),
    ("B03_pixel_nondyadic", "original_pixel_coefficients_dyadic_4096_profile"),
    ("B04_return_32769", "returned_fraction_32768_bit_cap"),
    ("T01_complete", None),
    ("T02_last_ID", "same_fixed_pixel_T_vertex_domain"),
    ("T03_coefficient_2221", "bounded_nonnegative_T_hex"),
    ("T04_extra_vertex", "no_extra_T_vertex"),
    ("W01_even_tie", None),
    ("W02_odd_tie", None),
    ("W03_single_inward", None),
    ("W04_subnormal_to_zero", None),
)


def limit_case(spec, account):
    name, changes, cap, alpha, indices, error = spec
    work = account.new(name)
    linears = [work.checked(F(-1)) for unused in range(N)]
    quadratics = [work.checked(F(0)) for unused in range(N)]
    for i,ln,ld,qn,qd in changes:
        linears[i],quadratics[i] = work.checked(F(ln,ld)),work.checked(F(qn,qd))
    if name == "R11_short":
        linears.pop()
    if name == "R12_integer_l":
        linears[0] = 0
    result = limit(linears,quadratics,work)
    need(error is None, "expected_ray_limit_rejection_returned")
    expected = (work.checked(F(*cap)),work.checked(F(*alpha)),indices)
    need(result == expected, "independent_paper_ray_limit_oracle")
    return dict(alpha_cap=record(result[0]),alpha=record(result[1]),limiting=indices)


def bit_case(name, account):
    work = account.new(name)
    if name == "B04_return_32769":
        factor = work.checked(F(1 << 16384))
        work.mul(factor,factor)
        raise ValueError("expected_32769_bit_product_rejection")
    values = (ONE,)+(ZERO,)*(D-1)
    exponent,integers,unused = vector_grid(values,work,1074)
    value = (F(1 << 4095) if name == "B01_pixel_4096" else
             F(1 << 4096) if name == "B02_pixel_4097" else F(1,3))
    row = (work.checked(value),)+(ZERO,)*(D-1)
    result = exact_pixel_dot(row,integers,exponent,work)
    need(name == "B01_pixel_4096" and result == value,
         "independent_exact_pixel_boundary_oracle")
    return dict(value=record(result))


def parser_case(name, account):
    work = account.new(name)
    zero = (ZERO,)*D
    matrix = MappingProxyType(dict(seed=7103,coordinate_order=ORDER,
        g=zero,H=(zero,)*HARD,R=(zero,)*N,identifiers=tuple(range(N))))
    def records():
        for i in range(N+int(name == "T04_extra_vertex")):
            text = ["0x0"]*D
            if name == "T03_coefficient_2221" and i == 0:
                text[0] = hex(1 << 2220)
            yield dict(schema="hepta.e96.pixel-T.vertex.v1",seed=7103,input_index=i,
                id=-1 if name == "T02_last_ID" and i == 511 else i,
                epsilon=[1,512],same_weight_vertex=True,delta=None,
                machine_difference_bound=None,grid_bits=160,
                coordinate_order=list(ORDER),diagonal_upper_hex=text)
    observation = {}
    value = prepare_T(records(),matrix,work,observation)
    need(name == "T01_complete" and observation["admitted_vertices"] == 512
         and observation["complete"] is True
         and len(value["diagonal"]) == N and all(v == 0 for row in value["diagonal"] for v in row),
         "independent_complete_zero_diagonal_parser_oracle")
    return dict(vertices=512,coefficients=49152,synthetic_identifiers=True)


WORD_PLAN = {
    "W01_even_tie": ("0x1.0000000000000p+0",(1,1<<49),
                     "0x1.0000000000000p+0","0x1.0000000000000p+0",[]),
    "W02_odd_tie": ("0x1.0000000000001p+0",(1,1<<49),
                    "0x1.0000000000002p+0","0x1.0000000000002p+0",[]),
    "W03_single_inward": ("0x1.0000000000001p+49",(1,1),
                          "0x1.0000000000002p+49","0x1.0000000000001p+49",[0]),
    "W04_subnormal_to_zero": ("-0x0.0p+0",(1,1<<1074),
                              "0x0.0p+0","0x0.0p+0",[]),
}


def word_case(name, account):
    before,direction,rounded,proposed,inward = WORD_PLAN[name]
    saved = None
    products = []
    for phase in ("form","verify"):
        work = account.new(name+":"+phase)
        floats = [float.fromhex(before)]+[float.fromhex("-0x0.0p+0")]*(D-1)
        old = tuple((v,work.checked(F.from_float(v))) for v in floats)
        point = (work.checked(F(*direction)),)+(ZERO,)*(D-1)
        radius = work.checked(F(1,16))
        result = build_words(old,point,radius,work,saved)
        need(result[0] == [rounded]+["-0x0.0p+0"]*(D-1)
             and result[1] == [proposed]+["-0x0.0p+0"]*(D-1) and result[2] == inward,
             "independent_RN_even_inward_signed_zero_oracle")
        step = work.sub(work.checked(F.from_float(float.fromhex(result[1][0]))),old[0][1])
        need(abs(step) <= radius, "actual_word_oracle_radius")
        need(work.word_calls["round_returned"] == int(phase == "form")
             and work.word_calls["nearest_returned"] == int(phase == "verify")
             and work.word_calls["inward_returned"] == len(inward),
             "one_round_or_independent_nearest_and_at_most_one_inward")
        products.append(dict(phase=phase,actual_step=record(step)))
        saved = dict(rounded_bias_hex=list(result[0]))
    return dict(before=before,rounded=rounded,proposed=proposed,inward=inward,
                zero_direction_negative_zero_preserved=True,products=products)


def execute(checkpoint, state):
    need(callable(checkpoint) and type(state) is dict and not state, "fresh_ray_oracle_state")
    account = Account(checkpoint,QUAL_CAPS)
    plan = [(item[0],item[-1]) for item in LIMIT_PLAN]+list(EXTRA_PLAN)
    state.update(scope="24 synthetic exact oracles; no actual provenance/whole-matrix acceptance.",
        cases=[dict(name=n,expected="return" if e is None else "reject",
                    expected_error=e,status="not_run") for n,e in plan],
        actual_data_read=False,new_model_AD_LP_calls=0,complete=False)
    try:
        for item,(name,expected_error) in zip(state["cases"],plan,strict=True):
            checkpoint()
            item["status"] = "running"
            item["first_work_index"] = len(account.works)
            try:
                if name.startswith("R"):
                    answer = limit_case(next(v for v in LIMIT_PLAN if v[0] == name),account)
                elif name.startswith("B"):
                    answer = bit_case(name,account)
                elif name.startswith("T"):
                    answer = parser_case(name,account)
                else:
                    answer = word_case(name,account)
                need(expected_error is None, "specified_rejection_did_not_occur")
                item.update(status="returned",answer=answer)
            except (ValueError,Incomplete) as error:
                if expected_error is None or str(error) != expected_error:
                    raise
                if name == "B04_return_32769":
                    work = account.works[-1]
                    need(work.local_attempted["scalar"] == 1
                         and work.local_returned["scalar"] == 0 and work.largest_bits == 32769,
                         "registered_attempted_not_returned_oversized_product")
                item.update(status="expected_rejection",
                    rejection=dict(type=type(error).__name__,message=str(error)))
            finally:
                item["last_work_index_exclusive"] = len(account.works)
            checkpoint()
        need(sum(v["status"] == "returned" for v in state["cases"]) == 14
             and sum(v["status"] == "expected_rejection" for v in state["cases"]) == 10
             and len(account.works) == 28 and account.first_failure is None,
             "all_24_predeclared_oracles_without_global_budget_failure")
        state.update(complete=True,passed=True,returned=14,expected_rejections=10)
        return state
    except BaseException as error:
        state.update(passed=False,first_error=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        state["new_work"] = account.report()
