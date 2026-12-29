#!/usr/bin/env python3
"""Run complete ABI boundary checks with a frozen Rust-produced expected digest."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import json
from pathlib import Path

CONFIG = {
    "control_grant_request_digest": ("control_grant_requests_digest", "grant_requests", "requests"),
    "control_prepared_plan_digest": ("control_prepared_plan_digest", "prepared_plan", "prepared"),
    "control_ndu_evaluation_digest": ("control_ndu_evaluation_digest", "ndu_evaluation", "evaluation"),
    "control_snapshot_digest": ("control_snapshot_digest", "snapshot", "snapshot"),
    "control_plan_receipt_digest": ("control_plan_receipt_digest", "receipt", "receipt"),
}

def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", choices=tuple(CONFIG), required=True)
    for name in ("native-dir", "original-work", "expected-boundary", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    fixture, prefix, input_key = CONFIG[args.module]
    raw_module = importlib.import_module(args.module + "_raw")
    cases_module = importlib.import_module(fixture + "_cases")
    protocol = importlib.import_module(args.module + "_protocol")
    original = json.loads((args.original_work / (
        "original-" + prefix.replace("_", "-") + "-report.json")).read_bytes())
    assert original["original_" + prefix + "_passed"] and original["original_profiles_equal"]
    corpus = original[prefix + "_corpus"]
    original_input = Path(corpus[input_key + "_input"])
    assert identity(original_input)["sha256"] == corpus[input_key + "_input_sha256"]
    cases = cases_module.cases()
    inputs = protocol.split_records(original_input.read_bytes())
    assert len(cases) == len(inputs)
    assert all(cases_module.pack_case(case) == row for case, row in zip(cases, inputs))
    expected_row = original["original_profiles"]["checked"]["actual_digest_stream"]
    expected = Path(expected_row["path"])
    assert identity(expected)["sha256"] == expected_row["sha256"]
    digests = protocol.split_records(expected.read_bytes())
    assert len(digests) == len(cases) and all(len(value) == 32 for value in digests)
    boundary = protocol.split_records(args.expected_boundary.read_bytes())
    assert len(boundary) == 1 and len(boundary[0]) == 32
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    evidence = raw_module.Evidence(output)
    report = dict(passed=False, module=args.module, symbols=[],
                  expected_boundary=identity(args.expected_boundary),
                  original_input=identity(original_input),
                  original_digest_stream=identity(expected),
                  whole_owner_qualified=False, whole_product_qualified=False,
                  arbitrary_external_workspace_authentication_claimed=False)
    try:
        for filename, symbol in ((args.module + ".so", "f0"),
                                 ("libcodex_hia_" + args.module + ".so",
                                  "codex_hia_" + args.module)):
            library = args.native_dir / filename
            row = dict(identity(library), symbol=symbol)
            probe = raw_module.Probe(row, evidence)
            raw_module.boundaries(probe, boundary[0])
            def concurrent(index):
                chosen = (index * 7) % 133
                raw_module.flow_original(probe, cases[chosen], digests[chosen],
                                         "concurrent-" + str(index), index,
                                         "concurrent-original")
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(concurrent, range(32)))
            assert identity(library)["sha256"] == row["sha256"]
            row.update(passed=True, independent_concurrent_calls=32)
            report["symbols"].append(row)
        assert evidence.verified == sum(evidence.counts.values())
        assert identity(original_input)["sha256"] == report["original_input"]["sha256"]
        assert identity(expected)["sha256"] == report["original_digest_stream"]["sha256"]
        assert identity(args.expected_boundary) == report["expected_boundary"]
        report["passed"] = True
    except BaseException as error:
        report["error"] = repr(error)
        raise
    finally:
        evidence.close()
        report.update(native_attempts=sum(evidence.counts.values()),
                      verified_native_calls=evidence.verified,
                      groups=dict(evidence.counts))
        report["evidence"] = {name: identity(output / name)
                              for name in ("native-buffers.zlib.bin", "native-calls.jsonl")}
        path = output / "report.json"
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps(dict(passed=report["passed"], report=identity(path))))

if __name__ == "__main__":
    main()
