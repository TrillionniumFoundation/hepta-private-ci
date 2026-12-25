"""Finite external-interface oracles; no model, archive, NPZ decode or external data."""
import copy
from fractions import Fraction
from pathlib import Path
from exact_cost import need, record
from paired_predicates import assess_external, root_grid_integer
from external_inputs import Inputs, actual_h
from external_saved_pairs import expected_files, close_checks, semantic

CASES = (
    "producer_decimal_interval_and_eight_checks", "root_interval_straddles_zero",
    "same_weight_vertex_unresolved", "robust_root_certified_nonpositive",
    "cheap_rejection_keeps_both_roots_unknown", "mean_pass_pixel_support_rejects",
    "different_selected_slot_rejected", "training_domain_IDs_rejected",
    "integer_MAC_mismatch_rejected", "noncanonical_decimal_rejected",
    "integer_instead_of_decimal_rejected", "decimal_bit_cap_rejected",
    "reversed_root_interval_rejected", "different_epsilon_rejected",
    "boolean_H_exit_rejected", "incomplete_H_rejected", "complete_H_projection",
    "no_CE_complete_inventory", "three_CE_complete_inventory",
    "primary_survives_parent_close_and_save", "close_failure_without_primary",
    "input_ledger_ignores_only_four_time_fields", "input_ledger_keeps_returned_bytes",
    "partial_input_read_failure_is_retained",
)


def fixture():
    ids = list(range(4000000, 4000512))
    summary = dict(seed=7103, rows=512, input_ids=ids,
        context_law="uniform over all 512 candidate-external IDs before revelation",
        integer_MAC_identity_verified=True, mean_integer_MAC_delta=record(Fraction(0)),
        mean_delta=dict(quality=record(Fraction(1)), pixel_error=record(Fraction(-1)), macs=record(Fraction(0))),
        cheap_actual_checks=dict(mean_quality_nondecrease=True,
            mean_pixel_error_nonincrease=True, mean_path_MAC_nonincrease=True),
        root_net_CE_gain=dict(lo=str(1<<156), hi=str(1<<158), denominator_power=160),
        CE_evaluation_status="evaluated", CE_rows_completed=512)
    binding = dict(schema="ndu.external-fixed-pair.v1", seed=7103, selected_k=4,
                   epsilon=[1,512], eta=5, input_ids=ids)
    supports = {"negative_quality_delta": Fraction(-1), "pixel_delta": Fraction(-1), "MAC_delta": Fraction(0)}
    ratios = [record(Fraction(1,2)) for unused in range(512)]
    certificate = dict(epsilon=[1,512], eta=5, context_count=512,
        context_set="(511/512)*uniform_512+(1/512)*simplex_512",
        TV_ball_substitution=False, new_exp_log_calls=0, root_status="certified_strict",
        hard={k:dict(support=record(v),nonincrease=True) for k,v in supports.items()},
        root=dict(vertex_ratio_lower=copy.deepcopy(ratios), vertex_ratio_upper=copy.deepcopy(ratios),
                  maximum_ratio_lower=record(Fraction(1,2)), maximum_ratio_upper=record(Fraction(1,2)), strict=True),
        all_four_conditions=True)
    return summary, certificate, binding


class Report:
    def report(self):
        return dict(complete=False, returned=0)


class FakeArray:
    def __init__(self):
        self.stream = object()
        self.attempts = 0

    def close(self):
        self.attempts += 1
        raise OSError("fixture_array_close")


class FakeBoot:
    def __init__(self, fail):
        self.fail, self.saved = fail, []

    def save(self, path, value):
        self.saved.append((path.name,value))
        if self.fail:
            raise OSError("fixture_save")


def execute(root, checkpoint, outcomes, stats):
    need(stats == {}, "fresh_fixture_progress")
    stats.update(attempts={}, returned={}, completed_cases=0, checkpoint_calls=0)
    def point():
        stats["checkpoint_calls"] += 1
        checkpoint()
    def call(kind, action):
        point()
        stats["attempts"][kind] = stats["attempts"].get(kind,0)+1
        need(stats["attempts"][kind] <= 64, "finite_interface_call_cap")
        value = action()
        stats["returned"][kind] = stats["returned"].get(kind,0)+1
        point()
        return value
    def reject(kind, action, message):
        try:
            call(kind, action)
        except ValueError as error:
            need(str(error)==message, "exact_designated_interface_rejection")
            return
        raise ValueError("required_rejection_not_observed")
    for index, name in enumerate(CASES):
        point()
        summary, certificate, binding = fixture()
        outcome = dict(name=name, passed=False, expected="fixed_hand_oracle", failure=None)
        outcomes.append(outcome)
        try:
            evaluate = lambda: call("predicate",lambda: assess_external(summary,certificate,binding))
            if index == 0:
                value=evaluate()
                need(value["external_eight_conjunction"] is True and value["external_eight_evaluated"] is True
                    and value["new_domain_Armijo"] is None and value["new_nine_gate_pass_claimed"] is False
                    and len(value["external_eight_checks"])==8 and len(value["checks"])==9,
                    "positive_external_eight_not_nine")
                need([call("decimal",lambda s=s: root_grid_integer(s)) for s in ("0","-1","17")]==[0,-1,17],
                    "producer_canonical_signed_decimal")
            elif index == 1:
                summary["root_net_CE_gain"].update(lo="-1",hi=str(1<<160))
                need(evaluate()["external_eight_conjunction"] is False, "nonpositive_lower_does_not_certify_strict_gain")
            elif index in (2,3):
                r=certificate["root"]
                lower,upper=(Fraction(1,2),Fraction(3,2)) if index==2 else (Fraction(1),Fraction(1))
                r.update(vertex_ratio_lower=[record(lower) for unused in range(512)],
                    vertex_ratio_upper=[record(upper) for unused in range(512)],
                    maximum_ratio_lower=record(lower),maximum_ratio_upper=record(upper),
                    strict=None if index==2 else False)
                certificate.update(root_status="unresolved_enclosure" if index==2 else "certified_not_strict",
                    all_four_conditions=None if index==2 else False)
                if index==3:summary["root_net_CE_gain"].update(lo="0",hi="0")
                need(evaluate()["external_eight_conjunction"] is (None if index==2 else False),
                    "ratio_enclosure_tristate")
            elif index == 4:
                summary["mean_delta"]["pixel_error"]=record(Fraction(1))
                summary["cheap_actual_checks"]["mean_pixel_error_nonincrease"]=False
                summary.update(root_net_CE_gain=None,CE_evaluation_status="not_evaluated",CE_rows_completed=0)
                certificate["hard"]["pixel_delta"]=dict(support=record(Fraction(1)),nonincrease=False)
                certificate.update(root=None,root_status="not_evaluated",all_four_conditions=False)
                value=evaluate()
                need(value["checks"]["root_net_CE_strict_increase"] is None
                    and value["checks"]["robust_root_strict_increase"] is None
                    and value["external_eight_conjunction"] is False
                    and value["external_eight_evaluated"] is False, "cheap_false_does_not_fill_missing_roots")
            elif index == 5:
                summary["mean_delta"]["pixel_error"]=record(Fraction(0))
                certificate["hard"]["pixel_delta"]=dict(support=record(Fraction(1,512)),nonincrease=False)
                certificate["all_four_conditions"]=False
                need(evaluate()["external_eight_conjunction"] is False, "positive_pixel_support_rejects")
            elif index == 6:
                binding["selected_k"]=5
                reject("predicate",lambda: assess_external(summary,certificate,binding),"fixed_parameters_and_new_context_order")
            elif index == 7:
                summary["input_ids"]=list(range(512))
                reject("predicate",lambda: assess_external(summary,certificate,binding),"fixed_parameters_and_new_context_order")
            elif index == 8:
                summary["mean_integer_MAC_delta"]=record(Fraction(1))
                reject("predicate",lambda: assess_external(summary,certificate,binding),"actual_integer_MAC_identity")
            elif index == 9:
                for s in ("01","-0","+1"," 1","1.0"):
                    reject("decimal",lambda s=s: root_grid_integer(s),"canonical_root_grid_decimal")
            elif index == 10:
                summary["root_net_CE_gain"]["lo"]=1
                reject("predicate",lambda: assess_external(summary,certificate,binding),"bounded_root_grid_text")
            elif index == 11:
                reject("decimal",lambda: root_grid_integer("9"*5462),"bounded_root_grid_integers")
            elif index == 12:
                summary["root_net_CE_gain"].update(lo="2",hi="1")
                reject("predicate",lambda: assess_external(summary,certificate,binding),"ordered_root_gain_interval")
            elif index == 13:
                certificate["epsilon"]=[1,511]
                reject("predicate",lambda: assess_external(summary,certificate,binding),"unchanged_robust_set")
            elif index in (14,15,16):
                h=dict(exit_code=0,complete=True,durable=True,terminal_confirmed=True,
                       stdout_eof=True,stderr_eof=True,job_id="synthetic",request_digest="0"*64)
                if index==14:h["exit_code"]=False
                if index==15:h["stderr_eof"]=False
                if index==16:call("H_projection",lambda: actual_h(h))
                else:reject("H_projection",lambda: actual_h(h),"actual_root_verified_complete_H_not_future_template")
            elif index in (17,18):
                status="not_evaluated" if index==17 else "evaluated"
                trials=[dict(seed=s,k=k,summary=dict(CE_evaluation_status=status))
                        for s,k in ((7103,4),(8207,6),(9301,4))]
                files=call("inventory",lambda: expected_files(trials))
                need(len(files)==(130 if index==17 else 178)
                    and sum("/CE_TRACE_" in n for n in files)==(0 if index==17 else 48)
                    and "9301/k4/ARRAYS_480.npz" in files,"hand_counted_full_external_inventory")
            elif index in (19,20):
                arrays,boot=FakeArray(),FakeBoot(index==19)
                primary=RuntimeError("fixture_primary") if index==19 else None
                if index==19:
                    call("parent_close",lambda: close_checks(boot,Path("/synthetic"),primary,arrays,Report(),Report(),Report()))
                    need(str(primary)=="fixture_primary" and len(primary.__notes__)==1
                        and arrays.attempts==1 and len(boot.saved)==3,"original_primary_and_all_save_attempts")
                else:
                    try:
                        call("parent_close",lambda: close_checks(boot,Path("/synthetic"),None,arrays,Report(),Report(),Report()))
                    except OSError as error:
                        need(str(error)=="fixture_array_close" and arrays.attempts==1 and len(boot.saved)==3,
                             "close_failure_is_not_success")
                    else:raise ValueError("expected_close_failure")
            elif index in (21,22):
                a=dict(IO=dict(bytes_returned=12,wall_ns=1,cpu_ns=2,read_wall_ns=3,read_cpu_ns=4),complete=True)
                b=copy.deepcopy(a)
                for key in ("wall_ns","cpu_ns","read_wall_ns","read_cpu_ns"):b["IO"][key]+=10
                if index==22:b["IO"]["bytes_returned"]+=1
                need((semantic(a)==semantic(b)) is (index==21),"only_time_fields_excluded_from_exact_IO")
            else:
                class FailedReads:
                    def __init__(self):self.attempts=0
                    def read(self,*args):
                        self.attempts+=1
                        raise OSError("fixture_input_read")
                item=Inputs.__new__(Inputs)
                item.raw,item.events,item.reads={},[],FailedReads()
                try:
                    call("input_read",lambda: item.read("x",dict(path="/synthetic",bytes=1,sha256="0"*64)))
                except OSError as error:
                    need(str(error)=="fixture_input_read" and item.reads.attempts==1
                        and item.raw=={} and item.events==[],"failed_read_not_recorded_as_returned")
                else:raise ValueError("expected_input_read_failure")
            outcome["passed"]=True
            stats["completed_cases"]+=1
            point()
        except BaseException as error:
            outcome["failure"]=dict(type=type(error).__name__,message=str(error))
            raise
    need(stats["completed_cases"]==24 and len(outcomes)==24,"all_finite_interface_cases")
    return stats
