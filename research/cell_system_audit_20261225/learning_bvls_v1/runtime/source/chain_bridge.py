"""Original A2 facts -> existing qualified exact chain ledger.

Only complete raw projections enter these success helpers. Failures stay in the
cost/raw ledger and use the separate explicit failure projection, never this path.
"""
from bindings import require, pinned, decode, SEEDS, unit
from curator_catalog import frozen_sets

def new_chain(initial_facts, catalog_pin, curator, references):
    require(type(initial_facts) is dict and set(initial_facts) == set(SEEDS),
            "all eight actual initial full-head decodes")
    heads = {}
    for seed, facts in initial_facts.items():
        invocation = facts["invocation"]
        require(invocation["seed"] == seed and invocation["profile"] == curator.profile_pin
                and invocation["checkpoint_slot"] == "theta0"
                and facts["head"]["fixed_profile_sha256"] == curator.profile_pin["sha256"],
                "actual seed/profile/theta0 identity")
        heads[seed] = facts["head"]
    sets = frozen_sets(catalog_pin, curator.result_pin, references)
    return references["chain_ledger"].StudyChain(heads, curator.profile_pin["sha256"], sets)

def evaluation(facts, *, curator, chain, arm, seed, generation, stage, references):
    role = "E" if stage.startswith("E_") else "V" + str(generation)
    require(role in ("V1", "V2", "E") and type(facts) is list and facts, "actual complete evaluation")
    expected = chain.sets[role]
    require(len(facts) == (len(expected.ids) + 63) // 64, "all fixed sixty-four-window chunks")
    all_ids, batches, head = [], [], None
    for ordinal, row in enumerate(facts):
        invocation = row["invocation"]
        require(invocation["unit_id"] == unit(arm, seed)
                and invocation["learning_generation"] == generation
                and invocation["phase"] == stage and invocation["ordinal"] == ordinal
                and invocation["mode"] == "owned_chunk"
                and invocation["profile"] == curator.profile_pin, "same original evaluation phase")
        if head is None:
            head = row["head"]
        require(row["head"] == head, "one actual full head across chunks")
        batch = row["chain_batch"]
        ids = [v["id"] for v in batch["predictions"]]
        require(len(ids) == min(64, len(expected.ids) - 64 * ordinal), "complete original chunk extent")
        all_ids.extend(ids)
        batches.append(batch)
    require(tuple(all_ids) == expected.ids, "original full order, no cherry-picking")
    labels = curator.labels_after_predictions(role, all_ids)
    evidence = {"labels": labels, "batches": batches}
    checked_head = references["chain_records"].checked_head(head, chain.profile)
    metric, _ = references["chain_records"].evaluation(evidence, checked_head, expected)
    return {"head": head, "evidence": evidence, "metric": metric}

def close_success(*, chain, arm, seed, generation, parent_evaluation,
                  candidate_evaluation, parent_load, next_use, references):
    """No automatic acceptance, retry, or changed numeric gate."""
    state = chain.state(arm, seed)
    parent = state["heads"][-1].to_json()
    require(parent_evaluation["head"] == parent, "actual previously retained parent validation")
    if generation == 2:
        require(parent_load is not None and parent_load["head"] == parent
                and parent_load["invocation"]["unit_id"] == unit(arm, seed)
                and parent_load["invocation"]["learning_generation"] == 2
                and parent_load["invocation"]["checkpoint_slot"] == "parent_reload",
                "gen2 original full accepted payload reload")
    else:
        require(parent_load is None, "no invented gen1 reload")
    candidate = None
    if arm == "frozen":
        require(candidate_evaluation is None and next_use is None, "frozen does not submit a candidate")
        outcome = "NO_UPDATE"
    else:
        require(candidate_evaluation is not None, "one complete actual candidate validation")
        candidate = candidate_evaluation["head"]
        gate = references["exact_metrics"].numeric_selection(
            parent_evaluation["metric"], candidate_evaluation["metric"])
        if gate["status"] == "NUMERIC_REJECT":
            require(next_use is None, "rejected candidate cannot claim adoption use")
            outcome = "REJECT"
        else:
            require(next_use is not None and next_use["head"] == candidate, "actual candidate next-use required")
            use = next_use["invocation"]
            require(use["unit_id"] == unit(arm, seed) and use["learning_generation"] == generation
                    and use["phase"] == "next_use" and use["checkpoint_slot"] == "selected_next_use"
                    and use["mode"] == "owned_chunk" and len(use["windows"]) == 1,
                    "new ordinary committed candidate use, not reused validation")
            outcome = "ACCEPT"
    record = {
        "outcome": outcome, "parent": parent, "candidate": candidate,
        "parent_load": None if parent_load is None else parent_load["chain_parent_load"],
        "parent_evaluation": parent_evaluation["evidence"],
        "candidate_evaluation": None if candidate_evaluation is None else candidate_evaluation["evidence"],
        "next_use": None if next_use is None else next_use["chain_batch"],
        "failure_receipt_sha256": None, "failure_invocation_id": None, "failure_completion": None,
    }
    event = chain.close_generation(arm, seed, generation, record)
    return {"record": record, "event": event, "runtime_adoption_authority": False}

def release_e(chain, curator, original_coordinator_pin, references):
    raw = pinned(original_coordinator_pin, 65536)
    receipt = decode(raw)
    require(receipt["schema"] == "hepta.learn.har.a4-e-release.v1"
            and receipt["closed_units"] == 56 and receipt["closed_generations"] == 112
            and receipt["chain_events_sha256"] == references["chain_records"].row_digest(chain.events)
            and receipt["profile_sha256"] == chain.profile,
            "original coordinator freezes every terminal selection before release")
    event = chain.release_e(original_coordinator_pin["sha256"])
    curator.bind_unique_e_release(chain, original_coordinator_pin, references)
    return event

def record_e(chain, arm, seed, slot, actual_evaluation):
    # The qualified ledger enforces original retained theta0/adopted1/adopted2
    # identity and unique distinct operations even when two heads have equal bytes.
    return chain.record_e(arm, seed, slot, actual_evaluation["head"], actual_evaluation["evidence"])
