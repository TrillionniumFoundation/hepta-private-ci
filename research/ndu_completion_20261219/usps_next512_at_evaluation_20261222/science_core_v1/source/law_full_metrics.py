"""Initial/final four-metric snapshot: one original full tree per batch.
No extra generator forward for pixel. This continuous F64 table is not a q+ certificate.
"""
import torch
import selected_metrics as core
from model import JointLowCost, WIDTHS, BUDGET, FEE

FULL_MAC_PER_CONTEXT = 646432


def new_work():
    return dict(schema="hepta.same-mu.full-metrics-work.v1", planned_mac=None,
                linear_attempted_mac=0, linear_returned_mac=0,
                moment_exp_attempted_elements=0, moment_exp_returned_elements=0,
                metric_events=[], metric_scalar_attempted=0, metric_scalar_returned=0,
                completed=False, first_error=None)


def full_metrics(model, inputs, target, label, *, work, arm="joint",
                 forward_mac_limit=64 * FULL_MAC_PER_CONTEXT,
                 capture_law_snapshot=False):
    core.need(type(work) is dict and work == new_work(), "fresh_full_metric_work")
    try:
        core.need(type(capture_law_snapshot) is bool, "literal_law_snapshot_flag")
        core._model(model, arm)
        for name in ("draft", "tree", "mlp", "action_probabilities", "terminal_mass", "flat_rewards"):
            method = getattr(model, name)
            core.need(getattr(method, "__func__", method) is getattr(JointLowCost, name),
                      "fixed_full_tree_operation")
        core.need(type(inputs) is torch.Tensor and inputs.ndim == 2, "full_input_rank")
