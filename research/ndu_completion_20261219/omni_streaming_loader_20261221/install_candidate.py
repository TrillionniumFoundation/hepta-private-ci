"""SOURCE ONLY: TF4.51/bnb0.51 per-tensor installation; no runnable CLI."""
import sys

def require(ok, code):
    if not ok:
        raise ValueError(code)

class TensorInstaller:
    def __init__(self, model, quantizer, tensor_metadata, expected_shards, record):
        import torch
        self.torch, self.model, self.quantizer = torch, model, quantizer
        self.expected, self.shards, self.record = tensor_metadata, expected_shards, record
        self.loaded, self.ready = set(), False
        require(sys.byteorder == "little", "original_bf16_byte_order")
        require(all(p.device.type == "meta" for p in model.parameters()), "initial_meta_parameters")
        self.hook = model.register_forward_pre_hook(self._before_forward)

    def _before_forward(self, module, args):
        require(self.ready, "full_checkpoint_hashes_required_before_forward")

    def _finite(self, value):
        flat = value.reshape(-1)
        for begin in range(0, flat.numel(), 1024 * 1024):
            require(self.torch.isfinite(flat[begin:begin + 1024 * 1024]).all().item(),
                    "nonfinite_or_f16_overflow")

    def __call__(self, name, shape, payload):
        torch = self.torch
        from accelerate.utils import set_module_tensor_to_device
        require(not self.ready and name in self.expected and name not in self.loaded, "install_scope")
        require(self.expected[name]["shape"] == list(shape), "install_shape")
        source = torch.frombuffer(payload, dtype=torch.bfloat16).reshape(shape)
        require(source.numel() * 2 == len(payload), "install_byte_count")
        self._finite(source)
        value = source.to(dtype=torch.float16, device="cpu")
        self._finite(value)
        quantized = self.quantizer.check_quantized_param(self.model, value, name, {})
        with torch.no_grad():
            if quantized:
                self.quantizer.create_quantized_param(self.model, value, name, "cuda:0", {})
            else:
                set_module_tensor_to_device(self.model, name, "cuda:0", value=value, dtype=torch.float16)
        owner_name, attr = name.rsplit(".", 1)
        module = self.model.get_submodule(owner_name)
        installed = getattr(module, attr)
        require(installed.device.type == "cuda" and installed.device.index == 0, "installed_device")
        quant_state_tensors = []
        if type(installed).__name__ == "Params4bit":
            require(installed.bnb_quantized and installed.quant_type == "nf4" and
                    installed.dtype == torch.uint8 and installed.quant_state is not None, "nf4_parameter")
            require(list(installed.quant_state.shape) == list(shape), "nf4_original_shape")
            state = installed.quant_state
            require(state.nested and state.state2 is not None, "double_quantization_state")
            for field in ("absmax", "code", "offset", "state2.absmax", "state2.code"):
                item = state
                for part in field.split("."):
                    item = getattr(item, part)
                require(isinstance(item, torch.Tensor) and item.device == installed.device,
                        "nf4_quant_state_device_" + field)
                self._finite(item)
                quant_state_tensors.append({"field": field, "device": str(item.device),
                                            "dtype": str(item.dtype), "shape": list(item.shape)})
        else:
            require(installed.dtype == torch.float16 and list(installed.shape) == list(shape), "f16_parameter")
        torch.cuda.synchronize()
        self.loaded.add(name)
        self.record({"event": "materialized_uncommitted", "name": name,
                     "kind": type(installed).__name__, "dtype": str(installed.dtype),
                     "quant_state_tensors": quant_state_tensors,
                     "cuda_allocated": torch.cuda.memory_allocated(),
                     "cuda_reserved": torch.cuda.memory_reserved()})
        del value, source

    def finish(self, commit, generation_config, tokenizer, *, generation_config_class, tokenizer_class):
        """Publish only after all original shard hashes and the full key inventory close.
        This custom report is not HF from_pretrained(output_loading_info=True).
        """
        torch = self.torch
        from accelerate.utils import set_module_tensor_to_device
        require(not self.ready and self.loaded == set(self.expected), "complete_installed_keys")
        expected = [{"name": s["name"], "bytes": s["size"], "sha256": s["sha256"]}
                    for s in self.shards]
        require(commit["all_shards_verified"] is True and commit["shards"] == expected and
                commit["tensor_keys"] == 1260 and commit["audio_keys"] == 921 and
                commit["original_shard_bytes"] == sum(s["size"] for s in self.shards) and
                commit["weight_files_written"] == 0 and commit["neural_forward_calls"] == 0,
                "complete_original_checkpoint_commit")
        require(type(generation_config) is generation_config_class and type(tokenizer) is tokenizer_class,
                "fixed_real_text_configuration_and_tokenizer")
        aliases = []
        for prefix, module in self.model.named_modules():
            if type(module).__name__ == "DreamRotaryEmbedding":
                require(module.original_inv_freq is module.inv_freq and
                        module.inv_freq.dtype == torch.float32, "pre_move_rope_alias")
                aliases.append(module)
        require(len(aliases) == 29, "rope_alias_count")
        buffers = []
        for name, value in list(self.model.named_buffers()):
            require(value.device.type != "meta", "nonpersistent_buffer_not_initialized")
            self._finite(value)
            set_module_tensor_to_device(self.model, name, "cuda:0", value=value, dtype=value.dtype)
            buffers.append({"name": name, "dtype_preserved": str(value.dtype), "shape": list(value.shape)})
        for module in aliases:
            # original_inv_freq is an ordinary tensor alias, not a registered buffer.
            module.original_inv_freq = module.inv_freq
        require(set(dict(self.model.named_parameters())) == set(self.expected), "final_parameter_keys")
        for value in list(self.model.parameters()) + list(self.model.buffers()):
            require(value.device.type == "cuda" and value.device.index == 0, "no_meta_or_cpu_model_tensor")
        require(self.model.get_input_embeddings().weight is not self.model.get_output_embeddings().weight,
                "distinct_checkpoint_embedding_and_head")
        # The actual waveform frontend remains CPU preprocessing; its CMVN is not a model buffer.
        require(self.model.model.audio_model.kwargs["frontend"].cmvn.device.type == "cpu", "frontend_cpu_cmvn")
        self.model.generation_config = generation_config
        self.model.tokenizer = tokenizer
        self.model.hf_quantizer = self.quantizer
        self.quantizer.postprocess_model(self.model)
        self.model.eval()
        torch.cuda.synchronize()
        report = {**commit, "nonpersistent_buffers_moved": buffers, "rope_aliases_repaired": len(aliases),
                  "quantized_decoder_matrices": 196, "custom_stream_loading_info": True,
                  "hf_from_pretrained_loading_info_claimed": False,
                  "cuda_allocated": torch.cuda.memory_allocated(), "cuda_reserved": torch.cuda.memory_reserved()}
        self.model.ndu_stream_loading_report = report
        self.record({"event": "verified_checkpoint_ready", **report})
        self.ready = True  # A failed final log must not unblock even this root-forward guard.
        return self.model
