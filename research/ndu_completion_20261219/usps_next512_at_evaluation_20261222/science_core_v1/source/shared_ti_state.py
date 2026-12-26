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
