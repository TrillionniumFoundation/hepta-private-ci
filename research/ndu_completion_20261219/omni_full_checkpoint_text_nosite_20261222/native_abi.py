"""SOURCE ONLY: finite native ABI checks, separate from Omni model forwards."""
import math
import time
from official_wheels import require


def qualify_native(modules, emit, deadline):
    torch, bnb = modules["torch"], modules["bitsandbytes"]
    require(time.monotonic() < deadline and torch.version.cuda == "13.0",
            "native_abi_fixed_cuda_deadline")
    require(torch.cuda.is_available() and torch.cuda.device_count() == 1 and
            torch.cuda.get_device_capability(0) == (7, 5) and
            "T4" in torch.cuda.get_device_name(0), "native_abi_one_t4")
    free, total = torch.cuda.mem_get_info(0)
    require(free >= 12 << 30 and total >= 14 << 30, "native_abi_capacity")
    torch.cuda.synchronize()
    before_allocated = torch.cuda.memory_allocated()
    started = time.monotonic()
    results = []
    with torch.inference_mode():
        a = torch.tensor([[1., 2., 3.], [4., 5., 6.]], dtype=torch.float32)
        b = torch.tensor([[1., 0.], [0., 1.], [1., 1.]], dtype=torch.float32)
        expected = torch.tensor([[4., 5.], [10., 11.]], dtype=torch.float32)
        cpu, gpu = a @ b, (a.cuda() @ b.cuda()).cpu()
        require(torch.equal(cpu, expected) and torch.equal(gpu, expected), "native_abi_exact_cpu_cuda_dot")
        results.append({"name": "cpu_cuda_f32_dot", "linear_macs": 24,
                        "cpu": cpu.tolist(), "cuda": gpu.tolist()})
        weight = torch.linspace(-1, 1, 4096, dtype=torch.float16, device="cuda").reshape(64, 64)
        packed, state = bnb.functional.quantize_nf4(weight, blocksize=64, compress_statistics=True)
        decoded = bnb.functional.dequantize_nf4(packed, quant_state=state)
        state_devices = {}
        def visit(value, prefix):
            for name in ("absmax", "code", "offset"):
                item = getattr(value, name, None)
                if torch.is_tensor(item):
                    require(item.device == torch.device("cuda:0"), "native_quantstate_tensor_cuda")
                    state_devices[prefix + name] = str(item.device)
            nested = getattr(value, "state2", None)
            if nested is not None:
                visit(nested, prefix + "state2.")
        visit(state, "")
        require(state_devices and decoded.shape == weight.shape and decoded.device == weight.device and
                bool(torch.isfinite(decoded).all()), "native_nf4_shape_device_finite")
        error = float((decoded.float() - weight.float()).abs().max())
        require(error <= .25, "native_nf4_fixed_roundtrip_bound")
        x = torch.linspace(-.5, .5, 64, dtype=torch.float16, device="cuda").reshape(1, 64)
        actual = bnb.matmul_4bit(x, packed.t(), quant_state=state)
        reference = x @ decoded.t()
        require(actual.shape == reference.shape and bool(torch.isfinite(actual).all()),
                "native_4bit_matmul_shape_finite")
        difference = float((actual.float() - reference.float()).abs().max())
        require(difference <= .125, "native_4bit_fixed_comparison_bound")
        results.append({"name": "nf4_quantstate_and_matmul", "elements": 4096,
                        "linear_macs": 8192, "roundtrip_max_abs": error,
                        "matmul_max_abs": difference, "state_devices": state_devices})
        wave = (.1 * torch.sin(torch.arange(1600, dtype=torch.float32) *
                              (2 * math.pi * 440 / 16000))).reshape(1, 1600)
        feature = modules["torchaudio.compliance.kaldi"].fbank(
            wave, sample_frequency=16000, num_mel_bins=80, dither=0.,
            frame_length=25., frame_shift=10., snip_edges=True)
        require(list(feature.shape) == [8, 80] and bool(torch.isfinite(feature).all()),
                "real_torchaudio_fbank_execution")
        results.append({"name": "torchaudio_fbank", "wave_shape": [1, 1600],
                        "feature_shape": [8, 80], "finite": True})
        boxes = torch.tensor([[0., 0., 1., 1.], [0., 0., 1., 1.]], dtype=torch.float32)
        scores = torch.tensor([.9, .8], dtype=torch.float32)
        kept = modules["torchvision"].ops.nms(boxes, scores, .5)
        require(kept.tolist() == [0], "real_torchvision_native_nms_execution")
        results.append({"name": "torchvision_nms", "boxes": 2, "kept": [0]})
        torch.cuda.synchronize()
        require(time.monotonic() < deadline, "native_abi_completed_before_fixed_deadline")
        require(torch.cuda.memory_allocated() - before_allocated < 128 << 20,
                "finite_abi_live_allocation_bound")
    report = {"schema": "hepta.omni.r3.native-abi.v1", "checks": results,
              "wall_seconds_including_sync": time.monotonic() - started,
              "omni_model_forwards": 0, "checkpoint_bytes_read": 0,
              "training_updates": 0, "qualification_linear_macs": 8216,
              "other_ops_not_counted_as_linear_macs": True, "automatic_retries": 0}
    emit({"event": "native_abi_qualified", **report})
    return report
