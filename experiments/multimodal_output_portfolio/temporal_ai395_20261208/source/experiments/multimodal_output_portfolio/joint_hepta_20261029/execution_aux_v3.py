"""Identity of execution state omitted from a module's persistent state_dict.

V3 matched-summary projections use nonpersistent buffers. Those buffers and
module training flags can affect behavior even when all parameter bytes and
configuration are unchanged, so an episode binds and checks them separately.
"""

from .model import tensor_digest


def auxiliary_snapshot(model):
    persistent = set(model.state_dict())
    return {"nonpersistent_buffers": {name: value for name, value in model.named_buffers()
                                      if name not in persistent},
            "training_flags": {name: module.training for name, module in model.named_modules()}}


def auxiliary_snapshot_digest(model):
    return tensor_digest(auxiliary_snapshot(model))
