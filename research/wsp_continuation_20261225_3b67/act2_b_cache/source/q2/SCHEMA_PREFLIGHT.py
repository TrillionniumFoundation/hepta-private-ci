#!/usr/bin/env python3
"""Validate only the official workload wire schema; never create an HIA service."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


C = module("schema_preflight_common", HERE / "COMMON.py")
need = C.need


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, "isolated schema-only interpreter")
    p, protocol_raw = C.protocol(HERE, args.protocol, args.protocol_sha256)
    start, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "hepta.act2-cache-recovery-schema-preflight.v1", "passed": False,
              "protocol": C.pin(protocol_raw), "schema_checks": [], "model_calls": 0,
              "reference_RN_calls": 0, "Core_calls": 0, "native_calls": 0, "HIA_service_created": False}
    before = C.check_sources(HERE, p)
    inherited = module("schema_preflight_inherited", HERE / "INHERITED.py")
    bundle = inherited.load(p, p["recovery"]["capture_job"], p["recovery"]["capture_binding"]["sha256"])
    old_helper = module("schema_preflight_package_identity", HERE / "reference/QUALIFY_RN_Q2.py")
    source = Path(p["hepta_source"])
    need(old_helper.package_identity(source) == p["hepta_package_sha256"], "fixed official schema source")
    for name, identity in p["hepta_support_sources"].items():
        C.read(source / name, identity)
    sys.path.insert(0, str(source))
    from hepta.hia_agent_contract import AgentRejected, WORKLOAD_SCHEMA, validate
    fixed, repair = inherited.repair_workload(bundle["oracle"], bundle["workload"])
    preview = C.read(HERE / "prepared/PREVIEW_WORKLOAD.json", p["recovery"]["corrected_workload"])
    need(json.loads(preview) == fixed, "same exact prepared wire projection")
    try:
        validate(bundle["workload"], WORKLOAD_SCHEMA, "workload")
    except AgentRejected as error:
        need("workload.cases[0].arguments[0]" in str(error), "original exact rejection location")
        result["schema_checks"].append({"case": "original_q1", "outcome": "rejected_as_expected", "message": str(error)})
    else:
        raise ValueError("original unsupported field unexpectedly accepted")
    prior = p["recovery"]["known_RN_q2_workload"]
    prior_raw = inherited.identified(prior)
    validate(json.loads(prior_raw), WORKLOAD_SCHEMA, "workload")
    result["schema_checks"].append({"case": "known_481_RN_q2", "outcome": "accepted", "identity": C.pin(prior_raw)})
    validate(fixed, WORKLOAD_SCHEMA, "workload")
    result["schema_checks"].append({"case": "corrected_222", "outcome": "accepted", "identity": C.pin(preview)})
    need(inherited.load(p, p["recovery"]["capture_job"], p["recovery"]["capture_binding"]["sha256"]) == bundle,
         "original provenance unchanged after schema-only validation")
    need(C.check_sources(HERE, p) == before and C.read(args.protocol) == protocol_raw and
         old_helper.package_identity(source) == p["hepta_package_sha256"], "sources unchanged")
    need(not any(name in sys.modules for name in ("torch", "numpy", "hepta.hia_agent_service")),
         "no model framework or service import")
    result.update(passed=True, repair=repair, actual_schema_validations=3,
                  wall_seconds=time.perf_counter() - start, CPU_seconds=time.process_time() - cpu)
    identity = C.write(HERE / "SCHEMA_PREFLIGHT_RESULT.json", result)
    print(json.dumps({"passed": True, "result": identity, "schema_checks": 3,
                      "new_model_or_RN_or_Core_or_native_calls": 0}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
