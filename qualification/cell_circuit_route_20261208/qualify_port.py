#!/usr/bin/env python3
"""Exercise the experiment port through the real native executable."""

import hashlib
import json
import copy
from pathlib import Path
import sys

from native_inference_port import NativeInferencePort, Q, action_contract_schema, write_new
from qualify_identity import head_digest
from qualify_native import fixture


def main():
    binary, root = [Path(value).resolve() for value in sys.argv[1:]]
    root.mkdir(parents=True, exist_ok=False)
    profile = fixture()
    profile["cases"] = []
    profile["profile"] = "hepta.native.cell-circuit.v2"
    profile["encoder_digest"] = hashlib.sha256(profile.pop("encoder_identity").encode()).hexdigest()
    for head in [profile["router"]] + [branch["head"] for branch in profile["branches"]]:
        head["expected_head_digest"] = head_digest(head, profile["generation"], profile["encoder_digest"])
    port = NativeInferencePort(binary, hashlib.sha256(binary.read_bytes()).hexdigest(), profile,
                               root / "positive", ("A", "B"))
    a = port.evaluate([Q, 0], "port:a")
    b = port.evaluate([0, Q], "port:b")
    tied = port.evaluate([Q, Q], "port:tie")
    assert (a["selected_index"], a["action"], a["logits_q24"]) == (0, "A", [Q, 0])
    assert (b["selected_index"], b["action"], b["logits_q24"]) == (1, "B", [0, Q])
    assert tied["selected_index"] is None and tied["action"] is None
    reordered = copy.deepcopy(profile)
    reordered["output_schema"] = action_contract_schema(("B", "A"))
    reordered_port = NativeInferencePort(binary, hashlib.sha256(binary.read_bytes()).hexdigest(), reordered,
                                        root / "reordered-contract", ("B", "A"))
    remapped = reordered_port.evaluate([Q, 0], "port:a")
    assert remapped["action"] == "B" and remapped["logits_q24"] == a["logits_q24"]
    assert remapped["native"]["child_head_digest"] == a["native"]["child_head_digest"]
    assert remapped["native"]["decision_digest"] != a["native"]["decision_digest"]
    original_prepare = json.loads((port.output / "call-000000/native/prepare.jsonl").read_text())
    remapped_prepare = json.loads((reordered_port.output / "call-000000/native/prepare.jsonl").read_text())
    assert original_prepare["policy_digest"] != remapped_prepare["policy_digest"]
    for features, request in [([Q, 0], "port:a"), ([True, 0], "port:bool"), ([Q + 1, 0], "port:range")]:
        try:
            port.evaluate(features, request)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid call was accepted")
    assert port.sequence == 3
    for name, uncertainty in [("child-tie", 0), ("child-uncertainty", 2 * Q)]:
        changed = copy.deepcopy(profile)
        head = changed["branches"][0]["head"]
        if uncertainty == 0:
            head["weights_q24"] = [0] * 8
        head["bias_q24"][3] = uncertainty
        head["expected_head_digest"] = head_digest(head, changed["generation"], changed["encoder_digest"])
        child_port = NativeInferencePort(binary, hashlib.sha256(binary.read_bytes()).hexdigest(), changed,
                                         root / name, ("A", "B"))
        actual = child_port.evaluate([Q, 0], "port:" + name)
        assert actual["selected_index"] == 0 and actual["action"] is None
        assert actual["native"]["child_abstain"] == (uncertainty > Q)
    for name in ("greedy-router-tie", "greedy-child-tie", "greedy-router-uncertainty"):
        changed = copy.deepcopy(profile)
        changed.update(selection_rule="first_maximum", minimum_margin_q24=0,
                       output_schema=action_contract_schema(("A", "B"), "first_maximum", 0))
        if name == "greedy-child-tie":
            head = changed["branches"][0]["head"]
            head["weights_q24"] = [0] * 8
        elif name == "greedy-router-uncertainty":
            head = changed["router"]
            head["bias_q24"][3] = 2 * Q
        else:
            head = changed["router"]
        head["expected_head_digest"] = head_digest(head, changed["generation"], changed["encoder_digest"])
        greedy_port = NativeInferencePort(binary, hashlib.sha256(binary.read_bytes()).hexdigest(), changed,
                                          root / name, ("A", "B"))
        actual = greedy_port.evaluate([Q, Q], "port:" + name)
        expected = (None, None) if name == "greedy-router-uncertainty" else (
            0, "A" if name == "greedy-router-tie" else None)
        assert (actual["selected_index"], actual["action"]) == expected
        if name == "greedy-child-tie":
            assert actual["logits_q24"] == [0, 0] and not actual["native"]["child_abstain"]
    profile["branches"][0]["head"]["weights_q24"][:4] = [8 * Q] * 4
    head = profile["branches"][0]["head"]
    head["expected_head_digest"] = head_digest(head, profile["generation"], profile["encoder_digest"])
    bad = NativeInferencePort(binary, hashlib.sha256(binary.read_bytes()).hexdigest(), profile,
                              root / "failing-child", ("A", "B"))
    try:
        bad.evaluate([Q, Q // 2], "port:failure")
    except RuntimeError:
        pass
    else:
        raise AssertionError("failing native child returned an action")
    failed = json.loads((root / "failing-child/call-000000/CALL_RESULT.json").read_text())
    assert failed["status"] == "failed" and "action" not in failed
    result = {"status": "passed", "actual_successful_calls": 9, "actual_failed_child_calls": 1,
              "reordered_contract_native_policy_and_decision_changed": True,
              "pre_dispatch_refusals": 3, "production_authority_claimed": False,
              "new_semantic_samples": 0, "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
    write_new(root / "QUALIFICATION.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
