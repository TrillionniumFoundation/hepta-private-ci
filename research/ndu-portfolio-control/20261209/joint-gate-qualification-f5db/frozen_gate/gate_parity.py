"""Real complete-packet parity of the two explicit seed lookups, zero updates."""

import numpy as np
import torch

from gate_io import require, sha, write
from gate_streams import shape_addresses
from joint_gate import PROFILE, digest
from plan import seed
from positive_rr import draw_shape
from rr_tree import RRTree as OriginalTree
from split_stream.rr_tree import RRTree as IssuedTree
from proper_joint_data_v1.contract import array_key, array_sha


def verify(experiment, model, original, protocol, output, operations, context):
    output.mkdir()
    require(torch.is_grad_enabled() and all(param.grad is None for param in model.parameters()),
            "Real seed-map parity requires the original gradient-enabled forward law")
    before = experiment.digest(model.state_dict())
    before_execution = experiment.validate(model)
    before_frozen, before_rng = experiment.frozen_identity(model), experiment.random_identity()
    initial_counts = dict(operations.counts)
    controls = []
    for mask in protocol["parity_masks"]:
        namespace = protocol["parity_namespace"] + f"/mask-{mask}"

        def coin(address, trial, probability):
            outcome = not address and trial == 0
            return outcome, {"control": "two_first_children_then_single_path", "scientific_random_draw": False}

        shape = draw_shape(PROFILE, coin)
        cores, emissions, counts = shape_addresses(shape)
        require(counts["core_callbacks"] == 6 and counts["leaf_callbacks"] == 2, "Wrong two-complete-path control")
        core_seeds = {key: seed(namespace, mask, "core", tuple(map(int, key.split(".")))) for key in cores}
        emission_seeds = {key: seed(namespace, mask, "emission", tuple(map(int, key.split(".")))) for key in emissions}
        directory = output / f"mask-{mask:02d}"
        directory.mkdir()
        input_seed = seed(namespace, mask, "input", ())
        write(directory / "CONTROL.json", {"mask": mask, "input_seed": input_seed, "namespace": namespace,
              "shape": shape, "core_seeds": core_seeds, "emission_seeds": emission_seeds,
              "excluded_from_every_gate_capital": True, "candidate_not_selected_using_controls": True})
        arrays, provenance = experiment.table.public(mask, input_seed)
        write(directory / "INPUT.json", provenance)
        with (directory / "PUBLIC.npz").open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
        bindings = {"model_sha256": before, "public_sha256": array_sha(arrays), "profile_sha256": digest(PROFILE.specification())}
        retained = {}
        for label, cls in (("original", OriginalTree), ("issued", IssuedTree)):
            here = directory / label
            here.mkdir()
            settings = {**original, "schema": namespace, "issued_core_seeds": core_seeds,
                        "issued_emission_seeds": emission_seeds}
            adapter = cls(model, settings, operations)
            context.update(phase="actual_explicit_seed_fork_parity", mask=mask, adapter=adapter, implementation=label)
            encoded = adapter.encode_case(public, mask, here)
            tree, leaves = adapter.build_rr(public, mask, here / "tree", bindings, PROFILE, shape, encoded)
            retained[label] = {"tree": tree, "observations": [leaf["observation"] for leaf in leaves],
                               "receipts": [leaf["receipt"] for leaf in leaves]}
            leaves.clear()
            adapter.leaves.clear()
            adapter.edge_scores.clear()
            context["adapter"] = None
            del adapter, leaves, encoded
        require(retained["original"]["tree"] == retained["issued"]["tree"], "A full actual seed-fork tree differs")
        require(retained["original"]["receipts"] == retained["issued"]["receipts"], "A complete native delivery receipt differs")
        require([array_key(row) for row in retained["original"]["observations"]]
                == [array_key(row) for row in retained["issued"]["observations"]], "A complete native multimodal observation differs")
        source, candidate = directory / "original", directory / "issued"
        files = {path.relative_to(source).as_posix() for path in source.rglob("*.pt")}
        require(files == {path.relative_to(candidate).as_posix() for path in candidate.rglob("*.pt")},
                "Original complete numeric packet population differs")
        compared = {}
        for name in sorted(files):
            first = torch.load(source / name, map_location="cpu", weights_only=True)
            second = torch.load(candidate / name, map_location="cpu", weights_only=True)
            one, two = experiment.digest(first), experiment.digest(second)
            require(one == two, "A whole actual state/core/decoder/emission packet changed: " + name)
            compared[name] = one
        media = {path.relative_to(source).as_posix(): sha(path) for path in source.rglob("*")
                 if path.is_file() and path.parent.name == "media"}
        require(len(media) == 8 and media == {path.relative_to(candidate).as_posix(): sha(path)
                for path in candidate.rglob("*") if path.is_file() and path.parent.name == "media"},
                "Actual complete text/audio/image/video media bytes differ")
        receipt = {"mask": mask, "control_sha256": sha(directory / "CONTROL.json"),
                   "all_complete_tensor_packets": compared, "all_native_media_sha256": media,
                   "whole_tree_and_all_native_delivery_receipts_equal": True,
                   "actual_total_outputs": 4, "actual_total_core_calls": 12, "actual_encoder_calls": 2,
                   "new_autograd_calls": 0, "new_optimizer_updates": 0}
        write(directory / "PARITY.json", receipt)
        controls.append({"mask": mask, "receipt_sha256": sha(directory / "PARITY.json"),
                         "compared_complete_packets": len(compared)})
    expected = {"encode": 6, "shared": 36, "stop": 12, "decoder": 12, "emission": 12,
                "delivery": 12, "target_readback": 0, "autograd": 0, "optimizer_step": 0}
    for operation, count in expected.items():
        require([operations.counts.get(operation + "_" + event, 0) - initial_counts.get(operation + "_" + event, 0)
                 for event in ("attempt", "returned")] == [count, count], "Wrong complete parity operation count")
    require(experiment.digest(model.state_dict()) == before and experiment.frozen_identity(model) == before_frozen
            and experiment.validate(model) == before_execution
            and experiment.random_identity() == before_rng and all(param.grad is None for param in model.parameters()),
            "Parity changed model state or unowned RNG")
    result = {"status": "complete_actual_seed_map_fork_parity", "model_sha256": before, "controls": controls,
              "actual_counts": expected, "native_media_files": 48, "sampled_primary_gate_blocks": 0,
              "all_controls_excluded_from_gate_capital": True, "both_forwards_use_unchanged_gradient_enabled_profile": True}
    write(output / "RESULTS.json", result)
    return result
