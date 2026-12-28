"""One frozen artificial A1 qualification; first failure is retained, never retried."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import hashlib
import json
from pathlib import Path
import resource
import time
import traceback
import cases
import fraction_oracle
import signed_oracle
import wire
from lineage_admission import admit as admit_lineage
from custody import admit_go, admit_source, require, run_recorded, sha, write_bytes, write_json

class Session:
    def __init__(self, arguments, output, source, libraries, reader):
        self.args, self.output, self.source = arguments, output, source
        self.libraries, self.reader = libraries, reader
        self.calls, self.reader_calls, self.reader_attempts = [], 0, []
        (output / "native").mkdir()
        (output / "reader").mkdir()
        (output / "reference").mkdir()

    def native(self, role, name, raw, expected, output_length=None, work_length=0, host_binding=True):
        if host_binding:
            wire.verify_binding(raw)
        size = (wire.ELIG_OUTPUT_WORDS if role == "eligibility" else wire.UPDATE_OUTPUT_WORDS) * 8
        output_length = size if output_length is None else output_length
        ordinal = len(self.calls) + 1
        directory = self.output / "native" / f"{ordinal:03d}_{role}_{name}"
        directory.mkdir()
        write_bytes(directory / "INPUT.bin", raw)
        expected_call = {"ordinal": ordinal, "role": role, "case": name,
                         "expected_status": expected, "output_length": output_length,
                         "workspace_length": work_length, "host_binding_checked": host_binding}
        write_json(directory / "EXPECTED_CALL.json", expected_call)
        info = dict(expected_call, status="FAIL", confirmed_returns=0, unknown_entry_attempts=0)
        self.calls.append(info)
        library = self.libraries[role]
        command = [
            sys.executable, "-B", str(self.source / "native_child.py"),
            "--library", library["local_path"], "--library-sha256", library["sha256"],
            "--input", str(directory / "INPUT.bin"), "--output-length", str(output_length),
            "--workspace-length", str(work_length), "--evidence", str(directory),
            "--source-manifest", str(self.args.source_manifest.resolve()),
            "--execution-go", str(self.args.execution_go.resolve()),
        ]
        try:
            run_recorded(command, self.source, directory, "TRANSPORT", 15)
            require((directory / "TRANSPORT.stdout").stat().st_size <= 65536, "bounded native stdout")
            reply = json.loads((directory / "TRANSPORT.stdout").read_bytes())
            stored = json.loads((directory / "F0_RETURN.json").read_bytes())
            require(reply == stored, "native stdout/durable return equality")
            before = json.loads((directory / "F0_BEGIN.json").read_bytes())
            require(reply["native_confirmed"] == 1 and before["ctypes_return"] == "c_uint32", "f0 ABI/count")
            require(before["source_sha256"] == hashlib.sha256(raw).hexdigest(), "attempt/input binding")
            require(reply["source_after_hex"] == before["source_before_hex"], "input/redzone modification")
            require(reply["workspace_after_hex"] == before["workspace_before_hex"], "workspace/redzone modification")
            old = bytes.fromhex(before["output_before_hex"])
            new = bytes.fromhex(reply["output_after_hex"])
            require(len(old) == len(new) and old[:32] == new[:32] and old[-32:] == new[-32:],
                    "output redzone")
            require(reply["return_u32"] == expected, "unexpected Core result")
            if expected in (wire.INVALID, wire.CAPACITY):
                require(new == old, "rejected call wrote output")
                result = b""
            else:
                require(expected == size and new[32 + size:] == old[32 + size:], "successful extent/tail")
                result = new[32:32 + size]
                write_bytes(directory / "OUTPUT.bin", result)
            info["status"] = "PASS"
            return result
        finally:
            begun, returned = (directory / "F0_BEGIN.json").exists(), False
            try:
                evidence_return = json.loads((directory / "F0_RETURN.json").read_bytes())
                returned = (evidence_return["schema"] == "hepta.learn.a1.native-reply.v1"
                            and evidence_return["native_confirmed"] == 1
                            and type(evidence_return["return_u32"]) is int
                            and 0 <= evidence_return["return_u32"] <= 0xffffffff)
            except (OSError, ValueError, KeyError, TypeError):
                pass
            info["intent_recorded"] = int(begun)
            info["confirmed_returns"] = int(returned)
            info["unknown_entry_attempts"] = int(begun and not returned)
            write_json(directory / "CALL_OUTCOME.json", info)

    def reader_batch(self, cases_, label):
        directory = self.output / "reader" / label
        directory.mkdir()
        raw = (json.dumps(cases_, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        write_bytes(directory / "CASES.json", raw)
        attempt = {"phase": label, "planned_forwards": len(cases_), "confirmed_forwards": 0,
                   "unknown_forward_upper_bound": len(cases_)}
        self.reader_attempts.append(attempt)
        try:
            require(sha(self.reader["local_path"]) == self.reader["executable_sha256"], "Reader binary identity")
            run_recorded([self.reader["local_path"]], directory, directory, "READER", 30, stdin=raw)
            require((directory / "READER.stdout").stat().st_size <= 1048576, "bounded Reader response")
            reply = json.loads((directory / "READER.stdout").read_bytes())
            require(reply["schema"] == "hepta.learn.a1.reader-numeric.v1", "Reader result schema")
            require(reply["request_sha256"] == hashlib.sha256(raw).hexdigest(), "Reader request binding")
            require(reply["reader_calls"] == len(cases_) and not reply["r1_current_loaded"]
                    and reply["production_owner_commits"] == 0, "Reader execution scope")
            records = reply["records"]
            require([r["id"] for r in records] == [c["id"] for c in cases_], "Reader IDs/order")
            for case, record in zip(cases_, records, strict=True):
                ordered = {key: case[key] for key in ("id", "x", "query", "key", "theta")}
                case_raw = json.dumps(ordered, separators=(",", ":"), ensure_ascii=False).encode()
                require(record["input_digest"] == hashlib.sha256(case_raw).hexdigest(), "full Reader case identity")
                require(record["authority"] == "DENY_ALL" and record["head_parameter_count"] == 49
                        and record["plastic_parameter_count"] == 25 and record["attention_pairs"] == 136,
                        "Reader observation dimensions")
                require(0 <= record["score_q24"] <= wire.Q, "Reader output domain")
            require(sha(self.reader["local_path"]) == self.reader["executable_sha256"], "Reader binary drift")
            self.reader_calls += len(cases_)
            attempt.update(confirmed_forwards=len(cases_), unknown_forward_upper_bound=0)
            return {r["id"]: r for r in records}
        finally:
            write_json(directory / "READER_OUTCOME.json", attempt)

def compare_eligibility(case, observed, actual_score):
    signed = signed_oracle.forward_and_eligibility(case)
    rational = fraction_oracle.analyze(case)
    names = ("phi", "query_rows", "key_rows", "weights")
    require(observed == {name: signed[name] for name in names}, "native/signed eligibility mismatch")
    require(observed == {name: rational[name] for name in names}, "native/Fraction eligibility mismatch")
    require(actual_score == signed["score"] == rational["score"], "actual Reader numeric mismatch")
    return {"signed": signed, "fraction": fraction_oracle.rational_json(rational)}

def host_refusals(elig_input, elig_output, update_input, update_output):
    failures = []
    for label, raw in (("eligibility_bad_input_binding", elig_input), ("update_bad_input_binding", update_input)):
        corrupted = bytearray(raw); corrupted[-1] ^= 1
        try:
            wire.verify_binding(bytes(corrupted))
        except ValueError:
            failures.append(label)
        else:
            raise ValueError("host accepted altered input")
    for role, raw_input, raw_output, decoder in (
        ("eligibility", elig_input, elig_output, wire.decode_eligibility),
        ("update", update_input, update_output, wire.decode_update),
    ):
        stale = bytearray(raw_output); stale[16 * 8] ^= 1
        for label, output in ((role + "_stale_output", bytes(stale)),
                              (role + "_short_output", raw_output[:-1])):
            try:
                decoder(raw_input, output)
            except ValueError:
                failures.append(label)
            else:
                raise ValueError("host accepted wrong output binding/extent")
    require(len(failures) == 6, "fixed host rejection count")
    return failures

def evidence_json(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, dict):
        return {key: evidence_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [evidence_json(item) for item in value]
    return value

def main():
    started, own_cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    parser = argparse.ArgumentParser()
    parser.add_argument("--hia-build-result", required=True, type=Path)
    parser.add_argument("--eligibility-library", required=True, type=Path)
    parser.add_argument("--update-library", required=True, type=Path)
    parser.add_argument("--reader-build-result", required=True, type=Path)
    parser.add_argument("--reader", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--execution-go", required=True, type=Path)
    parser.add_argument("--prior-source-root", required=True, type=Path)
    parser.add_argument("--prior-source-manifest", required=True, type=Path)
    parser.add_argument("--lineage-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    source = Path(__file__).resolve().parent
    frozen = admit_source(source, arguments.source_manifest)
    admit_go(arguments.execution_go, arguments.source_manifest, "qualify")
    output = arguments.output.resolve()
    require(output != source and source not in output.parents, "external qualification directory")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.learn.a1.qualification.v1", "status": "FAIL",
              "source_manifest_sha256": sha(arguments.source_manifest),
              "training_runs": 0, "public_data_reads": 0, "rsi_verified": False,
              "planned_native_calls": 106, "planned_reader_forwards": 52}
    session = None
    try:
        hia = json.loads(arguments.hia_build_result.read_bytes())
        reader = json.loads(arguments.reader_build_result.read_bytes())
        require(hia["status"] == reader["status"] == "PASS", "both independent builds must pass")
        require(hia["schema"] == "hepta.learn.a1.hia-build.v1"
                and reader["schema"] == "hepta.learn.a1.reader-build.v1", "build schemas")
        lineage = admit_lineage(
            source, arguments.source_manifest, arguments.prior_source_root,
            arguments.prior_source_manifest, arguments.lineage_manifest,
            arguments.hia_build_result, arguments.reader_build_result, arguments.execution_go,
        )
        report["build_lineage"] = lineage
        pins = json.loads((source / "REFERENCE_PINS.json").read_bytes())
        require(reader["base_commit"] == pins["reader"]["base_commit"], "original Reader base")
        require(sha(arguments.reader) == reader["executable_sha256"], "actual new Reader binary")
        reader = dict(reader, local_path=str(arguments.reader.resolve()))
        (output / "libraries").mkdir()
        libraries = {}
        for role, path in (("eligibility", arguments.eligibility_library), ("update", arguments.update_library)):
            expected = hia["libraries"][role]
            raw_library = path.read_bytes()
            require(hashlib.sha256(raw_library).hexdigest() == expected["sha256"]
                    and len(raw_library) == expected["bytes"], "actual compiled " + role)
            snapshot = output / "libraries" / (role + ".so")
            write_bytes(snapshot, raw_library)
            libraries[role] = dict(expected, local_path=str(snapshot), transport_source_path=str(path.resolve()))
        write_bytes(output / "SOURCE_MANIFEST.json", arguments.source_manifest.read_bytes())
        write_bytes(output / "EXECUTION_GO.json", arguments.execution_go.read_bytes())
        write_bytes(output / "HIA_BUILD_RESULT.json", arguments.hia_build_result.read_bytes())
        write_bytes(output / "READER_BUILD_RESULT.json", arguments.reader_build_result.read_bytes())
        write_bytes(output / "PRIOR_SOURCE_MANIFEST.json", arguments.prior_source_manifest.read_bytes())
        write_bytes(output / "LINEAGE_MANIFEST.json", arguments.lineage_manifest.read_bytes())
        (output / "prior-source").mkdir()
        prior_manifest = json.loads(arguments.prior_source_manifest.read_bytes())
        for item in prior_manifest["files"]:
            write_bytes(output / "prior-source" / item["path"],
                        (arguments.prior_source_root / item["path"]).read_bytes())
        write_json(output / "BUILD_LINEAGE.json", lineage)
        write_json(output / "CUSTODY.json", {"source_files": frozen, "libraries": libraries, "reader": reader})
        session = Session(arguments, output, source, libraries, reader)
        eligible = cases.eligibility_cases()
        require(tuple(c["id"] for c in eligible) == cases.ELIGIBILITY_IDS and len(eligible) == 22,
                "fixed eligibility inventory")
        write_json(output / "ELIGIBILITY_CASES.json", eligible)
        actual = session.reader_batch(eligible, "ELIGIBILITY_22")
        elig_outputs = {}
        for case in eligible:
            raw = wire.encode_eligibility(case)
            returned = session.native("eligibility", case["id"], raw, wire.ELIG_OUTPUT_WORDS * 8)
            observation = wire.decode_eligibility(raw, returned)
            comparison = compare_eligibility(case, observation, actual[case["id"]]["score_q24"])
            write_json(output / "reference" / (case["id"] + ".json"), comparison)
            elig_outputs[case["id"]] = {"input": raw, "output": returned, "eligibility": observation,
                                       "score": actual[case["id"]]["score_q24"]}
        first = elig_outputs["zero"]
        tail = session.native("eligibility", "oversized_output_tail", first["input"],
                              wire.ELIG_OUTPUT_WORDS * 8, output_length=wire.ELIG_OUTPUT_WORDS * 8 + 32)
        require(tail == first["output"], "oversized output changed successful frame")
        refusals = cases.rejection_cases(1, first["input"])
        require([c["id"] for c in refusals] == cases.planned_rejection_ids(1) and len(refusals) == 32,
                "fixed eligibility rejection inventory")
        for case in refusals:
            session.native("eligibility", case["id"], case["input"], case["expected_status"],
                           case["output_length"], case["work_length"], host_binding=False)

        updates = cases.update_cases(elig_outputs["mixed_positive_odd"])
        require(tuple(c["id"] for c in updates) == cases.UPDATE_IDS and len(updates) == 15,
                "fixed update inventory")
        write_json(output / "UPDATE_CASES.json", evidence_json(updates))
        update_outputs, reader_cases = {}, []
        for case in updates:
            raw = wire.encode_update(case["id"], case["theta"], case["parent"], case["records"],
                                     query=case["query"], key=case["key"])
            returned = session.native("update", case["id"], raw, wire.UPDATE_OUTPUT_WORDS * 8)
            observation = wire.decode_update(raw, returned)
            integer = signed_oracle.update(case["theta"], case["parent"], case["records"])
            rational = fraction_oracle.update(case["theta"], case["parent"], case["records"])
            require(observation == {key: integer[key] for key in ("theta", "gradient")}
                    == rational, "native update differs from independent oracles")
            write_json(output / "reference" / ("update_" + case["id"] + ".json"),
                       {"integer": integer, "fraction": rational})
            before = copy.deepcopy(case["reader_case"]); before["id"] = case["id"] + ":parent"
            after = copy.deepcopy(before); after["id"] = case["id"] + ":candidate"
            after["theta"] = list(observation["theta"])
            reader_cases.extend((before, after))
            update_outputs[case["id"]] = {"input": raw, "output": returned, "result": observation}
        observed_updates = session.reader_batch(reader_cases, "UPDATE_30")
        changes = []
        for case in reader_cases:
            integer = signed_oracle.forward_and_eligibility(case)
            rational = fraction_oracle.analyze(case)
            score = observed_updates[case["id"]]["score_q24"]
            require(score == integer["score"] == rational["score"], "updated actual Reader mismatch")
            write_json(output / "reference" / ("reader_" + case["id"].replace(":", "_") + ".json"),
                       {"case": case, "actual_score": score, "signed_score": integer["score"],
                        "fraction": fraction_oracle.rational_json(rational)})
        for case in updates:
            old = observed_updates[case["id"] + ":parent"]["score_q24"]
            new = observed_updates[case["id"] + ":candidate"]["score_q24"]
            changes.append({
                "id": case["id"], "provenance": case["provenance"],
                "old_theta": case["theta"], "new_theta": update_outputs[case["id"]]["result"]["theta"],
                "old_actual_score": old, "new_actual_score": new,
                "label0_brier_numerators": [old * old, new * new],
                "label1_brier_numerators": [(wire.Q - old) ** 2, (wire.Q - new) ** 2],
                "brier_denominator": wire.Q * wire.Q,
            })
        chain = changes[-1]
        require(chain["id"] == "actual_chain" and chain["old_theta"] != chain["new_theta"]
                and chain["old_actual_score"] < chain["new_actual_score"], "real candidate/Reader numeric effect")
        require(chain["label1_brier_numerators"][1] < chain["label1_brier_numerators"][0]
                and chain["label0_brier_numerators"][1] > chain["label0_brier_numerators"][0],
                "artificial utility effect includes opposing evaluation label")
        write_json(output / "ARTIFICIAL_PARAMETER_EFFECTS.json", changes)
        first_update = update_outputs["zero_gradient"]
        refusals = cases.rejection_cases(2, first_update["input"])
        require([c["id"] for c in refusals] == cases.planned_rejection_ids(2) and len(refusals) == 36,
                "fixed update rejection inventory")
        for case in refusals:
            session.native("update", case["id"], case["input"], case["expected_status"],
                           case["output_length"], case["work_length"], host_binding=False)
        host = host_refusals(first["input"], first["output"], first_update["input"], first_update["output"])
        write_json(output / "HOST_BINDING_REFUSALS.json", {"cases": host, "new_native_calls": 0})
        require(len(session.calls) == 106 and session.reader_calls == 52, "complete fixed qualification")
        require(all(c["status"] == "PASS" and c["confirmed_returns"] == 1
                    and c["unknown_entry_attempts"] == 0 for c in session.calls), "all native evidence admitted")
        require(admit_source(source, arguments.source_manifest) == frozen, "source drift")
        require(admit_lineage(
            source, arguments.source_manifest, arguments.prior_source_root,
            arguments.prior_source_manifest, arguments.lineage_manifest,
            arguments.hia_build_result, arguments.reader_build_result, arguments.execution_go,
        ) == lineage, "build lineage changed during qualification")
        report.update(status="PASS", native_accepted=38, native_rejected_zero_write=68,
                      host_refusals=6, artificial_parameter_effects=changes,
                      inference="numeric qualification only; no public-data learning, R1 adoption or RSI")

    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_ns"] = time.perf_counter_ns() - started
        report["coordinator_cpu_ns"] = time.process_time_ns() - own_cpu
        report["coordinator_process_cpu_ns"] = time.process_time_ns()
        report["wall_scope"] = "main entry through receipt preparation; outer process includes startup/final fsync"
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["child_cpu_seconds"] = (usage.ru_utime + usage.ru_stime
                                      - child_before.ru_utime - child_before.ru_stime)
        report["coordinator_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report["child_max_individual_peak_rss_bytes"] = usage.ru_maxrss * 1024
        report["rss_is_simultaneous_total"] = False
        if session is not None:
            report["native_transport_attempts"] = len(session.calls)
            report["native_confirmed_returns"] = sum(c["confirmed_returns"] for c in session.calls)
            report["native_unknown_entry_attempts"] = sum(c["unknown_entry_attempts"] for c in session.calls)
            report["reader_confirmed_forwards"] = session.reader_calls
            report["reader_unknown_forward_upper_bound"] = sum(
                r["unknown_forward_upper_bound"] for r in session.reader_attempts
            )
            report["native_outcomes"] = session.calls
            report["reader_attempts"] = session.reader_attempts
        report["evidence_bytes_before_final_receipt"] = sum(
            path.stat().st_size for path in output.rglob("*") if path.is_file()
        )
        write_json(output / "QUALIFICATION_RESULT.json", report)
        print(json.dumps({"status": report["status"], "wall_ns": report["wall_ns"]}))

if __name__ == "__main__":
    main()
