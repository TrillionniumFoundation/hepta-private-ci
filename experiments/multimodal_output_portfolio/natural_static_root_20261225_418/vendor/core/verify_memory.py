"""Prospective synthetic qualification; no private bank, encoder or checkpoint."""
import argparse
import json
import time
from memory_bootstrap import bootstrap


def qualify(engine, admission, output):
    from fractions import Fraction as F
    import torch
    import neural_media_codecs as codec
    import neural_media_model as neural
    from stateful_phase_media import StatefulPhaseMedia, zero_drive_initialization
    from stateful_actual import generate_actual_two_step
    from memory_codec import admit, serialize_integers, assert_visible
    from memory_rollout import generate, ACTUAL, SOFT, tensor_bytes
    from memory_objective import actual_score, soft_logmoment, path_fee
    from memory_parameters import snapshot, proposal, full_parameters
    from memory_restore import restore
    from memory_selection import NAMES, select
    from memory_store import Store, retain_tree
    import memory_soft
    from verify_pooled_objective import run_checks
    from verify_memory_archive import run_checks as archive_checks

    store = Store(output)
    store.json("ADMISSION.json", admission)
    pooled_started = time.perf_counter()
    pooled_checks = run_checks()
    store.json("POOLED.json", {"status": "passed", **pooled_checks,
                               "seconds": time.perf_counter()-pooled_started,
                               "complete_environment_and_source_bound_by_admission": True})
    store.json("ARCHIVE_CHECK.json", archive_checks())
    text = "_é中B".encode("utf-8")
    targets = [codec.decode(0, text)]
    for mode in (1, 2, 3):
        length = codec.LENGTHS[mode]
        values = tuple((i*29) % 65536-32768 if mode == 2 else (i*17) % 256 for i in range(length))
        targets.append(codec.decode(mode, serialize_integers(mode, values)))
    damaged = ["__中_".encode("utf-8")]
    for mode in (1, 2, 3):
        values = list(targets[mode][1])
        hidden = ([96*y+3*x+c for y in range(8, 24) for x in range(8, 24) for c in range(3)]
                  if mode == 1 else range(4000, 12000) if mode == 2 else range(3072, 9216))
        for i in hidden:
            values[i] = 0 if mode == 2 else 128
        damaged.append(serialize_integers(mode, tuple(values)))
    memories = tuple(admit(m, raw) for m, raw in enumerate(damaged))
    if memories[0].missing != (1, 5) or memories[0].values[0] != ord("_"):
        raise AssertionError("Unicode-character corruption and visible literal underscore")

    base = neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name, value in base.weights.items():
            sequence = torch.arange(value.numel(), dtype=torch.float32).reshape(value.shape)
            value.copy_(((sequence % 11)-5)*.002)
        base.weights["head0_b"].reshape(64, 257)[:, 256] = .5
    body24 = {"bias_0": torch.full((4,), .03, dtype=torch.float64, requires_grad=True),
              "U_1": torch.full((4, 4), .02, dtype=torch.float64, requires_grad=True),
              "bias_1": torch.full((4,), -.02, dtype=torch.float64, requires_grad=True)}
    body, projection = zero_drive_initialization(body24)
    with torch.no_grad():
        projection.weight.copy_(torch.linspace(-.04, .04, 44, dtype=torch.float64))
    model = StatefulPhaseMedia(base, engine)
    embedding = torch.linspace(-.07, .07, 3072, dtype=torch.float32).reshape(4, 768)
    mask = torch.ones(4, dtype=torch.float32)
    before = snapshot(model, body, projection)
    timings = {}
    started = time.perf_counter()
    legacy = generate(model, embedding, mask, body, projection, memories, representation=ACTUAL, decoder="legacy")
    timings["legacy_actual_tree"] = time.perf_counter()-started
    original = generate_actual_two_step(model, embedding, mask, body, projection,
                                       source_profile_sha256="0"*64)
    if tuple(o.raw for o in legacy.outputs) != tuple(o.raw for o in original.payloads):
        raise AssertionError("Legacy actual payloads changed during refactoring")
    for new, old in zip(legacy.nodes, original.nodes):
        if (tensor_bytes(new.state.physical) != old.state.physical_f64
                or new.policy_words != old.policy_f32 or tuple(int(p*16) for p in new.policy) != old.counts):
            raise AssertionError("Legacy physical/actor/count16 identity")
    if tuple((l.cache, l.path, int(l.probability*1024)) for l in legacy.leaves) != tuple(
            (l.state.cache, l.private_path, l.count) for l in original.leaves):
        raise AssertionError("Legacy complete terminal law differs")
    started = time.perf_counter()
    memory = generate(model, embedding, mask, body, projection, memories, representation=ACTUAL, decoder="memory")
    timings["memory_actual_tree"] = time.perf_counter()-started
    for item in memory.outputs:
        assert_visible(memories[item.mode], item.decoded)
        if item.mode == 2 and item.decoded[1][0] != -32768:
            raise AssertionError("Visible minimum PCM16 word was not copied exactly")
    started = time.perf_counter()
    score = actual_score(memory, tuple(targets))
    timings["actual_score"] = time.perf_counter()-started
    wrong_targets = tuple((True, tuple(reversed(t[1])), "synthetic-reward-only") for t in targets)
    wrong_score = actual_score(memory, wrong_targets)
    repeat = generate(model, embedding, mask, body, projection, memories, representation=ACTUAL, decoder="memory")
    if (tuple(o.raw for o in repeat.outputs) != tuple(o.raw for o in memory.outputs)
            or tuple(n.policy_words for n in repeat.nodes) != tuple(n.policy_words for n in memory.nodes)
            or tuple(tensor_bytes(n.state.physical) for n in repeat.nodes) != tuple(tensor_bytes(n.state.physical) for n in memory.nodes)
            or score["payload_qualities_exact"] == wrong_score["payload_qualities_exact"]):
        raise AssertionError("Reward perturbation must change reward without changing generation")
    for leaf in memory.leaves:
        actions = () if leaf.depth == 0 else leaf.path[:1] if leaf.depth == 1 else leaf.path[::2]
        expected = F(1, 8)+sum((F(1, (64, 32, 32, 16)[a]) for a in actions), F(0))
        expected += F(1, 32) if actions else 0
        expected += F(1, 256) if leaf.depth < 2 else 0
        copied = sum(m.visible_count for m in memories)+sum(memories[a].visible_count for a in actions)
        expected += F(1, 1024)+F(copied, 1 << 24)
        if path_fee(leaf, memories, "memory") != expected or len(leaf.cache) != 4:
            raise AssertionError("Complete path work is paid exactly once")

    decoder_checks = []
    for mode in range(4):
        shape = (64, 257) if mode == 0 else (codec.LENGTHS[mode],)
        head = torch.zeros(shape, dtype=torch.float64, requires_grad=True)
        payload = memory_soft.decode(memories[mode], head)
        grad, = torch.autograd.grad(payload.values.sum(), (head,))
        if mode == 0:
            expected = torch.zeros_like(head)
            alphabet = torch.arange(33, 127, dtype=torch.float64)
            for offset in memories[0].missing:
                expected[offset, 33:127] = (alphabet-alphabet.mean())/94
        else:
            expected = torch.zeros_like(head)
            expected[list(memories[mode].missing)] = 32767 if mode == 2 else 127.5
        error = float((grad-expected).abs().max())
        if error > 2e-14:
            raise AssertionError("Visible zero VJP / missing decoder analytic derivative")
        decoder_checks.append({"mode": mode, "max_abs": error})

    started = time.perf_counter()
    soft = generate(model, embedding, mask, body, projection, memories, representation=SOFT, decoder="memory")
    loss = soft_logmoment(soft, tuple(targets))/4
    timings["soft_tree_and_reward"] = time.perf_counter()-started
    first_feedback = tuple(soft.outputs[4+9*k].feedback for k in range(8))
    bars = torch.autograd.grad(loss, first_feedback, retain_graph=True, allow_unused=True)
    used = [(feedback, bar) for feedback, bar in zip(first_feedback, bars) if bar is not None]
    if len(used) != 8:
        raise AssertionError("All eight first-emission feedback branches remain connected")
    feedback_bar = torch.autograd.grad(tuple(f for f, _ in used), (base.weights["head1_b"],),
                                      grad_outputs=tuple(b for _, b in used), retain_graph=True)[0]
    feedback_norm = float(feedback_bar.to(torch.float64).square().sum().sqrt())
    if feedback_norm <= 1e-14:
        raise AssertionError("Synthetic nonzero projection must expose the retained feedback VJP")
    full = model.named_optimizer_tensors(body, projection)
    started = time.perf_counter()
    gradient = torch.autograd.grad(loss, tuple(v for _, v in full), allow_unused=True)
    timings["one_full_backward"] = time.perf_counter()-started
    named = tuple((n, torch.zeros_like(v) if g is None else g.detach()) for (n, v), g in zip(full, gradient))
    proposed, _ = proposal(model, body, projection, named, 1/8)
    fake = {}
    for index, name in enumerate(NAMES):
        fake[name] = {"pooled_ce_decimal": str(-index), "modal_quality": [0.5]*4,
                      "nonempty_text_probability": 1., "valid_four_output_probability": 1., "expected_fee": 1.}
    rejected = select(fake)
    if rejected["selected_name"] != "legacy_anchor" or snapshot(model, body, projection) != before:
        raise AssertionError("Rejected proposals cannot mutate any of the 22 anchor blocks")
    if snapshot(*proposed)[1]["sha256"] == before[1]["sha256"]:
        raise AssertionError("Rejection fixture must include a distinct proposed model")
    proposal_raw, proposal_layout = snapshot(*proposed)
    restored_identity = store.write("checkpoints/synthetic_proposal.words", proposal_raw)
    store.json("checkpoints/synthetic_proposal.json", proposal_layout)
    restored = restore(store.root, "synthetic_proposal", restored_identity, engine)
    if snapshot(*restored)[0] != proposal_raw:
        raise AssertionError("Stage restore changed any of the complete parameter words")
    old_storage = {p.untyped_storage().data_ptr() for _, p in full_parameters(*proposed)}
    new_storage = {p.untyped_storage().data_ptr() for _, p in full_parameters(*restored)}
    if len(new_storage) != 22 or old_storage & new_storage:
        raise AssertionError("All restored blocks must have new independent storage")
    try:
        restore(store.root, "synthetic_proposal", {**restored_identity, "sha256": "0"*64}, engine)
    except ValueError:
        pass
    else:
        raise AssertionError("Stage restore accepted a wrong full parameter identity")
    started = time.perf_counter()
    retain_tree(store, "legacy", legacy, model, parameter_sha256=before[1]["sha256"])
    retain_tree(store, "memory", memory, model, parameter_sha256=before[1]["sha256"])
    timings["two_actual_tree_writes"] = time.perf_counter()-started
    if torch.cuda.is_initialized():
        raise AssertionError("Unexpected CUDA initialization in CPU qualification")
    result = {"passed": True, "private_inputs_read": 0, "legacy_payloads_equal": 76,
        "legacy_nodes_equal": 9, "legacy_terminal_law_equal": 73,
        "memory_visible_payload_checks": 76, "target_perturbation_generation_equal": True,
        "all_leaf_fees_checked": 73, "terminal_mass": score["actual_mass_exact"],
        "complete_four_output_cache": True, "decoder_vjp": decoder_checks,
        "first_feedback_branches": len(used), "feedback_path_gradient_l2": feedback_norm,
        "rejected_anchor_all22_unchanged": True, "new_actual_gradient_claimed": False,
        "stage_restore_all22_exact": True, "stage_restore_independent_storage": True,
        "stage_wrong_identity_rejected": True,
        "torch_cuda_build": torch.version.cuda, "cuda_initialized_after": False,
        "seconds": timings, "timings_are_measurements_not_a_worst_case_proof": True}
    store.json("RESULT.json", result)
    store.seal()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("upstream-root", "environment-lock", "environment-lock-sha256",
                 "source-manifest-sha256", "freeze-commit", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    engine, admission = bootstrap(args)
    print(json.dumps(qualify(engine, admission, args.output), sort_keys=True))
