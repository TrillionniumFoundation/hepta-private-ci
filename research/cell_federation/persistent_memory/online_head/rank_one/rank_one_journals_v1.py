"""Independently qualify complete paired journals and original candidate bytes."""
from pathlib import Path
from fractions import Fraction
import statistics
from rank_one_originals_v1 import K, Q, digest, integer_string, inventory_originals
from rank_one_originals_v1 import need, read_artifact, read_journal, sha

def trace_delta(value):
    need(type(value) is list and len(value) == 6, "six original numerical counters required")
    for row in value:
        need(type(row) is list and len(row) == 3
             and all(type(v) is int and v >= 0 for v in row)
             and row[0] == row[1] and row[2] == 0, "paired trace contains a refused call")
    return value

def qualify_arm(root, control, repetition, arm, h, n):
    name = arm["arm"]
    need(name in ("fresh","cached") and arm["repetition"] == repetition, "arm identity differs")
    cached = name == "cached"
    directory = root / control / f"rep-{repetition}-{name}"
    saved = arm["saved"]
    need(saved["persisted"] is True and saved["complete"] is True
         and saved["directory"] == str(directory), "complete original journal not bound")
    rows, journal_record = read_journal(directory / "ORIGINAL.jsonl")
    need(saved["journal_records"] == len(rows), "journal final record count differs")
    cursor = 0
    def take(stage, prefix=None):
        nonlocal cursor
        need(cursor < len(rows), "journal ended before registered operation")
        event = rows[cursor]
        cursor += 1
        need(event["stage"] == stage, "unexpected original journal stage: " + event["stage"])
        value = event["actual"]
        if prefix is not None:
            need(value["prefix"] == prefix, "journal prefix differs")
        return value
    begin = take("arm_begin")
    need(begin["control"] == control and begin["repetition"] == repetition
         and begin["cached"] is cached and type(begin["process_id"]) is int
         and begin["process_id"] > 0, "original arm begin differs")
    need(len(arm["steps"]) == n, "registered prefix count differs")
    raw_candidates, observations, paths = [], [], [str(directory / "ORIGINAL.jsonl")]
    actual_predictions = 0
    epoch = None
    for prefix, step in enumerate(arm["steps"], 1):
        need(step["prefix"] == prefix, "result-frame prefix differs")
        observed = take("observe_request", prefix)
        index = prefix-1
        inputs = [Q if j == index else 0 for j in range(h)]
        targets = [12*Q if (index+o) % 2 == 0 else -12*Q for o in range(K)]
        identity_prefix = b"hepta.rank-one.paired-controls.v1:"
        need(observed["row_identity"] == sha(identity_prefix + index.to_bytes(8,"little"))
             and observed["source_binding"] == sha(identity_prefix + b"row-source:" + index.to_bytes(8,"little"))
             and observed["input_q12"] == inputs and observed["target_logits_q24"] == targets
             and observed["weight"] == 1 and observed["expected_revision"] == index,
             "original fixed observation differs")
        current_epoch = digest(observed["expected_epoch"])
        if epoch is None:
            epoch = current_epoch
        need(current_epoch == epoch, "epoch changes within paired arm")
        observations.append(observed)
        mutation = take("observe_return", prefix)
        integer_string(mutation["actual_call_wall_ns"])
        need(type(mutation["actual"]) is dict and set(mutation["actual"]) == {"Ok"},
             "registered observation did not return Ok")
        kind, detail = mutation["actual"]["Ok"]
        need(kind == "Applied" and detail == step["cached_mutation"], "actual mutation record differs")
        if cached:
            need(detail["factor_updated"] is True and detail["diagonal_steps"] == h+1
                 and detail["off_diagonal_steps"] == (h+1)*h//2, "rank-one operation counts differ")
        else:
            need(detail is None and step["actual_factor_identity"] is None, "fresh arm has cache data")
        proposal = take("proposal_request", prefix)
        need(type(proposal["request"]) is str and proposal["request"], "proposal request absent")
        returned = take("candidate_return_observed", prefix)
        persisted = take("candidate_persisted", prefix)
        need(persisted == step["candidate_original"], "journal and frame original binding differ")
        path = directory / f"step-{prefix:03}.hmcell3"
        raw, predictions = read_artifact(path,persisted,h,prefix,step)
        need(returned["bytes"] == len(raw) and returned["artifact_digest"] == sha(raw),
             "actual candidate return differs")
        paths.append(str(path))
        raw_candidates.append(raw)
        receipt = take("candidate_receipt", prefix)
        integer_string(receipt["actual_call_wall_ns"])
        need(type(receipt["receipt"]) is str and receipt["receipt"], "original receipt absent")
        digest(step["request"])
        if cached:
            digest(step["actual_factor_identity"])
            need(integer_string(step["factor_wall_ns"]) == 0, "cached proposal rebuilt factor")
        for query_index, prediction in enumerate(predictions):
            query = f"seen-{query_index}" if query_index < prefix else "zero"
            query_input = [Q if j == query_index else 0 for j in range(h)] if query_index < prefix else [0]*h
            requested = take("prediction_request",prefix)
            need(requested["query"] == query and requested["candidate"] == sha(raw)
                 and requested["input_q12"] == query_input, "actual prediction request differs")
            returned_prediction = take("prediction_return",prefix)
            need(returned_prediction["query"] == query
                 and returned_prediction["logits_q24"] == prediction,
                 "actual raw prediction return differs")
            integer_string(returned_prediction["actual_call_wall_ns"])
            actual_predictions += 1
        need(take("prefix_complete",prefix) == step, "journal/frame completed prefix differs")
    need(take("arm_complete") == {"all_registered_prefixes_completed":True},
         "original completion record differs")
    need(cursor == len(rows), "extra original journal tail")
    original_counts = trace_delta(arm["trace_delta"])
    expected_rank = [[1,1,0],[1,1,0],[n,n,0]] if cached else [[0,0,0],[n,n,0],[0,0,0]]
    need(arm["rank_trace_delta"] == expected_rank, "original rank-one counters differ")
    outer_ns = integer_string(arm["outer_arm_call_wall_ns"],positive=True)
    inner_ns = integer_string(arm["arm_through_persistence_wall_ns"],positive=True)
    need(outer_ns >= inner_ns >= journal_record["last_record_elapsed_wall_ns"],
         "nested recorded wall-time boundaries differ")
    need(arm["phase_scopes_not_additive_with_total"] is True, "cost nesting annotation absent")
    need(original_counts[3][0] == actual_predictions, "full_predict trace and actual journal calls differ")
    return {"directory":str(directory), "journal":journal_record, "outer_arm_call_wall_ns":outer_ns,
            "actual_candidate_predictions":actual_predictions, "paths":paths,
            "observations":observations, "candidate_bytes":raw_candidates,
            "trace_delta":original_counts, "rank_trace_delta":arm["rank_trace_delta"]}

def verify_pairs(root, completed, protocol):
    root = Path(root)
    inventory = inventory_originals(root)
    need(inventory["exists"], "required original evidence root absent")
    frames = {row["value"]["control"]:row["value"] for row in completed}
    definitions = [row for row in protocol["controls"] if "paired_repetitions" in row]
    need(len(definitions) == 4, "four prospective paired workloads required")
    used, results, journals, candidate_count, prediction_count = set(), [], 0, 0, 0
    for definition in definitions:
        control, h, n = definition["id"], definition["hidden"], definition["rows_per_arm"]
        actual = frames[control]["actual"]
        need((actual["input_dimension"],actual["hidden"],actual["outputs"],
              actual["positive_rows_per_arm"],actual["paired_repetitions"]) == (h,h,K,n,4),
             "result dimensions or finite repetition roster differs")
        need(actual["paired_prefix_proposals"] == 8*n and actual["serving_adoptions"] == 0
             and actual["bp_training_runs"] == 0 and actual["prior_experiments_replayed"] is False,
             "paired scope differs")
        pairs = actual["pairs"]
        need(len(pairs) == 4, "four original paired repetitions required")
        ratios, measurements = [], []
        for repetition, pair in enumerate(pairs):
            order = protocol["paired_order"][repetition]
            need(pair["repetition"] == repetition and pair["order"] == order
                 and [arm["arm"] for arm in pair["arms"]] == order
                 and pair["exact_statistics_and_all_integer_artifacts_equal"] is True,
                 "registered pair/order/equality differs")
            readbacks = {}
            originals_by_arm = {arm["arm"]:arm for arm in pair["arms"]}
            for arm in pair["arms"]:
                checked = qualify_arm(root,control,repetition,arm,h,n)
                need(not used.intersection(checked["paths"]), "original file reused by another arm")
                used.update(checked["paths"])
                candidate_count += n
                journals += 1
                prediction_count += checked["actual_candidate_predictions"]
                readbacks[arm["arm"]] = checked
            fresh, cached = readbacks["fresh"], readbacks["cached"]
            need(fresh["observations"] == cached["observations"], "fresh/cached input sources differ")
            need(fresh["candidate_bytes"] == cached["candidate_bytes"], "original full candidates differ")
            need(fresh["trace_delta"] == cached["trace_delta"], "paired original numerical calls differ")
            for a,b in zip(originals_by_arm["fresh"]["steps"],originals_by_arm["cached"]["steps"]):
                need(a["request"] != b["request"], "fresh/cache request identity was reused")
            ratio = Fraction(cached["outer_arm_call_wall_ns"],fresh["outer_arm_call_wall_ns"])
            ratios.append(ratio)
            measurements.append({"repetition":repetition,"order":order,
                "fresh_outer_ns":fresh["outer_arm_call_wall_ns"],
                "cached_outer_ns":cached["outer_arm_call_wall_ns"],
                "cached_over_fresh_exact":str(ratio),
                "journals":[fresh["journal"],cached["journal"]],
                "original_artifacts_equal":True,"original_predictions_equal":True})
        results.append({"control":control,"hidden":h,"rows_per_arm":n,"pairs":measurements,
            "median_paired_cached_over_fresh_exact":str(statistics.median(ratios)),
            "all_four_cached_faster":all(ratio < 1 for ratio in ratios),
            "speedup_required_for_control_pass":False})
    inventory_paths = {str(root / row["path"]) for row in inventory["files"]}
    need(used == inventory_paths, "missing or unregistered original files")
    need(journals == protocol["required_completed_arm_journals"]
         and candidate_count == protocol["required_candidate_originals"], "registered finite totals differ")
    return {"schema":"hepta.memory-rank-one.independent-originals.v1","accepted":True,
            "arm_journals":journals,"candidate_originals":candidate_count,
            "actual_candidate_predictions":prediction_count,"paired_workloads":results,
            "original_files":inventory["files"],"no_model_or_solver_reexecution":True,
            "scope":"finite fixed basis integer controls; outer arm includes original evidence IO",
            "backpropagation_speedup_established":False,"production_or_foundation_model_claim":False}
