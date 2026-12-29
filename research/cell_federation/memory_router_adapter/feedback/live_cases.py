"""Registered live feedback trajectory and two publication failure controls."""
from dataclasses import asdict
from fractions import Fraction as F
from unittest import mock

from . import gain
from .live_views import owner_view
from .owner_records import CENTER
from ..io_bound import publish_json
from ..records import digest, require


def _transition_check(control, history, previous, result):
    k = len(history)-1
    ages = (tuple(min(k, (k+r)%3) for r in range(8)),
            tuple(min(k, (2*k+r+1)%3) for r in range(8)),
            tuple(min(k, (k+2*r+2)%3) for r in range(8)))
    indices = tuple(tuple(k-age for age in row) for row in ages)
    states = tuple(tuple(history[row[r]][r] for r in range(8)) for row in indices)
    fields = ("value", "feature", "memory")
    require(result["index"] == k and result["prestate"] == history[k]
            and result["full_map"] == previous.full_map_identity
            and result["context"] == previous.identity, "live_exact_old_full_map")
    for name, selected, state in zip(fields, indices, states, strict=True):
        require(result[name+"_indices"] == selected and result[name+"_state"] == state,
                "live_independent_"+name+"_history_read")
    query_words = tuple((2*x-gain.Q+2048)//4096 for x in states[2])
    query = b"".join(word.to_bytes(2, "little", signed=True) for word in query_words)
    current = control.owner.snapshot().context
    with control.owner._lock:
        origin = control.owner._origins[result["feedback"]["identity"]]
        latest = control.owner._live.latest
    require(origin.endpoint.query == query and result["memory_query_words"] == query_words
            and result["memory_query_sha256"] == digest(query)
            and current.full_map_identity == previous.full_map_identity,
            "live_actual_Rust_input_and_fixed_function")
    drives = tuple(F(3*a+b, 4*gain.Q) for a, b in zip(
        previous.anchor.drive_q24, origin.drive_q24, strict=True))
    require(result["coupled_drives"] == drives, "live_exact_actual_anchor_mixture")
    cells = tuple(range((k % 2)*2, (k % 2+1)*2))
    updated = list(history[-1])
    for slot, (cell, block) in enumerate(zip(cells, result["blocks"], strict=True)):
        item, request = latest[cell], block["request"]
        require(item.pair_request is request and request.slot == slot
                and request.cell == cell and request.updated_cells == cells
                and request.prestate == history[-1] and request.value_state == states[0]
                and request.feature_state == states[1] and item.memory_state == states[2]
                and item.encoded_query == query and item.feedback is origin
                and request.coefficients == gain.LOCAL_COEFFICIENTS[cell]
                and item.full_map_identity == previous.full_map_identity
                and item.pair_response.identity == block["response"],
                "live_actual_materialized_pair_chain")
        require(control.workers[slot].owns_response(control.owner._worker_tokens[slot],
                    request, item.pair_response), "live_owned_actual_pair_response")
        updated[2*cell:2*cell+2] = item.pair_response.result
    require(tuple(updated) == result["state"] == current.state
            and current.transition == k+1, "live_one_atomic_two_cell_publication")
    return origin


def L01(control):
    contexts = []
    prior_claims, prior_attempts, prior_sequence = (), (), -1
    for number, item in enumerate(control.case["context_queries"]):
        snapshot = control.enter(item["label"], adopt=number == 0)
        initial = control.capture(item["label"]+"-cold-check")
        require(snapshot.context.state == CENTER and snapshot.context.transition == 0
                and initial["retained_states"] == ((0, CENTER),)
                and initial["latest"] == (None,)*4,
                "live_actual_independent_cold_context")
        require(snapshot.consumed_readouts[:len(prior_claims)] == prior_claims
                and snapshot.readout_attempts[:len(prior_attempts)] == prior_attempts
                and snapshot.context.publication_sequence > prior_sequence,
                "live_global_claims_and_clock_continue")
        history, queries, logits = [CENTER], [], []
        for k in range(60):
            previous = control.owner.snapshot().context
            result = control.action(item["label"]+":"+str(k), control.advance)
            origin = _transition_check(control, history, previous, result)
            history.append(result["state"])
            queries.append(origin.endpoint.query)
            logits.append(origin.raw_logits_q24)
            publish_json(control.root/(item["label"]+"."+str(k).zfill(3)+".transition.json"), result)
        stopped = control.action("close:"+item["label"], lambda:
            control.owner.diagnose(expected=control.owner.snapshot(), close=True))
        proof = stopped["diagnostic"]
        alpha, epsilon = F(111, 128), F(197, 4*gain.Q)
        radius = epsilon/(1-alpha)
        envelope = radius+(F(1, 2)-radius)*alpha**15
        require(proof.local_transition == 60 and proof.coverage_blocks == 15
                and proof.envelope_bound == envelope and envelope <= F(1, 16)
                and proof.envelope_pass and proof.numeric_target_pass
                and proof.residual_available and stopped["closed"] is True,
                "live_fixed_terminal_envelope_and_honest_diagnostic")
        require(len(set(queries)) > 1 and len(set(logits)) > 1,
                "live_actual_feedback_inputs_and_readouts_changed")
        publish_json(control.root/(item["label"]+".closure.json"), stopped)
        final = control.capture(item["label"]+"-closed")
        prior = control.owner.snapshot()
        prior_claims, prior_attempts = prior.consumed_readouts, prior.readout_attempts
        prior_sequence = prior.context.publication_sequence
        contexts.append(dict(label=item["label"], context=prior.context.identity,
            full_map=prior.context.full_map_identity, final_state=history[-1],
            state_transitions=60, actual_feedback_readouts=60, actual_anchor_readouts=1,
            distinct_actual_queries=len(set(queries)), distinct_raw_readouts=len(set(logits)),
            envelope=envelope, residual_bound=proof.residual_bound,
            residual_pass=proof.residual_pass, closed=final["context"]["lifecycle"] == "converged"))
    require(len(control.owner.histories()["closed_contexts"]) == 2
            and contexts[0]["context"] != contexts[1]["context"]
            and contexts[0]["full_map"] != contexts[1]["full_map"],
            "live_two_distinct_cold_context_maps_one_owner")
    return dict(contexts=contexts, exact_fixed_horizon=True, semantic_learning_measured=False)


class SynchronousSecondPairRefusal(RuntimeError):
    pass


def _retained_old_science(before, after):
    require(not before["poisoned"] and after["poisoned"], "live_expected_sticky_poison")
    for field in ("context", "retained_states", "latest", "closed_contexts",
                  "global_publications", "adopted_origin", "consumed_contexts"):
        require(before[field] == after[field], "live_failed_batch_changed:"+field)


def _poison_retry(control):
    before = dict(control.counts)
    control.action("poison_refusal", lambda: control.advance(zero=True),
        expected_type=ValueError, exact_reason="feedback_owner_poisoned")
    require(control.counts == before, "live_poison_refusal_executed_new_work")


def L02(control):
    label = control.case["context_query"]["label"]
    control.enter(label, adopt=True)
    before = control.capture("before-partial")
    calls = []
    def refuse(request, *, token):
        calls.append(request.identity)
        raise SynchronousSecondPairRefusal("registered_second_pair_not_entered")
    with mock.patch.object(control.workers[1], "execute", refuse):
        control.action("partial_batch", lambda: control.advance(zero=True),
            expected_type=SynchronousSecondPairRefusal,
            exact_reason="registered_second_pair_not_entered")
    after = control.capture("after-partial")
    _retained_old_science(before, after)
    require(len(calls) == 1 and len(after["consumed_readouts"]) == 2
            and len(after["readout_attempts"]) == 2
            and len(after["global_origins"]) == 2,
            "live_real_unpublished_feedback_exposure_retained")
    require(control.workers[0].status()["actual_pair_returns"] == 1
            and control.workers[1].status()["actual_pair_requests"] == 0,
            "live_partial_actual_pair_cost")
    _poison_retry(control)
    return dict(expected_refusal=True, published_transitions=0,
        real_unpublished_pair_returns=1, injected_second_slot_requests=calls,
        unconfirmed_backend_execution_claimed=False)


def L03(control):
    label = control.case["context_query"]["label"]
    control.enter(label, adopt=True)
    before = control.capture("before-postpub")
    original, injected = control.owner._record, []
    def fail_return(event, data):
        if event == "feedback_transition_publication_returned":
            injected.append(event)
            raise OSError("registered_after_publication_record_failure")
        return original(event, data)
    with mock.patch.object(control.owner, "_record", fail_return):
        control.action("postpublication_failure", lambda: control.advance(zero=True),
            expected_type=OSError, exact_reason="registered_after_publication_record_failure")
    after = control.capture("after-postpub")
    require(len(injected) == 1 and not before["poisoned"] and after["poisoned"]
            and after["context"]["local_transition"] == 1
            and after["context"]["state"] != before["context"]["state"]
            and len(after["retained_states"]) == 2
            and all(after["latest"][i] is not None for i in (0, 1))
            and all(after["latest"][i] is None for i in (2, 3))
            and after["global_publications"][-1][2] == "transition"
            and after["last_failure"]["state_already_published"] is True,
            "live_postpublication_state_and_clock_not_rolled_back")
    actual = list(CENTER)
    for cell in (0, 1):
        actual[2*cell:2*cell+2] = after["latest"][cell]["result"]
    require(tuple(actual) == after["context"]["state"]
            and len(after["consumed_readouts"]) == 2, "live_postpub_actual_pair_results_retained")
    _poison_retry(control)
    return dict(expected_postpublication_failure=True, published_transition=1,
                real_pair_returns=2, new_state_preserved=True)
