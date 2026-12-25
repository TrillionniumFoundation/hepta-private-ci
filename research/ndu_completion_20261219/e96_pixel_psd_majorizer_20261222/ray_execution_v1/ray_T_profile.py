"""Explicit old/sharp profiles; old T originals stay immutable and fully pinned."""
from types import MappingProxyType
from vertex_lp_work import need, Incomplete
from vertex_lp_fields import D, N
from ray_math import Account, T_BITS


def quarter(value, work):
    need(type(value) is int and 0 <= value and value.bit_length() <= T_BITS,
         "quarter_input_nonnegative_2220_bits")
    numerator = work.iop("add", value, 3)
    answer = work.iop("floor", numerator, 4)
    product = work.iop("mul", answer, 4)
    need(value <= product <= numerator and answer <= value,
         "exact_upward_quarter_and_no_enlargement")
    return answer


def project(T, profile, work, observation):
    need(profile in ("old", "sharp_quarter") and type(T) is MappingProxyType
         and T["grid_bits"] == 160 and len(T["diagonal"]) == N
         and all(len(row) == D for row in T["diagonal"]), "explicit_fixed_T_profile")
    observation.update(coefficient_profile=profile, transformed_coefficients=0,
                       original_T_bytes_unchanged=True)
    if profile == "old":
        return T
    rows = []
    for row in T["diagonal"]:
        work.checkpoint()
        values = []
        for value in row:
            values.append(quarter(value, work))
            observation["transformed_coefficients"] += 1
        rows.append(tuple(values))
    return MappingProxyType(dict(T, diagonal=tuple(rows)))


def execute_oracles(checkpoint, state):
    need(type(state) is dict and not state, "fresh_quarter_oracles")
    account = Account(checkpoint, dict(scalar=100,integer_operations=100,
                                      integer_checks=100,fraction_checks=100))
    state.update(complete=False,passed=False,cases=[
        dict(name="Q01_paper_ceil_quarter",status="not_run",expected="return"),
        dict(name="Q02_2221bit_input",status="not_run",
             expected="reject",expected_error="quarter_input_nonnegative_2220_bits")])
    try:
        checkpoint()
        item = state["cases"][0]
        item["status"] = "running"
        work = account.new("Q01")
        inputs = [0,1,2,3,4,5,8,15]
        expected = [0,1,1,1,1,2,2,4]
        values = [quarter(v,work) for v in inputs]
        need(values == expected, "independent_integer_quarter_oracle")
        zero = (0,)*D
        table = MappingProxyType(dict(grid_bits=160,diagonal=(zero,)*N))
        observation = {}
        need(project(table,"old",work,observation) is table
             and observation["transformed_coefficients"] == 0, "old_profile_exact_identity")
        item.update(status="returned",inputs=inputs,expected_values=expected,returned_values=values,
                    old_table_preserved_by_identity=True)
        checkpoint()
        item = state["cases"][1]
        item["status"] = "running"
        work = account.new("Q02")
        try:
            quarter(1 << 2220,work)
            raise ValueError("specified_profile_rejection_did_not_occur")
        except (ValueError,Incomplete) as error:
            need(str(error) == item["expected_error"], "exact_profile_rejection_identity")
            item.update(status="expected_rejection",rejection=dict(type=type(error).__name__,message=str(error)))
        checkpoint()
        need(account.first_failure is None, "quarter_oracles_no_global_cap_failure")
        state.update(complete=True,passed=True,returned=1,expected_rejections=1,
            full_sharp_512_by_96_loop_executed=False,actual_data_read=False)
        return state
    except BaseException as error:
        state.update(first_error=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        state["new_work"] = account.report()
