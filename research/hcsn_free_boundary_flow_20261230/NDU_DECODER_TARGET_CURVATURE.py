#!/usr/bin/env python3
"""Read only frozen exposed-heldout outputs/targets; enclose scalar MSE curvature.
No model import, forward, training, editing, or target-tensor publication.
The enclosure concerns stored binary64 numbers, not exact network activations.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
from fractions import Fraction
import resource
import struct
import sys
import time
from datetime import datetime, timezone

ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")
SPLITS = ("validation", "test")
KINDS = ("image", "speech")
SOURCE_COMMIT = "82655405824dbd8bd56d55fd86ae0d11ae35d849"
RESULT_PIN = (391831, "d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080")
NORMALIZED_PIN = (2283, "8d379f01ea8d583778cf66f953103c8a9ee484a66987f0ab1bed3d028f7d2afe")
MANIFEST_PIN = (90792, "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def exact_bytes(path, size, sha256, label):
    need(type(size) is int and 0 < size <= 4 * 1024 * 1024, "bounded file: " + label)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
         "regular exact-sized file: " + label)
    raw = path.read_bytes()
    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha256,
         "SHA256 identity: " + label)
    return raw


def tensor_identity(tensor):
    raw = tensor.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return dict(device=str(tensor.device), dtype=str(tensor.dtype), shape=list(tensor.shape),
                sha256=hashlib.sha256(raw).hexdigest())


def point(x):
    return x, x


def add(a, b):
    return np.nextafter(np.add(a[0], b[0]), -np.inf), np.nextafter(np.add(a[1], b[1]), np.inf)


def sub(a, b):
    return np.nextafter(np.subtract(a[0], b[1]), -np.inf), np.nextafter(np.subtract(a[1], b[0]), np.inf)


def mul(a, b):
    products = (np.multiply(a[0], b[0]), np.multiply(a[0], b[1]),
                np.multiply(a[1], b[0]), np.multiply(a[1], b[1]))
    lo = np.minimum.reduce(products)
    hi = np.maximum.reduce(products)
    return np.nextafter(lo, -np.inf), np.nextafter(hi, np.inf)


def enclose(values, targets, kind):
    v, t = point(values), point(targets)
    square_term = mul(point(-3.0), mul(v, v))
    if kind == "image":
        # k = -3*s*s + 2*(1+t)*s - t
        linear_term = mul(mul(point(2.0), add(point(1.0), t)), v)
        return sub(add(square_term, linear_term), t)
    # k = 1 - 3*v*v + 2*t*v
    return add(add(point(1.0), square_term), mul(mul(point(2.0), t), v))


def aggregate(values, targets, sample_ids, kind):
    lo, hi = enclose(values, targets, kind)
    need(bool(np.isfinite(lo).all() and np.isfinite(hi).all() and (lo <= hi).all()),
         "finite outward interval")
    positive, negative = lo > 0.0, hi < 0.0
    unresolved = ~(positive | negative)
    n = int(values.size)
    counts = np.bincount(sample_ids, minlength=64)
    pc = np.bincount(sample_ids[positive], minlength=64)
    nc = np.bincount(sample_ids[negative], minlength=64)
    uc = np.bincount(sample_ids[unresolved], minlength=64)
    need(bool((counts > 0).all() and (pc + nc + uc == counts).all()),
         "complete valid coordinates per sample")
    all_positive = pc == counts
    any_negative = nc > 0
    sample_unresolved = ~(all_positive | any_negative)
    need(bool((all_positive.astype(int) + any_negative.astype(int)
               + sample_unresolved.astype(int) == 1).all()), "sample partition")
    # Independent exact rational checks at deterministic indices, not a global proof.
    selected = set(int(x) for x in np.linspace(0, n - 1, 64, dtype=np.int64))
    selected.update((int(np.argmin(lo)), int(np.argmax(hi))))
    ambiguous = np.flatnonzero(unresolved)
    selected.update(int(x) for x in ambiguous[:64])
    for i in sorted(selected):
        v, t = Fraction.from_float(float(values[i])), Fraction.from_float(float(targets[i]))
        k = -3*v*v + 2*(1+t)*v - t if kind == "image" else 1 - 3*v*v + 2*t*v
        need(Fraction.from_float(float(lo[i])) <= k <= Fraction.from_float(float(hi[i])),
             "independent exact-rational enclosure check")
    coord_counts = dict(positive=int(positive.sum()), negative=int(negative.sum()),
                        unresolved_including_possible_zero=int(unresolved.sum()))
    sample_counts = dict(all_valid_coordinates_positive=int(all_positive.sum()),
                         has_at_least_one_negative_coordinate=int(any_negative.sum()),
                         no_negative_but_at_least_one_unresolved=int(sample_unresolved.sum()))
    return dict(coordinate_count=n, coordinate_counts=coord_counts,
                coordinate_fractions={key: value/n for key, value in coord_counts.items()},
                sample_count=64, sample_counts=sample_counts,
                sample_fractions={key: value/64 for key, value in sample_counts.items()},
                samples_with_both_positive_and_negative=int(((pc > 0) & (nc > 0)).sum()),
                curvature_interval_hull=[float(lo.min()), float(hi.max())],
                maximum_interval_width=float(np.subtract(hi, lo).max()),
                exact_fraction_spot_checks=len(selected))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", required=True)
    parser.add_argument("--inputs-root", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    roots = [Path(args.results_root).absolute(), Path(args.inputs_root).absolute()]
    for root in roots:
        need(root.resolve() == root and root.is_dir(), "regular declared root")
    results_root, inputs_root = roots
    need(sys.byteorder == "little", "frozen little-endian input contract")
    original = json.loads(exact_bytes(results_root / "RESULT.json", *RESULT_PIN, "RESULT.json"))
    normalized = json.loads(exact_bytes(results_root / "NORMALIZED_INPUT_IDENTITIES.json",
                                        *NORMALIZED_PIN, "NORMALIZED_INPUT_IDENTITIES.json"))
    manifest = json.loads(exact_bytes(inputs_root / "INPUT_MANIFEST.json", *MANIFEST_PIN,
                                     "INPUT_MANIFEST.json"))
    need(original["status"] == "PASSED_FUNCTIONAL_UPDATE"
         and original["heldout_kind"] == "development_heldout", "frozen execution status")
    need(manifest["schema"] == "hepta.global-ndu-development64-inputs.v1"
         and manifest["validation_test_previously_exposed"] is True
         and manifest["pristine_confirmation"] is False, "exposed development samples")
    raw_inputs, input_records = {}, []
    for split in SPLITS:
        ir, sr = manifest["image"]["split_records"][split], manifest["speech"]["split_records"][split]
        need(ir["source_rows"] == list(range(64)) and sr["source_rows"] == list(range(64)),
             "fixed exposed split rows")
        names = (("image." + split + ".u8", 50176),
                 ("speech." + split + ".s16le", 524288),
                 ("speech." + split + ".valid.u32le", 256))
        need(ir["output"] == names[0][0] and sr["pcm_output"] == names[1][0]
             and sr["valid_output"] == names[2][0], "manifest source filenames")
        for name, size in names:
            pin = manifest["files"][name]
            need(pin["bytes"] == size, "fixed selected input size")
            raw_inputs[name] = exact_bytes(inputs_root / name, size, pin["sha256"], name)
            input_records.append(dict(file=name, bytes=size, sha256=pin["sha256"]))
    arms = {a["arm"]: a for a in original["arms"]}
    need(set(arms) == set(ARMS), "four original branches")
    prepared = []
    for arm in ARMS:
        for split in SPLITS:
            evaluation = arms[arm]["final"][split]
            need(evaluation["heldout_kind"] == "development_heldout"
                 and evaluation["used_for_step_selection"] is False, "original exposure record")
            for kind in KINDS:
                pin = evaluation["private_predictions"][kind]
                name = "FINAL." + arm + "." + kind + "." + split + ".pt"
                need(pin["file"] == name and {k: pin[k] for k in ("bytes", "sha256")}
                     == original["evidence"]["private_files"][name], "output binding")
                raw = exact_bytes(results_root / "private" / name,
                                  pin["bytes"], pin["sha256"], name)
                prepared.append((arm, split, kind, evaluation, pin, raw))
    need(len(prepared) == 16 and len(raw_inputs) == 6, "exact bounded diagnostic files")
    global np, torch
    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(np.finfo(np.float64).nmant == 52 and np.nextafter(np.float64(0), 1.0) > 0,
         "binary64 and preserved subnormal nextafter")
    datasets = {}
    with torch.inference_mode(), np.errstate(over="raise", invalid="raise", divide="raise"):
        for split in SPLITS:
            image = torch.frombuffer(bytearray(raw_inputs["image." + split + ".u8"]), dtype=torch.uint8)
            image = image.reshape(64, 28, 28).float().div(255).double()
            speech = torch.frombuffer(bytearray(raw_inputs["speech." + split + ".s16le"]), dtype=torch.int16)
            speech = speech.reshape(64, 4096).float().div(32768).double()
            lengths = torch.tensor(struct.unpack("<64I", raw_inputs["speech." + split + ".valid.u32le"]),
                                   dtype=torch.int64)
            for name, tensor in (("image", image), ("speech", speech)):
                need(tensor_identity(tensor) == normalized[split][name + ".target"]
                     == normalized[split][name + ".source"], "matching normalized target identity")
            need(tensor_identity(lengths) == normalized[split]["speech.lengths"], "matching length identity")
            need(bool(((lengths > 0) & (lengths <= 4096)).all()), "valid speech lengths")
            mask = torch.arange(4096)[None, :] < lengths[:, None]
            need(bool((speech[~mask] == 0).all()), "original zero padding")
            datasets[split] = dict(image=image, speech=speech, lengths=lengths, mask=mask)
        records = []
        for arm, split, kind, evaluation, pin, raw in prepared:
            payload = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
            need(type(payload) is dict and set(payload) == {
                "reconstruction", "per_example_mse", "continuation", "lengths", "rows", "generation"},
                "exact saved payload schema")
            need(payload["generation"] == evaluation["generation"]
                 and payload["rows"] == list(range(64)), "generation and rows")
            values, target = payload["reconstruction"], datasets[split][kind]
            need(type(values) is torch.Tensor and values.dtype == torch.float64
                 and values.device.type == "cpu" and values.shape == target.shape
                 and bool(torch.isfinite(values).all()), "finite CPU FP64 reconstruction")
            need(bool(((values >= (0 if kind == "image" else -1)) & (values <= 1)).all()),
                 "decoder output support")
            mse = torch.tensor(evaluation["content"][kind]["per_example_mse"], dtype=torch.float64)
            need(torch.equal(payload["per_example_mse"], mse), "unchanged saved MSE")
            offset = 0 if kind == "image" else 64
            continuation = torch.tensor(evaluation["content"]["continuation"][offset:offset+64],
                                        dtype=torch.float64)
            need(torch.equal(payload["continuation"], continuation), "unchanged saved continuation")
            if kind == "image":
                need(payload["lengths"] is None, "image lengths absent")
                mask = torch.ones_like(values, dtype=torch.bool)
            else:
                need(torch.equal(payload["lengths"], datasets[split]["lengths"]), "matching valid mask")
                mask = datasets[split]["mask"]
            counts = mask.reshape(64, -1).sum(1).numpy()
            sample_ids = np.repeat(np.arange(64), counts)
            stats = aggregate(values[mask].numpy(), target[mask].numpy(), sample_ids, kind)
            records.append(dict(arm=arm, split=split, kind=kind, file=pin["file"],
                bytes=pin["bytes"], sha256=pin["sha256"], generation=payload["generation"],
                normalized_target_identity=normalized[split][kind + ".target"],
                normalized_lengths_identity=normalized[split].get("speech.lengths") if kind == "speech" else None,
                original_mse_unchanged_and_matches_public_record=True, valid_only=kind == "speech",
                padding_coordinates_excluded=int((~mask).sum()), **stats))
    output = dict(schema="hepta.hcsn.saved-output-target-curvature.v1",
        status="COMPLETED_STORED_POINT_CURVATURE_ENCLOSURE_ONLY",
        source_commit=SOURCE_COMMIT, result_source_sha256=RESULT_PIN[1],
        normalized_source_sha256=NORMALIZED_PIN[1], prepared_manifest_sha256=MANIFEST_PIN[1],
        source_root_aliases=["NDU_TRAINING_V1_RESULTS", "NDU_TRAINING_V1_INPUTS"],
        selected_input_files=input_records, selected_input_bytes=sum(x["bytes"] for x in input_records),
        verified_reconstruction_files_before_deserialization=16,
        reconstruction_bytes_read=sum(x[4]["bytes"] for x in prepared),
        tensor_deserializations=16, weights_only=True, map_location="cpu",
        formulas=dict(image="-3*s*s + 2*(1+t)*s - t", speech="1 - 3*v*v + 2*t*v"),
        enclosure_method="Separate binary64 NumPy add/subtract/multiply; each operation expands its interval endpoints with nextafter toward +/- infinity; finite IEEE-754 primitives are assumed.",
        sign_rule="positive iff lower>0; negative iff upper<0; otherwise unresolved including possible exact zero; no tolerance changes membership",
        sample_rule="all valid coordinates positive; else any certified negative; else unresolved; disjoint exhaustive classes",
        normalization="Exactly original Torch uint8->float32/255->float64 and int16->float32/32768->float64; normalized target SHA matched",
        new_forward_calls=0, parameter_edits=0, training_calls=0, solver_calls=0, native_HIA_calls=0,
        original_mse_changed=False, training_split_read=False, raw_targets_published=False,
        private_paths_published=False, raw_reconstructions_published=False,
        heldout_kind="previously_exposed_development_heldout", pristine_confirmation=False,
        exact_real_network_activation_proof=False, full_edit_budget_domain_proof=False,
        records=records, python_version=sys.version.split()[0], numpy_version=np.__version__,
        torch_version=torch.__version__, cpu_seconds=time.process_time()-cpu_started,
        wall_seconds=time.monotonic()-started, created_utc=datetime.now(timezone.utc).isoformat())
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
