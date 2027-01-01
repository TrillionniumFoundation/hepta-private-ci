"""Explicit JSON checkpoint for the frozen two-cell organ; no pickle or state relabeling."""
from pathlib import Path
import hashlib
import json
import math
import re
import copy

import numpy as np

from ..clock_organ_20261230 import model as frozen
from ..leased_stem_20261230.model import State, immutable

SCHEMA = "hepta.hcsn.clock-organ-checkpoint.v1"
CLOCK_COMMIT = "8085f98a61193c461fbe61a5786c77d794d374f8"
CLOCK_RELEASE_COMMIT = "50e89500d0c1b33963646dd19b5f794614865ff4"
CLOCK_SOURCE_SHA256 = "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6"
METHODS = ("hcsn_fast", "hcsn_slow", "uniform", "hcsn_mix", "hcsn_equal",
           "ewma_fast", "ewma_slow", "ewma_mix", "ewma_equal", "unknown_bayes", "last", "majority")
MAX_OBSERVATIONS = 2**52-2


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def plain(value):
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return plain(value.item())
    if isinstance(value, dict):
        if not all(type(key) is str for key in value):
            raise ValueError("JSON keys must be strings")
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("only finite explicit JSON values are allowed")


def canonical(value):
    return json.dumps(plain(value), sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def exact_keys(obj, names):
    if type(obj) is not dict or set(obj) != set(names):
        raise ValueError("checkpoint keys do not match the fixed schema")


def integer(value, maximum=MAX_OBSERVATIONS):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("bounded integer counter required")
    return value


def number(value, nonnegative=False):
    if type(value) not in (int, float) or not math.isfinite(value) or (nonnegative and value < 0):
        raise ValueError("finite scalar required")
    return float(value)


def array(value, shape):
    def numeric(item):
        if type(item) is list:
            return all(numeric(x) for x in item)
        return type(item) in (int, float) and math.isfinite(item)
    if not numeric(value):
        raise ValueError("finite numeric JSON array required")
    result = np.asarray(value, dtype="<f8")
    if result.shape != shape or not np.isfinite(result).all():
        raise ValueError("checkpoint array shape or finite-domain mismatch")
    return result


def identity(organ, owner_protocol_commit):
    if not re.fullmatch(r"[0-9a-f]{40}", owner_protocol_commit):
        raise ValueError("40-hex owner protocol reference required")
    source_sha = sha(Path(frozen.__file__).read_bytes())
    if source_sha != CLOCK_SOURCE_SHA256:
        raise ValueError("frozen clock source changed")
    local = Path(__file__).parent
    return dict(schema=SCHEMA, clock_commit=CLOCK_COMMIT, clock_release_commit=CLOCK_RELEASE_COMMIT,
        clock_source_sha256=source_sha,
        owner_protocol_commit=owner_protocol_commit,
        owner_source_sha256={name: sha((local/name).read_bytes()) for name in ("codec.py", "owner.py")},
        artifacts=dict(frozen.ARTIFACT_SHA256), artifact_commit=frozen.ARTIFACT_COMMIT,
        models={name: dict(model_id=cell.identity, core_id=cell.core_id, runtime_id=cell.runtime)
                for name, cell in organ.cells.items()})


def gate_dict(gate):
    return dict(log_weights=gate.log_weights, expert_loss=gate.expert_loss, mixture_loss=gate.mixture_loss)


def stored_state_margin(cell, state, last, closed):
    """Reconstruct the frozen readout in its original operation order, without renewal."""
    if np.any(cell.core["input_projection.weight"][:, 1:] != 0):
        raise ValueError("checkpoint profile requires the fixed nuisance-independent projection")
    x = np.zeros(32)
    x[0] = 0. if closed else last
    c = cell.config
    hidden = cell.core["input_projection.weight"] @ x+cell.core["input_projection.bias"]
    for layer in range(c.layers):
        prefix = "blocks."+str(layer)+"."
        norm = np.sqrt(np.mean(hidden*hidden)+c.rms_eps)
        u = hidden/norm
        gate = cell.core[prefix+"gate.weight"] @ u+cell.core[prefix+"gate.bias"]
        mix = 6*(state.boundary[layer]-.375)/(1+np.exp(-np.clip(gate, -700, 700)))
        hidden = hidden+c.effective_residual_scale*(
            cell.core[prefix+"out.weight"] @ mix+cell.core[prefix+"out.bias"])
    features = np.r_[hidden, 2*(state.memory @ cell.memory_weights-.5),
                     state.receipt, float(cell.exact_receipt and state.receipt == 0), 1.]
    outputs = cell.readout.astype(np.float64) @ features
    return frozen.margin(outputs)


def snapshot(organ, owner_identity, losses):
    return plain(dict(schema=SCHEMA, identity=owner_identity, cumulative_losses=losses,
        organ=dict(states={name: dict(core_id=s.core_id, cursor=s.cursor, physical_time=s.physical_time,
                    boundary=s.boundary, ready=s.ready, memory=s.memory,
                    receipt=s.receipt, receipt_cursor=s.receipt_cursor) for name, s in organ.states.items()},
            margins=organ.margins, ewma=organ.ewma, decays=organ.decays,
            hcsn_gate=gate_dict(organ.hcsn_gate), ewma_gate=gate_dict(organ.ewma_gate),
            bayes=dict(p=organ.bayes.p, h=organ.bayes.h, log_odds=organ.bayes.log_odds,
                log_weights=organ.bayes.log_weights, component_loss=organ.bayes.component_loss,
                mixture_loss=organ.bayes.mixture_loss, observations=organ.bayes.observations),
            last=organ.last, total=organ.total, observations=organ.observations,
            forward_calls=organ.forward_calls, pending=organ.pending, closed=organ.closed)))


def restore(data, owner_identity):
    """Validate identity, shapes and frontier before any real core forward.

    A separate zero-core-step shadow forecast verifies private pending. The
    stored pending values, not that shadow's values, are then restored.
    """
    exact_keys(data, ("schema", "identity", "cumulative_losses", "organ"))
    if data["schema"] != SCHEMA or canonical(data["identity"]) != canonical(owner_identity):
        raise ValueError("checkpoint owner/model/runtime identity mismatch")
    organ = frozen.ClockOrgan()
    actual = identity(organ, owner_identity["owner_protocol_commit"])
    if canonical(actual) != canonical(owner_identity):
        raise ValueError("current source or runtime does not match checkpoint")
    d = data["organ"]
    exact_keys(d, ("states", "margins", "ewma", "decays", "hcsn_gate", "ewma_gate", "bayes",
                   "last", "total", "observations", "forward_calls", "pending", "closed"))
    organ.observations = integer(d["observations"])
    if type(d["closed"]) is not bool:
        raise ValueError("explicit closed flag required")
    organ.closed = d["closed"]
    frontier = organ.observations+int(organ.closed)
    organ.forward_calls = integer(d["forward_calls"], 2**53)
    if organ.forward_calls != 2*frontier:
        raise ValueError("committed core-call frontier mismatch")
    exact_keys(d["states"], ("fast", "slow"))
    for name, cell in organ.cells.items():
        state = d["states"][name]
        exact_keys(state, ("core_id", "cursor", "physical_time", "boundary", "ready", "memory",
                           "receipt", "receipt_cursor"))
        cursor = integer(state["cursor"], MAX_OBSERVATIONS+1)
        clock = number(state["physical_time"], True)
        if cursor != frontier or clock != float(frontier):
            raise ValueError("two-core cursor/time frontier mismatch")
        c = cell.config
        obj = State(state["core_id"], cursor, clock,
            immutable(array(state["boundary"], (c.layers, c.width))),
            immutable(array(state["ready"], (c.layers, c.width))),
            immutable(array(state["memory"], (4, len(cell.rates)))), state["receipt"], state["receipt_cursor"])
        cell.validate_state(obj)
        organ.states[name] = obj
    organ.margins, organ.ewma = array(d["margins"], (2,)), array(d["ewma"], (2,))
    if np.any(abs(organ.ewma) > 1+1e-12) or not np.array_equal(array(d["decays"], (2,)), organ.decays):
        raise ValueError("EWMA state or fixed time constants changed")
    organ.last, organ.total = number(d["last"]), number(d["total"])
    if (organ.last not in ((0.,) if organ.observations == 0 else (-1., 1.))
            or abs(organ.total) > organ.observations or organ.total != int(organ.total)
            or (organ.observations-int(organ.total)) % 2):
        raise ValueError("observed-symbol accumulator mismatch")
    expected_margins = (np.zeros(2) if not organ.observations and not organ.closed else
        np.asarray([stored_state_margin(cell, organ.states[name], organ.last, organ.closed)
                    for name, cell in organ.cells.items()]))
    if not np.array_equal(organ.margins, expected_margins):
        raise ValueError("stored margins disagree with the complete core state and frozen readout")

    def log_weights(value, size):
        a = array(value, (size,))
        if abs(float(np.logaddexp.reduce(a))) > 1e-10:
            raise ValueError("unnormalized log weights")
        return a

    for key in ("hcsn_gate", "ewma_gate"):
        source, gate = d[key], getattr(organ, key)
        exact_keys(source, ("log_weights", "expert_loss", "mixture_loss"))
        gate.log_weights = log_weights(source["log_weights"], 3)
        gate.expert_loss = array(source["expert_loss"], (3,))
        gate.mixture_loss = number(source["mixture_loss"], True)
        if np.any(gate.expert_loss < 0):
            raise ValueError("negative cumulative expert loss")
    b, bank = d["bayes"], organ.bayes
    exact_keys(b, ("p", "h", "log_odds", "log_weights", "component_loss", "mixture_loss", "observations"))
    for name in ("p", "h"):
        if not np.array_equal(array(b[name], (12,)), getattr(bank, name)):
            raise ValueError("fixed HMM hypotheses changed")
    bank.log_weights = log_weights(b["log_weights"], 12)
    bank.log_odds = array(b["log_odds"], (12,))
    bank.component_loss = array(b["component_loss"], (12,))
    bank.mixture_loss = number(b["mixture_loss"], True)
    bank.observations = integer(b["observations"])
    if bank.observations != organ.observations or np.any(bank.component_loss < 0):
        raise ValueError("HMM count or loss mismatch")
    exact_keys(data["cumulative_losses"], METHODS)
    losses = {name: number(value, True) for name, value in data["cumulative_losses"].items()}
    for prefix, gate in (("hcsn", organ.hcsn_gate), ("ewma", organ.ewma_gate)):
        for index, method in enumerate((prefix+"_fast", prefix+"_slow", "uniform")):
            if losses[method] != float(gate.expert_loss[index]):
                raise ValueError("duplicated cumulative expert losses disagree")
        if losses[prefix+"_mix"] != gate.mixture_loss:
            raise ValueError("duplicated cumulative mixture losses disagree")
    # Probability-domain -log(p) and HMM cached log(p) are not bitwise identical.
    if abs(losses["unknown_bayes"]-bank.mixture_loss) > 1e-10*max(1, organ.observations):
        raise ValueError("HMM cumulative loss consistency diagnostic failed")
    if d["pending"] is not None:
        if organ.closed:
            raise ValueError("closed organ cannot have pending forecast")
        shadow = copy.copy(organ)  # predict only assigns pending; all forecasts are pure.
        shadow.predict()  # Validation arithmetic, no Stem.step and no published new forecast.
        stored = d["pending"]
        if canonical(shadow.pending) != canonical(stored):
            raise ValueError("private pending forecast does not match the stored full frontier")
        private = {key: dict(value) for key, value in stored.items()}
        for key in ("hcsn", "ewma"):
            for field in ("experts", "weights"):
                private[key][field] = array(stored[key][field], (3,))
        for field in ("prior_log_odds", "log_plus", "log_minus"):
            private["bayes"][field] = array(stored["bayes"][field], (12,))
        organ.pending = private  # Restore the already locked checkpoint values exactly.
    return organ, losses
