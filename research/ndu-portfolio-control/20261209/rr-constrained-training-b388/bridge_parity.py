"""Same-backend complete packet comparison, with live original risk factors kept."""

import torch

from admission import require, sha, write
from plan import seed


def compare(experiment, candidate, observed, reference, tree_root, directory):
    comparisons = {}

    def payload(path):
        return torch.load(path, map_location="cpu", weights_only=True)

    def equal(name, left, right):
        a, b = experiment.digest(left), experiment.digest(right)
        require(a == b, "Original CV path parity differs: " + name)
        comparisons[name] = a

    equal("complete_encoder", payload(tree_root / "ENCODED_STATE.pt"), payload(directory / "INITIAL_STATE.pt"))
    current = tree_root
    for depth in range(3):
        current /= "child-00"
        equal(f"core_packet_{depth}", payload(current / "CORE.pt"), payload(directory / f"CORE-{depth:02d}.pt"))
    equal("complete_stop", payload(current / "STOPPED_STATE.pt"), payload(directory / "STOPPED_STATE.pt"))
    equal("complete_decoder", payload(current / "RAW_DECODER.pt"), payload(directory / "RAW_DECODER.pt")["decoder_raw"])
    actual, original = payload(current / "RAW_EMISSION.pt"), payload(directory / "RAW_EMISSION.pt")
    for key in ("raw_latents", "text_probabilities", "rng_before", "rng_after"):
        equal("emission_" + key, actual[key], original[key])
    equal("sampled_pre_codec", actual["sampled"], original["sampled_pre_codec_values"])
    equal("complete_native_observation", observed, candidate["observation"])
    for key in ("status", "observation_sha256", "media_sha256", "service_account"):
        require(reference[key] == candidate["receipt"][key], "Original complete delivery differs: " + key)
    receipt = {"status": "passed", "tensor_equalities": comparisons, "reference_path_sha256": sha(directory / "PATH.json"),
               "same_gradient_enabled_generation_path": True}
    write(directory / "PARITY.json", receipt)
    return receipt


def references(experiment, model, bundle, declared, directory, operations):
    output = {"observations": [], "factors": [], "means": [], "latents": [], "leaves": [], "parity": []}
    for index, (namespace, item) in enumerate(zip(declared["root_namespaces"], bundle["items"], strict=True)):
        leaf = next(leaf for leaf in item["leaves"] if leaf["address"] == (0, 0, 0))
        particle = {"index": index, "core_seeds": [seed(namespace, declared["mask"], "core", (0,) * d) for d in (1, 2, 3)],
                    "emission_seed": seed(namespace, declared["mask"], "emission", (0, 0, 0))}
        here = directory / f"original-reference-{index:02d}"
        observed, factors, receipt, means, latents = experiment.path(model, bundle["public"], particle, here, operations, declared["mask"])
        parity = compare(experiment, leaf, observed, receipt, directory / f"tree-{index:02d}", here)
        for key, value in (("observations", observed), ("factors", factors), ("means", means), ("latents", latents), ("parity", parity)):
            output[key].append(value)
        output["leaves"].append({"head_logits": factors["head_logits"]})
    return output
