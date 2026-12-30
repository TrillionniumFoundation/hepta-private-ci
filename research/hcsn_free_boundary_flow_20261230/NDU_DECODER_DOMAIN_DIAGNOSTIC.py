"""Read pinned saved reconstructions; report aggregate output-domain diagnostics.

No model import, forward, optimization, target transformation, or parameter edit.
The private root is supplied locally and is never included in public output.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import stat
import sys
import time

SOURCE_COMMIT = "82655405824dbd8bd56d55fd86ae0d11ae35d849"
RESULT_PIN = (391831, "d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080")
NORMALIZED_PIN = (2283, "8d379f01ea8d583778cf66f953103c8a9ee484a66987f0ab1bed3d028f7d2afe")
ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")
KINDS = ("image", "speech")
SPLITS = ("validation", "test")
ROOT_ALIAS = "NDU_TRAINING_V1_RESULTS"
NEAR_ENDPOINT_TOLERANCE = 1e-12


def need(ok, message):
    if not ok:
        raise ValueError(message)


def exact_bytes(path, size, digest, alias):
    need(path.resolve() == path, "symlink source: " + alias)
    info = path.stat()
    need(stat.S_ISREG(info.st_mode) and info.st_size == size,
         "source kind or size mismatch: " + alias)
    raw = path.read_bytes()
    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
         "source identity mismatch: " + alias)
    return raw


def float_endpoint(numerator, denominator, upward):
    target = Fraction(numerator, denominator)
    value = float(target)
    stored = Fraction.from_float(value)
    if upward and stored < target:
        value = math.nextafter(value, math.inf)
    if not upward and stored > target:
        value = math.nextafter(value, -math.inf)
    return value


def aggregate(torch, values, mask, lower, upper):
    inside = (values >= lower) & (values <= upper)
    count = int(mask.sum())
    selected = values[mask]
    flattened_mask = mask.reshape(64, -1)
    all_inside = ((~mask) | inside).reshape(64, -1).all(dim=1)
    row_counts = flattened_mask.sum(dim=1).tolist()
    row_pass = [bool(ok) if n else None for ok, n in zip(all_inside.tolist(), row_counts)]
    inside_count = int((mask & inside).sum())
    near = ((values - lower).abs() <= NEAR_ENDPOINT_TOLERANCE) | (
        (values - upper).abs() <= NEAR_ENDPOINT_TOLERANCE)
    return {
        "coordinate_count": count, "inside_count": inside_count,
        "outside_count": count - inside_count,
        "below_count": int((mask & (values < lower)).sum()),
        "above_count": int((mask & (values > upper)).sum()),
        "inside_fraction": inside_count / count if count else None,
        "outside_fraction": (count - inside_count) / count if count else None,
        "minimum": float(selected.min()) if count else None,
        "maximum": float(selected.max()) if count else None,
        "sample_coordinate_counts": row_counts,
        "sample_all_coordinates_inside": row_pass,
        "samples_with_coordinates": sum(n > 0 for n in row_counts),
        "samples_all_coordinates_inside_count": sum(v is True for v in row_pass),
        "near_endpoint_count_separate_only": int((mask & near).sum()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    root = Path(args.results_root).absolute()
    need(root.resolve() == root and root.is_dir(), "regular declared results root")
    report = json.loads(exact_bytes(root / "RESULT.json", *RESULT_PIN, "RESULT.json"))
    normalized = json.loads(exact_bytes(root / "NORMALIZED_INPUT_IDENTITIES.json",
                                        *NORMALIZED_PIN, "NORMALIZED_INPUT_IDENTITIES.json"))
    need(report["status"] == "PASSED_FUNCTIONAL_UPDATE"
         and report["heldout_kind"] == "development_heldout", "fixed original result contract")
    arms = {a["arm"]: a for a in report["arms"]}
    need(set(arms) == set(ARMS), "exact four arms")
    records, prepared, checkpoints = [], [], []
    for arm in ARMS:
        checkpoint_name = "CURRENT." + arm + ".pt"
        pin = report["evidence"]["private_files"][checkpoint_name]
        exact_bytes(root / "private" / checkpoint_name, pin["bytes"], pin["sha256"], checkpoint_name)
        checkpoints.append(dict(file=checkpoint_name, **pin, opaque_identity_verified=True,
                                deserialized=False))
        for split in SPLITS:
            evaluation = arms[arm]["final"][split]
            need(evaluation["heldout_kind"] == "development_heldout"
                 and evaluation["used_for_step_selection"] is False,
                 "fixed exposed-heldout interpretation")
            for kind in KINDS:
                pin = evaluation["private_predictions"][kind]
                name = "FINAL." + arm + "." + kind + "." + split + ".pt"
                need(pin["file"] == name, "fixed output filename")
                need({k: pin[k] for k in ("bytes", "sha256")}
                     == report["evidence"]["private_files"][name], "retained-output binding")
                raw = exact_bytes(root / "private" / name, pin["bytes"], pin["sha256"], name)
                prepared.append((arm, split, kind, evaluation, pin, raw))
    need(len(prepared) == 16, "all sixteen identities checked before Tensor loading")
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    with torch.inference_mode():
        for arm, split, kind, evaluation, pin, raw in prepared:
            payload = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
            need(type(payload) is dict and set(payload) == {
                "reconstruction", "per_example_mse", "continuation", "lengths", "rows", "generation"
            }, "saved-output schema: " + pin["file"])
            need(payload["generation"] == evaluation["generation"], "exact evaluation generation")
            need(type(payload["rows"]) is list and payload["rows"] == list(range(64)), "fixed row order")
            values = payload["reconstruction"]
            shape = (64, 28, 28) if kind == "image" else (64, 4096)
            need(type(values) is torch.Tensor and tuple(values.shape) == shape
                 and values.dtype == torch.float64 and values.device.type == "cpu"
                 and bool(torch.isfinite(values).all()), "finite CPU FP64 reconstruction")
            expected_mse = torch.tensor(evaluation["content"][kind]["per_example_mse"], dtype=torch.float64)
            need(torch.equal(payload["per_example_mse"], expected_mse), "unchanged stored original MSE")
            offset = 0 if kind == "image" else 64
            continuation = torch.tensor(evaluation["content"]["continuation"][offset:offset+64], dtype=torch.float64)
            need(torch.equal(payload["continuation"], continuation), "saved continuation identity")
            if kind == "image":
                need(payload["lengths"] is None, "image length contract")
                mask = torch.ones_like(values, dtype=torch.bool)
                lower, upper = float_endpoint(1, 3, True), float_endpoint(2, 3, False)
                interval = ["1/3", "2/3"]
                lengths_sha = None
            else:
                lengths = payload["lengths"]
                need(type(lengths) is torch.Tensor and tuple(lengths.shape) == (64,)
                     and lengths.dtype == torch.int64 and lengths.device.type == "cpu"
                     and bool(((lengths > 0) & (lengths <= 4096)).all()), "saved speech lengths")
                length_bytes = lengths.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
                lengths_sha = hashlib.sha256(length_bytes).hexdigest()
                need(lengths_sha == normalized[split]["speech.lengths"]["sha256"], "normalized length identity")
                mask = torch.arange(4096)[None, :] < lengths[:, None]
                lower, upper = float_endpoint(-1, 3, True), float_endpoint(1, 3, False)
                interval = ["-1/3", "1/3"]
            row = dict(file=pin["file"], bytes=pin["bytes"], sha256=pin["sha256"],
                arm=arm, split=split, kind=kind, generation=payload["generation"],
                shape=list(shape), dtype=str(values.dtype), rows="0 through 63 in frozen order",
                original_mse_unchanged_and_matches_public_record=True,
                normalized_input_identity=normalized[split][kind+".source"],
                lengths_sha256=lengths_sha, exact_rational_closed_interval=interval,
                binary64_lower_inward=lower.hex(), binary64_upper_inward=upper.hex(),
                valid=aggregate(torch, values, mask, lower, upper))
            row["padding"] = aggregate(torch, values, ~mask, lower, upper) if kind == "speech" else None
            records.append(row)
            del payload, values
    output = dict(schema="hepta.hcsn.saved-output-convex-domain-diagnostic.v1",
        status="COMPLETED_SAVED_OUTPUT_DIAGNOSTIC_ONLY", source_commit=SOURCE_COMMIT,
        result_source_sha256=RESULT_PIN[1], normalized_source_sha256=NORMALIZED_PIN[1],
        source_root_alias=ROOT_ALIAS, private_paths_published=False, private_tensors_published=False,
        created_utc=datetime.now(timezone.utc).isoformat(),
        input_files_verified_before_deserialization=len(prepared),
        reconstruction_bytes_read=sum(len(x[-1]) for x in prepared),
        tensor_deserializations=len(prepared), weights_only=True, map_location="cpu",
        torch_version=torch.__version__, python_version=sys.version.split()[0],
        heldout_kind="previously_exposed_development_heldout", pristine_confirmation=False,
        stored_original_mse_unchanged=True, new_forward_calls=0, parameter_edits=0,
        training_calls=0, solver_calls=0, native_HIA_calls=0,
        raw_preactivation_proof=False, parameter_budget_domain_proof=False,
        strict_membership="Stored finite binary64 values compared with inward-rounded endpoints of exact rational closed intervals; no tolerance alters membership.",
        near_endpoint_tolerance_separate_only=NEAR_ENDPOINT_TOLERANCE,
        checkpoint_availability=checkpoints, records=records,
        cpu_seconds=time.process_time()-cpu_started, wall_seconds=time.monotonic()-started)
    print(json.dumps(output, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
