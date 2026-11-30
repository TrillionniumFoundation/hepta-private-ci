"""Fixed-budget three-way risk-port mechanism ablation on the original UCI split."""
import time
START = time.perf_counter()

import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import platform
import resource

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
import scipy
import torch

import study
import literal_fv
import put_pricing


ARMS = ("credit_loss", "american_put", "off")
SEEDS = (71, 137, 263)
HISTORICAL = {
    71: ("06e49d774ae67618b9d23c47391a7ffe7cfa16c2818b817822468868a85febe7", 2014, 1051, 822),
    137: ("3bce09d2560faf71faf9ff07ec9afb7f7d8f45ee74d19827cfe21677a60cb83c", 2045, 1049, 583),
    263: ("a50fa7cd8a550089e81438a97d49ec18390da1aad655941659eddb23c1bd1336", 2031, 824, 898),
}
EXPECTED = {"archive": "3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d",
            "train": "cecd3ee9951658e5391f0342e9b6467ba7c0e7ecff5c9012b9c1ed9f81b97bc6",
            "test": "de40eac66ce18fca8924bad592002ee7ef646fc84d48b065ce21ac9f88946922",
            "study": "e3e09d612562cabdfa08a893d34d3479b1c1e736864a9401dc139ebeb3b8519a",
            "protocol": "6bfa5437f38f5ede5e2df75dcc2ac092ffaa36254c81ed14bdacb261d969ce95",
            "original": "da2a5ae3e2160c901820017323c65da868b54fa5a540ae15637442a6a8099d2b",
            "pricing": "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35",
            "fv": "5acfeb8f89a79f9ce5e6cf75d3144c0c6e9d77db02ff3a51726d50fdc2ee9497"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parameter_identity(model):
    result = {}
    for name, v in model.named_parameters():
        raw = v.detach().contiguous().cpu().numpy()
        result[name] = {"shape": list(raw.shape), "dtype": str(raw.dtype), "sha256": digest(raw.tobytes())}
    return result


def quote_tables(model):
    return {name: values.detach().cpu().tolist() for name, values in model.named_buffers()
            if "quote" in name or "table" in name}


@torch.no_grad()
def observations(model, examples):
    records = []
    last = []
    def pre_head(module, args):
        last[:] = [args[0].detach()]
    hook = model.head.register_forward_pre_hook(pre_head)
    try:
        for x in examples.split(48):
            logits, state = model(x.transpose(0, 1).contiguous())
            feature = last[0]
            risk = state[-1].risk_value
            if feature.shape != (len(x), 24) or risk.shape != (len(x), 6):
                raise ValueError("unexpected reference head layout")
            if not torch.allclose(feature[:, -6:], risk/20, atol=1e-7, rtol=1e-6):
                raise ValueError("head input differs from emitted active monetary risk")
            records.append((logits[-1].cpu(), feature.cpu(), risk.cpu()))
    finally:
        hook.remove()
    return tuple(torch.cat(parts, 0) for parts in zip(*records))


def geometry(training, held, y, risk):
    training, held = training.double(), held.double()
    norm = (held - training.mean(0)) / training.std(0, unbiased=False).clamp_min(1e-6)
    centered = norm - norm.mean(0)
    covariance = centered.T @ centered / len(norm)
    trace = covariance.trace().item()
    tr2 = (covariance**2).sum().item()
    between = sum((y == k).sum().item() * centered[y == k].mean(0).square().sum().item() for k in range(10)) / len(norm)
    return {"held_participation_ratio": trace**2/tr2 if tr2>0 else 0.0,
            "held_between_digit_scatter_share": between/trace if trace>0 else 0.0,
            "held_risk_mean": risk.double().mean().item(), "held_risk_rms": risk.double().square().mean().sqrt().item(),
            "held_risk_peak_absolute": risk.double().abs().max().item()}


def run(args):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    sources = {name: digest(Path(inspect.getfile(module)).read_bytes()) for name, module in
               {"study": study, "original": study.original, "pricing": study.pricing, "fv": study.torch_fv,
                "literal_fv": literal_fv, "put_pricing": put_pricing}.items()}
    sources["protocol"] = digest(Path(__file__).with_name("PROTOCOL.md").read_bytes())
    sources["port_study"] = digest(Path(__file__).read_bytes())
    for name in ("study", "original", "pricing", "fv", "protocol"):
        if sources[name] != EXPECTED[name]:
            raise ValueError("input pin mismatch for " + name)
    x, y, held, target, data = study.read_inputs(args.data_dir)
    if data["archive_sha256"] != EXPECTED["archive"] or data["files"]["Train_Arabic_Digit.txt"]["sha256"] != EXPECTED["train"] or data["files"]["Test_Arabic_Digit.txt"]["sha256"] != EXPECTED["test"]:
        raise ValueError("UCI source differs from earlier official study")
    ids = np.random.default_rng(args.seed+10000).integers(0, len(x), size=(48,24), dtype=np.int64)
    np.save(out/"training_ids.npy", ids)
    ids = torch.from_numpy(ids)
    unique, inv = torch.unique(ids.flatten(), sorted=True, return_inverse=True)
    models, records = {}, {}
    for arm in ARMS:
        tic = time.perf_counter()
        torch.manual_seed(args.seed)
        model = literal_fv.FinancialChannelFVNetwork(13, 6, 10, layers=2, atoms=4, dt=.25,
                                                      dtype=torch.float32, risk_channel=arm)
        if arm != "credit_loss":
            model.copy_trainable_from(models["credit_loss"])
        models[arm] = model
        records[arm] = {"status": "INITIALIZED", "construct_seconds": time.perf_counter()-tic,
                        "trainable_parameters": sum(p.numel() for p in model.parameters()),
                        "initial_parameters": parameter_identity(model), "initial_quote_tables": quote_tables(model), "trace": []}
    common = records["credit_loss"]["initial_parameters"]
    assert all(common == v["initial_parameters"] for v in records.values())
    previous = study.make_model("finite_volume", args.seed)
    with torch.no_grad():
        old = study.logits(previous, x[:3], True)
        new = study.logits(models["credit_loss"], x[:3], True)
    historical = {"source": "https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46325447697",
                  "parameter_start_eq": common == parameter_identity(previous),
                  "three_training_probe_max_abs_start_error": (old-new).abs().max().item()}
    for arm, model in models.items():
        tic = time.perf_counter()
        row = records[arm]
        try:
            study.train_network(model, True, x, y, ids, row["trace"])
            row["fit_seconds"] = time.perf_counter()-tic
            tic = time.perf_counter()
            row["weights_sha256"] = study.save_weights(model, arm, out)
            row["seal_seconds"] = time.perf_counter()-tic
            row["status"] = "SEALED"
        except (FloatingPointError, RuntimeError) as err:
            row.update(status="FIT_FAILED", error=str(err), fit_seconds=time.perf_counter()-tic)
        study.save_json(out/"fit.json", records)
    study.save_json(out/"pre_held_seal.json", records)
    hits = {}
    for arm, model in models.items():
        row = records[arm]
        if row["status"] != "SEALED":
            continue
        tic = time.perf_counter()
        _, train_features, _ = observations(model, x[unique])
        train_features = train_features[inv]
        row["train_diagnostics_seconds"] = time.perf_counter()-tic
        tic = time.perf_counter()
        full, features, risk = observations(model, held)
        row.update(study.scores(full, target, arm, out))
        row["held_logits_raw_sha256"] = digest(full.contiguous().numpy().tobytes())
        row["eval_seconds"] = time.perf_counter()-tic
        tic = time.perf_counter()
        row["geometry"] = geometry(train_features, features, target, risk)
        path = out/(arm+"_features.npz")
        np.savez_compressed(path, training=train_features.numpy(), held=features.numpy(), held_risk=risk.numpy())
        row["features_sha256"] = digest(path.read_bytes())
        row["geometry_and_archive_seconds"] = time.perf_counter()-tic
        hits[arm] = full.argmax(1) == target
        row["status"] = "COMPLETE"
        row["charged_with_corpus_seconds"] = data["corpus_seconds"] + sum(row[key] for key in ("construct_seconds",
            "fit_seconds","seal_seconds","train_diagnostics_seconds","eval_seconds","geometry_and_archive_seconds"))
    hist_digest, mfcc, attention, gru = HISTORICAL[args.seed]
    historical["previous_fv_held_logits_raw_sha256"] = hist_digest
    historical["new_credit_bitwise_matches_prior_fv"] = records["credit_loss"].get("held_logits_raw_sha256") == hist_digest
    historical["previous_correct_on_same_labels"] = {"mfcc_ridge": mfcc, "attention": attention, "gru": gru}
    paired = {}
    for a,b in (("american_put","credit_loss"),("american_put","off"),("credit_loss","off")):
        if a not in hits or b not in hits:
            continue
        delta = hits[a].to(torch.int32)-hits[b].to(torch.int32)
        paired[a+"_minus_"+b] = {"accuracy_delta": delta.double().mean().item(), "nll_delta":records[a]["nll"]-records[b]["nll"],
                                 "a_only": int((delta>0).sum()), "b_only": int((delta<0).sum()),
                                 "digit_accuracy_delta": delta.reshape(10,220).double().mean(1).tolist()}
    gate = len(hits)==3 and all(records["american_put"]["accuracy"]>records[b]["accuracy"]
                and records["american_put"]["nll"]<=records[b]["nll"] for b in ("credit_loss","off"))
    for arm in hits:
        records[arm]["accuracy_gap_to_prior_mfcc_ridge"] = records[arm]["accuracy"]-mfcc/2200
    result = {"seed": args.seed, "dataset": data, "source_hashes":sources, "official_test_count": len(target),
              "unique_training_records":len(unique), "indices_file_sha256": digest((out/"training_ids.npy").read_bytes()),
              "history":historical,"arms":records,"paired":paired,"literal_gate_this_seed":bool(gate),
              "python_wall_seconds":time.perf_counter()-START,
              "environment":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
                             "torch":str(torch.__version__),"threads":torch.get_num_threads(),
                             "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    study.save_json(out/"result.json",result)
    print(json.dumps({arm:[r["status"],r.get("accuracy"),r.get("nll")] for arm,r in records.items()}),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,choices=SEEDS,required=True)
    parser.add_argument("--data-dir",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
