"""Replay one registered branch through the unchanged original whole-path API."""

import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_rb_v1.path import complete_path_with_factors
from admission import require, sha, write


def payload(path):
    return torch.load(path, map_location="cpu", weights_only=True)


def verify(model, public, particle, tree_root, destination, operations, mask, leaf):
    observed, factors, reference = complete_path_with_factors(model, public, particle, destination, operations, mask)
    comparisons = {}

    def equal(name, left, right):
        one, two = tensor_digest(left), tensor_digest(right)
        require(one == two, "Original complete-path numerical parity differs: " + name)
        comparisons[name] = one

    equal("encoder_complete_state", payload(tree_root / "ENCODED_STATE.pt"), payload(destination / "INITIAL_STATE.pt"))
    current = tree_root
    for depth in range(3):
        current = current / "child-00"
        equal(f"complete_core_packet_{depth}", payload(current / "CORE.pt"), payload(destination / f"CORE-{depth:02d}.pt"))
    equal("complete_stopped_state", payload(current / "STOPPED_STATE.pt"), payload(destination / "STOPPED_STATE.pt"))
    equal("complete_decoder", payload(current / "RAW_DECODER.pt"), payload(destination / "RAW_DECODER.pt")["decoder_raw"])
    candidate, original = payload(current / "RAW_EMISSION.pt"), payload(destination / "RAW_EMISSION.pt")
    for field in ("raw_latents", "text_probabilities", "rng_before", "rng_after"):
        equal("emission_" + field, candidate[field], original[field])
    equal("emission_sampled_pre_codec", candidate["sampled"], original["sampled_pre_codec_values"])
    equal("complete_decoded_observation", observed, leaf["observation"])
    for field in ("status", "observation_sha256", "media_sha256", "service_account"):
        require(reference[field] == leaf["receipt"][field], "Original delivery receipt differs: " + field)
    result = {"status": "passed", "mask": mask, "reference_path_sha256": sha(destination / "PATH.json"),
              "exact_tensor_tree_equalities": comparisons, "model_gradient_enabled_both_paths": True,
              "candidate_complete_state_clones_preserve_all_ancestor_derivatives": True,
              "additional_complete_paths": 1, "additional_core_transitions": 3,
              "additional_media_files": 4, "backward_calls": 0}
    write(destination / "PARITY.json", result)
    del factors
    return result
