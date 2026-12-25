"""SOURCE ONLY: prerequisite meta/real-asset compatibility, no checkpoint weights."""
import copy
import importlib.metadata
import math
import sys

EXPECTED_VERSIONS = {"torch": "2.14.1+cu130", "numpy": "2.4.6", "transformers": "4.51.3",
                     "accelerate": "1.6.0", "bitsandbytes": "0.51.0", "funasr": "1.4.30",
                     "huggingface-hub": "0.30.2", "tokenizers": "0.21.4"}
SKIP_MODULES = ["lm_head", "model.audio_model", "model.audio_projection"]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def expected_decoder_matrices(tensors):
    suffixes = tuple("." + name + ".weight" for name in
                     ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"))
    return {name for name in tensors if name.startswith("model.layers.") and name.endswith(suffixes)}

def build_text_candidate(tokenizer_class, generation_config_class, asset_directory, config, record):
    """Caller verifies all local files first; these explicit classes cannot fetch a checkpoint."""
    tokenizer = tokenizer_class.from_pretrained(asset_directory, local_files_only=True)
    generation = generation_config_class.from_pretrained(asset_directory, local_files_only=True)
    require(type(tokenizer) is tokenizer_class and type(generation) is generation_config_class,
            "real_fixed_text_classes")
    require(len(tokenizer) == config.vocab_size == 176264, "complete_text_token_inventory")
    # The pinned generation_config.json has mask_token_id=null. The original default
    # generate branch builds from model.config, where the mask is 151666; preserve both.
    defaults = generation_config_class.from_model_config(config)
    require(generation.mask_token_id is None and defaults.mask_token_id == config.mask_token_id == 151666,
            "original_generation_mask_sources")
    for field in ("bos_token_id", "eos_token_id", "pad_token_id", "mask_token_id"):
        value = getattr(defaults if field == "mask_token_id" else generation, field)
        require(type(value) is int and value == getattr(config, field), "text_special_id_" + field)
        token = tokenizer.convert_ids_to_tokens(value)
        require(token is not None and tokenizer.convert_tokens_to_ids(token) == value, "special_id_roundtrip")
    ids = tokenizer.encode("Hello", add_special_tokens=False)
    require(len(ids) > 0 and all(type(x) is int and 0 <= x < len(tokenizer) for x in ids), "text_tokenize")
    record({"event": "real_text_assets_compatible", "token_count": len(tokenizer),
            "fixed_probe_ids": ids, "file_mask_token_id": None, "default_model_mask_token_id": 151666,
            "neural_forward_calls": 0})
    return tokenizer, generation

def build_meta_candidate(model_class, config, audio_classes, pinned_tensors, record):
    """Caller must first verify the full patched-source/module/asset/wheel inventory.
    This draft has no installer/CLI/network bootstrap and is not execution-authorized.
    """
    require(sys.version_info[:3] == (3, 13, 18), "python_version_gate")
    actual_versions = {name: importlib.metadata.version(name) for name in EXPECTED_VERSIONS}
    require(actual_versions == EXPECTED_VERSIONS, "dependency_version_gate")
    import torch
    import funasr
    from funasr.register import tables
    from funasr.utils import fbank
    from accelerate import init_empty_weights
    from transformers.modeling_utils import no_init_weights
    from transformers import BitsAndBytesConfig
    from transformers.quantizers.quantizer_bnb_4bit import Bnb4BitHfQuantizer

    import_errors = funasr.get_import_errors()
    record({"event": "funasr_import_errors", "errors": import_errors})
    require(tables.model_classes.get("SenseVoiceSmall") is audio_classes["model"], "real_audio_model_class")
    require(tables.encoder_classes.get("SenseVoiceEncoderSmall") is audio_classes["encoder"],
            "real_audio_encoder_class")
    require(tables.frontend_classes.get("WavFrontend") is audio_classes["frontend"], "real_frontend_class")
    require(tables.tokenizer_classes.get("SentencepiecesTokenizer") is audio_classes["tokenizer"],
            "real_audio_tokenizer_class")
    # Construction alone would miss a lazy failure of both real fbank backends.
    backend = "torchaudio" if fbank._HAS_TORCHAUDIO else "kaldi_native_fbank"
    require(fbank._HAS_TORCHAUDIO or fbank._knf is not None, "no_functional_audio_frontend_backend")
    cfg = copy.deepcopy(config)
    require(cfg.tie_word_embeddings is False, "checkpoint_has_distinct_embeddings_and_head")
    cfg.torch_dtype = torch.float16
    cfg._attn_implementation = "eager"  # Fixed initial compatibility choice; no automatic FA2 fallback.
    old_dtype = torch.get_default_dtype()
    with no_init_weights(), init_empty_weights(include_buffers=False):
        model = model_class(cfg)
    require(torch.get_default_dtype() == old_dtype, "global_dtype_unchanged")
    state = model.state_dict(keep_vars=True)
    require(set(state) == set(pinned_tensors) and len(state) == 1260, "model_checkpoint_key_bijection")
    require(sum(math.prod(t["shape"]) for t in pinned_tensors.values()) == 8037762367, "element_inventory")
    for name, value in state.items():
        require(value.device.type == "meta" and list(value.shape) == pinned_tensors[name]["shape"],
                "model_meta_shape_" + name)
    require(len({id(value) for value in state.values()}) == len(state), "unexpected_tied_parameter")
    require(sum(n.startswith("model.audio_model.") for n in state) == 917, "audio_encoder_inventory")
    require(sum(n.startswith("model.audio_projection.") for n in state) == 4, "audio_projector_inventory")
    audio = model.model.audio_model
    require(audio.ndu_audio_assets and len(audio.ndu_audio_assets) == 3, "real_three_audio_assets")
    frontend, tokenizer = audio.kwargs["frontend"], audio.kwargs["tokenizer"]
    require(type(frontend) is audio_classes["frontend"] and type(tokenizer) is audio_classes["tokenizer"],
            "constructed_real_frontend_and_tokenizer")
    require(frontend.output_size() == 560 and tokenizer.get_vocab_size() == 25055, "audio_asset_dimensions")
    require(frontend.cmvn.shape == (2, 560) and frontend.cmvn.device.type == "cpu" and
            frontend.cmvn.dtype == torch.float32 and torch.isfinite(frontend.cmvn).all().item(),
            "real_cmvn_shape_dtype")
    # Non-neural frontend call, not an encoder/transformer forward or generation.
    waveform = 0.02 * torch.sin(2 * math.pi * 440 * torch.arange(16000, dtype=torch.float32) / 16000)
    features, lengths = frontend(waveform.unsqueeze(0), torch.tensor([16000], dtype=torch.int64))
    require(features.ndim == 3 and features.shape[0] == 1 and features.shape[-1] == 560 and
            torch.isfinite(features).all().item() and lengths.shape == (1,) and
            0 < lengths[0].item() <= features.shape[1], "actual_frontend_output")
    nonpersistent, rope_aliases = {}, []
    for prefix, module in model.named_modules():
        for name, value in module.named_buffers(recurse=False):
            require(value.device.type != "meta", "meta_buffer_needs_explicit_reconstruction")
            full = prefix + "." + name if prefix else name
            nonpersistent[full] = {"shape": list(value.shape), "dtype": str(value.dtype),
                                   "persistent": name not in module._non_persistent_buffers_set}
        if type(module).__name__ == "DreamRotaryEmbedding":
            require(module.original_inv_freq is module.inv_freq, "original_rope_alias")
            require(module.inv_freq.dtype == torch.float32, "original_rope_f32")
            rope_aliases.append(prefix)
    require(len(rope_aliases) == 29, "rope_inventory")
    quant_config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16, bnb_4bit_quant_storage=torch.uint8,
        bnb_4bit_use_double_quant=True, llm_int8_skip_modules=list(SKIP_MODULES))
    quantizer = Bnb4BitHfQuantizer(quant_config, pre_quantized=False)
    quantizer.validate_environment(device_map={"": "cuda:0"}, torch_dtype=torch.float16)
    # In TF4.51.3 this mutates model and returns None; do not assign its return.
    quantizer.preprocess_model(model, device_map={"": "cuda:0"}, keep_in_fp32_modules=[])
    matrices = {name for name, value in model.named_parameters() if type(value).__name__ == "Params4bit"}
    require(matrices == expected_decoder_matrices(pinned_tensors) and len(matrices) == 196,
            "fixed_decoder_only_quantization")
    require(all(value.device.type == "meta" for value in model.parameters()), "weights_still_meta")
    model.requires_grad_(False)
    report = {"versions": actual_versions, "original_key_count": 1260, "audio_encoder_keys": 917,
              "audio_projector_keys": 4, "nf4_matrix_count": 196, "frontend_backend": backend,
              "frontend_dither_preserved": frontend.dither, "frontend_shape": list(features.shape),
              "frontend_calls": 1, "neural_forward_calls": 0, "checkpoint_tensor_bytes_read": 0,
              "buffers": nonpersistent, "rope_alias_modules": rope_aliases,
              "funasr_import_errors_recorded": True, "whole_funasr_health_claimed": False}
    record({"event": "meta_and_real_audio_assets_compatible", **report})
    return model, quantizer, report
