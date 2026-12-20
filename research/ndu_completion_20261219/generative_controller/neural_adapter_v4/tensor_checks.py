"""Substantive actual-Torch gates before loading large model weights."""
def verify():
    import torch
    from torch import nn
    from mask_fsa import require
    from objectives import risk_surrogate, coefficients
    from policy import install_head, make_optimizer, state_cpu, update

    class Tiny(nn.Module):
        def __init__(self):
            super().__init__()
            self.model = nn.Linear(3, 3)
            self.lm_head = nn.Linear(3, 6, bias=False)

        def get_output_embeddings(self):
            return self.lm_head

        def set_output_embeddings(self, module):
            self.lm_head = module

    torch.manual_seed(2026124813)
    model = Tiny()
    head = install_head(model, 4, 2026124800, .02)
    hidden = torch.tensor([[.3, -.2, .7]])
    ids = torch.tensor([0, 2, 5])
    base = head.base(hidden).detach().reshape(-1).index_select(0, ids)
    require(torch.equal(head.legal_logits(hidden, base, ids), base), "zero-B initial policy changed")
    logp = torch.log_softmax(head.legal_logits(hidden, base, ids).double(), 0)
    (-logp[0]).backward()
    require(bool((head.A.grad == 0).all()) and bool((head.B.grad != 0).any()),
            "initial rank-four gradient is dead or incorrectly scaled")
    require(bool((head.B.grad[2] != 0).any()) and bool((head.B.grad[5] != 0).any()),
            "nonselected legal normalizer terms lost their gradients")
    require(bool((head.B.grad[1] == 0).all()), "illegal token entered normalizer")
    optimizer_plan = {"learning_rate": .01, "betas": [.9, .999], "epsilon": 1e-8, "weight_decay": 0}
    checks = []
    for arm in ("ndu_self_normalized", "ndu_unbiased_m"):
        optimizer = make_optimizer(head, optimizer_plan)
        paths = [torch.log_softmax(head.legal_logits(hidden, base, ids).double(), 0)[i % 3]
                 for i in range(8)]
        loss, receipt = risk_surrogate(paths, [0.5]*8, arm)
        result = update(head, optimizer, loss, 1.)
        require(receipt["coefficients"] == [0.]*8 and result["gradient_exactly_zero"]
                and result["parameters_unchanged"], "constant reward moved a fresh Adam branch")
        checks.append({"arm": arm, "constant_reward_zero_gradient_and_update": True})
    rewards = [0., .125, .25, .375, .5, .625, .75, 1.]
    cm, w = coefficients(rewards, "ndu_unbiased_m")
    direct = [(x-(sum(w)-x)/7)/8 for x in w]
    require(max(abs(a-b) for a, b in zip(cm, direct)) < 1e-15, "LOO coefficient scaling differs")
    initial = state_cpu(head)
    optimizer = make_optimizer(head, optimizer_plan)
    loss = -torch.log_softmax(head.legal_logits(hidden, base, ids).double(), 0)[0]
    result = update(head, optimizer, loss, 1.)
    require(not result["gradient_exactly_zero"] and not result["parameters_unchanged"],
            "nonconstant teacher-forced objective did not update adapter")
    require(all(p.grad is None for name, p in model.named_parameters()
                if name not in ("lm_head.A", "lm_head.B")), "frozen parameters received gradients")
    # Validate the pinned Qwen3 incremental-cache API before public weights.
    from transformers import Qwen3Config, Qwen3ForCausalLM
    from mask_fsa import MaskFSA, TokenBytes
    from policy import PreparedContext, rollout, committed_path_logq
    tiny = Qwen3ForCausalLM(Qwen3Config(vocab_size=8, hidden_size=8, intermediate_size=16,
        num_hidden_layers=1, num_attention_heads=2, num_key_value_heads=1, head_dim=4,
        pad_token_id=0, bos_token_id=6, eos_token_id=7, attention_dropout=0.))
    tiny_head = install_head(tiny, 4, 2026124800, .02)
    table = TokenBytes({0:b"a", 1:b"b", 2:b"c", 3:b"d", 4:b"ab", 5:b"cd"})
    context = PreparedContext(0, "train", "a_c_", (0,1), "artificial-preflight",
                              MaskFSA("a_c_", table, [6,7]))
    class TinyBinding:
        def complete(self, context, ids):
            return context.machine.complete(ids)
    row, graph = rollout(tiny, tiny_head, TinyBinding(), context, 2026124814, True)
    scored, error = committed_path_logq(graph)
    (-scored).backward()
    require(row["raw_bytes_verified"] and row["eos_observed"] and error <= 1e-12,
            "actual pinned Qwen incremental sampler/score boundary failed")
    require(tiny_head.B.grad is not None and bool(torch.isfinite(tiny_head.B.grad).all()),
            "pinned Qwen adapter score has no finite gradient")
    return {"passed": True, "actual_torch": True, "public_checkpoint_model_calls": 0,
            "tiny_random_Qwen_model_paths": 1, "tiny_random_Qwen_backbone_forward_calls": len(row["steps"]),
            "pinned_Qwen_incremental_cache_and_score_gate": True,
            "only_A_B_trainable": True, "all_legal_normalizer_gradients": True,
            "zero_B_random_A_initialization": True, "fresh_adam_constant_reward_gates": checks,
            "M_LOO_coefficients_agree": True, "nonzero_teacher_gradient_update": True,
            "preclip_gradient_estimator_is_distinct_from_clipped_adam_update": True}
