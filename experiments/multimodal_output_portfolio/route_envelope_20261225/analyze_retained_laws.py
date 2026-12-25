"""Read only complete all8 validation originals; never call a model or codec."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from route_envelope import decompose, logprob, logsumexp, root_ce

SOURCE_SHA = "ed36700788d7ba1d9cd50acbbdae274f11f65abbe9bc934f545ca0da5a8ef154"
INPUT_SHA = "da44c1aef01f0c1461c572e634a1a13dc798b0384eefb03e1511e4ff6773a40f"
ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
NAMES = ("static_Emit", "static_A", "static_B", "static_AA", "static_AB", "static_BA", "static_BB")
DYNAMIC = np.asarray([4, 21, 21, 38, 38, 38, 38])
STATIC = np.asarray([3, 19, 19, 35, 35, 35, 35])


def checked(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Retained original identity differs: "+Path(path).name)
    return raw


def inside(root, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or str(relative) != name:
        raise ValueError("Relative original path required")
    path = (root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Original path escapes admitted root")
    return path


def admit(args):
    own_root = Path(__file__).resolve().parent
    own = json.loads(checked(own_root/"SOURCE_MANIFEST.json", args.diagnostic_source_manifest_sha256))
    for name, record in own["files"].items():
        if len(checked(inside(own_root, name), record["sha256"])) != record["bytes"]:
            raise ValueError("Diagnostic source length differs")
    if len(args.freeze_commit) != 40 or any(c not in "0123456789abcdef" for c in args.freeze_commit):
        raise ValueError("Exact published diagnostic commit required")
    source = json.loads(checked(args.all8_source_manifest, SOURCE_SHA))
    expected = {name: record["sha256"] for name, record in source["files"].items()}
    expected.update({"../hepta_controlled_training_20261225/"+name: sha
                     for name, sha in source["frozen_legacy_dependencies"].items()})
    expected["../hepta_initial_state_20261225/qvi_batch.py"] = source["physics_sha256"]
    selection = json.loads(checked(args.selection, args.selection_sha256))
    if (selection["schema"] != "hepta.all-boundary-qvi.validation-selection.v1"
            or selection["seed"] not in (17, 71) or selection["source_sha256"] != expected
            or selection["validation_rows"] != 256
            or selection["confirmation_forward_examples"] != 0
            or selection["confirmation_metrics_computed"] is not False):
        raise ValueError("Complete frozen validation receipt required")
    checked(args.inputs, INPUT_SHA)
    with np.load(args.inputs, allow_pickle=False) as archive:
        # Only the split permutation is accessed, never any confirmation data.
        order = archive["order"]
        if order.shape != (1797,) or order.dtype.kind not in "iu" or sorted(order.tolist()) != list(range(1797)):
            raise ValueError("Frozen split permutation differs")
        indices = order[1024:1280].copy()
    candidates = selection["candidates"]
    if (len(candidates) != 117 or [c["candidate_index"] for c in candidates] != list(range(117))
            or len({c["candidate_id"] for c in candidates}) != 117
            or sum(c["kind"] == "static" for c in candidates) != 113
            or sum(c["kind"] == "sampled" for c in candidates) != 2
            or sum(c["kind"] == "greedy" for c in candidates) != 2):
        raise ValueError("Complete original 117-candidate union required")
    laws, identities, errors = {}, {}, []
    for candidate in candidates:
        name = candidate["candidate_id"]
        law_path = inside(args.selection.parent, candidate["law_file"])
        checked(law_path, candidate["law_sha256"])
        checked(inside(args.selection.parent, candidate["png_archive"]), candidate["png_archive_sha256"])
        checked(inside(args.selection.parent, candidate["model_checkpoint_path"]), candidate["model_checkpoint_sha256"])
        with np.load(law_path, allow_pickle=False) as archive:
            arrays = {key: archive[key].copy() for key in archive.files}
        probability, reward = arrays["atom_probability"], arrays["atom_reward"]
        if (probability.ndim not in (2, 3) or probability.shape != reward.shape
                or probability.shape[0] != 256 or probability.shape[-1] != 10
                or not np.array_equal(arrays["indices"], indices)
                or not np.isfinite(probability).all() or not np.isfinite(reward).all()
                or np.any(probability < 0)
                or not np.allclose(probability.reshape(256, -1).sum(axis=1), 1, rtol=0, atol=2e-14)):
            raise ValueError("Complete original actual terminal law required")
        log_moment = logsumexp(logprob(probability.reshape(256, -1))-4*reward.reshape(256, -1), 1)
        value = root_ce(log_moment, 4)
        error = abs(value-candidate["validation"]["root_ce_eta4"])
        if error > 2e-12:
            raise ValueError("Reported original CE differs from retained actual law")
        errors.append(error)
        laws[name] = (candidate, arrays, value)
        identities[name] = {key: candidate[key] for key in (
            "law_sha256", "png_archive_sha256", "model_checkpoint_sha256")}
    return selection, laws, identities, max(errors)


def analyze(args):
    selection, laws, identities, admission_error = admit(args)
    # Preserve the previously sealed index ordering and tie rule.
    strongest = min((c for c in selection["candidates"] if c["kind"] == "static"),
                   key=lambda c: (-c["validation"]["root_ce_eta4"], c["validation"]["mean_work"], c["candidate_index"]))
    if strongest["candidate_id"] != selection["selected_static_baseline_id"]:
        raise ValueError("Original static selection seal differs")
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    for panel in ("cold", "warm"):
        prefix = panel+"__joint__"
        _, sampled, sampled_ce = laws[prefix+"sampled"]
        token, quality, policy = (sampled[name] for name in (
            "token_probabilities", "quality_reward_atoms", "path_weights"))
        if (token.shape != (256, 7, 10) or not np.array_equal(sampled["work_per_path"], DYNAMIC)
                or not np.allclose(sampled["atom_probability"], policy[:, :, None]*token, rtol=0, atol=2e-14)
                or not np.allclose(sampled["atom_reward"], quality-.0005*DYNAMIC[None, :, None], rtol=0, atol=2e-14)):
            raise ValueError("Actual sampled law is not the frozen paired seven-path law")
        for j, name in enumerate(NAMES):
            candidate, static, _ = laws[prefix+name]
            if (candidate["static_route"] != list(ROUTES[j])
                    or not np.all(static["charged_work"] == STATIC[j])
                    or not np.array_equal(static["image_u8"], sampled["image_u8"][:, j])
                    or not np.allclose(static["atom_probability"], token[:, j], rtol=0, atol=2e-13)
                    or not np.allclose(static["atom_reward"], quality[:, j]-.0005*STATIC[j], rtol=0, atol=2e-14)):
                raise ValueError("Paired static execution does not share the actual generator outputs")
        _, greedy, greedy_ce = laws[prefix+"greedy"]
        greedy_policy = np.zeros((256, 7))
        for i, generation in enumerate(greedy["generations"]):
            route = tuple(greedy["routes"][i, :int(generation)])
            if int(generation) not in (0, 1, 2) or route not in ROUTES:
                raise ValueError("Undeclared actual greedy route")
            j = ROUTES.index(route)
            greedy_policy[i, j] = 1
            if (greedy["charged_work"][i] != DYNAMIC[j]
                    or not np.array_equal(greedy["image_u8"][i], sampled["image_u8"][i, j])
                    or not np.allclose(greedy["atom_probability"][i], token[i, j], rtol=0, atol=2e-13)
                    or not np.allclose(greedy["atom_reward"][i], quality[i, j]-.0005*DYNAMIC[j], rtol=0, atol=2e-14)):
                raise ValueError("Greedy path differs from the paired actual generator law")
        for mode, weights, expected_ce in (("sampled", policy, sampled_ce), ("greedy", greedy_policy, greedy_ce)):
            result, arrays = decompose(token, quality, weights, DYNAMIC, STATIC,
                eta=4, price=.0005, strong_static_ce=laws[strongest["candidate_id"]][2])
            if abs(result["actual_controller_ce"]-expected_ce) > 2e-12:
                raise ValueError("Paired diagnostic changed the actual controller value")
            name = panel+"__"+mode
            np.savez_compressed(args.output/(name+".npz"), **arrays)
            results.append({"panel": panel, "mode": mode, **result})
    if hashlib.sha256(args.selection.read_bytes()).hexdigest() != args.selection_sha256:
        raise ValueError("Original selection changed while being diagnosed")
    summary = {"schema": "hepta.route-envelope.retained-law-diagnostic.v1",
        "seed": selection["seed"], "selection_sha256": args.selection_sha256,
        "source_manifest_sha256": SOURCE_SHA, "original_candidate_identities": identities,
        "diagnostic_source_manifest_sha256": args.diagnostic_source_manifest_sha256,
        "diagnostic_freeze_commit": args.freeze_commit,
        "all_117_original_CEs_checked": True, "maximum_CE_reconstruction_error": admission_error,
        "strongest_static_id": strongest["candidate_id"], "results": results,
        "model_forwards": 0, "codec_executions": 0, "optimizer_updates": 0,
        "confirmation_data_or_metrics_accessed": False,
        "oracle_routes_are_target_informed_and_not_used_for_selection": True,
        "original_selection_file_unchanged": True}
    (args.output/"DIAGNOSTIC.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("selection", "inputs", "all8-source-manifest", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--selection-sha256", required=True)
    parser.add_argument("--diagnostic-source-manifest-sha256", required=True)
    parser.add_argument("--freeze-commit", required=True)
    arguments = parser.parse_args()
    print(json.dumps(analyze(arguments), sort_keys=True, allow_nan=False))
