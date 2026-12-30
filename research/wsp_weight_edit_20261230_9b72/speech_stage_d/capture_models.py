"""Exactly four CURRENT loads and original speech-only predictor captures."""
import gc
import hashlib
import io
import json
import struct

from capture_io import (encode, load_json, pin, read_original, require,
                        tensor_bytes, tensor_identity)


def flat_state(torch, current, architecture):
    require(type(current) is dict and set(current) == {"models", "accepted_steps", "generation"},
            "original CURRENT container keys")
    require(type(current["accepted_steps"]) is int and current["accepted_steps"] == 6
            and type(current["models"]) is dict and set(current["models"]) == {"image", "speech"},
            "six accepted steps and two stored modality states")
    tensors = {}
    for kind in ("image", "speech"):
        item = current["models"][kind]
        require(type(item) is dict and set(item) == {"model", "head"}
                and type(item["model"]) is dict and len(item["model"]) == 22, "original model state shape")
        tensors.update({kind + "." + k: v for k, v in item["model"].items()})
        if architecture == "context":
            require(type(item["head"]) is dict and set(item["head"]) == {"linear.weight", "linear.bias"},
                    "fixed original context head")
            tensors.update({kind + ".context_head." + k: v for k, v in item["head"].items()})
        else:
            require(item["head"] is None, "original arm has no context head")
    require(len(tensors) == (48 if architecture == "context" else 44), "all original parameter tensors")
    for value in tensors.values():
        require(type(value) is torch.Tensor and value.device.type == "cpu"
                and value.dtype == torch.float64 and not value.requires_grad
                and bool(torch.isfinite(value).all()), "finite CPU FP64 checkpoint state")
    return tensors


def prepared_train(torch, inputs):
    rows = {r["relative_path"].split("/")[-1]: r for r in inputs["original_files"]}
    manifest = load_json(inputs, rows["INPUT_MANIFEST.json"])
    normalized = load_json(inputs, rows["NORMALIZED_INPUT_IDENTITIES.json"])
    require(manifest["schema"] == "hepta.global-ndu-development64-inputs.v1"
            and manifest["samples_per_modality_per_split"] == 64
            and manifest["labels_fed_to_model"] is False
            and manifest["selection_fixed_before_new_training"] is True
            and manifest["sample_selection_depends_on_metrics"] is False,
            "original fixed 64-row input contract")
    raw = {}
    for name in ("speech.train.s16le", "speech.train.valid.u32le", "speech.config.json"):
        row = rows[name]
        require(manifest["files"][name] == {k: row[k] for k in ("bytes", "sha256")}, "input manifest pin")
        raw[name] = read_original(inputs, row)[0]
    expected_rows = tuple(block * 64 + offset for block in range(4) for offset in range(16))
    rec = manifest["speech"]["split_records"]["train"]
    require(tuple(rec["source_rows"]) == expected_rows and rec["pcm_output"] == "speech.train.s16le"
            and rec["valid_output"] == "speech.train.valid.u32le"
            and len(rec["selected_records"]) == 64, "fixed TRAIN source row and byte-file order")
    integers = torch.frombuffer(bytearray(raw["speech.train.s16le"]), dtype=torch.int16).reshape(64, 4096)
    source = integers.float().div(32768).double()
    target = source.detach().clone()
    length_tuple = struct.unpack("<64I", raw["speech.train.valid.u32le"])
    require(all(0 < n <= 4096 for n in length_tuple), "original effective lengths")
    lengths = torch.tensor(length_tuple, dtype=torch.int64)
    mask = torch.arange(4096)[None, :] < lengths[:, None]
    require(bool(((target >= -1) & (target < 1)).all()) and bool((target[~mask] == 0).all()),
            "original target normalization and zero padding")
    for i, row in enumerate(rec["selected_records"]):
        require(row["source_row"] == expected_rows[i] and row["valid_samples"] == length_tuple[i],
                "original selected record/mask binding")
    identities = {"speech.source": tensor_identity(torch, source),
                  "speech.target": tensor_identity(torch, target),
                  "speech.lengths": tensor_identity(torch, lengths)}
    require(all(identities[k] == normalized["train"][k] == inputs["normalized_train_expected"][k]
                for k in identities), "exact original F32 division then F64 normalized bytes")
    require(hashlib.sha256(tensor_bytes(torch, integers)).hexdigest() == pin(raw["speech.train.s16le"])["sha256"],
            "private target payload is original int16 bytes, not inferred from outputs")
    return {"source": source, "target": target, "lengths": lengths, "rows": expected_rows,
            "identities": identities, "pcm_bytes": raw["speech.train.s16le"],
            "u16_lengths": struct.pack("<64H", *length_tuple),
            "config": json.loads(raw["speech.config.json"])}


def prepare_arm(torch, inputs, row, modules, result):
    arm = load_json(inputs, row["arm_record"])
    require(arm["arm"] == row["arm"] and arm["architecture"] == row["architecture"]
            and arm["status"] == "COMPLETED" and arm["completed"] is True
            and arm["accepted_updates"] == 6 and len(arm["updates"]) == 6
            and all(v["accepted"] is True and v["step"] == i for i, v in enumerate(arm["updates"])),
            "original completed six accepted updates")
    last = arm["updates"][-1]
    require(last["final_generation"] == row["generation"]
            and last["accepted_checkpoint"] == {"file": row["checkpoint"]["relative_path"].split("/")[-1],
                                                **{k: row["checkpoint"][k] for k in ("bytes", "sha256")}},
            "final accepted checkpoint and generation binding")
    require(arm["final_train"]["reused_last_actual_same_value_generation"] is True
            and arm["final_train"]["new_forward_for_this_summary"] is False, "original TRAIN generation reuse")
    raw, identity = read_original(inputs, row["checkpoint"])
    result["checkpoint_load_attempts"] += 1
    require(result["checkpoint_load_attempts"] <= 4, "four CURRENT loads only")
    current = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
    result["checkpoint_loads_completed"] += 1
    require(current["generation"] == row["generation"], "actual stored CURRENT generation")
    tensors = flat_state(torch, current, row["architecture"])
    identities = {k: tensor_identity(torch, v) for k, v in sorted(tensors.items())}
    require(identities == arm["final_parameter_identities"] == row["all_parameter_identities"],
            "all image/speech/context parameter hashes match original FINAL")
    content = arm["final_train"]["content"]
    require(len(content["continuation"]) == 128 and len(content["speech"]["per_example_mse"]) == 64,
            "original 128 TRAIN values and 64 speech losses")
    yi = torch.tensor(content["continuation"], dtype=torch.float64)
    losses = torch.tensor(content["speech"]["per_example_mse"], dtype=torch.float64)
    require(bool(torch.isfinite(yi).all()) and bool(((yi >= -2.25) & (yi <= -.25)).all())
            and bool(torch.isfinite(losses).all()), "finite original TRAIN metadata")
    require(hashlib.sha256(tensor_bytes(torch, yi[:64])).hexdigest() == row["image_Y_sha256"]
            and hashlib.sha256(tensor_bytes(torch, yi[64:])).hexdigest() == row["speech_Y_sha256"]
            and hashlib.sha256(tensor_bytes(torch, losses)).hexdigest() == row["speech_MSE_sha256"],
            "fixed TRAIN value bytes")
    original_rng = torch.get_rng_state().clone()
    with torch.random.fork_rng(devices=[]):
        types = (modules["natural_text_frozen_hcsn.config"].HCSNConfig,
                 modules["natural_text_frozen_hcsn.model"].HCSNStem)
        model = modules["speech_models"].make_model("hcsn_state", types).double().eval()
        model.load_state_dict(current["models"]["speech"]["model"], strict=True)
        predictor = modules["training_models"].Predictor("speech", row["architecture"], model)
        if predictor.head is not None:
            predictor.head.load_state_dict(current["models"]["speech"]["head"], strict=True)
    result["speech_model_constructions"] += 1
    require(torch.equal(original_rng, torch.get_rng_state()), "construction preserves global RNG")
    require(model.configuration == arm["original_metadata"]["speech"]["original_config"]["model"],
            "exact original predictor configuration")
    refs = {**predictor.parameters(), **predictor.buffers()}
    require({k: tensor_identity(torch, v) for k, v in refs.items()}
            == {k: v for k, v in identities.items() if k.startswith("speech.")}, "loaded predictor identity")
    require(len(model.decoder) == 4 and type(model.decoder[2]) is torch.nn.Linear
            and type(model.decoder[3]) is torch.nn.Tanh
            and tuple(model.decoder[2].weight.shape) == (4096, 64)
            and tuple(model.decoder[2].bias.shape) == (4096,), "original final Linear/Tanh wiring")
    return predictor, refs, current, identity, yi[:64].clone(), yi[64:].clone(), losses, arm


def capture(torch, predictor, refs, dataset, generation, modules, result, output):
    state = {k: (id(v), v._version, v.requires_grad, v.dtype, v.device) for k, v in refs.items()}
    values = {k: tensor_identity(torch, v) for k, v in refs.items()}
    inputs_before = {k: tensor_identity(torch, dataset[k]) for k in ("source", "target", "lengths")}
    rng = torch.get_rng_state().clone()
    h, z, ys, losses, batches = [], [], [], [], []
    observed = {}
    linear, tanh = predictor.model.decoder[2], predictor.model.decoder[3]
    require(not linear._forward_hooks and not tanh._forward_hooks, "no existing final-layer hook")

    def linear_hook(module, args, value):
        require(not observed and len(args) == 1 and args[0].shape == (8, 64)
                and value.shape == (8, 4096), "one fixed-shape final Linear per predictor")
        observed.update(h=args[0].detach().clone(), z=value.detach().clone(), z_reference=value)
        return None

    def tanh_hook(module, args, value):
        require(set(observed) == {"h", "z", "z_reference"} and len(args) == 1
                and args[0] is observed["z_reference"], "actual Tanh directly consumes captured Linear output")
        require(tensor_identity(torch, args[0]) == tensor_identity(torch, observed["z"]), "exact Tanh input bytes")
        observed["tanh_output"] = value
        return None

    handles = [linear.register_forward_hook(linear_hook), tanh.register_forward_hook(tanh_hook)]
    try:
        for start in range(0, 64, 8):
            output.guard()
            require(not torch.is_grad_enabled() and not torch.is_inference_mode_enabled(), "original no_grad versioned mode")
            require(all((id(v), v._version, v.requires_grad, v.dtype, v.device) == state[k]
                        and v.grad is None for k, v in refs.items()), "parameters unchanged before predictor")
            require(not any(m.training for m in predictor.modules()), "original eval mode")
            result["predictor_attempts"] += 1
            require(result["predictor_attempts"] <= 32, "32 predictor attempts maximum")
            value = predictor.forward(dataset["source"][start:start + 8],
                                      dataset["lengths"][start:start + 8], generation)
            result["predictor_completed"] += 1
            require(set(observed) == {"h", "z", "z_reference", "tanh_output"}
                    and value is observed["tanh_output"], "original Tanh output is actual predictor reconstruction")
            for item in (observed["h"], observed["z"], value):
                require(item.dtype == torch.float64 and item.device.type == "cpu"
                        and not item.requires_grad and bool(torch.isfinite(item).all()), "finite FP64 capture")
            y, loss = modules["training_models"].terminal("speech", value,
                dataset["target"][start:start + 8], dataset["lengths"][start:start + 8])
            h.append(observed["h"]); z.append(observed["z"])
            ys.append(y.detach().clone()); losses.append(loss.detach().clone())
            batch = {"start": start, "stop": start + 8, "h": tensor_identity(torch, h[-1]),
                     "z": tensor_identity(torch, z[-1]), "actual_reconstruction": tensor_identity(torch, value),
                     "original_Tanh_input_and_output_link_pass": True, "extra_Tanh_evaluations": 0}
            batches.append(batch)
            output.event("predictor_batch_complete", {"completed_predictors": result["predictor_completed"],
                                                       "generation": generation, **batch})
            observed.clear()
        require({k: tensor_identity(torch, v) for k, v in refs.items()} == values
                and all((id(v), v._version, v.requires_grad, v.dtype, v.device) == state[k]
                        and v.grad is None for k, v in refs.items()), "predictor parameter identity after capture")
        require({k: tensor_identity(torch, dataset[k]) for k in inputs_before} == inputs_before
                and torch.equal(torch.get_rng_state(), rng), "normalized inputs and RNG unchanged")
    finally:
        for handle in handles:
            handle.remove()
    return {"h": torch.cat(h), "z": torch.cat(z), "speech_y": torch.cat(ys),
            "speech_mse": torch.cat(losses), "batches": batches}
