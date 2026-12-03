"""Exact additive catalog and cloud caller custody; historical gates remain intact."""
import hashlib
import json


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def contract_for(root):
    contract = json.loads((root / "hia/datetime_order_contract.json").read_bytes())
    require(contract["schema"] == "codex.hia.datetime-order-custody.v1",
            "datetime-order custody contract differs")
    return contract


def inverse(raw, splice):
    current, original = splice["new"].encode(), splice["old"].encode()
    require(bool(current) and raw.count(current) == 1, "exact successor splice differs")
    return raw.replace(current, original, 1)


def historical_catalog(raw, lock, contract):
    require(digest(raw) == contract["current_toolchain"], "current lock differs")
    projected = inverse(raw, contract["toolchain_splice"])
    require(digest(projected) == contract["historical_toolchain"], "historical lock differs")
    previous = json.loads(projected)
    modules = previous["modules"]
    require(len(modules) == contract["historical_module_count"]
            and len(set(modules)) == len(modules)
            and contract["added_module"] not in modules
            and lock == json.loads(raw)
            and lock == {**previous, "modules": modules + [contract["added_module"]]}
            and len(lock["modules"]) == contract["current_module_count"]
            and contract["added_module"] == "datetime_order",
            "native catalog is not the exact additive successor")
    return len(modules)


def historical_native_count(root, lock):
    return historical_catalog((root / "hia/toolchain.json").read_bytes(), lock, contract_for(root))


def historical_cloud_caller(raw, contract):
    require(digest(raw) == contract["current_cache_caller"], "current cloud caller differs")
    previous = raw
    for splice in contract["cache_caller_splices"]:
        previous = inverse(previous, splice)
    require(digest(previous) == contract["historical_cache_caller"], "historical cloud caller differs")
    return previous


def cloud_caller_projection(root, current):
    contract = contract_for(root)
    tests = (root / "codex-rs/cloud-config/src/cache_tests.rs").read_bytes()
    require(digest(tests) == contract["original_cache_tests"], "original owner tests differ")
    return historical_cloud_caller(current, contract)
