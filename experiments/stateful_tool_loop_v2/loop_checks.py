"""Read-only joins of the actual loop outputs; zero new environment/model execution."""

import json

from experiments.stateful_tool_cas_v2 import store
from .common import canonical, sha
from .exposure import parse
from .loop_io import artifact_load, child_request
from .public_process import validate_copy


def inspect(root, plan, owners):
    originals = [json.loads(path.read_bytes()) for path in sorted(root.glob("worker-*/ATTEMPT-*.json"))]
    returned = [json.loads(path.read_bytes()) for path in sorted(root.glob("worker-*/TOOL-RETURN-*.json"))]
    public_raw = [path.read_bytes() for path in sorted((root / "public").glob("source-*.json"))]
    public = [parse(raw) for raw in public_raw]
    processes = sorted(root.glob("worker-*/child-*/PROCESS.json"))
    records, outputs, input_gates = [], [], []
    private = plan["private_tool_info"]["environment_commitment"].encode()
    for path in processes:
        folder = path.parent
        record = json.loads(path.read_bytes())
        payload_raw, stdout = (folder / "STDIN.bin").read_bytes(), (folder / "STDOUT.bin").read_bytes()
        payload, output = json.loads(payload_raw), json.loads(stdout)
        records.append(record)
        outputs.append(output)
        mode = payload["mode"]
        count = int(folder.name[-2:])
        task, prior = None, None
        if mode == "decide":
            start, source_count, goal = (5, 4, 26) if count <= 9 else (10, 9, 27)
            prior = artifact_load(root, source_count)
            rows = [r for r in originals if start <= r["index"] <= count]
            task = dict(goal=goal, current_steps=[dict(body_utf8=public_raw[i-1].decode(), body_sha256=sha(public_raw[i-1]))
                for i in range(start, count+1)], read_intents=[r["read_intent"] for r in rows if r["read_intent"] is not None])
        else:
            source_count = count
            if mode == "continue":
                prior = artifact_load(root, 4 if count == 9 else 9)
            elif mode == "restore":
                prior = artifact_load(root, 14)
        expected = child_request(root, plan, payload["operation_id"], mode, source_count, prior, task)
        source_manifest = [dict(source_id=json.loads(e["body_utf8"])["source_id"], body_sha256=e["body_sha256"],
            bytes=len(e["body_utf8"].encode())) for e in payload["sources"]]
        task_manifest = [] if task is None else [dict(source_id=json.loads(e["body_utf8"])["source_id"],
            body_sha256=e["body_sha256"], bytes=len(e["body_utf8"].encode())) for e in task["current_steps"]]
        input_gates.append(canonical(payload) == canonical(expected) and private not in payload_raw
            and b'"environment_commitment"' not in payload_raw and b'"world.sqlite"' not in payload_raw
            and output["request_sha256"] == sha(payload_raw) and stdout == (canonical(output)+"\n").encode()
            and output["actual_source_read_manifest"] == source_manifest and output["actual_task_read_manifest"] == task_manifest)
    with store.connect(root / "world.sqlite", "ro") as db:
        journal = list(db.execute("SELECT sequence,raw_utf8,raw_sha256,response FROM exposures_v2 ORDER BY sequence"))
    row_joins = []
    for attempt, response, row in zip(originals, returned, journal, strict=True):
        row_joins.append(attempt["index"] == response["index"] == row[0]
            and row[1] == attempt["raw_request_utf8"] and row[2] == attempt["raw_request_sha256"]
            and row[3] == canonical(response["response"]))
    artifacts = [artifact_load(root, count) for count in (4, 9, 14)]
    states = [value["checkpoint"] for value in artifacts]
    results = [json.loads((root / f"worker-{n:02}" / "RESULT.json").read_bytes()) for n in (1, 2, 3)]
    final = store.owner_snapshot(root / "world.sqlite")
    modes = {mode: sum(o["mode"] == mode for o in outputs) for mode in ("fit", "decide", "continue", "restore")}
    outcomes = [v["observation"]["outcome"] for v in public]
    validate_copy(root / "public-code", plan["identity"]["public_child_identity"])
    gates = dict(all_actual_fourteen_attempts_returns_and_journal=len(originals) == len(returned) == len(journal) == 14 and all(row_joins),
        all_public_bodies_new_and_resolved=len(public) == 14 and all(v["observation"]["resolution"] == "new" for v in public),
        exactly_three_completed_owner_processes=len(owners) == 3 and all(p["response_status"] == "COMPLETED" for p in owners),
        fourteen_completed_public_children=len(records) == 14 and all(p["response_status"] == "COMPLETED" for p in records),
        actual_modes=modes == {"fit": 1, "decide": 10, "continue": 2, "restore": 1},
        complete_exact_public_child_inputs=bool(input_gates) and all(input_gates),
        all_four_actual_probes=[o.get("staged_value") for o in outcomes[:4]] == [12, 10, 22, -11],
        probes_rolled_back=all(not r["response"]["object_state_changed_this_call"] for r in returned[:4]),
        actual_memory_retains_four_nine_fourteen=[len(s["sources"]) for s in states] == [4, 9, 14]
            and [s["derived"]["exposure_body_variants"] for s in states] == [4, 9, 14],
        functional_support_remains_four=all(s["derived"]["functional_facts"] == 4 for s in states),
        same_conditional_function_space=all(s["derived"]["contexts"][0]["compatible_bijections"] == 24 for s in states)
            and all(s["derived"]["contexts"][0]["possibilities"] == states[0]["derived"]["contexts"][0]["possibilities"] for s in states),
        final_state_has_every_public_body=set(states[-1]["sources"]) == {raw.decode() for raw in public_raw},
        task_one_uses_new_fit=results[1]["input_artifact_sha256"] == results[0]["output_artifact_sha256"],
        task_two_uses_retained_next_artifact=results[2]["input_artifact_sha256"] == results[1]["output_artifact_sha256"],
        final_restore_exact_bytes=results[2]["restored_artifact_sha256"] == results[2]["output_artifact_sha256"],
        distinct_current_task_reads=outcomes[4] == dict(status="OBSERVED", value=13, version=0, stage_revision=0, staged_value=None, staged_base=None)
            and outcomes[9] == dict(status="OBSERVED", value=26, version=1, stage_revision=2, staged_value=None, staged_base=None),
        both_actual_goal_stops=all(r["final_decision"] == "OBSERVED_GOAL_STOP" and r["actual_task_steps"] == 5 for r in results[1:]),
        independent_final_goal_reads=outcomes[8] == dict(status="OBSERVED", value=26, version=1, stage_revision=2, staged_value=None, staged_base=None)
            and outcomes[13] == dict(status="OBSERVED", value=27, version=2, stage_revision=4, staged_value=None, staged_base=None),
        durable_full_history=(final["requests"], final["exposures"], final["quarantined"]) == (14, 14, 0),
        final_actual_world=final["world"] == [dict(object_key="a", value=27, version=2, stage_revision=4, staged_value=None, staged_base=None)])
    details = dict(public_processes=records, public_child_modes=modes, public_source_body_copies=sum(len(o["actual_source_read_manifest"]) for o in outputs),
        prior_source_copies=sum(o["prior_source_copies"] for o in outputs), current_task_body_copies=sum(len(o["actual_task_read_manifest"]) for o in outputs),
        arithmetic_function_evaluations=sum(o["arithmetic_function_evaluations"] for o in outputs),
        enumeration_nodes=sum(o["enumeration_nodes"] for o in outputs),
        public_child_subtotal_cpu_seconds=sum(r["cpu_seconds"] for r in records),
        public_child_internal_cpu_seconds=sum(o["process_cpu_seconds"] for o in outputs),
        actual_handler_cpu_ns=sum(r["handler_cpu_ns"] for r in returned), actual_owner_results=results, final=final)
    return gates, details
