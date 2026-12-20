"""Read real old/new session rows and every complete retained retry."""

import json

from owner_evidence import (
    canonical,
    digest,
    intents,
    partition_digest,
    read,
    require,
    session_record,
)
from owner_process_evidence import process_tuple


def check_serving(
    root,
    case,
    snapshots,
    source_identity,
    candidate_identity,
    admission,
    cold,
    training_set,
):
    target, final = root / case, snapshots["cold"]
    record, prior = cold["cases"][case], admission["cases"][case]
    accepted = prior["branch"] == "ADOPT"
    warm = read(target / "admission/WARM_REQUESTS.json")
    committed, admitted = intents(final), intents(snapshots["admitted"])
    source_expected = set() if accepted else set(training_set)
    candidate_expected = set()
    for name, request in (("old", "before-admission"), ("new", "after-admission")):
        session = session_record(final, request)
        require(
            session == warm[name]["session"] == record["requests"][name]["snapshot"],
            "original request pins survive cold restart",
        )
        if name == "old":
            require(
                session == session_record(snapshots["prepared"], request),
                "old request predates candidate adoption",
            )
        binding = session["bindings"]["pred"]
        expected_identity = (
            candidate_identity if name == "new" and accepted else source_identity
        )
        expected_epoch = int(name == "new" and accepted)
        require(
            binding["identity"] == expected_identity
            and binding["logical_epoch"] == expected_epoch,
            "old/new actual pinned parameter version",
        )
        part = partition_digest(binding["partition"])
        first_key, next_key = (part, "serve:0"), (part, "serve:1")
        first, next_receipt = committed[first_key][2], committed[next_key][2]
        require(
            first == warm[name]["receipt"] == admitted[first_key][2],
            "original warm receipt retained exactly",
        )
        require(
            first_key in admitted and next_key not in admitted,
            "next call occurs after the separate process",
        )
        replay = record["requests"][name]
        require(
            replay["warm_replay"]["receipt"] == first
            and replay["cold_next"]["receipt"] == next_receipt
            and replay["cold_next_replay"]["receipt"] == next_receipt,
            "all full retry receipts match actual SQLite bytes",
        )
        for stage in ("warm_replay", "cold_next_replay"):
            item = replay[stage]
            require(
                item["native_calls_before"] == item["native_calls_after"]
                and item["native_calls_delta"] == 0,
                "retry executes no new native call",
            )
        actual = replay["cold_next"]
        require(
            actual["native_calls_after"] == actual["native_calls_before"] + 1
            and actual["native_calls_delta"] == 1,
            "one new native step after restart",
        )
        clock = binding["execution_binding"]
        timestamp, total_ticks = clock["start_us"], 0
        for i, key in enumerate((first_key, next_key)):
            row = session["payload"]["inputs"]["rows"][i]
            timestamp += row["T"] * 1000
            total_ticks += row["T"]
            raw, payload, receipt = committed[key]
            expected_event = {
                "cursor": i,
                "available_us": timestamp,
                "clock_identity": [
                    clock["contract"][field]
                    for field in ("owner_id", "clock_domain", "boot_id")
                ],
                "values": [v / 4096 for v in row["U"]],
            }
            require(
                payload
                == warm[name]["payloads"][i]
                == {"operation": "observe", "event": expected_event},
                "original clock and timed input survive restart",
            )
            require(
                json.loads(raw["identity"]) == expected_identity
                and receipt["population"]["logical_epoch"] == expected_epoch,
                "serving receipt source epoch",
            )
            require(
                receipt["output"]["step_ticks_q8"] == row["T"]
                and receipt["output"]["elapsed_ticks_q8"] == total_ticks,
                "absolute tick encoding after cold restart",
            )
            state = {
                "schema": "hepta.cell.native-temporal-param-state.v1",
                "identity": digest(expected_identity),
                "execution_binding": clock,
                "available_us": timestamp,
                "elapsed_ticks_q8": total_ticks,
                "cursor": i + 1,
                "state_q24": receipt["output"]["state_q24"],
            }
            require(
                digest(state) == receipt["state_digest"],
                "receipt binds actual next hidden state",
            )
            if i == 1:
                cell = next(row for row in final["cells"] if row["partition"] == part)
                require(
                    cell["state"] == canonical(state) and cell["generation"] == 0,
                    "cold journal applies actual pinned hidden state",
                )
        (candidate_expected if name == "new" and accepted else source_expected).update(
            (first_key, next_key)
        )
    consumed = {
        (row["partition"], row["request"]) for row in final["population_consumed"]
    }
    source_unused = {
        key
        for key, (_, _, receipt) in committed.items()
        if key not in consumed
        and receipt["identity_digest"] == digest(source_identity)
        and receipt["population"]["logical_epoch"] == 0
    }
    candidate_unused = {
        key
        for key, (_, _, receipt) in committed.items()
        if accepted
        and key not in consumed
        and receipt["identity_digest"] == digest(candidate_identity)
        and receipt["population"]["logical_epoch"] == 1
    }
    require(
        source_unused == source_expected and candidate_unused == candidate_expected,
        "independently reconstructed unused exact sets",
    )
    require(
        sorted(map(list, source_unused)) == record["unused_source"]
        and sorted(map(list, candidate_unused)) == record["unused_candidate"],
        "printed unused sets agree with real database",
    )
    management = partition_digest(
        {
            "principal_id": "native-parameter-owner",
            "agent_id": case,
            "cell_id": "pred",
            "run_id": "management",
        }
    )
    manager = next(row for row in final["cells"] if row["partition"] == management)
    active = candidate_identity if accepted else source_identity
    state = json.loads(manager["state"])
    require(
        manager["generation"] == int(accepted)
        and json.loads(manager["identity"]) == active
        and state["state_q24"] == [[0, 0]]
        and state["cursor"] == 0,
        "management adoption resets only its own state",
    )
    candidate_history = [
        row
        for row in final["history"]
        if candidate_identity is not None
        and row["identity"] == digest(candidate_identity)
    ]
    require(
        len(candidate_history) == (2 if accepted else 0),
        "candidate deployed only in accepted management and new request",
    )
    require(
        record["admission_process_id"] == prior["process_id"]
        and record["admission_process_identity"] == prior["process_identity"]
        and record["cold_process_id"] == record["cold_process_identity"]["pid"]
        and process_tuple(record["cold_process_identity"])
        != process_tuple(record["admission_process_identity"]),
        "actual distinct kernel process lifetimes, even if numeric PIDs coincide",
    )
    require(
        record["native_forward_calls"] == 2
        and record["full_replay_count"] == 4
        and prior["native_forward_calls"] == 2,
        "actual serving call/replay counters",
    )
    for rejection in prior["rejections"]:
        require(
            rejection == read(target / "admission" / (rejection["name"] + ".json")),
            "retained complete rejection",
        )
        require(
            rejection["state_before"] == rejection["state_after"]
            and rejection["native_calls_before"]
            == rejection["native_calls_after"]
            == 0,
            "actual rejection preserves all owner state and performs no forward",
        )
    require(
        len(prior["rejections"])
        == (2 if accepted else 3 if candidate_identity is not None else 0),
        "all prescribed rejection branches",
    )
    return {
        "unused_source": len(source_unused),
        "unused_candidate": len(candidate_unused),
        "consumed_training": len(consumed),
        "management_generation": manager["generation"],
        "full_replays": 4,
        "actual_owner_step_receipts": len(committed),
        "retained_rejections": len(prior["rejections"]),
    }
