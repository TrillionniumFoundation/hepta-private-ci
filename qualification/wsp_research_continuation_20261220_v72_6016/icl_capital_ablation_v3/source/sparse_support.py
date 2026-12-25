"""Explicit coordinate replacement and a bounded CPU autograd identity probe.

Only the supplied coordinate vectors are optimizer leaves. The full parameter
tensors are frozen inputs; materialization copies every non-support stored word.
No target model is constructed or evaluated by the qualification probe.
"""
import hashlib
import time

from public_support import require


def raw_bytes(tensor):
    return tensor.detach().contiguous().cpu().numpy().tobytes(order="C")


def materialize_selected(base, indices, leaves):
    require(set(base) == set(indices) == set(leaves), "sparse_support_key_set")
    result = {}
    for name, parameter in base.items():
        index, leaf = indices[name], leaves[name]
        require(not parameter.requires_grad and parameter.grad is None,
                "frozen_projection_base")
        require(index.ndim == leaf.ndim == 1 and index.numel() == leaf.numel(),
                "sparse_projection_shape")
        require(parameter.device == index.device == leaf.device and
                parameter.dtype == leaf.dtype, "sparse_projection_device_dtype")
        result[name] = parameter.detach().reshape(-1).index_copy(0, index, leaf).view_as(parameter)
    return result


def qualify_sparse_autograd(torch, emit):
    """Three CPU model forwards, two backwards, no optimizer or target model.

    Compare a sparse-coordinate gradient with selected entries of an
    independently dense-parameterized SwiGLU reference. Then check commitment
    and original-byte restoration. This is only a runtime interface probe.
    """
    started_wall, started_cpu = time.monotonic(), time.process_time()
    counts = {"toy_cpu_model_forward_started": 0, "toy_cpu_model_forward_returned": 0,
              "toy_cpu_backward_started": 0, "toy_cpu_backward_returned": 0,
              "toy_optimizer_steps": 0, "target_model_calls": 0}

    def event(name):
        emit({"event": name, "counts": dict(counts)})

    class TinySwiGLU(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.gate = torch.nn.Linear(4, 5, bias=False, dtype=torch.float32)
            self.up = torch.nn.Linear(4, 5, bias=False, dtype=torch.float32)
            self.down = torch.nn.Linear(5, 4, bias=False, dtype=torch.float32)

        def forward(self, x):
            return self.down(torch.nn.functional.silu(self.gate(x)) * self.up(x))

    sparse, dense = TinySwiGLU().eval(), TinySwiGLU().eval()
    with torch.no_grad():
        for ordinal, parameter in enumerate(sparse.parameters()):
            parameter.copy_((torch.arange(parameter.numel(), dtype=torch.float32)
                             .reshape_as(parameter) - 9 + ordinal) / 20)
            parameter.requires_grad_(False)
    base = dict(sparse.named_parameters())
    saved = {name: value.detach().clone() for name, value in base.items()}
    before = {name: raw_bytes(value) for name, value in base.items()}
    identities = {name: id(value) for name, value in base.items()}
    indices = {"gate.weight": torch.tensor([8, 9, 10, 11], dtype=torch.int64),
               "up.weight": torch.tensor([8, 9, 10, 11], dtype=torch.int64),
               "down.weight": torch.tensor([2, 7, 12, 17], dtype=torch.int64)}
    leaves = {name: (value.reshape(-1)[indices[name]].detach().clone() +
                     torch.tensor([-0.02, -0.01, 0.01, 0.02], dtype=torch.float32))
                    .requires_grad_(True)
              for name, value in base.items()}
    x = torch.tensor([[0.2, -0.4, 0.7, 0.3], [-0.8, 0.1, 0.2, 0.5]], dtype=torch.float32)
    target = torch.tensor([1, 3], dtype=torch.int64)
    maximum_gradient_difference = None
    restoration_passed = False
    try:
        with torch.enable_grad():
            mapped = materialize_selected(base, indices, leaves)
            with torch.no_grad():
                for name, parameter in dense.named_parameters():
                    parameter.copy_(mapped[name])
                    parameter.requires_grad_(True)
                for name, tensor in mapped.items():
                    restored_copy = tensor.detach().clone().reshape(-1)
                    restored_copy[indices[name]] = saved[name].reshape(-1)[indices[name]]
                    require(raw_bytes(restored_copy) == before[name], "probe_non_support_bytes_changed")
            counts["toy_cpu_model_forward_started"] += 1
            event("TOY_FORWARD_BEGIN")
            a = torch.func.functional_call(sparse, mapped, args=(x,), tie_weights=True, strict=False)
            counts["toy_cpu_model_forward_returned"] += 1
            event("TOY_FORWARD_RETURN")
            counts["toy_cpu_model_forward_started"] += 1
            event("TOY_FORWARD_BEGIN")
            b = dense(x)
            counts["toy_cpu_model_forward_returned"] += 1
            event("TOY_FORWARD_RETURN")
            require(raw_bytes(a) == raw_bytes(b), "probe_dense_sparse_logits")
            loss_a = torch.nn.functional.cross_entropy(a, target)
            loss_b = torch.nn.functional.cross_entropy(b, target)
            require(raw_bytes(loss_a) == raw_bytes(loss_b), "probe_dense_sparse_loss")
            for loss in (loss_a, loss_b):
                counts["toy_cpu_backward_started"] += 1
                event("TOY_BACKWARD_BEGIN")
                loss.backward()
                counts["toy_cpu_backward_returned"] += 1
                event("TOY_BACKWARD_RETURN")
            dense_params = dict(dense.named_parameters())
            differences = []
            for name, leaf in leaves.items():
                expected = dense_params[name].grad.reshape(-1)[indices[name]]
                require(leaf.grad is not None and bool(torch.isfinite(leaf.grad).all()),
                        "probe_sparse_gradient_missing")
                require(raw_bytes(leaf.grad) == raw_bytes(expected), "probe_selected_dense_gradient_not_exact")
                differences.append(float((leaf.grad - expected).abs().max()))
            maximum_gradient_difference = max(differences)
        require(all(id(dict(sparse.named_parameters())[name]) == identities[name]
                    and raw_bytes(base[name]) == before[name] and base[name].grad is None
                    for name in base), "probe_functional_call_changed_original")
        with torch.no_grad():
            for name, parameter in base.items():
                parameter.reshape(-1)[indices[name]] = leaves[name]
            counts["toy_cpu_model_forward_started"] += 1
            event("TOY_FORWARD_BEGIN")
            committed = sparse(x)
            counts["toy_cpu_model_forward_returned"] += 1
            event("TOY_FORWARD_RETURN")
            require(raw_bytes(committed) == raw_bytes(a), "probe_committed_forward_mismatch")
    finally:
        with torch.no_grad():
            for name, parameter in base.items():
                parameter.copy_(saved[name])
        restoration_passed = all(raw_bytes(base[name]) == before[name] for name in base)
        emit({"event": "TOY_RESTORATION", "passed": restoration_passed, "counts": dict(counts)})
        require(restoration_passed, "probe_original_byte_restore")
    require(counts["toy_cpu_model_forward_started"] == counts["toy_cpu_model_forward_returned"] == 3
            and counts["toy_cpu_backward_started"] == counts["toy_cpu_backward_returned"] == 2,
            "probe_count_contract")
    return {"schema": "small-sparse-autograd-runtime-identity-probe-v1", "passed": True,
            "scope": "small CPU interface/gradient identity only; not target-model quality",
            "counts": counts, "trainable_coordinate_count": 12,
            "maximum_gradient_difference": maximum_gradient_difference,
            "original_byte_restoration_passed": restoration_passed,
            "original_parameter_sha256": {name: hashlib.sha256(raw).hexdigest()
                                           for name, raw in before.items()},
            "wall_seconds": time.monotonic() - started_wall,
            "process_cpu_seconds": time.process_time() - started_cpu}
