"""Run four frozen eta/bias arms through the original native affine159 kernel.

This is an isolated component qualification. It does not register a resident
provider, implement the encoder or admit a production policy. Every scientific
input and expected exact score comes from the already archived control study.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import signal
import shutil
import sys
import tempfile
import time
import traceback


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read(path, expected):
    raw = Path(path).read_bytes()
    require(pin(raw) == expected, "changed input: " + str(path))
    return raw


def persist(path, value):
    raw = value if type(value) is bytes else (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("protocol", "source-root", "fixture", "reference", "output"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    protocol_bytes = args.protocol.read_bytes()
    protocol = json.loads(protocol_bytes)
    require(pin(Path(__file__).read_bytes()) == protocol["driver"], "driver differs from frozen source")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    fixture = args.fixture.resolve(strict=True)
    reference = args.reference.resolve(strict=True)
    source = args.source_root.resolve(strict=True)
    manifest_bytes = read(fixture/"MANIFEST.private.json", protocol["fixture"])
    manifest = json.loads(manifest_bytes)
    for name, expected in protocol["reference_files"].items():
        read(reference/name, expected)
    require(manifest["arms"] == protocol["arms"] and len(manifest["rows"]) == 32, "frozen factorial scope differs")
    require(manifest["parameters"] == protocol["parameters"], "selected parameter identity differs")
    inputs = []
    for row in manifest["rows"]:
        raw = read(fixture/row["input_file"], row["input"])
        expected = read(fixture/row["expected_file"], row["expected"])
        require(len(raw) == 3496 and len(expected) == 200, "exact fixture extent differs")
        inputs.append((row, raw, expected))
    for name in list(os.environ):
        if name.startswith("HEPTA_"):
            del os.environ[name]
    sys.path.insert(0, str(source))
    spec = importlib.util.spec_from_file_location("frozen_affine159_codec", reference/"codec.py")
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    selected_parameters = read(fixture/manifest["parameter_file"], protocol["parameters"])
    for row, raw, _expected in inputs:
        parameters = selected_parameters if row["arm"].endswith("selected_bias") else bytes(1272)
        packed = codec.pack(parameters, bytes.fromhex(row["phi_f64le_hex"]),
                            bytes.fromhex(row["base_f64le_hex"]), row["tick"], row["mask_u8"])
        require(packed == raw, "native fixture does not encode the frozen weights/features: " + row["input_file"])
    from hepta.hia_agent_service import HIAAgentService
    from tools.hia_agent_native_qualification import ToolClient, Session

    report = {"schema": "hepta.eta1-native-affine159-qualification.v1", "status": "running",
              "driver": pin(Path(__file__).read_bytes()), "protocol": pin(protocol_bytes),
              "fixture": pin(manifest_bytes), "parameters": manifest["parameters"],
              "source_control_result": manifest["scientific_result"],
              "native_row_calls": 0, "native_negative_calls": 0,
              "new_model_or_actor_calls": 0, "new_LP_DP_calls": 0, "new_PMFs": 0,
              "model_backward_calls": 0, "live_services": False, "parameter_inputs_only": True,
              "full_resident_provider_qualified": False, "full_encoder_or_planner_qualified": False,
              "joint_root_gate_publication_qualified": False, "new_physical_costs_in_NDU": False,
              "new_control_eta": "1", "unchanged_kernel_and_codec": True,
              "rows": [], "negative_controls": []}
    service = None
    temporary = Path(tempfile.mkdtemp(prefix="eta1-native-affine-", dir=output))
    report["qualification_state"] = str(temporary)
    journal = (output/"tool_calls.jsonl").open("xb")

    def record(value):
        journal.write((json.dumps(value, sort_keys=True) + "\n").encode())
        journal.flush()
        os.fsync(journal.fileno())

    def deadline(_signum, _frame):
        raise TimeoutError("native qualification exceeded the frozen wall bound")

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(protocol["wall_seconds"])
    try:
        service = HIAAgentService(temporary/"state", artifact_roots=(str(temporary),))
        client = ToolClient(service.call, validate=True, journal=record)
        session = Session(client, prefix="eta1-native-affine159")
        selected = [entry for entry in inputs if entry[0]["arm"] == "eta1_selected_bias"]
        require(len(selected) == 8, "selected arm has wrong row count")
        malformed = bytearray(selected[0][1])
        malformed[8:24] = ((1 << 101) + 1).to_bytes(16, "little", signed=True)
        formal = [(selected[0][1], 0), (selected[-1][1], 0), (bytes(malformed), 12)]
        workload = {"schema": "hepta.hia.agent.workload.v2",
                    "foreign_buffer_exports": [{"function": codec.TARGET, "max_buffer_bytes": 4096}],
                    "cases": [{"function": codec.TARGET,
                               "arguments": [{"bytes_hex": raw.hex()}, {"byte_length": 232, "fill_byte": 165}],
                               "expected": {"status": "returned", "values": [status]}}
                              for raw, status in formal],
                    "warmup_iterations": 0, "repetitions": 1}
        session.freeze(workload, budget={"max_candidates": 3, "max_total_wall_ms": 60000, "max_native_wall_ms": 5000})
        candidate = session.import_program((reference/"affine159.hia").read_text(), format="hia-asm.v1")
        verified = session.verify(candidate)
        build = session.emit(candidate, receipts=[verified["verification_receipt"]])
        encoding = session.encoding(candidate, build)
        require(all(check["status"] == "proved" for check in encoding["checks"]), "encoding qualification incomplete")
        receipts = [verified["verification_receipt"], encoding["verification_receipt"]]
        evaluation = session.evaluate(build, build, receipts=receipts)
        require(evaluation["outcome"] == "unchanged" and evaluation["termination_confirmed"]
                and evaluation["planned_workload_complete"], "formal execution qualification incomplete")
        slot = "eta1-native-affine159/operator"
        adoption = client.result("hia_adopt", session.arguments(target_slot=slot,
            expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=build["native_artifact"],
            evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts))
        owner = service.owned_slot_leases("eta1-native-affine159/owner", {
            "purpose": "standalone frozen four-arm component qualification",
            "protocol": pin(protocol_bytes), "fixture": pin(manifest_bytes),
            "selected_parameters": manifest["parameters"], "adoption": adoption["current"]})
        owner.acquire("affine", slot, expected_generation=adoption["current"]["generation"],
                      expected_artifact=adoption["active_artifact"])

        def invoke(key, raw, expected_status):
            args = [{"bytes_hex": raw.hex()}, {"byte_length": 232, "fill_byte": 165}]
            result = owner.invoke("affine", key, codec.TARGET, args)
            require(result["status"] == "returned" and result["values"] == [expected_status]
                    and result["termination_confirmed"] is True, "native return status differs")
            buffers = result.get("buffers", [])
            require([(b["argument"], b["kind"]) for b in buffers] == [(0, "readbuf"), (1, "mutbuf")], "native buffer shape differs")
            before, after = [service.store.get(b["artifact"])[0] for b in buffers]
            require(before == raw and len(after) == 232, "native input changed or output extent differs")
            if expected_status:
                require(after == b"\xa5" * 232, "refused request changed output")
            return after, result

        aggregates = {arm: {"rows": 0, "exact_matches": 0, "target_matches": 0,
                            "saved_F64_action_matches": 0, "tie_mask_matches": 0}
                      for arm in protocol["arms"]}
        for row, raw, expected in inputs:
            key = row["arm"] + "/row-" + str(row["node"])
            after, native = invoke(key, raw, 0)
            report["native_row_calls"] += 1
            require(after[:200] == expected, "full exact semantic output differs at " + key)
            action, ties, numerators = codec.decode(after)
            exact_scores = [Fraction(value) for value in row["exact_scores"]]
            require([Fraction(value, 2**192) for value in numerators] == exact_scores, "native six-score arithmetic differs")
            item = {"arm": row["arm"], "node": row["node"], "target": row["target_action"],
                    "action": action, "tie_mask": ties, "expected_exact_action": row["expected_exact_action"],
                    "saved_F64_action": row["observed_original_F64_action"],
                    "input": row["input"], "semantic_output": pin(after[:200]), "full_output": pin(after),
                    "six_scores_match": True, "native_result": native}
            report["rows"].append(item)
            tally = aggregates[row["arm"]]
            tally["rows"] += 1
            tally["exact_matches"] += action == row["expected_exact_action"]
            tally["target_matches"] += action == row["target_action"]
            tally["saved_F64_action_matches"] += action == row["observed_original_F64_action"]
            tally["tie_mask_matches"] += ties == row["expected_exact_ties_u8"]
            persist(output/(row["arm"] + "_" + str(row["node"]) + ".output.bin"), after)
        illegal = bytearray(selected[0][1])
        illegal[3] = 0
        negatives = [("short_extent", selected[0][1][:-1], 10),
                     ("illegal_mask", bytes(illegal), 11),
                     ("out_of_domain", bytes(malformed), 12)]
        for label, raw, status in negatives:
            after, native = invoke("negative/" + label, raw, status)
            report["native_negative_calls"] += 1
            report["negative_controls"].append({"label": label, "status": status, "output_unchanged": True,
                                                 "output": pin(after), "native_result": native})
        row, raw, _expected = selected[0]
        prior_count = service.store.db.execute("SELECT COUNT(*) FROM hia_owned_lease_calls_v1").fetchone()[0]
        replay, _receipt = invoke(row["arm"] + "/row-" + str(row["node"]), raw, 0)
        require(service.store.db.execute("SELECT COUNT(*) FROM hia_owned_lease_calls_v1").fetchone()[0] == prior_count,
                "confirmed replay inserted another native invocation")
        require(replay[:200] == (fixture/row["expected_file"]).read_bytes(), "replay changed semantic output")
        require(aggregates["eta1_selected_bias"]["target_matches"] == 8
                and aggregates["eta1_selected_bias"]["saved_F64_action_matches"] == 8, "selected candidate is not actual native target realization")
        require(owner.close()["closed"], "native owner cleanup incomplete")
        active = service.store.db.execute("SELECT COUNT(*) FROM leases WHERE active=1").fetchone()[0]
        require(active == 0, "native qualification leaked leases")
        image = session.read(build["native_artifact"])
        persist(output/"affine159.so", image)
        report.update(status="passed", aggregates=aggregates, native_image=pin(image), active_leases=active,
                      confirmed_response_replayed=True, core_checks=verified["checks"], encoding_checks=encoding["checks"],
                      evaluation=evaluation, adoption=adoption, installation=service.identities,
                      actual_owned_invocations=prior_count, trailing32_semantics="scratch bytes retained, not compared as scores")
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        raise
    finally:
        signal.alarm(0)
        report["wall_seconds"] = time.monotonic()-started
        report["coordinator_cpu_seconds"] = time.process_time()-cpu_started
        persist(output/"RESULT.json", report)
        if service is not None:
            service.close()
        journal.close()
        if report["status"] == "passed":
            shutil.rmtree(temporary)
        print(json.dumps({"status": report["status"], "seconds": report["wall_seconds"],
                          "native_row_calls": report["native_row_calls"], "native_negative_calls": report["native_negative_calls"]}), flush=True)


if __name__ == "__main__":
    main()
