# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Receipt adapter for the existing frozen row-wise Ledger, not a new observer."""
from hashlib import sha256
import json
from host_backend import require

LEDGER_SHA256 = "21fa6d9968ade5f5a2681100a4d4a879f69a41ac276e7a5eb167a6fe15b8797c"
LAYERS = {"encoder.0": (128, 32), "encoder.2": (32, 16), "text_head": (16, 10),
          "image_head": (16, 64), "text_refiner.0": (90, 32), "text_refiner.2": (32, 10),
          "image_refiner.0": (90, 32), "image_refiner.2": (32, 64)}
ROUTE_MACS = {"STOP": 6080, "T": 9568, "TI": 14496, "I": 11296, "IT": 14496}


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "E_LINEAR_DUPLICATE_JSON")
        out[key] = value
    return out


def no_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def observed_cost(raw, *, expected_sha256, source_sha256, scope, route=None):
    """Read a bound saved Ledger.report(). Authentic execution needs its Owner/H
    closure; byte identity and this arithmetic do not themselves prove execution."""
    require(type(raw) is bytes and len(raw) <= 1 << 20
            and sha256(raw).hexdigest() == expected_sha256
            and source_sha256 == LEDGER_SHA256, "E_LINEAR_SOURCE_BINDING")
    require(scope in ("live_selected_path", "counterfactual_audit_row"), "E_LINEAR_SCOPE")
    report = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=no_constant)
    calls = report["calls"]
    require(type(calls) is list and len(calls) <= 504, "E_LINEAR_CALL_COUNT")
    attempted, returned, generator, actor = 0, 0, 0, 0
    complete = report.get("binding_restore_observed") is True and bool(calls)
    for index, row in enumerate(calls):
        require(type(row["index"]) is int and row["index"] == index, "E_LINEAR_SEQUENCE")
        require(row["kind"] in ("actor", "generator"), "E_LINEAR_KIND")
        if row["kind"] == "actor":
            require(row["name"] in ("actor0", "actorT", "actorI"), "E_LINEAR_ACTOR")
            width, height = 96, 3
            weight_shape = [width, height]
        else:
            require(row["name"] in LAYERS, "E_LINEAR_LAYER")
            width, height = LAYERS[row["name"]]
            weight_shape = [height, width]
        shape = row["input_shape"]
        require(type(shape) is list and len(shape) in (2, 3)
                and all(type(v) is int for v in shape)
                and shape[-1] == width and all(v == 1 for v in shape[:-1])
                and row["weight_shape"] == weight_shape and row["bias_shape"] == [height],
                "E_LINEAR_REGISTERED_SHAPE")
        macs = width * height
        require(type(row["macs"]) is int and row["macs"] == macs
                and row["cumulative_before"] == attempted, "E_LINEAR_MACS")
        require(type(row["operation_returned"]) is bool and type(row["returned"]) is bool
                and (not row["returned"] or row["operation_returned"]), "E_LINEAR_OUTCOME")
        require(all(type(row[k]) is int and row[k] >= 0
                    for k in ("cumulative_before", "cumulative_after")), "E_LINEAR_COUNT_TYPE")
        attempted += macs
        require(row["cumulative_after"] == attempted, "E_LINEAR_CUMULATIVE")
        if row["operation_returned"]:
            returned += macs
            if row["kind"] == "generator":
                generator += macs
            else:
                actor += macs
        complete = complete and row["returned"] is True
    require(all(type(report[k]) is int and report[k] >= 0 for k in
                ("attempted_macs", "returned_macs", "generator_macs", "actor_macs")),
            "E_LINEAR_TOTAL_TYPE")
    require(report["attempted_macs"] == attempted and report["returned_macs"] == returned
            and report["generator_macs"] == generator and report["actor_macs"] == actor,
            "E_LINEAR_TOTALS")
    cap = 14496 if scope == "live_selected_path" else 680992
    require(attempted <= cap, "E_LINEAR_REGISTERED_CAP")
    if complete and scope == "live_selected_path":
        require(route in ROUTE_MACS and returned == ROUTE_MACS[route], "E_LINEAR_ROUTE")
    return dict(schema="ndu.registered-linear-cost.v1", scope=scope, route=route,
                receipt_sha256=expected_sha256, ledger_source_sha256=source_sha256,
                cost_ledger_complete=complete, calls=len(calls), attempted_macs=attempted,
                operation_returned_macs=returned, generator_macs=generator, actor_macs=actor,
                physical_fee_conversion=None, hardware_FLOPs=None,
                budget_scope="actual registered Linear calls; no wall-speed or total-compute equivalence")
