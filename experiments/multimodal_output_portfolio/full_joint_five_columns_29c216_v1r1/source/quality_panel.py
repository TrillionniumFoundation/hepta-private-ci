"""Explicit four-quality input closure; no codec, target read or inferred quality."""
from fractions import Fraction
import hashlib
import json
import numpy as np
import mm4_live_reverse as old
from natural400_common import owned
from multi_contract import COLUMNS, TERMINALS, SHAPES, bars, sha, call, keep
import ce_columns

_ISSUED = {}


def _projection(x):
    if type(x) is np.ndarray:
        return {"dtype": x.dtype.str, "shape": list(x.shape),
                "bytes_sha256": hashlib.sha256(x.tobytes(order="C")).hexdigest()}
    if type(x) is Fraction:
        return {"fraction": [str(x.numerator), str(x.denominator)]}
    if type(x) is float:
        if not np.isfinite(x) and x != -np.inf:
            raise ValueError("Finite panel scalar or absent-support -inf")
        return {"f64_hex": x.hex()}
    if type(x) is tuple:
        return {"tuple": [_projection(v) for v in x]}
    if type(x) is list:
        return {"list": [_projection(v) for v in x]}
    if type(x) is dict:
        if any(type(k) is not str for k in x):
            raise ValueError("String-key panel structure")
        return {k: _projection(v) for k, v in sorted(x.items())}
    if x is None or type(x) in (str, int, bool):
        return x
    raise TypeError("Unsupported panel field")


def identity(panel):
    p = {k: v for k, v in panel.items() if k != "identity"}
    return hashlib.sha256(json.dumps(_projection(p), sort_keys=True,
        ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def _admit(result, frame, definitions):
    keys = {"output_identity", "definition_identities", "value_source_identity",
            "kinds", "values", "output_gradients", "hard_gradient"}
    if type(result) is not dict or set(result) != keys:
        raise ValueError("Complete fixed four-quality provider record")
    if result["output_identity"] != frame.output.identity or result["hard_gradient"] is not False:
        raise ValueError("Actual output binding; no derivative of hard codec invented")
    if result["definition_identities"] != definitions:
        raise ValueError("Same four predeclared quality functions")
    sha(result["value_source_identity"], "actual provider value source")
    if (type(result["values"]) is not tuple or len(result["values"]) != 4
            or any(type(v) is not Fraction or not 0 <= v <= 1 for v in result["values"])):
        raise ValueError("Four exact returned qualities in [0,1]")
    if any(max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096 for v in result["values"]):
        raise ValueError("Bounded exact returned Fraction words")
    if (type(result["kinds"]) is not tuple or len(result["kinds"]) != 4
            or type(result["output_gradients"]) is not tuple or len(result["output_gradients"]) != 4):
        raise ValueError("Four explicit terminal derivative scopes")
    gradients = []
    for kind, grad in zip(result["kinds"], result["output_gradients"]):
        if kind == "retained_hard_constant":
            if grad is not None:
                raise ValueError("Frozen hard payoff has no continuous generator edge")
            gradients.append(None)
        elif kind in ("declared_smooth_quality", "declared_hard_lower"):
            gradients.append(bars(grad, SHAPES, "declared complete quality gradient"))
        else:
            raise ValueError("No unsupported hard-codec differential")
    return dict(result, output_gradients=tuple(gradients))


def build(live, provider, definitions, *, retain):
    if type(live) is not old.LiveTape or live.reversed or not callable(provider):
        raise ValueError("Unused actual old N2 objective, explicit provider")
    if len(_ISSUED) >= 2:
        raise ValueError("At most two outstanding quality panels; close the earlier transaction")
    if type(definitions) is not tuple or len(definitions) != 4:
        raise ValueError("Four frozen quality definitions")
    for d in definitions:
        sha(d, "quality definition")
    all_values = []
    kinds = None
    for i, row in enumerate(live.rows):
        old._validate_common(live.base, live.actuator, row)
        values = []
        for index, key in enumerate(TERMINALS):
            frame = row["frames"][key]
            returned = call(retain, "quality.row%d.terminal%d" % (i, index),
                            provider, i, key, frame)
            value = _admit(returned, frame, definitions)
            if kinds is None:
                kinds = value["kinds"]
            elif kinds != value["kinds"]:
                raise ValueError("Do not mix terminal objectives/scopes within a column")
            values.append(value)
        all_values.append(tuple(values))
    columns = []
    for m, name in enumerate(COLUMNS[1:]):
        locals_ = []
        for i, row in enumerate(live.rows):
            records = all_values[i]
            action_values = [float(records[0]["values"][m])]
            events = []
            for a in range(4):
                p = float(row["frames"][("paid", a, -1)].routing["signal"].probability_plus[0])
                if not 1.0/16.0 <= p <= 15.0/16.0:
                    raise ValueError("Same two-atom event law")
                vals = owned(np.array([records[1+2*a+j]["values"][m] for j in range(2)],
                                      dtype="<f8"))
                logs = call(retain, name+".row%d.event%d.logs" % (i, a),
                            _event_logs, p)
                cell = ce_columns.evaluate(logs, vals, normalized=True, retain=retain,
                                           label=name+".row%d.event%d" % (i, a))
                events.append({"probability_plus": p, "cell": cell})
                action_values.append(cell["value"])
            action = ce_columns.evaluate(row["policy_return"]["log_policy"],
                owned(np.array(action_values, dtype="<f8")), normalized=True,
                retain=retain, label=name+".row%d.action" % i)
            locals_.append({"action": action, "events": tuple(events)})
        context = ce_columns.evaluate(live.context_logs[0],
            owned(np.array([x["action"]["value"] for x in locals_], dtype="<f8")),
            normalized=True, retain=retain, label=name+".context")
        columns.append({"name": name, "kind": kinds[m], "rows": tuple(locals_),
                        "context": context, "gross_quality_no_cash_fee_subtracted": True})
    panel = {"schema": "ndu.four-quality-panel.v1",
        "actuator_identity": live.actuator.identity,
        "base_identity": live.base.identity,
        "row_identities": tuple(row["identity"] for row in live.rows),
        "root_input_identities": tuple(row["root"].input_tape.identity for row in live.rows),
        "context_log_words": owned(live.context_logs),
        "policy_identities": tuple(row["policy_return"]["identity"] for row in live.rows),
        "definitions": definitions, "terminals": tuple(all_values), "columns": tuple(columns),
        "new_native_calls": 0, "internal_codec_or_hard_quality_scoring_calls": 0,
        "quality_provider_returns_required": 18, "inferred_from_old_joint_quality": False}
    panel["identity"] = identity(panel)
    keep(retain, "quality.complete_panel_return", panel)
    _ISSUED[id(panel)] = (panel, live, panel["identity"])
    return panel


def _event_logs(p):
    return owned(np.log(np.array([1.0-p, p], dtype="<f8")))


def validate(panel, live):
    issued = _ISSUED.get(id(panel))
    if issued is None or issued[0] is not panel or issued[1] is not live:
        raise ValueError("Same actually issued panel and live graph, no hand-built posterior")
    if (type(panel) is not dict or panel.get("schema") != "ndu.four-quality-panel.v1"
            or panel.get("identity") != issued[2] or panel.get("identity") != identity(panel)
            or panel["row_identities"] != tuple(r["identity"] for r in live.rows)
            or panel["actuator_identity"] != live.actuator.identity
            or panel["base_identity"] != live.base.identity
            or panel["root_input_identities"] != tuple(r["root"].input_tape.identity for r in live.rows)
            or panel["policy_identities"] != tuple(r["policy_return"]["identity"] for r in live.rows)
            or panel["context_log_words"].tobytes() != live.context_logs.tobytes()):
        raise ValueError("Full same-forward quality panel")
    for i, row in enumerate(live.rows):
        for j, key in enumerate(TERMINALS):
            _admit(panel["terminals"][i][j], row["frames"][key], panel["definitions"])
    return panel


def release(panel):
    """Release only this transaction binding; it does not close the native session."""
    _ISSUED.pop(id(panel), None)
