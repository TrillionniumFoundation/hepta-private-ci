"""Independent artifact-only causal/loss checker. No observer or native rerun."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import struct

from artifact_checks import actual, check_phase, journal, load, require


def visible_update(rows, packet):
    # Literal frozen four-edge model, deliberately separate from the Rust loop.
    result = [[0]*7 for _ in range(2)]
    edges = ((0, 0, 1, (0, 2048)), (0, 1, 2, (1, -2048)),
             (1, 0, 1, (0, 2048)), (1, 1, 0, (1, -2048)))
    for source, target, event, visible in edges:
        if tuple(packet) != visible:
            continue
        w, vf, mf, sf, vl, ml, sl = rows[source]
        x = packet[1]
        if event == 1:
            row = (w, w, mf+x*(w-vf), sf+x*x*(w-vf), w, x*w, x*x*w)
        elif event == 2:
            row = (w, 0, 0, 0, 0, 0, 0)
        else:
            row = (w, vf, mf, sf, vl, ml, sl)
        result[target] = [a+b for a, b in zip(result[target], row)]
    return result


def check_planner(path, previous, rows, packet, index):
    observation = load(path / "H12_OBSERVATION.json")
    buffers = tuple(bytes.fromhex(value) for value in observation["buffers"])
    require(tuple(map(len, buffers)) == (432, 96, 0), "complete H12 buffers")
    source, output = struct.unpack("<54Q", buffers[0]), struct.unpack("<12Q", buffers[1])
    evidence = json.loads(observation["public_evidence_json"])
    response, lease = evidence["response"], evidence["lease"]
    require(response["status"] == "returned" and response["termination_confirmed"] is True
            and response["values"] == [96] and response["generation"] == lease["generation"]
            and response["artifact"] == lease["artifact"], "actual public lease return")
    artifacts = load(path / "ARTIFACT_INDEX.json")
    for buffer, descriptor in zip(buffers, response["buffers"], strict=True):
        reference = descriptor["artifact"]
        stored = artifacts[reference["id"]]
        relative = Path(stored["file"])
        require(not relative.is_absolute() and ".." not in relative.parts, "bounded retained artifact path")
        require(stored["reference"] == reference and (path / relative).read_bytes() == buffer
                and descriptor["sha256"] == reference["sha256"] == sha256(buffer).hexdigest(),
                "complete actual artifact identity")
    state = load(path / "CONSUMER_STATE.json")
    require(state["state"]["termination_confirmed"] is True and state["state"]["release_confirmed"] is True
            and state["state"]["buffers_hex"] == [b.hex() for b in buffers], "confirmed full lifecycle")
    require(state["counts"] == {"acquire_attempts": 1, "acquire_returns": 1, "invoke_attempts": 1,
            "invoke_confirmed_returns": 1, "release_attempts": 1, "release_returns": 1}, "one real lease")
    request = load(path / "REQUEST.json")
    binding = request["binding"]
    require(binding["before"] == previous and binding["stage"] == index
            and binding["packet"] == packet and binding["belief"] == rows
            and binding["source_hex"] == request["source_hex"] == buffers[0].hex(), "complete input/owner/visible binding")
    memory = actual(bytes.fromhex(previous["snapshot"]["checkpoint_hex"]))
    require(source[:8] == (1, 2048, 2-index, 2, 1, 2, 1, 100)
            and source[8:12] == (2048+memory[0], 2048+memory[1], memory[2], 2048+packet[1]),
            "actual input comes from prior real MEM receipt")
    expected_rows = tuple(value for row in rows for value in
                          (row[0], row[1], (1 << 23)+row[2], row[3], row[4], (1 << 23)+row[5], row[6]))
    require(source[16:30] == expected_rows, "literal visible filter moments")
    kernel = [0]*24
    for a, b, event, z in ((0, 0, 1, 0), (0, 1, 2, 1), (1, 0, 1, 0), (1, 1, 0, 1)):
        kernel[((a*2+b)*3+event)*2+z] = 1
    require(source[12:16] == (0, 4096, 1, 0) and source[30:] == tuple(kernel), "frozen passive future kernel")
    mass = sum(row[0] for row in rows)
    require(output[5] == 10*2048**2*100*4**(2-index) and output[6:] == (mass, 1, 2-index, 2, 2, 1)
            and all(n < 2**60 for n in output[2:5]), "H12 value denominator/domain")
    choice = min(range(3), key=lambda a: output[2+a])
    require(output[0] == 1 and observation["core_status"] == 96
            and output[1] == observation["action"] == choice, "true output selection")
    reply = load(path / "BOUND_REPLY.json")
    require(reply["action"] == choice and reply["binding"] == binding and reply["output_hex"] == buffers[1].hex(),
            "complete bridge reply bound to true output")
    return choice


def check(root, protocol, private_path):
    totals = {"H12": 0, "MEM_raw": 0, "MEM_parent_confirmed": 0, "clock_probes": 0}
    summaries = []
    for case in protocol["roster"]:
        run = root / "episodes" / case["name"]
        process = load(root / "commands" / (case["name"] + ".live.json"))
        require(process["returncode"] == case["expected_exit"] and process["timed_out"] is False, "real episode process exit")
        result, final = load(run / "RESULT.json"), load(run / "FINAL_STATE.json")
        require(result["status"] == ("PASS" if case["expected_exit"] == 0 else "FAIL"), "recorded failure retained")
        require((final["pending"] != "None") == case["pending"], "pending boundary")
        cold = load(run / "COLD_RESULT.json")
        require(cold["status"] == "PASS" and cold["state"] == final and cold["new_native_calls"] == 0, "real cold owner replay")
        require(load(root / "commands" / (case["name"] + ".cold.json"))["returncode"] == 0, "cold process exit")
        calls = {"H12": 0, "MEM_raw": 0, "MEM_parent_confirmed": 0, "clock_probes": 0}
        for request in run.rglob("REQUEST.json"):
            termination = load(request.parent / "TERMINATION.json")
            require(termination["leader_waited"] is True and termination["active_group_members"] == [], "task-owned child terminated")
            if request.parent.name == "clock":
                sample, mapping = load(request.parent / "STDOUT.raw"), load(request.parent / "DEADLINE.json")
                require(sample["native_calls"] == 0 and sample["epoch"] == mapping["epoch"]
                        and mapping["wire_ns"] == sample["monotonic_ns"]+mapping["budget_ns"]-mapping["elapsed_at_mapping_ns"],
                        "original monotonic mapping, no renewal")
                calls["clock_probes"] += 1
        setup = check_phase(run / "setup")
        require(setup["raw_calls"] == 2 and setup["actual"] == (0, 0, 0), "real empty-state setup HOLD")
        previous, rows = setup["witnessed"], [[1, 0, 0, 0, 0, 0, 0], [0]*7]
        calls["MEM_raw"] += setup["raw_calls"]
        calls["MEM_parent_confirmed"] += load(run / "setup/MEM_COST.json")["host_confirmed_returns"]
        committed = 0
        for index, packet in enumerate(((0, 2048), (0, 2048), (1, -2048))):
            phase = run / f"stage-{index}"
            if not phase.exists():
                break
            rows = visible_update(rows, packet)
            choice = check_planner(phase / "planner", previous, rows, list(packet), index)
            calls["H12"] += 1
            if (phase / "MEM_INPUT.json").exists():
                consumption, mem_input = load(phase / "CONSUMPTION.json"), load(phase / "MEM_INPUT.json")
                require(consumption["selected_action"] == mem_input["action_tag"] == choice
                        and mem_input["value_q24"] == (packet[1]*8192 if choice == 1 else 0)
                        and mem_input["snapshot"] == previous["snapshot"], "H12 output causally consumed by actual admission")
                checked = check_phase(phase)
                calls["MEM_raw"] += checked["raw_calls"]
                calls["MEM_parent_confirmed"] += load(phase / "MEM_COST.json")["host_confirmed_returns"]
                if checked["committed"]:
                    previous = checked["witnessed"]
                    committed += 1
            else:
                require(case["name"] in ("stale_owner", "timeout_planner"), "no unexplained missed admission")
        require({k: calls[k] for k in ("H12", "MEM_raw", "MEM_parent_confirmed")} ==
                {k: case[k] for k in ("H12", "MEM_raw", "MEM_parent_confirmed")}
                and committed == case["committed_stages"], "frozen actual call counts, not planned imputation")
        expected_final = previous["snapshot"]
        if case["name"] == "stale_owner":
            empty = b"HPTAMP01" + bytes(16) + b"".join(struct.pack("<8Qi", 1, 1, generation, 1, 0, 0, 0, 0, 0)
                                                        for generation in (7, 9))
            expected_final = {**expected_final, "writer_epoch": 2, "revision": expected_final["revision"]+1,
                              "frontier": sha256(b"declared-stale-owner-fault").hexdigest(), "checkpoint_hex": empty.hex()}
        require(final["snapshot"] == expected_final, "only completed original commits or the declared reset change actual state")
        history, _ = journal((run / "journal").read_bytes())
        require(len(history) == 2+2*committed+int(case["pending"])+int(case["name"] == "stale_owner"), "complete final history length")
        if case["name"] == "timeout_mem":
            require((run / "stage-0/mem-00/DELAY_AFTER_NATIVE.json").is_file()
                    and load(run / "stage-0/mem-00/TERMINATION.json")["forced"] is not None, "actual withheld native reply / unknown parent result")
        if case["name"] == "timeout_planner":
            require((run / "stage-0/planner/DELAY_AFTER_RESULT.json").is_file()
                    and load(run / "stage-0/planner/TERMINATION.json")["forced"] is not None, "actual withheld planner result")
        for key in totals:
            totals[key] += calls[key]
        summaries.append({"name": case["name"], **calls, "committed_stages": committed, "pending": case["pending"]})
    # This is the first semantic decode of hidden truth by the evaluation path.
    sealed = load(root / "episodes/positive/ACTIONS_SEALED.json")
    require(sealed["all_three_stages_completed_before_scoring"] is True, "actions sealed before evaluation")
    evaluation = load(private_path)
    actions = [row["action"] for row in sealed["actions"]]
    require(actions == evaluation["expected_actions"], "predeclared functional positive case")
    ideal, losses = (0, 0, 0), []
    for index, (entry, event, payload) in enumerate(zip(sealed["actions"], evaluation["events"], (2048, 2048, -2048), strict=True)):
        if event == 1:
            ideal = (ideal[0] if ideal[2] else payload, payload, 1)
        elif event == 2:
            ideal = (0, 0, 0)
        else:
            require(event == 0, "frozen hidden event domain")
        receipt = entry["receipt"]
        memory = actual(bytes.fromhex(receipt["after"]["checkpoint_hex"]))
        error = sum(Fraction(memory[i]-ideal[i], 2048)**2 for i in (0, 1))/10 + Fraction(2*(memory[2]-ideal[2])**2, 10)
        loss = error + Fraction(receipt["native_calls"], 500)
        losses.append({"stage": index, "memory_error": str(error), "actual_MEM_calls": receipt["native_calls"],
                       "loss": str(loss), "discounted_loss": str(Fraction(1, 2)**index*loss)})
    objective = sum(Fraction(row["discounted_loss"]) for row in losses)
    require(totals == {"H12": 8, "MEM_raw": 30, "MEM_parent_confirmed": 29, "clock_probes": 6}, "complete aggregate calls")
    return {"status": "PASS", "episodes": summaries, "actual_counts": totals,
            "positive_actions": actions, "positive_losses": losses, "positive_discounted_objective": str(objective),
            "setup_MEM_calls_excluded_from_three_stage_objective": 2, "unknown_parent_response_not_redispatched": True,
            "no_new_native_or_planner_execution_by_checker": True, "general_policy_advantage": False}
