"""Fixed shared-cache image continuation; reuses the original path Ledger, not an Owner."""
import copy
import time
import torch
from torch.nn import functional as F
from model import key
from single_path_support import ORDER, Q32, CAPS, Ledger, admit_model, need, new_work

PROFILE = "hepta.shared-mean-TI-cache.visible-token-halves.v1"
TABLES = tuple((a, b) for a in ORDER for b in ORDER)
META_CAPS = dict(copy_values=154, exported_values=1116, record_units=12288)
_PRIVATE = object()


def new_meta():
    return dict(schema="hepta.shared-TI.observation.v1", attempted={k: 0 for k in META_CAPS},
        returned={k: 0 for k in META_CAPS}, events=[], first_error=None)


def observed(meta, deadline, name, charges, function):
    need(time.monotonic() < deadline and len(meta["events"]) < 16, "shared_observation_bound")
    need(all(k in META_CAPS and type(v) is int and v >= 0
             and meta["attempted"][k] + v <= META_CAPS[k] for k, v in charges.items()),
         "shared_observation_reservation")
    row = dict(name=name, charges=dict(charges), returned=False)
    meta["events"].append(row)
    for k, v in charges.items():
        meta["attempted"][k] += v
    try:
        answer = function()
        for k, v in charges.items():
            meta["returned"][k] += v
        row["returned"] = True
        need(time.monotonic() < deadline, "shared_observation_deadline")
        return answer
    except BaseException as error:
        if meta["first_error"] is None:
            meta["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def words(value):
    return tuple(float(v).hex() for v in value.reshape(-1).tolist())


class Registry:
    def __init__(self, token, policies, public, deadline, admission):
        need(token is _PRIVATE, "private_shared_registry")
        self.models, self.public, self.deadline = dict(policies), public, deadline
        self.admission = admission


@torch.no_grad()
def admit_registry(policies, public, deadline, record):
    need(type(record) is list and not record, "fresh_registry_admission")
    need(type(policies) is dict and tuple(policies) == ORDER, "shared_three_original_models")
    for name in ORDER:
        row = dict(policy=name, work=new_work(), complete=False)
        record.append(row)
        ledger = Ledger(row["work"], deadline, 14496)
        admit_model(policies[name], public, ledger)
        need(row["work"]["attempted"] == row["work"]["returned"]
             and row["work"]["returned"]["linear_mac"] == 0, "registry_no_forward")
        row["complete"] = True
    return Registry(_PRIVATE, policies, public, deadline, record)


def suffix_choice(table, token):
    need(type(table) is tuple and table in TABLES, "fixed_two_cell_suffix_table")
    need(type(token) is int and 0 <= token < 10, "visible_refined_token")
    return table[int(token >= 5)]


def run_image_refiner(model, context, base_logits, ledger):
    def linear(layer, value):
        weight, bias = model.theta[key(layer + ".weight")], model.theta[key(layer + ".bias")]
        need(value.numel() == weight.shape[1], "single_shared_suffix_row")
        answer = ledger.call(layer, dict(linear_mac=weight.numel(), linear_bias_add=bias.numel()),
                             lambda: F.linear(value, weight, bias))
        need(type(answer) is torch.Tensor and answer.dtype == torch.float64
             and answer.device.type == "cpu", "shared_suffix_float64")
        return answer
    middle = linear("image_refiner.0", context)
    middle = ledger.call("image_refiner/tanh", dict(tanh=32), middle.tanh)
    correction = linear("image_refiner.2", middle)
    logits = ledger.call("image_ti/add", dict(add=64), lambda: base_logits + correction)
    return ledger.call("image_ti/sigmoid", dict(sigmoid=64), logits.sigmoid)


class TIContinuation:
    """One real path; at most two explicitly charged counterfactual suffixes afterwards."""
    def __init__(self, registry, table):
        need(type(registry) is Registry and type(table) is tuple and table in TABLES,
             "shared_continuation_profile")
        self.registry, self.table = registry, table
        self.meta, self.state, self.started, self.sealed = new_meta(), None, False, False
        self.branch_rows, self.used, self.path_work = [], set(), None
