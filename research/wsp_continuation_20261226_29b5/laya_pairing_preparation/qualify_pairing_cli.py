#!/usr/bin/env python3
"""Final file-interface qualification, using only four synthetic records."""
import argparse
import hashlib
import json
import pathlib
import resource
import subprocess
import sys
import tempfile
import time
import paired_price_replay as api
import qualify_pairing_contract as fixtures


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--out", required=True); args = parser.parse_args()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    functional = fixtures.check_all()
    source = pathlib.Path(api.__file__)
    runs = []
    with tempfile.TemporaryDirectory(prefix="hepta-pair-synthetic-") as directory:
        root = pathlib.Path(directory)
        p, c, e, labels = fixtures.fixture()
        def save(name, value):
            path = root/(name + ".json"); path.write_bytes(api.canonical(value)); return str(path)
        protocol, corpus, exposures = save("protocol", p), save("corpus", c), save("exposures", e)
        def run(name, arguments, expected):
            before = resource.getrusage(resource.RUSAGE_CHILDREN); begin = time.monotonic()
            result = subprocess.run([sys.executable, "-B", str(source)] + arguments,
                                    capture_output=True, timeout=10)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            assert result.returncode == expected, (name, result.stderr.decode())
            runs.append({"name": name, "exit_code": result.returncode,
                         "whole_child_CPU_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                         "wall_seconds": time.monotonic() - begin,
                         "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
                         "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
                         "last_stderr_line": result.stderr.decode().splitlines()[-1] if result.stderr else None})
        frozen_path = str(root/"frozen.json")
        run("freeze creates bound output packet", ["freeze", "--protocol", protocol,
            "--corpus", corpus, "--exposures", exposures, "--out", frozen_path], 0)
        packet = api.strict_load(pathlib.Path(frozen_path).read_bytes()); frozen = packet["result"]
        label_path = save("labels", {"schema": "hepta.wsp.frozen-price-labels.v1",
            "freeze_sha256": frozen["freeze_sha256"], "rows": labels[:3]})
        receipts = {"schema": "hepta.wsp.saved-paired-price-receipts.v1", "freeze_sha256": frozen["freeze_sha256"], "rows": []}
        for row in frozen["rows"]:
            for role in api.ROLES:
                probs = [.5, .5, 0, 0, 0, 0, 0] if role == "parent" else [.75, .25, 0, 0, 0, 0, 0]
                receipts["rows"].append({"row_key": row["row_key"], "role": role,
                    "model_binding_sha256": api.digest(p["model_bindings"][role]),
                    "model_input_sha256": row["model_input_sha256s"][role],
                    "source_receipt_sha256": fixtures.sha(row["row_key"] + role),
                    "channels": {channel: fixtures.words(probs) for channel in api.CHANNELS}, "status": "complete"})
        receipt_path = save("receipts", receipts); score_path = str(root/"score.json")
        run("score consumes unmodified freeze CLI output", ["score", "--protocol", protocol,
            "--frozen", frozen_path, "--labels", label_path, "--receipts", receipt_path, "--out", score_path], 0)
        scored = api.strict_load(pathlib.Path(score_path).read_bytes())["result"]
        assert scored["pairs"] == 3 and scored["summaries"]["raw"]["mean_candidate_brier_gain"]["float"] == .375
        forbidden = str(root/"forbidden.json")
        run("freeze refuses quality path before opening it", ["freeze", "--protocol", protocol,
            "--corpus", corpus, "--exposures", exposures, "--receipts", str(root/"absent.json"), "--out", forbidden], 1)
        assert not pathlib.Path(forbidden).exists()
        packet["source_sha256"] = fixtures.sha("wrong source")
        wrong = save("wrong-source", packet)
        run("score refuses altered freeze implementation identity", ["score", "--protocol", protocol,
            "--frozen", wrong, "--labels", label_path, "--receipts", receipt_path, "--out", forbidden], 1)
        assert not pathlib.Path(forbidden).exists()
    result = {"schema": "hepta.wsp.paired-price-final-qualification.v1", "status": "passed",
              "functional_checks": functional["checks"], "functional_check_names": functional["check_names"],
              "CLI_checks": len(runs), "CLI_records": runs, "synthetic_records": 4,
              "actual_Laya_records": 0, "new_model_calls": 0, "new_GPU_calls": 0, "new_worlds": 0,
              "CPU_scope": "harness CPU excludes four CLI children, separately recorded",
              "harness_CPU_seconds": time.process_time() - start_cpu, "wall_seconds": time.monotonic() - start_wall,
              "source_pins": {name: hashlib.sha256(source.with_name(name).read_bytes()).hexdigest()
                              for name in ("paired_price_replay.py", "qualify_pairing_contract.py", "qualify_pairing_cli.py")}}
    with pathlib.Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write("\n")
    print(json.dumps({key: result[key] for key in ("status", "functional_checks", "CLI_checks", "harness_CPU_seconds", "wall_seconds")}))


if __name__ == "__main__":
    main()
