"""Replay real synthetic research outputs and export v2 Rust interop fixtures.

No issuer, source-use grant, gradient, selection or production claim is made.
The owner/signature setup in the Rust tests is a separate, explicit test fixture.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import shutil
import tarfile

import numpy as np


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).digest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def checked_sources(directory, recorded):
    actual = {name: sha((directory / name).read_bytes()).hex() for name in recorded}
    if actual != recorded:
        raise ValueError(f"source code changed since retained run: {directory}")
    return actual


def em_source(directory):
    raw = (directory / "CHECKS_MAIN.json").read_bytes()
    report = json.loads(raw)
    sources = checked_sources(directory, report["source_sha256"])
    if not report["synthetic_only"] or report["full_network_training"] or report["performance_claim"]:
        raise ValueError("expected the bounded synthetic EM run")
    sys.path.insert(0, str(directory))
    implementation = load_module("first_passage", directory / "first_passage.py")
    checks = load_module("hcsn_archived_em_check", directory / "check.py")
    observation = checks.fixture()
    model = implementation.FirstPassageWrite(observation, lam=.2)
    weights = np.zeros(model.dim)
    trace = [model.objective(weights)]
    for _ in range(report["em"]["iterations"]):
        weights = model.em_step(weights)
        trace.append(model.objective(weights))
    archived = np.asarray(report["em"]["final_weights"])
    error = float(np.max(abs(weights - archived)))
    if error > 2e-12 or np.max(abs(np.asarray(trace) - report["em"]["objective_trace"])) > 2e-11:
        raise ArithmeticError("archived EM run does not replay")
    data = {name: getattr(observation, name).tolist() for name in
            ("features", "distance", "sigma", "window", "symbols", "label")}
    frozen = {name: data[name] for name in ("distance", "sigma", "window")}
    features = data["features"][0][0]
    return dict(
        name="em", family=0, rule=0, weights=archived.reshape(-1, 1), initial=np.zeros((model.dim, 1)),
        features=features, updates=report["em"]["iterations"], data=data,
        feature=dict(seed=2026122531, construction="check.fixture fixed Gaussian features", dimension=model.dim),
        dynamics=dict(model=report["model_identity"], learned="linear drift only", frozen=frozen),
        time=dict(kind="independent reset windows", windows=data["window"]),
        objective=dict(kind="terminal-symbol negative log likelihood", ridge=.2),
        sources=sources, source_artifact_sha256=sha(raw).hex(),
        solver=dict(method="stopped_path_EM", synthetic_only=True, full_network_training=False,
                    replay_trace=trace, archived_trace=report["em"]["objective_trace"],
                    archived_weights=archived.tolist(), replay_weight_max_error=error),
        evaluation=dict(scope="synthetic replay and scalar drift", archived_status=report["status"],
                        max_objective_increase=float(np.max(np.diff(trace))), performance_claim=False),
        cost=dict(scope="archived complete synthetic check suite, not this export", seconds=report["seconds"],
                  environment=report["environment"], independently_attested=False))


def edit_source(directory):
    raw = (directory / "analytic_fixture.json").read_bytes()
    report = json.loads(raw)
    sources = checked_sources(directory, report["implementation_sha256"])
    if report["evidence_kind"] != "synthetic_analytic_fixture" or report["production_claim"]:
        raise ValueError("expected the explicit synthetic analytic fixture")
    sys.path.insert(0, str(directory))
    domain_module = load_module("target_domain", directory / "target_domain.py")
    implementation = load_module("strict_output", directory / "strict_output.py")
    features = np.asarray(report["features"])
    before = np.asarray(report["weights_before"])
    model = implementation.StrictOutput(features, before, lam=report["ridge"])
    domain = domain_module.ProbabilityTargets(model.base, np.asarray(report["target_lower"]),
                                             np.asarray(report["target_upper"]))
    delta, _, solve_report = model.solve(domain, tol=1e-10)
    weights = np.asarray(report["weights_after"])
    error = float(np.max(abs(before + delta - weights)))
    if error > 2e-12 or np.max(abs(features @ weights - report["output_probability"])) > 2e-12:
        raise ArithmeticError("analytic edit fixture does not replay")
    data = {key: report[key] for key in ("features", "target_lower", "target_upper", "protected_columns")}
    return dict(
        name="edit", family=1, rule=1, weights=weights, initial=before, features=features[0].tolist(),
        updates=1, data=data, feature=dict(kind="fixed support features", values=report["features"]),
        dynamics=dict(kind="linear readout", target_encoding=report["target_encoding"],
                      protected_columns=report["protected_columns"], support_only=True),
        time=dict(kind="one committed parameter-block edit; no neuron time integration"),
        objective=dict(kind=report["method"], ridge=report["ridge"],
                       target_lower=report["target_lower"], target_upper=report["target_upper"]),
        sources=sources, source_artifact_sha256=sha(raw).hex(), solver=report,
        evaluation=dict(scope="synthetic fixed-support analytic edit replay", replay_weight_max_error=error,
                        output=report["output_probability"], gap=solve_report["gap"], production_claim=False),
        cost=dict(scope="single archived edit", measured_seconds=None,
                  measurement_status="no isolated edit timing retained", independently_attested=False))


def real_edit_source(directory, edit_directory, baseline_repository):
    raw = (directory / "real_edit_example.json").read_bytes()
    metadata = json.loads(raw)
    run = json.loads((directory / "result.json").read_bytes())
    array_path = directory / "real_edit_example.npz"
    if sha(array_path.read_bytes()).hex() != metadata["arrays_sha256"] or metadata["production_claim"]:
        raise ValueError("real SHD parameter source mismatch")
    source_roots = (edit_directory.parents[2], baseline_repository)
    archive_path = edit_directory / "evidence/primary_source_v1.tar.gz"
    archived = {}
    if archive_path.exists():
        with tarfile.open(archive_path) as archive:
            for member in archive.getmembers():
                if member.isfile():
                    archived[(Path(member.name).name, sha(archive.extractfile(member).read()).hex())] = True
    sources = {}
    for old_path, expected in run["source_sha256"].items():
        relative = "tools/" + old_path.split("/tools/", 1)[1]
        source = next((root / relative for root in source_roots if (root / relative).exists()), None)
        live_matches = source is not None and sha(source.read_bytes()).hex() == expected
        if Path(relative).name in {"strict_output.py", "target_domain.py"} and not live_matches:
            raise ValueError(f"current replay solver differs from retained SHD source: {relative}")
        if not live_matches and (Path(relative).name, expected) not in archived:
            raise ValueError(f"SHD source changed since recorded run: {relative}")
        sources[relative] = expected
    record = next(row for row in run["records"] if row["group"] == 0
                  and not row["protected"] and row["level"] == "physical12")
    if record["support"] != metadata["source_group"] or record["editors"]["strict_output"] != metadata["source"]:
        raise ValueError("SHD evaluation does not match source parameters")
    with np.load(array_path, allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    sys.path.insert(0, str(edit_directory))
    domain_module = load_module("target_domain", edit_directory / "target_domain.py")
    implementation = load_module("strict_output", edit_directory / "strict_output.py")
    model = implementation.StrictOutput(arrays["features"], arrays["weights_before"], arrays["protected_columns"])
    domain = domain_module.ProbabilityTargets(model.base, arrays["lower"], arrays["upper"])
    delta, _, replay = model.solve(domain, maxiter=4096, tol=1e-8, inner_maxiter=2048, inner_tol=1e-11)
    error = float(np.max(abs(arrays["weights_before"] + delta - arrays["weights_after"])))
    if error > 2e-10 or not replay["converged"]:
        raise ArithmeticError("real SHD parameter update does not replay")
    prediction = arrays["features"] @ arrays["weights_after"]
    violation = max(0., -float(prediction.min()), float(np.max(abs(prediction.sum(1)-1))))
    if violation > 1e-9:
        raise ArithmeticError("retained SHD support output violates the declared tolerance")
    return dict(
        name="shd", family=1, rule=1, weights=arrays["weights_after"], initial=arrays["weights_before"],
        features=arrays["features"][0].tolist(), updates=1,
        data={key: arrays[key].tolist() for key in ("features", "lower", "upper", "protected_columns")},
        feature=dict(kind="frozen SHD features", cache_sha256=metadata["cache_sha256"],
                     support=metadata["source_group"], dimension=arrays["features"].shape[1]),
        dynamics=dict(kind="linear readout", support_only=True, protection="empty fixed subspace", classes=20),
        time=dict(kind="one committed readout edit", source_level="physical12"),
        objective=dict(kind="protected strict-output robust edit", ridge=.25, source_level="physical12"),
        sources=sources, source_artifact_sha256=metadata["arrays_sha256"],
        solver=dict(source=metadata, replay_weight_max_error=error,
                    replay_lower=replay["lower"], replay_upper=replay["upper"], production_claim=False),
        evaluation=dict(scope="full retained first SHD evaluation, including worse query and retention outcomes",
                        record=record, support_replay_violation=violation, quality_improvement_claim=False),
        cost=dict(scope="recorded SHD edit; excludes cache and factor construction", independently_attested=False,
                  solver_seconds=metadata["source"]["solver_seconds"],
                  total_edit_seconds=metadata["source"]["total_edit_seconds"],
                  evaluation_seconds=metadata["source"]["evaluation_seconds"]),
        retained_arrays=array_path,
        retained_origin=dict(metadata=metadata, source_metadata_sha256=sha(raw).hex(),
                             source_sha256=sources, registration_sha256=run["registration_sha256"],
                             cache_receipt_sha256=run["cache_receipt_sha256"],
                             run_result_sha256=sha((directory / "result.json").read_bytes()).hex()))


def export_vector(case, vector_directory, evidence_directory):
    name = case["name"]
    weights = case["weights"]
    height, width = weights.shape
    if not np.isfinite(weights).all() or height > 4096 or width > 256:
        raise ValueError("invalid bounded parameter block")
    hashes = {key: sha(canonical(case[key])) for key in ("feature", "dynamics", "time", "objective")}
    hashes["normalization"] = sha(canonical(dict(kind="identity", scope="frozen synthetic features")))
    contract = bytes([case["family"]]) + struct.pack(">II", height, width) + b"".join(
        hashes[key] for key in ("feature", "dynamics", "normalization"))
    contract_digest = sha(b"hepta.hcsn.parameter-contract.v2.f64-be.row-major-fma\0" + contract)
    payload = b"HCSNPB02" + contract + weights.astype(">f8").tobytes(order="C")
    data = canonical(case["data"])
    (evidence_directory / f"{name}_dataset.json").write_bytes(data + b"\n")
    dataset_digest = sha(data + b"\n")
    code_digest = sha(canonical(case["sources"]))
    runtime = sha(canonical(dict(numeric="archived Python FP64", family=name, source=case["source_artifact_sha256"])))
    graph = sha(canonical(dict(family=case["family"], input_width=height, output_width=width)))
    base = sha(case["initial"].astype(">f8").tobytes(order="C"))
    operation = f"hcsn-v2-{name}-synthetic-owner-test"
    request = sha(canonical(dict(operation=operation, source_use="test fixture with no external Memory grant",
        production_claim=False, contract=contract_digest.hex(), source=case["source_artifact_sha256"], updates=case["updates"])))
    fields = dict(request=request, training_code=code_digest, runtime_tuple=runtime, graph=graph,
                  time_profile=hashes["time"], base_checkpoint=base, dataset=dataset_digest,
                  objective_class=hashes["objective"])
    binding = sha(b"hepta.hcsn.parameter-learning-binding.v2\0" + bytes([case["rule"]]) +
        sha(operation.encode()) + b"".join(fields.values()) + contract_digest + struct.pack(">QQ", 1, case["updates"]))
    evidence = {key: canonical(dict(source_artifact_sha256=case["source_artifact_sha256"],
                    source_code_sha256=case["sources"], body=case[key])) + b"\n" for key in ("solver", "evaluation", "cost")}
    handoff = (b"hepta.hcsn.parameter-learning-handoff.v2\0" + bytes([case["rule"]]) + binding + sha(payload) +
               b"".join(sha(evidence[key]) for key in ("solver", "evaluation", "cost")) + struct.pack(">Q", case["updates"]))
    values = dict(schema="hepta.hcsn.research-interop-vector.v2", operation_id=operation,
                  rule=str(case["rule"]), family=str(case["family"]), input_width=str(height), output_width=str(width),
                  updates=str(case["updates"]), source_artifact_sha256=case["source_artifact_sha256"])
    values.update({f"{key}_digest": digest.hex() for key, digest in fields.items()})
    values.update({f"{key}_digest": hashes[key].hex() for key in ("feature", "dynamics", "normalization")})
    values.update(payload=payload.hex(), handoff=handoff.hex(), binding_digest=binding.hex(),
                  weights=",".join(map(repr, weights.ravel().tolist())),
                  features=",".join(map(repr, case["features"])),
                  outputs=",".join(map(repr, (np.asarray(case["features"]) @ weights).tolist())))
    values.update({f"{key}_hex": value.hex() for key, value in evidence.items()})
    vector = "".join(f"{key}={value}\n" for key, value in values.items()).encode()
    (vector_directory / f"{name}.vector").write_bytes(vector)
    for key, value in evidence.items():
        (evidence_directory / f"{name}_{key}.json").write_bytes(value)
    if "retained_arrays" in case:
        shutil.copyfile(case["retained_arrays"], evidence_directory / "shd_source_arrays.npz")
        (evidence_directory / "shd_origin.json").write_bytes(canonical(case["retained_origin"]) + b"\n")
    return dict(name=name, source_artifact_sha256=case["source_artifact_sha256"],
        dataset_sha256=dataset_digest.hex(), payload_sha256=sha(payload).hex(), binding_sha256=binding.hex(),
        vector_sha256=sha(vector).hex(), parameters=int(weights.size), outputs=np.asarray(case["features"]).dot(weights).tolist(),
        scope="research numeric and test-owner contract interop; no production adoption")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--em-directory", type=Path, required=True)
    parser.add_argument("--edit-directory", type=Path, required=True)
    parser.add_argument("--vector-directory", type=Path, required=True)
    parser.add_argument("--real-edit-directory", type=Path)
    parser.add_argument("--evidence-directory", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    args.vector_directory.mkdir(parents=True, exist_ok=True)
    args.evidence_directory.mkdir(parents=True, exist_ok=True)
    cases = [em_source(args.em_directory), edit_source(args.edit_directory)]
    if args.real_edit_directory is not None:
        cases.append(real_edit_source(args.real_edit_directory, args.edit_directory, args.em_directory.parents[2]))
    result = dict(schema="hepta.hcsn.learning-contract-export.v2", production_claim=False,
                  vectors=[export_vector(case, args.vector_directory, args.evidence_directory) for case in cases])
    (args.evidence_directory / "EXPORT_CHECKS.json").write_bytes(canonical(result) + b"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
