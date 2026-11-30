"""Frozen direct-write and online-readout experiment on the actual two-layer financial FV model."""
import time
START = time.perf_counter()

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import types

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "stage"))
# The archived study imports Unix resource for its unrelated original experiment's RSS probe.
# Its cross-platform read_inputs function never uses that module.
if os.name == "nt" and "resource" not in sys.modules:
    sys.modules["resource"] = types.ModuleType("resource")
import numpy as np
import torch
import study
from literal_fv import FinancialChannelFVNetwork

from linear_native import directions, offline, projection_write, raw_affine, ridge

PROTOCOL = "765c9c3ce29276d99704bed1d1dfaca358c5f0cf583147b45a0ad07402272d3c"
ARCHIVE = "3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
TRAIN = "cecd3ee9951658e5391f0342e9b6467ba7c0e7ecff5c9012b9c1ed9f81b97bc6"
HELD = "de40eac66ce18fca8924bad592002ee7ef646fc84d48b065ce21ac9f88946922"
INDEX_HASH = {71: "8e0943d1efcbaed6a2b17e29df0cfe391eff12a7e9b99a27e6abdc325cf2b438",
              137: "b27fbd94c0358af2f16e697445fa93a27c56ea3979d699083c8314dc8f8fdc92",
              263: "b1040ef6d5e419dd87b7c9d07e6623e2a27a62d5c5dd771603f11f810b2b1695"}
CHANNELS = ("credit_loss", "american_put")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


@contextmanager
def timing(costs, name, device):
    sync(device)
    start = time.perf_counter()
    try:
        yield
    finally:
        sync(device)
        costs[name] = time.perf_counter() - start


def choose_device(mode):
    if mode == "hip":
        if not torch.version.hip or not torch.cuda.is_available():
            raise RuntimeError("HIP required. Use explicit --device cpu for an independently labeled CPU run.")
        dev = torch.device("cuda", 0)
        witness = torch.ones((3, 3), device=dev, dtype=torch.float64)
        if (witness @ witness)[1, 2].item() != 3:
            raise RuntimeError("HIP tensor execution failed")
        return dev
    return torch.device("cpu")


def physical(channel, writes=None):
    # The saved encoder has no unused classifier; all time-dependent ridge weights are separate.
    model = FinancialChannelFVNetwork(13, 6, 10, layers=2, risk_channel=channel,
                                      atoms=4, dt=.25, dtype=torch.float32)
    model.head = torch.nn.Identity()
    if writes is not None:
        first, upper = model.cells
        first.input_projection.weight.copy_(torch.as_tensor(writes["first_weight"]))
        first.input_projection.bias.copy_(torch.as_tensor(writes["first_bias"]))
        upper.input_projection.weight.copy_(torch.eye(6) / upper.log_wall_gain)
        upper.input_projection.bias.zero_()
        for cell in model.cells:
            cell.recurrent.weight.copy_(.10 * torch.eye(6))
            cell.flow_feedback.fill_(.25)
            cell.force_logits.fill_(-1.5)
    return model.eval().requires_grad_(False)


def probe(model, dev):
    cell = model.cells[0]
    drift = torch.tensor([-.13, .17], device=dev)
    generator = cell.generator(drift)
    transition = torch.linalg.matrix_exp(cell.dt * generator)
    row_sum_error = float((transition.sum(-1) - 1).abs().max().item())
    if generator.device != dev or transition.device != dev or row_sum_error > 1e-10 or transition.min().item() < -1e-12:
        raise ValueError("native dense FV transport failed")
    frames = torch.zeros((2, 3, 13), device=dev)
    features, states = model(frames)
    mass_error = max((st.active.sum(-1) + st.refractory - 1).abs().max().item() for st in states)
    if features.device != dev or any(st.active.device != dev for st in states) or mass_error > 1e-5:
        raise ValueError("two native FV layers did not preserve mass on the requested device")
    return {"generator_device": str(generator.device), "transition_device": str(transition.device),
            "kernel_dtype": str(transition.dtype), "neuron_dtype": str(features.dtype),
            "layers_state_devices": [str(st.active.device) for st in states],
            "matrix_exp_row_sum_max_error": row_sum_error, "two_step_mass_max_error": mass_error}


def offline_batch(model, x, dev):
    features, _ = model(x.to(dev).transpose(0, 1).contiguous())
    return features.transpose(0, 1).contiguous()


def capture_train(model, x, dev, batch_size):
    return torch.cat([offline_batch(model, batch, dev).cpu() for batch in x.split(batch_size)]).numpy()


def gpu_head(head, dev):
    slope, offset = raw_affine(head)
    return (torch.from_numpy(slope.copy()).to(dev), torch.from_numpy(offset.copy()).to(dev))


class OnlineReceiver:
    """Hold only the running ten scores, fixed readout parameters, and position."""
    def __init__(self, head, batch_size):
        slope, intercept = head
        self.slope = slope.reshape(8, 24, 10)
        self.value = intercept.expand(batch_size, -1).clone()
        self.position = 0

    def receive(self, current_feature):
        if self.position >= 8:
            raise ValueError("receiver supports eight preprocessed positions")
        self.value.add_(current_feature.double() @ self.slope[self.position])
        self.position += 1


def streaming_batch(model, examples, head, last_head, dev):
    # Input MFCC is stored only by the caller. Within the receiver there is one physical
    # state per layer and one ten-score accumulator per trajectory.
    states = None
    receiver = OnlineReceiver(head, len(examples))
    for frame in examples.unbind(1):
        values, states = model(frame.to(dev).unsqueeze(0), state=states)
        receiver.receive(values[0])
    slope, bias = last_head
    return receiver.value, states[-1].log_boundary.double() @ slope + bias


def paired_inference(model, x, heads, device, batch_size, costs):
    gpu = {name: gpu_head(head, device) for name, head in heads.items()}
    offline_predictions = {k: [] for k in heads}
    online_predictions = {k: [] for k in heads}
    # Reference uses the original centered design, with the same accelerator as streaming.
    refs = {k: tuple(torch.as_tensor(h[n], dtype=torch.float64, device=device)
                     for n in ("weight", "mean", "scale")) for k,h in heads.items()}
    with timing(costs, "held_offline_encoder_and_readouts", device):
        for batch in x.split(batch_size):
            history = offline_batch(model, batch, device)
            for key, raw in (("physical_all", history.flatten(1)), ("boundary_last", history[:, -1, :6])):
                weight, mean, scale = refs[key]
                scores = ((raw.double() - mean) / scale) @ weight[:-1] + weight[-1]
                offline_predictions[key].append(scores.cpu())
    with timing(costs, "held_online_encoder_and_readouts", device):
        for batch in x.split(batch_size):
            all_scores, last_scores = streaming_batch(model, batch, gpu["physical_all"], gpu["boundary_last"], device)
            online_predictions["physical_all"].append(all_scores.cpu())
            online_predictions["boundary_last"].append(last_scores.cpu())
    return {k: (torch.cat(online_predictions[k]).numpy(), torch.cat(offline_predictions[k]).numpy()) for k in heads}


def held_score(path, y, online, reference):
    if online.shape != (len(y), 10) or not np.isfinite(online).all() or not np.isfinite(reference).all():
        raise ValueError("invalid endpoint score")
    pred = online.argmax(1)
    same = np.array_equal(pred, reference.argmax(1))
    gap = float(np.max(np.abs(online-reference)))
    if not same or not np.allclose(online, reference, atol=2e-7, rtol=2e-7):
        raise ValueError(f"streaming scores failed: absolute error {gap}, all argmax equal {same}")
    centered = online - online.max(1, keepdims=True)
    nll = float(np.mean(np.log(np.exp(centered).sum(1)) - centered[np.arange(len(y)), y]))
    np.savez_compressed(path, logits=online, offline_logits=reference, predicted=pred, label=y)
    return {"accuracy": float(np.mean(pred == y)), "nll": nll, "correct": int((pred == y).sum()),
            "per_class_correct": [int(np.sum((pred == y) & (y == i))) for i in range(10)],
            "all_stream_labels_match_offline": bool(same), "max_stream_abs_error": gap, "sha256": digest(path)}


def head_write(out, name, features, labels):
    value = ridge(features, labels)
    file = out / (name + "_head.npz")
    np.savez(file, **value)
    return digest(file)


def head_read(out, name):
    with np.load(out / (name + "_head.npz"), allow_pickle=False) as file:
        return {k: file[k] for k in file.files}


def seed_run(seed, out, x, y, held, target, meta, device, batch_size, environment, source_seal):
    start = time.perf_counter()
    out.mkdir(parents=True, exist_ok=False)
    costs = {}
    seals = {}
    ids = np.random.default_rng(seed+10000).integers(0, len(x), (48, 24), dtype=np.int64)
    np.save(out/"training_ids.npy", ids)
    if digest(out/"training_ids.npy") != INDEX_HASH[seed]:
        raise ValueError("training multiset differs from archived UCI study")
    unique, inverse = np.unique(ids, return_inverse=True)
    inverse = inverse.reshape(-1)
    train = x[ids.reshape(-1)].numpy()
    labels = y[ids.reshape(-1)].numpy()
    with timing(costs, "cpu_teacher_ridge_fit_and_seal", device):
        seals["teacher"] = head_write(out, "teacher", train, labels)
        teacher = head_read(out, "teacher")
    with timing(costs, "cpu_svd_pca_qr_and_seal", device):
        bases, subspace = directions(train, teacher, seed)
        np.savez(out/"subspace.npz", **bases, **subspace)
        seals["subspace"] = digest(out/"subspace.npz")
    physical_seals = {}
    witnesses = {}
    for basis_name, basis in bases.items():
        proj_name = basis_name + "_linear"
        with timing(costs, proj_name+"_fit_and_seal", device):
            writes = projection_write(train, basis)
            np.savez(out/(basis_name+"_write.npz"), **writes)
            seals[basis_name+"_write"] = digest(out/(basis_name+"_write.npz"))
            seals[proj_name] = head_write(out, proj_name, train.astype(np.float64) @ basis, labels)
        for channel in CHANNELS:
            name = basis_name + "_" + channel
            model_path = out/(name+"_encoder.pt")
            phase = costs[name] = {}
            with timing(phase, "construct_write_and_serialize_reload", device):
                model = physical(channel, writes)
                torch.save(model.state_dict(), model_path)
                physical_seals[name] = digest(model_path)
                restored = physical(channel)
                restored.load_state_dict(torch.load(model_path, map_location="cpu", weights_only=True), strict=True)
                model = restored.to(device)
                witnesses[name] = probe(model, device)
            with timing(phase, "device_train_feature_capture", device):
                all_features = capture_train(model, x[unique], device, batch_size)[inverse]
            with timing(phase, "cpu_ridge_two_readouts_and_seal", device):
                for suffix, fields in (("physical_all", all_features), ("boundary_last", all_features[:, -1, :6])):
                    key = name+"_"+suffix
                    seals[key] = head_write(out, key, fields, labels)
            print(f"sealed seed={seed} {name}", flush=True)
    save_json(out/"pre_held_seal.json", {"heads_and_subspaces": seals, "physical_weights": physical_seals,
                                        "sources": source_seal, "training_ids": INDEX_HASH[seed]})
    results = {}
    with timing(costs, "cpu_linear_held_score", device):
        linear_features = {"teacher": held.numpy()}
        for name, basis in bases.items():
            linear_features[name + "_linear"] = held.numpy().astype(np.float64) @ basis
        for name, feats in linear_features.items():
            logits = offline(feats, head_read(out, name))
            results[name] = held_score(out/(name+"_held.npz"), target.numpy(), logits, logits)
    for basis in bases:
        for channel in CHANNELS:
            name = basis+"_"+channel
            phase = costs[name]
            with timing(phase, "deploy_reload_model_and_heads", device):
                model = physical(channel)
                model.load_state_dict(torch.load(out/(name+"_encoder.pt"), map_location="cpu", weights_only=True))
                model.to(device)
                heads = {suffix: head_read(out, name+"_"+suffix) for suffix in ("physical_all", "boundary_last")}
            rows = paired_inference(model, held, heads, device, batch_size, phase)
            with timing(phase, "score_and_write_held", device):
                for suffix, (online, ref) in rows.items():
                    key = name+"_"+suffix
                    results[key] = held_score(out/(key+"_held.npz"), target.numpy(), online, ref)
            print(f"scored seed={seed} {name} {results[name + '_physical_all']['accuracy']:.6f}", flush=True)
    gates = {}
    for channel in CHANNELS:
        candidate = results["supervised_"+channel+"_physical_all"]
        keys = ["pca_"+channel+"_physical_all", "random_"+channel+"_physical_all", "teacher"]
        gates[channel] = {key: candidate["accuracy"] > results[key]["accuracy"] and candidate["nll"] <= results[key]["nll"]
                          for key in keys}
    save_json(out/"result.json", {"seed": seed, "dataset": meta, "sources": source_seal, "environment": environment,
              "costs_seconds": costs, "device_witness": witnesses, "physical_weights": physical_seals,
              "heads_and_subspaces": seals, "rows": results, "supervised_gates": gates,
              "seed_elapsed_excluding_shared_corpus_seconds": time.perf_counter()-start})
    return gates


def main(args):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    device = choose_device(args.device)
    if args.batch_size < 1:
        raise ValueError("positive batch size required")
    torch.manual_seed(17)
    with torch.inference_mode():
        if args.smoke:
            smoke(device)
            return
        if args.output is None or args.data_dir is None:
            raise ValueError("--output and --data-dir required for corpus experiment")
        sources = {str(p.relative_to(HERE)): digest(p) for p in (HERE/"stage").rglob("*.py")}
        for file in ("PROTOCOL.md", "native_study.py", "linear_native.py"):
            sources[file] = digest(HERE/file)
        if sources["PROTOCOL.md"] != PROTOCOL:
            raise ValueError("frozen protocol differs")
        run_start = time.perf_counter()
        x, y, held, target, data = study.read_inputs(args.data_dir)
        if (data["archive_sha256"], data["files"]["Train_Arabic_Digit.txt"]["sha256"],
                data["files"]["Test_Arabic_Digit.txt"]["sha256"]) != (ARCHIVE, TRAIN, HELD):
            raise ValueError("corpus hash differs")
        args.output.mkdir(parents=True, exist_ok=False)
        env = {"device": str(device), "requested": args.device, "hip_runtime": str(torch.version.hip),
               "torch": str(torch.__version__), "python": platform.python_version(), "system": platform.platform(),
               "device_name": torch.cuda.get_device_name(device) if device.type == "cuda" else platform.processor(),
               "transport": "torch.linalg.matrix_exp of native float64 FV generator",
               "ridge_and_svd_device": "cpu float64", "native_neuron_precision": "float32",
               "inference_readout_precision": "float64", "cpu_fallback": False,
               "physical_batch_size": args.batch_size, "torch_train_grad_enabled": torch.is_grad_enabled()}
        all_gates = {}
        for seed in args.seeds:
            all_gates[seed] = seed_run(seed, args.output/str(seed), x, y, held, target, data, device,
                                       args.batch_size, env, sources)
        save_json(args.output/"run.json", {"gates": all_gates, "environment": env, "dataset": data,
                  "duration_including_shared_corpus_seconds": time.perf_counter()-run_start,
                  "elapsed_since_python_entry_seconds": time.perf_counter()-START})


def smoke(device):
    rng = np.random.default_rng(71)
    x = torch.as_tensor(rng.normal(size=(32, 8, 13)), dtype=torch.float32)
    y = np.arange(len(x)) % 10
    basis, _ = directions(x.numpy(), ridge(x.numpy(), y), 71)
    writes = projection_write(x.numpy(), basis["supervised"])
    for channel in CHANNELS:
        model = physical(channel, writes).to(device)
        signal = model.cells[0].input_projection(x.to(device)).cpu().numpy()
        expected = (x.numpy() @ basis["supervised"] - writes["coordinate_mean"]) * .6 / writes["coordinate_scale"]
        np.testing.assert_allclose(signal, expected, atol=5e-7)
        witness = probe(model, device)
        raw = capture_train(model, x, device, 11)
        heads = {"physical_all":ridge(raw, y), "boundary_last":ridge(raw[:, -1, :6], y)}
        rows = paired_inference(model, x, heads, device, 11, {})
        agreement = {}
        for name, (online, ref) in rows.items():
            np.testing.assert_allclose(online, ref, atol=2e-7, rtol=2e-7)
            assert np.array_equal(online.argmax(1), ref.argmax(1))
            agreement[name] = float(np.max(np.abs(online-ref)))
        print(json.dumps({"channel": channel, "physical_probe": witness, "stream_abs_error": agreement}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("hip","cpu"), default="hip")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seeds", type=int, choices=(71, 137, 263), nargs="+", default=[71, 137, 263])
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--smoke", action="store_true")
    main(parser.parse_args())
