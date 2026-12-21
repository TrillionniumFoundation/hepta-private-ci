"""Execute target-blind greedy control with native HIA choose and real model heads.

The native result drives each action. IEEE binary32 ranks preserve finite
nonnegative actor-probability order; this protocol is separate from Q16 replay.
Only the selector is native HIA. No speed or global-control-optimality claim.
"""

import argparse
from collections import Counter
import ctypes
import hashlib
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
import torch

import model as model_source
from model import JointDigitsModel


ELF_SHA256 = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
MODEL_SHA256 = "e970eaea1247cfa312d452145a0a2f1126be19ca5387c77161e103f3ac0f9a4d"
EVALUATE_SHA256 = "97f9b793d42ef872b81a0a9547fe427b763b3104b37b191fadeb1be16a6dea4d"
BASE, ACTOR, TEXT, IMAGE, BUDGET = 5792, 1536, 3200, 4928, 18000
FIELDS = ("token", "image_uint8", "macs", "route", "forced_stop")
ROUTE_MACS = {"": 7328, "T": 12064, "I": 13792, "TI": 16992, "IT": 16992}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def archive(raw, expected=None):
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        if expected is not None and set(data.files) != set(expected):
            raise ValueError("unexpected archive keys")
        return {name: data[name].copy() for name in data.files}


def save_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def bitrank(probability):
    if not np.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("actor probability must be finite and lie in [0,1]")
    return 0 if probability == 0 else struct.unpack("<I", struct.pack("<f", probability))[0]


@torch.no_grad()
def rollout(model, x, generator, choose):
    h = model.encoder(x)
    tl, il = model.text_head(h), model.image_head(h)
    token = torch.multinomial(tl.softmax(-1), 1, generator=generator).squeeze(-1)
    used, spent, route, trace = (False, False), BASE, "", []
    while not all(used):
        context = model._context(h, token, il)
        probabilities, model_legal = model._action_probabilities(context, used, spent, "learned")
        if probabilities.dtype != torch.float32 or probabilities.shape != (1, 3):
            raise ValueError("actor must return one binary32 probability vector")
        p = probabilities[0].tolist()
        ranks = [bitrank(value) for value in p]
        remaining = BUDGET - spent - ACTOR
        costs = [0, TEXT + (0 if used[1] else ACTOR), IMAGE + (0 if used[0] else ACTOR)]
        legal = [True, not used[0] and costs[1] <= remaining,
                 not used[1] and costs[2] <= remaining]
        if remaining < 0 or model_legal != legal or abs(sum(p) - 1.0) > 2e-6:
            raise ValueError("actor legality, normalization or budget mismatch")
        if any(p[index] != 0 for index in range(3) if not legal[index]):
            raise ValueError("illegal action has nonzero probability")
        mask = sum(1 << index for index in range(3) if legal[index])
        words = [(ranks[index] << 32) | costs[index] for index in range(3)] + [0]
        action = int(choose(remaining, mask, *words))
        if action not in (0, 1, 2) or not legal[action] or costs[action] > remaining:
            raise RuntimeError("native selector returned an infeasible action")
        # This audit value never controls branching or consumes generator state.
        float_argmax = int(probabilities.argmax(-1).item())
        trace.append(dict(token=int(token.item()), action=action, legal=legal,
                          spent_before=spent, probabilities=p, budget=remaining,
                          costs=costs, mask=mask, ranks=ranks,
                          packed_words=[str(word) for word in words],
                          float_argmax=float_argmax, argmax_match=action == float_argmax))
        spent += ACTOR
        if action == 0:
            break
        if action == 1:
            tl = tl + model.text_refiner(context)
            token = torch.multinomial(tl.softmax(-1), 1, generator=generator).squeeze(-1)
            used, spent, route = (True, used[1]), spent + TEXT, route + "T"
        else:
            il = il + model.image_refiner(context)
            used, spent, route = (used[0], True), spent + IMAGE, route + "I"
    image = il.sigmoid()[0].cpu().numpy()
    if not np.isfinite(image).all() or spent > BUDGET or spent != ROUTE_MACS[route]:
        raise RuntimeError("invalid generated image or final cost")
    pixels = np.rint(image * 255.0).clip(0, 255).astype(np.uint8)
    return dict(token=int(token.item()), image_uint8=pixels, macs=spent,
                route=route, forced_stop=all(used), trace=trace)


def run(args):
    destination = args.output_dir
    if destination.exists():
        raise FileExistsError(destination)
    raw_manifest = (args.export_dir / "manifest.json").read_bytes()
    manifest = json.loads(raw_manifest)
    input_raw, state_raw = args.inputs.read_bytes(), args.checkpoint.read_bytes()
    model_sha = digest(Path(model_source.__file__).read_bytes())
    if (manifest["schema"] != "hepta.ndu.joint-digits.exports.v1" or
            manifest["evaluation_targets_read"] is not False or
            manifest["inputs_sha256"] != digest(input_raw) or
            manifest["checkpoint_sha256"] != digest(state_raw) or
            manifest["training_seed"] != args.seed or
            manifest["source_sha256"]["model.py"] != model_sha or model_sha != MODEL_SHA256 or
            manifest["source_sha256"]["evaluate.py"] != EVALUATE_SHA256):
        raise ValueError("reference export identity or source mismatch")
    inputs = archive(input_raw, {"x", "id"})
    ids, x = inputs["id"], inputs["x"]
    n = ids.size
    if (ids.shape != (n,) or n == 0 or ids.dtype != np.int64 or (ids < 0).any() or
            np.unique(ids).size != n or x.shape != (n, 128) or x.dtype != np.float32 or
            not np.isfinite(x).all() or ((x < 0) | (x > 1)).any() or
            not np.isin(x[:, 64:], [0, 1]).all() or manifest["input_count"] != n):
        raise ValueError("invalid target-blind inputs")
    reference_raw = (args.export_dir / "sampled_outputs.npz").read_bytes()
    entry = manifest["files"]["sampled_outputs.npz"]
    if digest(reference_raw) != entry["sha256"] or len(reference_raw) != entry["bytes"]:
        raise ValueError("reference sampled-output bytes differ from manifest")
    keys = {"id"} | {f"{mode}_{field}" for mode in ("stochastic", "greedy_actor") for field in FIELDS}
    reference = archive(reference_raw, keys)
    if reference["id"].dtype != np.int64 or not np.array_equal(reference["id"], ids):
        raise ValueError("reference identifiers or order differ")
    shapes = {"token": (n,), "image_uint8": (n, 64), "macs": (n,), "route": (n,), "forced_stop": (n,)}
    types = {"token": np.int64, "image_uint8": np.uint8, "macs": np.int64, "forced_stop": np.bool_}
    for field in FIELDS:
        value = reference[f"greedy_actor_{field}"]
        if value.shape != shapes[field] or (field in types and value.dtype != types[field]):
            raise ValueError(f"reference shape or dtype mismatch: {field}")
    routes = reference["greedy_actor_route"]
    if (routes.dtype.kind != "U" or any(route not in ROUTE_MACS for route in routes) or
            not np.isin(reference["greedy_actor_token"], np.arange(10)).all() or
            any(reference["greedy_actor_macs"][i] != ROUTE_MACS[route] or
                bool(reference["greedy_actor_forced_stop"][i]) != (len(route) == 2)
                for i, route in enumerate(routes))):
        raise ValueError("invalid reference terminal values")
    torch.set_num_threads(2)
    model = JointDigitsModel().to(device="cpu", dtype=torch.float32)
    state = archive(state_raw, model.state_dict())
    if any(value.dtype != np.float32 or not np.isfinite(value).all() for value in state.values()):
        raise ValueError("checkpoint must be finite binary32 model state")
    model.load_state_dict({name: torch.from_numpy(value) for name, value in state.items()}, strict=True)
    model.eval()
    elf = args.image.resolve()
    if digest(elf.read_bytes()) != ELF_SHA256:
        raise ValueError("native ELF identity mismatch")
    library = ctypes.CDLL(str(elf))
    choose = library.choose
    choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
    choose.restype = ctypes.c_uint32
    calls = []
    def hook(name):
        def record(module, arguments, output):
            rows = arguments[0].numel() // module.in_features
            if rows != 1 or output.numel() != module.out_features:
                raise RuntimeError("non-single-path Linear execution")
            calls.append(dict(module=name, macs=rows * module.in_features * module.out_features))
        return record
    handles = [module.register_forward_hook(hook(name)) for name, module in model.named_modules()
               if isinstance(module, torch.nn.Linear)]
    destination.mkdir(parents=True, exist_ok=False)
    outputs = {field: [] for field in FIELDS}
    mismatch_counts, action_counts = Counter(), Counter()
    native_calls = argmax_mismatches = 0
    try:
        with (destination / "native_traces.jsonl").open("x", encoding="utf-8") as handle:
            for i, sample_id in enumerate(ids):
                sample_seed = int(np.random.SeedSequence([20261220, args.seed, int(sample_id)]).
                                  generate_state(1, dtype=np.uint64)[0])
                calls.clear()
                output = rollout(model, torch.from_numpy(x[i:i + 1]),
                                 torch.Generator().manual_seed(sample_seed), choose)
                expected = Counter({"encoder.0": 1, "encoder.2": 1, "text_head": 1, "image_head": 1})
                for prefix, count in (("actor", len(output["trace"])),
                                      ("text_refiner", int("T" in output["route"])),
                                      ("image_refiner", int("I" in output["route"]))):
                    if count:
                        expected.update({f"{prefix}.0": count, f"{prefix}.2": count})
                measured = sum(item["macs"] for item in calls)
                if Counter(item["module"] for item in calls) != expected or measured != output["macs"]:
                    raise RuntimeError("actual Linear calls disagree with path or MAC ledger")
                matches = {field: bool(np.array_equal(output[field], reference[f"greedy_actor_{field}"][i]))
                           for field in FIELDS}
                for field in FIELDS:
                    outputs[field].append(output[field])
                    mismatch_counts[field] += int(not matches[field])
                native_calls += len(output["trace"])
                argmax_mismatches += sum(not event["argmax_match"] for event in output["trace"])
                action_counts.update(event["action"] for event in output["trace"])
                handle.write(json.dumps(dict(id=int(sample_id), seed=str(sample_seed),
                             mode="native_greedy_actor_bitrank", token=output["token"],
                             text=str(output["token"]), route=output["route"], macs=output["macs"],
                             forced_stop=output["forced_stop"], trace=output["trace"],
                             linear_calls=list(calls), measured_macs=measured,
                             reference_matches=matches), sort_keys=True, allow_nan=False) + "\n")
    finally:
        for handle in handles:
            handle.remove()
    arrays = {field: np.asarray(values) for field, values in outputs.items()}
    with (destination / "native_outputs.npz").open("xb") as handle:
        np.savez_compressed(handle, id=ids, **arrays)
    grid = np.full((((n + 19) // 20) * 8, 160), 255, dtype=np.uint8)
    for i, pixels in enumerate(arrays["image_uint8"]):
        row, column = divmod(i, 20)
        grid[row * 8:(row + 1) * 8, column * 8:(column + 1) * 8] = pixels.reshape(8, 8)
    with (destination / "native_greedy_actor.png").open("xb") as handle:
        Image.fromarray(grid).save(handle, format="PNG")
    report = dict(schema="hepta.ndu.joint-digits.hia-native-rollout.v1",
                  protocol="unsigned-binary32-probability-rank-high32-cost-low32",
                  passed=not any(mismatch_counts.values()) and argmax_mismatches == 0,
                  input_count=n, training_seed=args.seed, native_calls=native_calls,
                  native_action_counts={str(key): value for key, value in sorted(action_counts.items())},
                  argmax_mismatches=argmax_mismatches, output_mismatches=dict(mismatch_counts),
                  linear_hooks_verified_every_input=True, targets_read=False, scores_read=False,
                  checkpoint_sha256=digest(state_raw), inputs_sha256=digest(input_raw),
                  reference_manifest_sha256=digest(raw_manifest), reference_outputs_sha256=digest(reference_raw),
                  elf_sha256=ELF_SHA256, model_sha256=model_sha,
                  source_sha256=digest(Path(__file__).read_bytes()),
                  versions={"torch": str(torch.__version__), "numpy": np.__version__},
                  scope="Native choose drives real greedy-actor paths; text remains stochastic. "
                        "No claim of stochastic-policy equivalence, globally optimal Q, speedup, or all-model HIA.",
                  mac_scope="Measured Linear-layer MACs only; excludes activations, RNG, HIA selector and IO.",
                  grid_columns=20, grid_order="input id order; unused cells white",
                  files={path.name: {"sha256": digest(path.read_bytes()), "bytes": path.stat().st_size}
                         for path in sorted(destination.iterdir()) if path.is_file()})
    save_json(destination / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkpoint", "inputs", "image", "export-dir", "output-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=(1103, 2207, 3301), required=True)
    report = run(parser.parse_args())
    print(json.dumps({"passed": report["passed"], "input_count": report["input_count"],
                      "native_calls": report["native_calls"]}, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
