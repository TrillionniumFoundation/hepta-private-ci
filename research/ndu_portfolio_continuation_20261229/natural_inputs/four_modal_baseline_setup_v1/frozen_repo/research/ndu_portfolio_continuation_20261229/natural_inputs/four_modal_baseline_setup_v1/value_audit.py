"""Offline values for sealed actual paths; never feeds a decision back."""
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction
import json
from pathlib import Path
import time

from four_modal_joint_v1 import four_contract as contract
from four_modal_ndu_joint_v1.controller_state import need
from four_modal_joint_v1.qualification_common import identity, write_json

from .audit_graph import prepare_batch
from .audit_runner import AuditRunner


def fraction_pair(values):
    return [Fraction.from_float(x) for x in values]


def difference(left, right):
    a,b = fraction_pair(left),fraction_pair(right)
    lower,upper = a[0]-b[1],a[1]-b[0]
    displays = []
    for value,rounding in ((lower,ROUND_FLOOR),(upper,ROUND_CEILING)):
        with localcontext() as ctx:
            ctx.prec,ctx.rounding = 80,rounding
            displays.append(str(Decimal(value.numerator)/Decimal(value.denominator)))
    return dict(exact_fraction_bounds=[str(lower),str(upper)],outward_decimal_display=displays,
        sign="positive" if lower > 0 else "negative" if upper < 0 else "undetermined")


def evaluate(args, paths, records, common, original_metadata, seal_path, seal_sha, evidence):
    output = Path(args.output)/"value_audit"; output.mkdir(mode=0o700)
    batches,prepared = [],{}
    binding3 = [contract.digest(common),common["explicit_fields"]["registry_generation"],
                contract.digest(dict(fields=common["explicit_fields"],integer_fee_rules_verified=True))]
    for index in range(3):
        raw,layout,bindings = prepare_batch(records[9*index:9*(index+1)],contract.profile_words(),binding3)
        folder = output/("batch_"+str(index)); folder.mkdir(mode=0o700)
        path = folder/"prepared_input.tsv"
        with path.open("xb") as handle:
            handle.write(raw); handle.flush()
            import os
            os.fsync(handle.fileno())
        write_json(folder/"LAYOUT.json",layout)
        prepared[str(index)] = dict(path=str(path),**identity(path),bindings=bindings)
        batches.append((raw,layout,folder))
    input_seal = write_json(output/"AUDIT_INPUTS_SEALED.json",dict(
        schema="hepta.four-baseline-fixed-native-inputs.v1",files=prepared,all_27_actual_paths_sealed=True,
        trajectory_seal_sha256=seal_sha,model_or_native_calls_while_building=0))
    runner = AuditRunner(paths,seal_path,seal_sha); evidence.audit_runner = runner
    intervals,raw_files = [],{}
    for index,(raw,layout,folder) in enumerate(batches):
        evidence.stage = "offline_audit:"+str(index)
        parsed,receipt = runner.call(raw,layout["graph"],folder/"native",args.deadline)
        need(parsed["authority"] == "DENY_ALL" and parsed["numerical_gate_passed"],
             "offline exact fixed graph and unchanged numeric gate")
        root_actions = [a for a in parsed["actions"] if a["state_id"] == 0]
        need(len(root_actions) == 9, "all nine actual fixed policies must be reported")
        for mapping,action in zip(layout["layout"],root_actions):
            need(action["local_index"] == mapping["root_action"], "all offline root actions in fixed order")
            state = parsed["states"][mapping["generation_state_id"]]
            intervals.append(dict(policy=mapping["policy"],generation=state["policy"],full_setup=action["interval"],
                audit_batch=index,root_action=mapping["root_action"],audit_work=receipt["completed_operations"]))
        for name in ("input.tsv","stdout.tsv","stderr.log","NATIVE_RECEIPT.json"):
            path = folder/"native"/name
            raw_files[str(index)+"/"+name] = dict(path=str(path),**identity(path))
    need(runner.calls == 3 and not runner.failed and [x["policy"] for x in intervals] == [x["policy"] for x in records],
         "exactly three complete nonretryable offline audits")
    sealed = dict(schema="hepta.four-baseline-native-outputs-sealed.v1",input_seal=input_seal,
                  files=raw_files,reference_opened=False,all_three_calls_completed=True)
    native_seal = write_json(output/"NATIVE_OUTPUTS_SEALED.json",sealed)
    original = original_metadata["original_generation_interval"]
    need(max(original[0],intervals[0]["generation"][0]) <= min(original[1],intervals[0]["generation"][1]),
         "original A generation policy and independent fixed-path audit intervals must intersect")
    write_json(output/"ALL_POLICY_INTERVALS.json",intervals)
    # The independent nonlinear reference is not imported until all raw native outputs seal.
    from .decimal_reference import Reference, check_intervals
    class RecordedReference(Reference):
        def __init__(self, words):
            super().__init__(words)
            self.requests = []
        def root(self, rhs, label):
            row = dict(label=label,rhs=str(rhs),status="attempted")
            self.requests.append(row)
            try:
                answer = super().root(rhs,label)
                row.update(status="returned",value=str(answer))
                return answer
            except BaseException as error:
                row.update(status="failed",error_type=type(error).__name__,error=str(error)[:512])
                raise
    reference = RecordedReference(contract.profile_words())
    try:
        decimal = reference.evaluate(records)
    except BaseException:
        write_json(output/"DECIMAL_REFERENCE_FAILED.json",dict(roots=reference.roots,lookups=reference.lookups,requests=reference.requests))
        raise
    decimal["request_attempts"] = reference.requests
    write_json(output/"DECIMAL_REFERENCE.json",decimal)
    comparison = check_intervals(decimal,intervals)
    write_json(output/"DECIMAL_COMPARISONS.json",comparison)
    need(comparison["passed"] and comparison["comparisons"] == 54, "fixed independent Decimal100 comparison")
    for row in raw_files.values():
        need(identity(row["path"]) == {k:row[k] for k in ("bytes","sha256")}, "sealed native originals unchanged")
    best = [max(x["full_setup"][i] for x in intervals[1:]) for i in range(2)]
    result = dict(schema="hepta.four-baseline-full-setup-values.v1",passed=True,policy_count=27,
        intervals=intervals,best_baseline_value_interval=best,
        ndu_minus_each_baseline=[dict(policy=x["policy"],**difference(intervals[0]["full_setup"],x["full_setup"])) for x in intervals[1:]],
        ndu_minus_best_baseline=difference(intervals[0]["full_setup"],best),
        native_input_seal=input_seal,native_output_seal=native_seal,original_A_generation_interval=original,
        original_generation_intersects=True,offline_native_calls=3,offline_receipts=runner.receipts,
        decimal_lookup_count=decimal["lookup_count"],decimal_unique_roots=decimal["unique_root_count"],
        audit_cost_not_feedback_or_deployment_setup=True,strict_advantage_is_not_a_pass_gate=True,
        natural_quality_or_new_holdout_claim=False)
    write_json(output/"VALUE_COMPARISON.json",result)
    return result
