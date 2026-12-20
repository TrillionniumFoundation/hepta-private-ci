"""Offline preserved owner audit; no producer imports or native execution."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import sys
import traceback

S = 16777216
LIBRARY = "d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3"
TABLES = ("cells", "intents", "attempts", "history", "population_sessions", "population_session_members")
COEFFICIENTS = [[64, 768], [512, -256]]
FIRST, NEXT = [1.0, 0.0, None, -0.5], [0.25, None, 0.5, 1.0]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def partition_digest(partition):
    encoded = bytearray(b"hepta.cell.state-partition.v1\0")
    for name in ("principal_id", "agent_id", "cell_id", "run_id"):
        raw = partition[name].encode()
        encoded.extend(len(raw).to_bytes(4, "big"))
        encoded.extend(raw)
    return hashlib.sha256(encoded).hexdigest()


def source_pins(args):
    archived, original = args.evidence/"SOURCE_MANIFEST.json", args.source_root/"SOURCE_MANIFEST.json"
    need(sha(archived) == sha(original) == args.manifest_sha, "external original/archived source-manifest pin")
    manifest = load(archived)
    need(manifest["library_sha256"] == LIBRARY, "source manifest native library")
    for path, expected in manifest["files"].items():
        need(sha(args.source_root/path) == expected, "frozen source: " + path)
    artifacts = load(args.evidence/"ARTIFACTS.json")
    for path, expected in artifacts.items():
        need(sha(args.evidence/path) == expected, "persisted artifact: " + path)
    command = load(args.evidence/"COLD_ARGV.json")["argv"]
    library = Path(command[command.index("--library")+1])
    need(sha(library) == LIBRARY, "actual cold library file identity")
    need(command[command.index("--manifest-sha")+1] == args.manifest_sha, "child manifest pin")
    return dict(source_files=len(manifest["files"]), artifact_files=len(artifacts), library_sha256=LIBRARY)


def database(path):
    connection = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        need(connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity: " + path.name)
        return {name: [dict(row) for row in connection.execute(f'SELECT * FROM "{name}" ORDER BY rowid')]
                for name in TABLES}
    finally:
        connection.close()


def fraction_step(states, ticks, values):
    result = []
    for index, coefficient in enumerate(COEFFICIENTS):
        dt, lam, omega = F(ticks, 256), F(coefficient[0], 256), F(coefficient[1], 256)
        drive = [F(0) if value is None else F(float(value)) for value in values[2*index:2*index+2]]
        drive = [F(math.floor(value*4096+F(1, 2)), 4096) for value in drive]
        matrix = [[1+lam*dt, omega*dt], [-omega*dt, 1+lam*dt]]
        rhs = [F(value, S)+dt*force for value, force in zip(states[index], drive, strict=True)]
        multiplier = matrix[1][0]/matrix[0][0]
        second = (rhs[1]-multiplier*rhs[0])/(matrix[1][1]-multiplier*matrix[0][1])
        first = (rhs[0]-matrix[0][1]*second)/matrix[0][0]
        rounded = [math.floor(value*S+F(1, 2)) for value in (first, second)]
        need(sum(value*value for value in rounded) <= (8*S)**2, "state ball")
        result.append(rounded)
    return result


def check_snapshot(snapshot, request, start, tables):
    need(snapshot["request_id"] == request, "snapshot request")
    need(snapshot["run_id"] == "session:"+digest([snapshot["population_digest"], request]), "retained run identity")
    body = {key: value for key, value in snapshot.items() if key != "session_digest"}
    need(digest(body) == snapshot["session_digest"], "session snapshot digest")
    session = next(row for row in tables["population_sessions"] if row["request"] == request)
    need(session["record"] == canonical(body) and session["digest"] == snapshot["session_digest"],
         "snapshot equals retained database record")
    need(session["fingerprint"] == digest(["hepta.population-request.v1", body["population_digest"],
         request, body["payload"], body["retrieval_views"]]), "retained request fingerprint")
    expected_members, versions = {}, []
    for cell_id, member in sorted(body["bindings"].items()):
        partition = dict(principal_id="native:principal", agent_id="native:agent", cell_id=cell_id,
                         run_id=body["run_id"])
        need(member["partition"] == partition and member["identity_digest"] == digest(member["identity"]),
             "every member partition and identity")
        expected_members[cell_id] = partition_digest(partition)
        cell = next(row for row in tables["cells"] if row["partition"] == expected_members[cell_id])
        need(json.loads(cell["identity"]) == member["identity"] and cell["generation"] == 0,
             "every member points to the pinned database cell")
        versions.append(dict(cell_id=cell_id, identity=member["identity_digest"],
                             logical_epoch=member["logical_epoch"]))
    actual_members = {row["cell_id"]: row["partition"] for row in tables["population_session_members"]
                      if row["request"] == request}
    need(expected_members == actual_members and len(actual_members) == 7, "seven database session members")
    need(body["source_population_digest"] == digest(dict(population_digest=body["population_digest"],
         versions=versions)), "source population version-vector digest")
    binding = snapshot["bindings"]["pred"]
    clock = dict(schema="hepta.cell.time-execution.v1", episode_id=snapshot["run_id"],
                 contract=dict(value_dim=4, owner_id="clock:native", clock_domain="availability",
                               boot_id="boot:"+request, max_gap_us=2000000), start_us=start)
    identity = binding["identity"]
    need(binding["execution_binding"] == clock, "retained execution clock")
    need(binding["identity_digest"] == digest(identity) and binding["logical_epoch"] == 0, "model identity/epoch")
    need(identity["implementation"] == "hepta.native-temporal-be.v1" and identity["effectful"] is False, "frozen native profile")
    need(identity["bundle_digest"] == digest(dict(abi="hepta.hia.temporal-be-q24.v1", coefficients_q8=COEFFICIENTS)), "coefficient identity")
    config = dict(library_sha256=LIBRARY, value_dim=4, max_gap_us=2000000, time_unit_us=1000000,
                  time_encoding="absolute-elapsed-q8-nearest-ties-positive.v1",
                  drive_encoding="binary64-to-q12-nearest-ties-positive-missing-zero.v1",
                  forcing="current-observation-right-endpoint")
    need(identity["configuration_digest"] == digest(config), "time/drive/library configuration")
    return binding, clock


def check_transition(receipt, event, old, previous_ticks, cursor, binding, clock, tables):
    item = event["event"]
    need(event["operation"] == "observe" and item["cursor"] == cursor-1, "original operation cursor")
    need(item["clock_identity"] == ["clock:native", "availability", clock["contract"]["boot_id"]], "event clock")
    ticks = math.floor(F((item["available_us"]-clock["start_us"])*256, 1000000)+F(1, 2))
    expected = fraction_step(old, ticks-previous_ticks, item["values"])
    output = receipt["output"]
    need(output["state_q24"] == expected and output["state"] == [[value/S for value in row] for row in expected], "every coordinate and float readout")
    need(output["observed_mask"] == [float(value is not None) for value in item["values"]], "missing mask")
    need(output["step_ticks_q8"] == ticks-previous_ticks and output["elapsed_ticks_q8"] == ticks
         and output["available_us"] == item["available_us"] and output["clock_identity"] == item["clock_identity"], "absolute/step clock")
    need(output["execution_binding_digest"] == digest(clock), "output execution binding")
    state = dict(schema="hepta.cell.native-temporal-be-state.v1", identity=binding["identity_digest"],
                 execution_binding=clock, available_us=item["available_us"], elapsed_ticks_q8=ticks,
                 cursor=cursor, state_q24=expected)
    part = partition_digest(binding["partition"])
    need(receipt["state_digest"] == digest(state) and receipt["partition_digest"] == part
         and receipt["identity_digest"] == binding["identity_digest"] and receipt["bundle_digest"] == binding["identity"]["bundle_digest"], "receipt digests")
    need(receipt["status"] == "committed" and receipt["state_applied"] is True
         and receipt["requires_recovery"] is False and receipt["epoch"] == 0
         and receipt["sequence"] == cursor and receipt["work_units"] == 2, "committed transition/budget")
    cell = next(row for row in tables["cells"] if row["partition"] == part)
    need(cell["state"] == canonical(state) and cell["sequence"] == cursor and cell["generation"] == 0
         and json.loads(cell["identity"]) == binding["identity"] and cell["remaining"] == 1000000-2*cursor, "durable state/budget")
    intent = next(row for row in tables["intents"] if row["partition"] == part and row["request"] == receipt["request_id"])
    need(json.loads(intent["receipt"]) == receipt and json.loads(intent["payload"]) == event
         and intent["status"] == "committed", "original intent")
    attempts = [row for row in tables["attempts"] if row["partition"] == part and row["request"] == receipt["request_id"]]
    need(len(attempts) == 1 and attempts[0]["phase"] == "settled" and attempts[0]["outcome"] == "committed"
         and attempts[0]["elapsed_ns"] == receipt["elapsed_ns"] and attempts[0]["work_units"] == 2, "one settled attempt")
    return expected, ticks, part


def verify(args):
    pins = source_pins(args)
    root = args.evidence
    inputs, prefix, cold = load(root/"INPUTS.json"), load(root/"PREFIX_RESULT.json"), load(root/"COLD_RESULT.json")
    result = load(root/"RESULT.json")
    need(inputs["coefficients_q8"] == COEFFICIENTS and inputs["requests"] == [["early", 1000], ["late", 9000000]]
         and inputs["first_values"] == FIRST and inputs["next_values"] == NEXT
         and inputs["first_offset_us"] == 500000 and inputs["next_offset_us"] == 1500000
         and inputs["source_manifest_sha256"] == args.manifest_sha, "unchanged original unit fixture")
    need(load(root/"COLD_PROCESS.json")["returncode"] == 0 and json.loads((root/"cold.stdout").read_text()) == cold,
         "original child process/stdout")
    before, after = database(root/"owner_before_child.sqlite"), database(root/"owner_after_child.sqlite")
    need(before == load(root/"OWNER_BEFORE.json") and after == load(root/"OWNER_AFTER.json"), "JSON equals closed SQLite copies")
    need(database(root/"owner.sqlite") == after and sha(root/"owner.sqlite") == sha(root/"owner_after_child.sqlite"), "final owner copy")
    need(len(before["cells"]) == len(after["cells"]) == 21 and before["history"] == after["history"], "retained population/epochs")
    need(len(before["intents"]) == len(before["attempts"]) == 2 and len(after["intents"]) == len(after["attempts"]) == 4,
         "four new committed transitions")
    need(before["population_sessions"] == after["population_sessions"]
         and before["population_session_members"] == after["population_session_members"], "request bindings unchanged")
    changed, final_states = set(), {}
    for request, start in inputs["requests"]:
        left, right = prefix["requests"][request], cold["requests"][request]
        binding, clock = check_snapshot(left["snapshot"], request, start, before)
        check_snapshot(right["snapshot"], request, start, after)
        need(right["snapshot"] == left["snapshot"] and right["binding"] == clock, "cold retained session")
        need(right["replay"] == left["receipt"], "first receipt exact replay")
        need(left["input"]["event"]["available_us"] == start+500000 and left["input"]["event"]["values"] == FIRST
             and right["input"]["event"]["available_us"] == start+1500000 and right["input"]["event"]["values"] == NEXT,
             "actual fixture inputs")
        state, ticks, part = check_transition(left["receipt"], left["input"], [[0, 0], [0, 0]], 0, 1, binding, clock, before)
        final, _, _ = check_transition(right["next"], right["input"], state, ticks, 2, binding, clock, after)
        changed.add(part)
        final_states[request] = final
    before_cells, after_cells = ({row["partition"]: row for row in item["cells"]} for item in (before, after))
    need({part for part in before_cells if before_cells[part] != after_cells[part]} == changed, "only two request PRED cells changed")
    need(prefix["pid"] != cold["pid"] and prefix["native_calls"] == cold["native_calls"] == 2, "two process call counters")
    need(result["status"] == "PASS" and result["native_calls"] == result["new_transitions"] == result["exact_replays"] == 4
         and result["requests"] == 2, "outcome counters")
    return dict(status="PASS", source_pins=pins, requests=2, transitions=4, output_coordinates=16,
                stored_original_replay_receipts_equal=2, retry_assertions_in_pinned_harness=2,
                unchanged_other_cells=19, final_states_q24=final_states,
                exact_sqlite_json_snapshots=True, database_snapshot_and_member_links=True, read_only_sqlite=True,
                scope="Original fixture preservation, not new confirmation; retry equality also relies on pinned executed assertions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.source_root, args.evidence = args.source_root.resolve(), args.evidence.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).resolve()
    shutil.copyfile(script, args.output/script.name)
    frozen = {str(path.relative_to(args.evidence)): sha(path) for path in sorted(args.evidence.rglob("*")) if path.is_file()}
    with (args.output/"REVIEW_INPUT.json").open("x") as stream:
        json.dump(dict(argv=sys.argv, script_sha256=sha(script), original_files=frozen, native_executions=0), stream, indent=2, sort_keys=True)
    result = dict(status="FAIL", native_executions=0, new_samples=0)
    try:
        result.update(verify(args))
        need(source_pins(args) == result["source_pins"], "source and artifact pins rechecked at end")
        result["pins_rechecked_at_end"] = True
        need(frozen == {str(path.relative_to(args.evidence)): sha(path)
                        for path in sorted(args.evidence.rglob("*")) if path.is_file()}, "original evidence unchanged")
        result["original_evidence_unchanged"] = True
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        with (args.output/"REVIEW_RESULT.json").open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({"status": result["status"], "output_coordinates": result.get("output_coordinates")}))


if __name__ == "__main__":
    main()
