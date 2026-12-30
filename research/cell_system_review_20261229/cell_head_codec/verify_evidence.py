"""Verify archived codec run bytes and observations without executing Rust."""

import argparse
import difflib
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path


def identity(data):
    return {
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest(),
    }


def collect_run(review, name, expected_exit, expected_summary):
    root = review / name
    result = json.loads((root / "RESULT.json").read_text())
    assert result["exit_code"] == expected_exit
    assert result["base_commit"] == "db82b5af77c018c494a44560387b2a820bea6e40"
    for filename in ("stdout.txt", "stderr.txt", "TESTED_SOURCE.zip"):
        actual = identity((root / filename).read_bytes())
        assert all(actual[k] == v for k, v in result[filename].items())
    with zipfile.ZipFile(root / "TESTED_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 7
        sources = {name: archive.read(name) for name in archive.namelist()}
    for item in result["source_records"]:
        actual = identity(sources[item["path"]])
        assert all(actual[k] == item[k] for k in actual)
    log = (root / "stderr.txt").read_text()
    summaries = [line.strip() for line in log.splitlines() if "Summary [" in line]
    assert len(summaries) == 1 and summaries[0].endswith(expected_summary)
    observations = {}
    for tag in ("ROUNDTRIP", "ALLOCATION"):
        matches = re.findall(r"HEPTA_HEAD_CODEC_" + tag + r" (\{[^\n]+\})", log)
        assert len(matches) == 1
        observations[tag.lower()] = json.loads(matches[0])
    return sources, {
        "result_identity": identity((root / "RESULT.json").read_bytes()),
        "summary": summaries[0],
        "exit_code": result["exit_code"],
        "command": result["command"],
        "observations": observations,
    }


def decode_observation(observation):
    # Independent byte inspection of the actual Rust log's one fixture. This
    # is not a second implementation of the production decoder or an oracle
    # for all valid heads, generations, inputs or arithmetic rounding cases.
    data = bytes.fromhex(observation["bytes_hex"])
    assert hashlib.sha256(data).hexdigest() == observation["head_digest"]
    domain = b"hepta.neuron.cell-head.v1"
    assert len(domain) == 25 and data[:25] == domain
    offset = 25

    def take(count):
        nonlocal offset
        value = data[offset : offset + count]
        assert len(value) == count
        offset += count
        return value

    def unsigned():
        return struct.unpack(">Q", take(8))[0]

    def signed():
        return struct.unpack(">q", take(8))[0]

    cell_id = take(unsigned()).decode("ascii")
    generation = unsigned()
    encoder = take(32).hex()
    input_width, action_width, threshold = unsigned(), unsigned(), signed()
    weights = [signed() for _ in range(unsigned())]
    bias = [signed() for _ in range(unsigned())]
    assert offset == len(data) == 202
    assert cell_id == "cell:materializer" and generation == 8
    assert (input_width, action_width, threshold) == (2, 1, 16777216)
    assert weights == [16777216, 8388608, 0, 16777216, 0, 0]
    assert bias == [0, -4194304, 8388608]
    features = [8388608, 4194304]
    # This fixture's products are exactly divisible, so no rounding-policy
    # assumption is needed for the independent integer arithmetic check.
    products = [weights[row * 2 + col] * features[col]
                for row in range(3) for col in range(2)]
    assert all(product % (1 << 24) == 0 for product in products)
    output = [sum(products[row * 2 : row * 2 + 2]) // (1 << 24) + bias[row]
              for row in range(3)]
    assert output == [10485760, 0, 8388608]
    assert observation["action_logits_q24"] == output[:1]
    assert observation["value_q24"] == output[1]
    assert observation["uncertainty_q24"] == output[2]
    assert observation["old_batch_rejected"] is True
    return {
        "bytes": len(data), "domain_bytes": len(domain),
        "cell_id": cell_id, "generation": generation, "encoder_digest": encoder,
        "input_width": input_width, "action_width": action_width,
        "threshold_q24": threshold, "weights_q24": weights, "bias_q24": bias,
        "features_q24": features, "independent_exact_outputs_q24": output,
        "head_digest": observation["head_digest"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args()
    review = Path(__file__).resolve().parent
    initial, run1 = collect_run(
        review, "full_tests_v1", 100, "510 tests run: 509 passed, 1 failed, 0 skipped"
    )
    tested, run2 = collect_run(
        review, "full_tests_v2", 0, "510 tests run: 510 passed, 0 skipped"
    )
    corrected = "codex-rs/hepta-neuron/src/cell_head_codec_tests.rs"
    assert set(initial) == set(tested)
    for path in initial:
        assert tested[path] == (
            initial[path].replace(b"590_207", b"590_209") if path == corrected
            else initial[path]
        )
    assert initial[corrected].count(b"590_207") == 1
    assert run1["observations"] == run2["observations"]
    allocation = run2["observations"]["allocation"]
    assert allocation["malformed_cases"] == 207
    assert allocation["malformed_allocations_each"] == 0
    assert allocation["malformed_requested_bytes_each"] == 0
    assert allocation["valid_requests"] > 0 and allocation["valid_requested_bytes"] > 0
    wire = decode_observation(run2["observations"]["roundtrip"])
    with zipfile.ZipFile(review / "FINAL_SOURCE.zip") as archive:
        assert len(archive.namelist()) == 5
        final = {name: archive.read(name) for name in archive.namelist()}
    fmt = json.loads((review / "fmt_v1/RESULT.json").read_text())
    assert fmt["exit_code"] == fmt["diff_check_exit_code"] == 0
    assert fmt["unexpected_paths"] == fmt["fix_source_change_paths"] == []
    assert (review / "post_test_fix.patch").read_bytes() == b""
    reconstructed = ""
    final_records = []
    for item in fmt["final_sources"]:
        path = item["path"]
        actual = identity(final[path])
        assert all(actual[k] == item[k] for k in actual)
        if args.source_root is not None:
            assert (args.source_root / path).read_bytes() == final[path]
        final_records.append({"path": path, **actual})
        reconstructed += "".join(difflib.unified_diff(
            tested[path].decode().splitlines(True), final[path].decode().splitlines(True),
            fromfile="pre-format/" + path, tofile="final/" + path,
        ))
    assert reconstructed == (review / "post_test_format.patch").read_text()
    fix = json.loads((review / "fix_v1/RESULT.json").read_text())
    assert fix["exit_code"] == 0
    for name, record in (("fix_v1", fix), ("fmt_v1", fmt)):
        for filename, expected in record["files"].items():
            actual = identity((review / name / filename).read_bytes())
            assert all(actual[k] == v for k, v in expected.items())
    observations = {
        "schema": "hepta.cell-head-codec.observations.v1",
        "source_log": "full_tests_v2/stderr.txt",
        "source_log_identity": identity((review / "full_tests_v2/stderr.txt").read_bytes()),
        "rust_observations": run2["observations"], "independent_fixture_check": wire,
        "scope": "Synthetic fixture; no owner, adoption, task-quality or RSI claim.",
    }
    validation = {
        "schema": "hepta.cell-head-codec.evidence-validation.v1",
        "validator_identity": identity(Path(__file__).read_bytes()),
        "initial_run": run1, "corrected_run": run2,
        "final_sources": final_records,
        "final_sources_compared_to_disk": args.source_root is not None,
        "tested_source_members_each": 7, "final_source_members": 5,
        "initial_to_successful_change": "Only the hard-coded expected maximum byte count.",
        "fix_changed_source": False, "format_patch_exactly_reconstructed": True,
        "rust_reexecuted": False, "tests_rerun_after_fix_or_fmt": False,
        "maximum_wire_bytes": 25 + 8 + 128 + 8 + 32 + 16 + 8 + 16 + 8 * 18 * 4097,
    }
    assert validation["maximum_wire_bytes"] == 590209
    for name, value in (("OBSERVATIONS.json", observations), ("EVIDENCE_VALIDATION.json", validation)):
        (review / name).write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps({"verified": True, "run1": run1["summary"], "run2": run2["summary"],
                      "maximum_wire_bytes": 590209, "decoded_fixture_bytes": wire["bytes"],
                      "malformed_zero_allocation_cases": 207, "rust_reexecuted": False}))


if __name__ == "__main__":
    main()
