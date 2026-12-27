"""Compare a shared stem with the original role runtimes and test isolation.

Inputs are deterministic numerical fixtures, never scientific evaluation data.
The --synthetic mode additionally tests rejection and immutable-generation rules.
"""
import argparse
import copy
from dataclasses import asdict
import gc
import json
from pathlib import Path
import tempfile

import numpy as np
import torch

from bundle import MARKET, WORKER, SharedStemBank, build_payload, json_digest, read_bound, role_modules, sha_file


def fixtures(norm):
    rng = np.random.default_rng(4987827)
    market = np.asarray(norm["feature_mean"])[None, None, :] + np.asarray(norm["feature_std"])[None, None, :] * rng.normal(0, .3, (8, 24, 8))
    market[:, :, 6:] = 0
    worker = np.zeros((8, 16), np.float64)
    for i in range(8):
        worker[i, i] = 1
        if i % 2:
            worker[i, 8:12] = (30 * (i + 1), 100, 2 ** 30, 19)
            worker[i, 12:] = 1
    return market, worker


def synthetic_artifacts(source, folder):
    rc, rr, wc, _ = role_modules(source)
    ct, mt, _ = wc.model_classes(source)
    torch.manual_seed(4987827)
    config = ct(width=16, layers=3, input_dim=8,
                heads={"drive": {"kind": "mse", "dim": 4}, "prediction": {"kind": "mse", "dim": 4}, "value": {"kind": "mse", "dim": 1}})
    model = mt(config, dtype=torch.bfloat16)
    model.heads["prediction"] = rr.FloatReadout(16, 4, dtype=torch.float32)
    names = ("config.py", "model.py", "weight_edit_train.py", "guarded_edit.py", "campaign_data.py", "train_stem_campaign.py")
    sources = {name: sha_file(Path(source) / name) for name in names}
    norm = dict(feature_mean=[0.] * 8, feature_std=[1.] * 8, input_clip_abs=8.)
    market = dict(version=rc.SCHEMA, config=asdict(config), model=model.state_dict(),
                  body_dtype="bfloat16", normalization=norm, decoder=rr.DECODER,
                  lineage=dict(arm="all", normalization_digest=json_digest(norm), phase_sources=rc.source_hashes()), parent_model_source_hashes=sources)
    parent = dict(config=asdict(config), model=model.state_dict(), contract=dict(dtype="bfloat16"))
    wm, wconfig = wc.build_worker(parent, source)
    with torch.no_grad():
        for value in wm.heads.parameters():
            value.copy_(torch.randn_like(value) * .03)
    state = wm.state_dict()
    worker = dict(schema=wc.SCHEMA, definition=wc.DEFINITION, config=wconfig, model=state,
                  body_dtype="bfloat16", normalization=dict(resource_mean=[1.] * 4, resource_std=[1.] * 4),
                  phase_sources=wc.sources(), parent_sources=sources,
                  lineage=dict(initial_body=False), weights_digest=json_digest({name: wc.tensor_hash(value) for name, value in state.items()}))
    paths = {}
    for domain, payload in ((MARKET, market), (WORKER, worker)):
        path = folder / (domain + ".pt")
        torch.save(payload, path)
        paths[domain] = dict(path=str(path), sha256=sha_file(path), bytes=path.stat().st_size)
    return market, worker, paths


def compare(payload, source, bindings, device):
    _, rr, _, wr = role_modules(source)
    market_raw, worker_raw = fixtures(payload["domains"][MARKET]["metadata"]["normalization"])
    # Run each original loader and inference implementation independently.
    market_ref = rr.ResidualRuntime(bindings[MARKET]["path"], bindings[MARKET]["sha256"], source, device)
    reference_market = market_ref(market_raw)
    expected = {key: reference_market[key].detach().cpu() for key in
                ("prediction_raw", "prediction_normalized", "prediction_increment_normalized", "hidden", "drive_normalized", "value_normalized")}
    del reference_market, market_ref
    gc.collect()
    if device.startswith("cuda"):
        torch.cuda.empty_cache()
    worker_ref = wr.WorkerCostRuntime(bindings[WORKER]["path"], bindings[WORKER]["sha256"], source, device)
    expected_worker = worker_ref.predict(worker_raw)
    del worker_ref
    gc.collect()
    if device.startswith("cuda"):
        torch.cuda.empty_cache()
    bank = SharedStemBank(payload, source, device=device)
    calls = [0]
    def count(module, args, output):
        calls[0] += 1
    hook = bank.views[MARKET].blocks[0].register_forward_hook(count)
    actual_market = bank.infer(MARKET, market_raw)
    actual_worker = bank.infer(WORKER, worker_raw)
    hook.remove()
    differences = {key: float((actual_market[key].detach().cpu().double() - value.double()).abs().max()) for key, value in expected.items()}
    worker_differences = {key: float(np.max(np.abs(actual_worker[key] - expected_worker[key]))) for key in ("hidden", "cost_log", "exit_logits")}
    worker_differences.update({"decoded/" + key: float(np.max(np.abs(actual_worker["decoded"][key] - expected_worker["decoded"][key]))) for key in
                               ("log_location", "back_transformed_log_location_ms", "nonzero_exit_probability")})
    if any(value != 0 for value in list(differences.values()) + list(worker_differences.values())):
        raise AssertionError("shared bank differs from original role runtime")
    left = dict(bank.views[MARKET].blocks.named_parameters())
    right = dict(bank.views[WORKER].blocks.named_parameters())
    shared = all(left[name] is right[name] and left[name].data_ptr() == right[name].data_ptr() for name in left)
    if not shared or calls[0] != 9:
        raise AssertionError("one shared core / per-input forward count failed")
    # Alternating domains must not create hidden cross-call state.
    again = bank.infer(MARKET, market_raw)
    if not torch.equal(again["prediction_raw"], actual_market["prediction_raw"]):
        raise AssertionError("worker call changed independent market state")
    return bank, dict(market_max_abs_differences=differences, worker_max_abs_differences=worker_differences,
                      shared_core_parameter_objects=len(left), shared_core_storage=True,
                      market_windows=8, market_steps_per_window=24, worker_cold_events=8,
                      first_core_block_forward_calls=calls[0], expected_forward_calls=9,
                      cross_domain_call_state_isolation=True, unique_parameters=sum(value.numel() for value in bank.parameters()),
                      device=device, torch_version=str(torch.__version__), all_numerical_differences_zero=True)


def main(args):
    torch.set_num_threads(2)
    source = str(Path(args.source).resolve())
    checks = []
    with tempfile.TemporaryDirectory(prefix="hcsn-stem-bundle-qualification-") as temp:
        if args.synthetic:
            market, worker, bindings = synthetic_artifacts(source, Path(temp))
            payload = build_payload(market, worker, bindings, source)
            path = Path(temp) / "bundle.pt"
            torch.save(payload, path)
            payload, binding = read_bound(path, sha_file(path))
        else:
            payload, binding = read_bound(args.bundle, args.bundle_sha256)
            bindings = {name: row["source_artifact"] for name, row in payload["domains"].items()}
        bank, results = compare(payload, source, bindings, args.device)
        if args.synthetic:
            def rejected(name, call):
                try:
                    call()
                except (ValueError, RuntimeError):
                    checks.append(name)
                else:
                    raise AssertionError("expected rejection: " + name)
            rejected("unknown domain", lambda: bank.infer("implicit-domain", np.zeros((1, 8))))
            rejected("worker input cannot enter market schema", lambda: bank.infer(MARKET, np.zeros((1, 16))))
            bad = copy.deepcopy(worker)
            bad["model"]["blocks.0.drive.weight"][0, 0] += 1
            _, _, wc, _ = role_modules(source)
            bad["weights_digest"] = json_digest({name: wc.tensor_hash(value) for name, value in bad["model"].items()})
            rejected("different core", lambda: build_payload(market, bad, bindings, source))
            bad = copy.deepcopy(worker)
            bad["lineage"]["initial_body"] = True
            rejected("initialized control cannot masquerade as transfer", lambda: build_payload(market, bad, bindings, source))
            bad_market = copy.deepcopy(market)
            bad_market["lineage"]["phase_sources"]["runtime.py"] = "0" * 64
            rejected("residual runtime lineage changed", lambda: build_payload(bad_market, worker, bindings, source))
            bad = copy.deepcopy(payload)
            bad["core"]["blocks.0.drive.weight"][0, 0] += 1
            rejected("modified serialized tensor", lambda: SharedStemBank(bad, source))
            bad = copy.deepcopy(payload)
            bad["domains"][WORKER]["metadata"]["normalization"]["resource_mean"][0] += 1
            rejected("modified serialized domain contract", lambda: SharedStemBank(bad, source))
            before = bank.domain_metadata[WORKER]["normalization"]["resource_mean"][0]
            bank.domain_metadata[WORKER]["normalization"]["resource_mean"][0] += 1
            rejected("modified normalization", bank.check)
            bank.domain_metadata[WORKER]["normalization"]["resource_mean"][0] = before
            bank.check()
            with torch.no_grad():
                next(bank.parameters()).add_(1)
            rejected("mutated resident generation", bank.check)
            rejected("wrong file digest", lambda: read_bound(path, "0" * 64))
        result = dict(schema="hepta.hcsn.shared-stem-bundle-qualification.v1", artifact=binding,
                      source_sha256=sha_file(Path(__file__).with_name("bundle.py")), qualifier_sha256=sha_file(__file__),
                      synthetic_artifact=args.synthetic, inputs="deterministic numerical fixtures; no quality labels",
                      temporary_synthetic_artifacts_removed_at_exit=args.synthetic,
                      results=results, rejection_checks=checks, qualified=True,
                      training_updates=0, quality_evaluation=False, native_owner_receipt=None)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--bundle")
    parser.add_argument("--bundle-sha256")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if not args.synthetic and (not args.bundle or not args.bundle_sha256):
        parser.error("a bound real bundle or --synthetic is required")
    main(args)
