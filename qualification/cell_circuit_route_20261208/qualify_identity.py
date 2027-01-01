#!/usr/bin/env python3
"""Qualify exact exported head identities; no publication authority is inferred."""

import copy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

from qualify_native import fixture


def head_digest(head, generation, encoder):
    """Independent byte-level implementation of the native public hash format."""
    name = head["cell_id"].encode()
    data = bytearray(b"hepta.neuron.cell-head.v1")
    data.extend(struct.pack(">Q", len(name)) + name)
    data.extend(struct.pack(">Q", generation) + bytes.fromhex(encoder))
    data.extend(struct.pack(">QQq", head["input_width"], head["action_width"],
                            head["abstain_threshold_q24"]))
    for values in [head["weights_q24"], head["bias_q24"]]:
        data.extend(struct.pack(">Q", len(values)))
        for value in values:
            data.extend(struct.pack(">q", value))
    return hashlib.sha256(data).hexdigest()


def main():
    binary, root = map(lambda value: Path(value).resolve(), sys.argv[1:])
    root.mkdir(parents=True, exist_ok=False)
    v1 = fixture()
    v1["cases"] = v1["cases"][:2]
    encoder = hashlib.sha256(v1["encoder_identity"].encode()).hexdigest()
    for head in [v1["router"]] + [branch["head"] for branch in v1["branches"]]:
        head["expected_head_digest"] = head_digest(head, v1["generation"], encoder)
    v2 = copy.deepcopy(v1)
    v2["profile"] = "hepta.native.cell-circuit.v2"
    del v2["encoder_identity"]
    v2["encoder_digest"] = encoder
    runs = []

    def invoke(label, phase, value, directory, error=None):
        profile = root / (label + ".json")
        profile.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
        command = [str(binary), phase, str(profile), str(directory)]
        start = time.perf_counter_ns()
        with (root / (label + ".stdout")).open("xb") as out, (root / (label + ".stderr")).open("xb") as err:
            result = subprocess.run(command, stdout=out, stderr=err, timeout=120)
        runs.append({"label": label, "command": command, "exit": result.returncode,
                     "wall_ns": time.perf_counter_ns() - start, "expected_error": error})
        (root / "PROCESS_RECEIPTS.json").write_text(json.dumps(runs, indent=2) + "\n")
        if error is None:
            assert result.returncode == 0, (label, (root / (label + ".stderr")).read_text())
        else:
            assert result.returncode != 0 and error in (root / (label + ".stderr")).read_text()
            assert not directory.exists(), "identity failure must precede any Circuit creation"

    for label, value in [("v1", v1), ("v2", v2)]:
        invoke(label + "-prepare", "prepare", value, root / label)
        invoke(label + "-resume", "resume", value, root / label)
    a = [json.loads(row) for row in (root / "v1/resume.jsonl").read_text().splitlines()]
    b = [json.loads(row) for row in (root / "v2/resume.jsonl").read_text().splitlines()]
    for old, new in zip(a, b):
        for field in ["selected_edge", "decision_digest", "child_head_digest",
                      "child_action_digest", "child_logits_q24", "child_cell_id"]:
            assert old[field] == new[field], field
    negative = []
    for name in ["generation", "encoder", "cell", "weight", "missing", "ambiguous"]:
        value = copy.deepcopy(v2)
        error = "head digest mismatch"
        if name == "generation":
            value["generation"] += 1
        elif name == "encoder":
            value["encoder_digest"] = "ab" * 32
        elif name == "cell":
            value["branches"][0]["head"]["cell_id"] = "cell:renamed"
        elif name == "weight":
            value["branches"][0]["head"]["weights_q24"][0] += 1
        elif name == "missing":
            del value["branches"][0]["head"]["expected_head_digest"]
            error = "v2 requires every exact expected head digest"
        elif name == "ambiguous":
            value["encoder_identity"] = v1["encoder_identity"]
            error = "v2 requires the exact encoder digest only"
        invoke(name, "prepare", value, root / ("refused-" + name), error)
        negative.append(name)
    contract_negative = []
    for name in ["profile-route", "route-selection", "route-margin", "route-uncertainty",
                 "semantic-selection", "semantic-uncertainty", "duplicate-labels",
                 "empty-label", "label-width", "extra-contract-field"]:
        value = copy.deepcopy(v2)
        contract = json.loads(value["output_schema"])
        error = "native action contract rules differ from profile"
        if name == "profile-route":
            value.update(selection_rule="first_maximum", minimum_margin_q24=0)
        elif name == "route-selection":
            contract["native_route_rule"]["selection"] = "first_maximum"
        elif name == "route-margin":
            contract["native_route_rule"]["minimum_margin_q24"] += 1
        elif name == "route-uncertainty":
            contract["native_route_rule"]["uncertainty"] = "ignore"
        elif name == "semantic-selection":
            contract["semantic_action_rule"]["selection"] = "first_maximum"
        elif name == "semantic-uncertainty":
            contract["semantic_action_rule"]["uncertainty"] = "ignore"
        elif name == "duplicate-labels":
            contract["ordered_actions"] = ["A", "A"]
            error = "ordered action labels must be unique and nonempty"
        elif name == "empty-label":
            contract["ordered_actions"] = ["", "B"]
            error = "ordered action labels must be nonempty strings"
        elif name == "label-width":
            contract["ordered_actions"] = ["A"]
            error = "action contract and actual head width differ"
        else:
            contract["extra"] = True
        value["output_schema"] = json.dumps(contract, sort_keys=True, separators=(",", ":"))
        invoke(name, "prepare", value, root / ("refused-" + name), error)
        contract_negative.append(name)
    summary = {"status": "passed", "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
               "same_known_cases_per_profile": 2, "native_head_identity_comparisons": 4,
               "pre_execution_refusals": negative,
               "action_contract_pre_execution_refusals": contract_negative,
               "production_authority_claimed": False,
               "new_encoder_forwards": 0, "learning_utility_claimed": False}
    (root / "QUALIFICATION.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
