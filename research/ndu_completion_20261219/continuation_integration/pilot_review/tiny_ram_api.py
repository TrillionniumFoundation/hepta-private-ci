"""Check pinned byte-loading APIs with a tiny random CPU model, without training."""
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

os.umask(0o077)
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-qwen-bytes-api-ec2b-20261219-v1")
TASK.mkdir(exist_ok=False)
TARGET = TASK / "pinned"
started = time.perf_counter()
result = {"schema": "hepta.ndu.tiny-qwen-byte-loader-check.v1", "passed": False,
          "source_sha256": os.environ["HEPTA_NDU_REVIEW_SOURCE_SHA256"],
          "original_environment_modified": False, "provider_allocations": 0,
          "public_model_weights_downloaded": False, "training_calls": 0,
          "stage": "dependencies"}
try:
    pins = ["transformers==4.51.3", "huggingface-hub==0.30.2",
            "safetensors==0.5.3", "tokenizers==0.21.4"]
    with (TASK / "dependencies.log").open("wb") as log:
        subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(TARGET),
                        "--no-deps", "--no-compile", "--no-cache-dir", "--only-binary=:all:",
                        "--disable-pip-version-check", "--no-input", *pins],
                       stdout=log, stderr=subprocess.STDOUT, timeout=150, check=True)
    sys.path.insert(0, str(TARGET))
    os.environ.update(USE_TF="0", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    result["stage"] = "imports"
    import torch
    import transformers
    import huggingface_hub
    import safetensors
    from safetensors.torch import load, save
    from transformers import AutoModelForCausalLM, Qwen3Config
    versions = {name: metadata.version(name) for name in
                ("torch", "transformers", "huggingface-hub", "safetensors", "tokenizers")}
    assert transformers.__version__ == versions["transformers"] == "4.51.3"
    assert huggingface_hub.__version__ == versions["huggingface-hub"] == "0.30.2"
    assert safetensors.__version__ == versions["safetensors"] == "0.5.3"
    assert versions["tokenizers"] == "0.21.4"
    result.update(versions=versions, device="cpu", stage="tiny_model")
    torch.set_num_threads(1)
    torch.manual_seed(20261219)
    config = Qwen3Config(vocab_size=64, hidden_size=32, intermediate_size=64,
                        num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
                        head_dim=8, max_position_embeddings=32, tie_word_embeddings=True,
                        attention_dropout=0.0, bos_token_id=1, eos_token_id=2, pad_token_id=0)
    reference = AutoModelForCausalLM.from_config(config, torch_dtype=torch.bfloat16,
                attn_implementation="sdpa", trust_remote_code=False).eval()
    # Omit only the tied alias, as a standard safetensors checkpoint can do.
    state = {name: value.detach().clone().contiguous()
             for name, value in reference.state_dict().items() if name != "lm_head.weight"}
    packed = save(state, metadata={"format": "pt"})
    assert len(packed) < 128 * 1024
    decoded = load(packed)
    assert set(decoded) == set(state)
    assert all(torch.equal(decoded[name], value) for name, value in state.items())
    loaded, info = AutoModelForCausalLM.from_pretrained(None, config=config,
        state_dict=decoded, torch_dtype=torch.float16, output_loading_info=True,
        low_cpu_mem_usage=False, attn_implementation="sdpa", trust_remote_code=False,
        local_files_only=True)
    assert all(not info.get(key) for key in
               ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), info
    reference = reference.to(dtype=torch.float16).eval()
    loaded = loaded.eval()
    expected, actual = reference.state_dict(), loaded.state_dict()
    assert set(expected) == set(actual)
    assert all(torch.equal(actual[name], value) for name, value in expected.items())
    tokens = torch.tensor([[1, 3, 7, 2]], dtype=torch.long)
    with torch.inference_mode():
        before, after = reference(tokens).logits, loaded(tokens).logits
    torch.testing.assert_close(after, before, rtol=0, atol=0)
    result.update(stage="complete", passed=True, forward_calls=2,
        parameter_count=sum(parameter.numel() for parameter in loaded.parameters()),
        packed_bytes=len(packed), packed_sha256=hashlib.sha256(packed).hexdigest(),
        independent_checkpoint_keys=len(state), complete_model_keys=len(actual),
        all_checkpoint_tensors_equal=True, all_loaded_parameters_equal=True,
        exact_cpu_logits_equal=True, maximum_logit_difference=(after-before).abs().max().item(),
        loading_info=info,
        claim="Pinned CPU byte-loader correctness on a tiny random model; no T4/public-model claim.")
except Exception as error:
    result["failure"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    (TASK / "failure.log").write_text(traceback.format_exc())
finally:
    result["wall_seconds"] = time.perf_counter()-started
    (TASK / "RESULT.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, sort_keys=True), flush=True)
if not result["passed"]:
    raise SystemExit(1)
