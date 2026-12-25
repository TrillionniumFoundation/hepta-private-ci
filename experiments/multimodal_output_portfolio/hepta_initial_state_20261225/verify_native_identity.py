"""Audit native probe content identities, without regenerating scientific data."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def sha(data):
    return hashlib.sha256(data).hexdigest()


def words(values):
    return struct.pack("<" + "d" * len(values), *values)


def model_bytes(values):
    shapes = ((2, 4, 5, 20), (1, 8, 1, 8), (2, 8, 2, 16),
              (1, 24, 1, 24), (1, 8, 1, 8), (2, 8, 10, 80), (1, 10, 1, 10))
    constants = [-.5, .25, .5, 1., .2, .1, -.45, -.05, 1.5, 2., .05]
    header = b"HCSNQ001" + struct.pack(">5I6H", 1, 1, 7, 166, 1, 8, 4, 5, 10, 40, 8)
    return header + words(constants) + b"".join(struct.pack(">HHHI", *s) for s in shapes) + words(values)


def flat_state(state):
    assert list(map(len, state["active"])) == [40] * 8
    assert list(map(len, state["age"])) == [8] * 8
    assert len(state["boundary"]) == len(state["escape"]) == 8
    return (state["boundary"] + sum(state["active"], [])
            + sum(state["age"], []) + state["escape"])


def audit(inputs, outputs):
    requests = inputs.read_bytes().splitlines(keepends=True)
    records = [json.loads(line) for line in outputs.read_bytes().splitlines()]
    if len(requests) != 8 or len(records) != 8:
        raise ValueError("expected all eight frozen probe fixtures")
    results = []
    for index, (raw, output) in enumerate(zip(requests, records)):
        request = json.loads(raw)
        law = {"ResetDeposit": 0, "FullSimplex": 1}[output["law"]]
        assert output["authority"] == "deny_all"
        assert output["schema"] == "hepta.hcsn.qvi.initial-state-native-probe.v1"
        assert output["law"] == ("ResetDeposit" if request["law"] == "reset_deposit" else "FullSimplex")
        assert len(output["model_parameters"]) == 166
        assert len(output["encoder_parameters"]) == 2400
        assert len(output["features"]) == 5
        expected = {
            "model_digest": sha(model_bytes(output["model_parameters"])),
            "encoder_digest": sha(b"hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters"
                                  + bytes([law]) + words(output["encoder_parameters"])),
            "features_digest": sha(b"hepta.hcsn.qvi.initial-features.v1" + words(output["features"])),
            "state_digest": sha(b"hepta.hcsn.qvi.initial-state-words.v1" + words(flat_state(output["initial"]))),
        }
        actual = {key: bytes(value).hex() for key, value in output["identity"].items()}
        for key, value in expected.items():
            assert actual[key] == value, (index, key, actual[key], value)
        framings = {"jsonl_line_including_newline": sha(raw),
                    "jsonl_line_without_newline": sha(raw.rstrip(b"\r\n"))}
        matching = [name for name, value in framings.items() if value == actual["source_digest"]]
        assert matching, (index, "unidentified raw request framing")
        assert [tick["step"] for tick in output["trace"]] == list(range(1, 17))
        assert output["output"]["state"] == output["trace"][-1]["state"]
        assert len(output["output"]["features"]) == 8
        assert len(output["output"]["logits"]) == 10
        assert len(output["output"]["event_count"]) == 8
        pullback = output["initial_pullback"]
        assert len(pullback["encoder_parameters"]) == 2400
        assert len(pullback["input_features"]) == 5
        assert len(pullback["model_parameters"]) == 166
        results.append({"fixture": index, "law": output["law"], "digests": actual,
                        "matching_raw_input_framings": matching, "trace_steps": 16})
    return {"schema": "hepta.hcsn.qvi.native-probe-identity-audit.v1", "status": "pass",
            "inputs_sha256": sha(inputs.read_bytes()), "outputs_sha256": sha(outputs.read_bytes()),
            "fixtures": results, "note": "Digests use actual native-echo F64 words. This audit does not infer unechoed cotangent bits or replace numerical parity."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--outputs", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.inputs, args.outputs)
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "fixtures": len(result["fixtures"])}))
