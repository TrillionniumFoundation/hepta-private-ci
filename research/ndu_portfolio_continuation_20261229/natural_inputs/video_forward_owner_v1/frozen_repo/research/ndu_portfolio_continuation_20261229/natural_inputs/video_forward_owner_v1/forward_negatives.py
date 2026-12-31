"""Finite causal/phase rejection checks; none may invoke a neural model."""
from copy import deepcopy
from dataclasses import replace

import torch

from durable_state_v1.budget_types import BudgetError, Cost
from durable_real_forward_v1.durable_bridge import DurableProcess
from forward_common import step
from state_codec import clone_tree


class NegativeChecks:
    def __init__(self, owner, run_id, meter):
        self.owner, self.run_id, self.meter = owner, run_id, meter
        self.rows = []

    def reject(self, name, call):
        before = self.owner.inspect(self.run_id)
        physical = deepcopy(self.meter.rows)
        try:
            call()
        except (ValueError, BudgetError) as error:
            if self.owner.inspect(self.run_id) != before or self.meter.rows != physical:
                raise ValueError("rejected operation changed owner or performed model work: "+name)
            self.rows.append(dict(name=name, rejected=True, error_type=type(error).__name__,
                owner_unchanged=True, actual_model_meter_unchanged=True))
        else:
            raise ValueError("malformed video operation was accepted: "+name)

    def before_initialize(self, process, context):
        self.reject("advance_before_initialize", lambda:process.step("advance"))
        self.reject("readout_before_initialize", lambda:process.step("readout"))
        wrong = context.clone()
        wrong.flatten()[0] = 1.0 if float(wrong.flatten()[0]) < 0.5 else 0.0
        self.reject("changed_raw_context_digest", lambda:process.step("initialize", wrong))
        self.reject("context_wrong_dtype", lambda:process.step("initialize", context.double()))
        self.reject("context_future_length_rejected", lambda:process.step("initialize",
            torch.cat((context, context[:, -1:]), 1)))
        binding = replace(process.binding, resource_profile_digest="0"*64)
        self.reject("wrong_binding_before_registration", lambda:DurableProcess.register(
            self.owner, self.run_id, "wrong-binding", process.adapter, binding))

    def after_prefix(self, process, context):
        self.reject("readout_without_own_feedback_advance", lambda:process.step("readout"))
        self.reject("external_feedback_argument_rejected", lambda:process.step("advance", process.payload["history"][-1]))
        self.reject("raw_context_reencode_on_advance_rejected", lambda:process.step("advance", context))
        payload = clone_tree(process.payload)
        payload["pending"].flatten()[0] = 1.0 if float(payload["pending"].flatten()[0]) < 0.5 else 0.0
        self.reject("pending_is_not_own_emitted_frame", lambda:process.adapter.validate(payload))
        wrong_last = clone_tree(process.payload)
        wrong_last["state"]["last"].flatten()[0] = 1.0 if float(wrong_last["state"]["last"].flatten()[0]) < 0.5 else 0.0
        self.reject("last_frame_is_not_last_actual_feedback", lambda:process.adapter.validate(wrong_last))
        wrong_count = clone_tree(process.payload)
        wrong_count["action_index"] += 1
        self.reject("phase_action_count_disagreement", lambda:process.adapter.validate(wrong_count))
        wrong_shape = clone_tree(process.payload)
        wrong_shape["state"]["neural"][0] = (wrong_shape["state"]["neural"][0][0][:1],
                                              wrong_shape["state"]["neural"][0][1])
        self.reject("patch_bank_shape_disagreement", lambda:process.adapter.validate(wrong_shape))

    def after_terminal(self, process):
        self.reject("advance_after_fourth_output", lambda:process.step("advance"))
        self.reject("fifth_output_rejected", lambda:process.step("readout"))


def stop_new(owner, stores, input_digest, meter):
    """An actual zero-neural stop is not four-frame completion."""
    before = deepcopy(meter.rows)
    run_id = "new-video-stop"
    owner.create_run(run_id, Cost(0,0,0,0), stores.objective_digest, maximum_operations=4,
                     maximum_retained_bytes=1024*1024)
    adapter, binding = stores.video.adapter(input_digest, stores.objective_digest)
    process = DurableProcess.register(owner, run_id, "video", adapter, binding)
    record = step(process, "stop")
    view = owner.inspect(run_id)
    passed = (meter.rows == before and process.payload["phase"] == "TERMINAL"
        and not process.payload["history"] and process.payload["state"] is None
        and view["run"]["used_operations"] == 1 and not any(view["run"]["remaining"].values())
        and record["observed_cost"] == dict(dense_macs=0, neural_calls=0, events=0, output_bytes=0))
    if not passed:
        raise ValueError("NEW-stop accounting or completion semantics changed")
    return dict(passed=passed, record=record, generated_frames=0, complete_video_service=False,
                owner=view, actual_model_meter_unchanged=True)
