"""Artificial CPU autograd checks; no foundation model or label files."""
import argparse
import itertools
import json
from pathlib import Path
import torch
from head_objective import FrozenBaseHead, paired_surrogate, replay_log_probability


def gradient(loss, head):
    return torch.cat([v.flatten() for v in torch.autograd.grad(loss, (head.a, head.b), retain_graph=True)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("retain prior evidence")
    generator = torch.Generator().manual_seed(19072026)
    weight = torch.randn((7, 4), generator=generator) / 3
    original = weight.clone()
    head = FrozenBaseHead(weight, rank=2, alpha=2, seed=19122026)
    hidden = torch.randn((4,), generator=generator)
    assert torch.equal(head.legal_logits(hidden, [0, 2, 4]), torch.nn.functional.linear(hidden, weight[[0, 2, 4]]))
    assert set(head.state_dict()) == {"a", "b"}
    assert [id(p) for p in head.parameters()] == [id(head.a), id(head.b)]
    g0 = gradient(head.log_distribution(hidden, [0, 2, 4], .7)[1], head)
    assert torch.count_nonzero(g0[:8]) == 0 and torch.count_nonzero(g0[8:]) > 0
    with torch.no_grad():
        head.b.copy_(torch.randn(head.b.shape, generator=generator) / 10)
    normal_law = head.log_distribution(hidden, [0, 2, 4], .7)
    with torch.autocast(device_type="cpu", dtype=torch.bfloat16):
        positive_control = torch.nn.functional.linear(hidden, weight[[0, 2, 4]])
        isolated_law = head.log_distribution(hidden, [0, 2, 4], .7)
    assert positive_control.dtype == torch.bfloat16
    assert isolated_law.dtype == torch.float32 and torch.equal(normal_law, isolated_law)
    observations = []
    for support, token in (([0, 2, 4], 2), ([1, 3], 1), ([0, 5, 6], 6)):
        vector = torch.randn((4,), generator=generator)
        with torch.no_grad():
            value = head.log_distribution(vector, support, .7)[support.index(token)].item()
        observations.append({"hidden": vector, "legal_token_ids": support, "selected_token_id": token,
                             "selected_log_probability": value})
    identity = head.parameter_identity()
    actual = gradient(replay_log_probability(head, observations, .7, identity), head)

    def path_value():
        return torch.stack([head.log_distribution(r["hidden"], r["legal_token_ids"], .7)
                            [r["legal_token_ids"].index(r["selected_token_id"])] for r in observations]).sum().item()

    numerical, step = [], 1e-3
    for parameter in (head.a, head.b):
        for i in range(parameter.numel()):
            with torch.no_grad():
                flat = parameter.flatten()
                old = flat[i].item()
                flat[i] = old + step
                plus = path_value()
                flat[i] = old - step
                minus = path_value()
                flat[i] = old
            numerical.append((plus-minus)/(2*step))
    fd_error = (actual-torch.tensor(numerical)).abs().max().item()
    assert fd_error < 2e-3 and head.parameter_identity() == identity
    root = head.log_distribution(torch.tensor([.25, -.5, .75, 1.]), [0, 1], .7)
    paths = []
    for branch, vector in enumerate(([.5, .1, -.3, .8], [-.5, .2, .4, .3])):
        child = head.log_distribution(torch.tensor(vector), [2, 3], .7)
        for choice in range(2):
            logp = root[branch] + child[choice]
            paths.append((logp, logp.exp(), (2+2*branch+choice)/4))
    direct = gradient(sum(p*w for _, p, w in paths), head)
    pair = sum(p.detach()*q.detach()*paired_surrogate(w, v, lp, lq)
               for (lp, p, w), (lq, q, v) in itertools.product(paths, repeat=2))
    pair_error = (direct-gradient(pair, head)).abs().max().item()
    assert pair_error < 3e-6 and direct.abs().max().item() > 0
    shared = paired_surrogate(paths[0][2], paths[0][2], paths[0][0], paths[0][0])
    assert torch.count_nonzero(gradient(shared, head)) == 0
    rejected = []
    changed = [dict(row) for row in observations]
    changed[0]["selected_log_probability"] += .01
    extreme = FrozenBaseHead(torch.tensor([[0.], [-1000.]]), 1, 1, 7)
    for label, call in (
        ("stale parameter version", lambda: replay_log_probability(head, observations, .7, "0"*64)),
        ("altered selected log probability", lambda: replay_log_probability(head, changed, .7, identity)),
        ("probability underflow", lambda: extreme.log_distribution(torch.tensor([1.]), [0, 1], 1.))):
        try:
            call()
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError(label)
    assert torch.equal(weight, original) and weight.grad is None and not weight.requires_grad
    result = {"schema": "hepta.ndu.frozen-head-tensor-check.v1", "passed": True,
        "torch_version": torch.__version__, "device": "cpu", "foundation_models_loaded": 0,
        "real_labels_read": False, "all_tensors_artificial": True, "base_unchanged": True,
        "zero_b_preserves_base_and_has_gradient": True, "same_head_logp_replay_exact": True,
        "ambient_cpu_autocast_positive_control": "bfloat16", "isolated_head_law_bitwise_unchanged": True,
        "finite_difference_coordinates": len(numerical), "finite_difference_step": step,
        "maximum_absolute_head_gradient_difference": fd_error, "finite_paths": 4, "independent_pairs": 16,
        "maximum_absolute_paired_gradient_difference": pair_error, "rejected": rejected,
        "limits": ["No transformer, CUDA, tokenizer, independence, task-quality or actual decoder training validation."]}
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
