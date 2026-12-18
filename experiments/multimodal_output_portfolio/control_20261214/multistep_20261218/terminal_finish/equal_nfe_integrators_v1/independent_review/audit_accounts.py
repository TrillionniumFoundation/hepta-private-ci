"""Shape-derived physical accounting and saved source/model receipt checks."""
from audit_io import tree_error


def audit_accounts(data, protocol, record):
    result, ledger, binding = data["result"], data["ledger"], data["binding"]
    previous = data["prefix"]["results/MODEL_BINDING.json"]
    definition = previous["definition"]
    record.check("binding", "75_saved_tensor_hashes",
                 len(binding["before"]) == 75
                 and binding["before"] == binding["after"] == previous["before"] == previous["after"]
                 and binding["binding"] == previous["binding"]
                 and binding["definition"] == definition)
    decoder = next(row for row in definition["bindings"] if row["model"] == "image_decoder_net")
    shapes = {row["parameter"]: row["shape"] for row in decoder["tensor_bindings"]}
    names = ["input_proj", "final_layer.linear", "final_layer.adaLN_modulation.1",
             "t_embedder.mlp.0", "t_embedder.mlp.2", "context_proj.0", "context_proj.2"]
    names += [f"blocks.{j}.{suffix}" for j in range(10)
              for suffix in ("mlp.fc1", "mlp.fc2", "adaLN_modulation.1")]
    flow = ledger["image_flow"]
    if set(flow["layers"]) != set(names):
        raise ValueError("Exactly the 37 pinned Linear layers required; embedding lookup excluded")
    mac, invocations, conditional_mac, unconditional_mac = 0, 0, 0, 0
    for name in names:
        out_dim, in_dim = shapes[name + ".weight"]
        calls = 192 if name.startswith("context_proj.") else 384
        expected = {"calls": calls, "mac": 8 * calls * in_dim * out_dim,
                    "in_features": in_dim, "out_features": out_dim}
        record.check("layer_cost", name, flow["layers"][name] == expected)
        mac += expected["mac"]
        invocations += calls
        conditional_mac += 192 * 8 * in_dim * out_dim
        if not name.startswith("context_proj."):
            unconditional_mac += 192 * 8 * in_dim * out_dim
    contexts = {
        "conditional": {"batch_calls": 192, "sample_calls": 1536,
                        "linear_calls": 7104, "mac": conditional_mac},
        "unconditional_context_none": {"batch_calls": 192, "sample_calls": 1536,
                                       "linear_calls": 6720, "mac": unconditional_mac},
    }
    record.check("physical_cost", "both_CFG_branches", flow["contexts"] == contexts)
    work = {"entered_batch_nfe": 384, "completed_batch_nfe": 384,
            "sample_nfe": 3072, "decoder_linear_mac": 210788941824}
    record.check("physical_cost", "whole_run",
                 (mac, invocations, flow["batch_calls"], flow["linear_calls"],
                  flow["linear_mac"], ledger["completed_calls"]) ==
                 (210788941824, 13824, 384, 13824, 210788941824, 384)
                 and result["actual_new_work"] == work)
    mechanism = {"new_batch_nfe": 384, "new_sample_nfe": 3072, "new_linear_mac": mac,
                 "linear_layer_invocations": invocations, "fresh_field_evaluations": 192,
                 "accepted_steps": 144, "model_calls_at_u1": 24,
                 "output_paths": 24, "images_per_path": 8}
    record.check("physical_cost", "mechanism_receipt", result["mechanism_checks"] == mechanism)
    boundaries = [{"case": method + suffix, "rejected": True, "new_calls": 0}
                  for method in ("euler", "heun") for suffix in ("_budget15", "_consumed")]
    record.check("boundaries", "zero_call_rejections", result["boundary_checks"] == boundaries)
    progress = {"phase": "finished", "complete": True, "completed_paths": 24, **work}
    record.check("completion", "final_progress", data["progress"] == progress)
    flags = {"training_steps": 0, "new_noise_draws": 0, "encoder_forward_calls": 0,
             "clip_forward_calls": 0, "policy_trained": False,
             "quality_improvement_required": False, "independent_content_generalization_claim": False,
             "decoder_weights_unchanged": True, "generation_rng_unchanged": True}
    record.check("study_scope", "exploratory_batch8_receipts",
                 all(tree_error(result[k], v)[0] for k, v in flags.items())
                 and result["historical_acquisition_batch_nfe"] ==
                 {"natural36": 792, "prefix": 600, "finish": 72})
    runtime = result["runtime"]
    record.check("source_receipt", "exact_frozen_CPU_profile",
                 result["protocol_sha256"] == protocol["generation_sources"]["PROTOCOL.json"]["sha256"]
                 and result["source_git_blobs"] == {
                     k: v["git_blob"] for k, v in protocol["generation_sources"].items() if k.endswith(".py")}
                 and runtime["python"].split()[0] == "3.12.3"
                 and runtime["packages"] == protocol["generation_packages"]
                 and (runtime["device"], runtime["threads"], runtime["interop_threads"]) == ("cpu", 1, 1))
    return {"decoder_linear_mac": mac, "linear_layer_invocations": invocations,
            "batch_nfe_new": 384, "sample_nfe_new": 3072,
            "historical_acquisition_batch_nfe": {"natural36": 792, "prefix": 600, "finish": 72},
            "saved_model_tensor_hash_records_compared": 75,
            "physical_cost_scope": "Saved actual invocation ledger and pinned Linear shapes; not hardware FLOPs."}
