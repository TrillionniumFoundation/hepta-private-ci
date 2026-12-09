"""Owned RR draws after source sealing; off-path forced controls are separate."""

from admission import require
from geometry import shape_for
from plan import identity
from rr.positive_rr import draw_shape, validate_shape


def predraw(p, rows):
    result = []
    for row in rows:
        roots = []
        for index, namespace in enumerate(row["root_namespaces"]):
            if row["role"] != "PREFLIGHT":
                root = shape_for(p, row, namespace)
            else:
                def coin(address, trial, probability):
                    outcome = index == 0 and address == () and trial == 0
                    return outcome, {"control": "first_root_N2_then_N1_else_N1", "scientific_random_draw": False}
                shape = draw_shape(p, coin)
                root = {"namespace": namespace, "shape": shape, "counts": validate_shape(shape, p),
                        "shape_sha256": identity(shape), "mode": "forced_off_path_bridge"}
            roots.append(root)
        result.append({"case_id": row["case_id"], "role": row["role"], "mask": row["mask"], "roots": roots})
    return result


def counts(rows, geometries):
    require(len(rows) == len(geometries), "Missing geometry")
    roots = [root for geometry in geometries for root in geometry["roots"]]
    refs = 4 * sum(row["role"] == "PREFLIGHT" for row in rows)
    outputs = sum(root["counts"]["leaf_callbacks"] for root in roots) + refs
    cores = sum(root["counts"]["core_callbacks"] for root in roots) + 3 * refs
    encoders = len(rows) + refs
    training = sum(row["role"] == "TRAIN" for row in rows)
    preflight = sum(row["role"] == "PREFLIGHT" for row in rows)
    return {"candidate_roots": len(roots), "original_references": refs, "encode": encoders,
            "delivery": outputs, "stop": outputs, "decoder": outputs, "emission": outputs, "shared": cores,
            "target_readback": len(rows), "kernel_loss": len(rows) + preflight,
            "autograd": training + 5 * preflight, "gradient_clip": training, "optimizer_step": training,
            "media_files": 4 * outputs, "tariff_credits": 10 * encoders + 40 * cores + 55 * outputs,
            "auxiliary_coin_records": sum(root["counts"]["auxiliary_coin_draws"] for root in roots)}
