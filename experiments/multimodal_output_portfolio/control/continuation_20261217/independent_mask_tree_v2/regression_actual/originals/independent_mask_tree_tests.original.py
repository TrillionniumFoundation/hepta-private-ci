"""Independent-mask regressions; explicit fixed words, no initializer RNG.
These are proposed tests, separate from the one real frozen-checkpoint floor query.
"""
import json
import struct


def run(old_tree, new_tree, model_api, codec, torch):
    model = model_api.NeuralMedia(static=False)
    with torch.no_grad():
        w = model.weights
        w["adapter_w"][3, 0, 0] = 1
        w["head0_b"].reshape(64, 257)[:, 256] = 0.5
        w["head0_b"][120] = 0.45
        w["head0_b"][121] = 0.6
        w["head0_w"][120, 12] = 1
        w["flow1_w"][0, 12] = 1
        w["flow2_w"][12, 0] = 1
        w["policy_w"][0, 12] = 0.1
    embedding = torch.zeros((4, 768), dtype=torch.float32, device="cpu")
    embedding[3, 0] = 1
    ones = torch.ones(4, dtype=torch.float32, device="cpu")
    text = torch.tensor([1, 0, 0, 0], dtype=torch.float32, device="cpu")
    video = torch.tensor([0, 0, 0, 1], dtype=torch.float32, device="cpu")
    audio = torch.tensor([0, 0, 1, 0], dtype=torch.float32, device="cpu")
    cases, trees = [], []

    class Trace:
        def __init__(self):
            self.initial_masks, self.policy_masks, self.advance_masks = [], [], []
        def initial(self, e, m):
            self.initial_masks.append(model_api.tensor_words(m))
            return model.initial(e, m)
        def policy(self, h, r, m):
            self.policy_masks.append(model_api.tensor_words(m))
            return model.policy(h, r, m)
        def advance(self, h, a, o, r, m):
            self.advance_masks.append(model_api.tensor_words(m))
            return model.advance(h, a, o, r, m)
        def head(self, h, m, s):
            return model.head(h, m, s)

    def keep(tree):
        trees.append(tree)
        return tree

    def actual_equal(a, b):
        assert [p["raw"] for p in a["payloads"]] == [p["raw"] for p in b["payloads"]]
        assert [p["head_sha256"] for p in a["payloads"]] == [p["head_sha256"] for p in b["payloads"]]
        assert a["leaves"] == b["leaves"]
        assert a["root_legal_actions"] == b["root_legal_actions"]
        for x, y in zip(a["nodes"], b["nodes"]):
            assert {k: v for k, v in x.items() if k != "public_history_sha256"} == {
                k: v for k, v in y.items() if k != "public_history_sha256"}

    old_shared, new_shared = {}, {}
    old = keep(old_tree.build_tree(model, embedding, ones, old_shared))
    legacy = keep(new_tree.build_tree(model, embedding, ones, new_shared))
    actual_equal(old, legacy)
    assert old_shared == new_shared and old == legacy
    targets = [p["decoded"] for p in old["payloads"][:4]]
    old_record = old_tree.tree_record(old_tree.evaluate_tree(old, targets))
    new_record = new_tree.tree_record(new_tree.evaluate_tree(legacy, targets))
    assert json.dumps(old_record, sort_keys=True, separators=(",", ":")) == json.dumps(
        new_record, sort_keys=True, separators=(",", ":"))
    cases.append("legacy four-input four-output words, counts, history and serialized record unchanged")

    explicit = keep(new_tree.build_tree_with_masks(model, embedding, ones, ones, {}))
    # Evaluation adds fields, so compare with the already evaluated old tree only after evaluation.
    new_tree.evaluate_tree(explicit, targets)
    actual_equal(old, explicit)
    assert len(explicit["root_key"]) == 3
    assert explicit["root_key"] == (old["root_key"][0], old["root_key"][1], old["root_key"][1])
    record = new_tree.tree_record(explicit)
    assert record["schema"] == "neural-media-actual-tree-independent-masks-v2"
    assert record["initial_public_components_hex"] == [x.hex() for x in explicit["root_key"]]
    cases.append("explicit four-to-four preserves numerical behavior with separately framed mask identity")

    trace = Trace()
    cross = keep(new_tree.build_tree_with_masks(trace, embedding, video, text, {}))
    coupled = keep(old_tree.build_tree(model, embedding, text, {}))
    assert cross["payloads"][0]["raw"] == b"x" and coupled["payloads"][0]["raw"] == b"y"
    h_cross = struct.unpack("<16f", cross["root_key"][0])
    h_coupled = struct.unpack("<16f", coupled["root_key"][0])
    assert h_cross[12] > 0 and h_coupled[12] == 0
    assert cross["root_legal_actions"] == (0, 4)
    assert all(node["legal_actions"] == [0, 4] for node in cross["nodes"])
    assert all(node["integer_counts"][i] == 0 for node in cross["nodes"] for i in (1, 2, 3))
    assert trace.initial_masks == [model_api.tensor_words(video)]
    assert trace.policy_masks == [model_api.tensor_words(text)]*9
    assert trace.advance_masks == [model_api.tensor_words(text)]*8
    assert cross["input_available_modalities"] == (False, False, False, True)
    assert cross["requested_modalities"] == (True, False, False, False)
    cases.append("actual video block changes actual text bytes; policy and flow consume only requested output")

    shared = {}
    zero = torch.zeros_like(embedding)
    video_zero = keep(new_tree.build_tree_with_masks(model, zero, video, text, shared))
    audio_zero = keep(new_tree.build_tree_with_masks(model, zero, audio, text, shared))
    assert video_zero["root_key"][0] == audio_zero["root_key"][0]
    assert video_zero["root_key"] != audio_zero["root_key"]
    assert new_tree.public_digest(video_zero["root_key"]) != new_tree.public_digest(audio_zero["root_key"])
    cases.append("equal h0 does not erase different complete input-availability words")

    invalid = [
        (None, text), (video, None), (torch.zeros_like(video), text),
        (video, torch.zeros_like(text)), (video, text.to(dtype=torch.float64)),
        (video, torch.tensor([1, 0, 0, 0.5], dtype=torch.float32)),
        (video, text[:3]), (video, torch.tensor([1, 0, 0, float("nan")], dtype=torch.float32)),
    ]
    for index, (available, requested) in enumerate(invalid):
        trace = Trace()
        try:
            new_tree.build_tree_with_masks(trace, embedding, available, requested, {})
        except ValueError:
            assert not trace.initial_masks and not trace.policy_masks and not trace.advance_masks
        else:
            raise AssertionError("invalid independent mask accepted: "+str(index))
    cases.append("eight missing, empty, dtype, shape, nonbinary or nonfinite masks reject before model calls")
    assert len(trees) == 7 and all(len(t["leaves"]) == 73 for t in trees)
    return {"schema": "hepta.independent-mask-tree-regressions.v1", "passed": True,
            "cases": cases, "actual_trees": 7, "actual_heads_and_decodes": 7*76,
            "policy_calls": 7*9, "advance_calls": 7*8, "initialization_rng_calls": 0,
            "fixture_parameters_are_fixed_test_words": True,
            "real_encoder_or_population_quality_claimed": False}
