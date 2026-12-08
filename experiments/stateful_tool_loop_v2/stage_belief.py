"""Versioned extension of the existing exact public learner; no owner access."""

from collections import Counter

from .belief import SCHEMA as LEGACY_SCHEMA, checkpoint as probe_checkpoint, possibilities, restore as probe_restore
from .common import I64_MAX, canonical, fields, integer, nonce, sha
from .exposure import parse


SCHEMA = "hepta.public-tool-conditional-memory.v3"
WINDOW = "hepta.public-stage-read-window.v1"
RULE = "hepta.exact-probe-and-bound-stage-learning.v1"


def _window(value):
    fields(value, ("schema", "public_body_sha256"))
    pins = value["public_body_sha256"]
    if value["schema"] != WINDOW or type(pins) is not list or len(pins) != 3:
        raise ValueError("one ordered distinct pre-read/stage/post-read public window required")
    for pin in pins:
        nonce(pin)
    if len(set(pins)) != 3:
        raise ValueError("one window cannot repeat a public body")
    return canonical(value)


def _relation(values, pins, quarantined, ambiguous):
    before, stage, after = values
    for value in values:
        key = (value["context"]["context_id"], value["world_id"], value["request"]["request_id"])
        if key in quarantined or value["source_id"] in ambiguous:
            raise ValueError("source_or_request_quarantined")
        if any(value[key] != before[key] for key in ("context", "world_id", "episode_id")):
            raise ValueError("window_crosses_context_revision_world_or_episode")
        if value["observation"]["resolution"] != "new":
            raise ValueError("replay_rejection_or_unknown_is_not_a_new_stage_window")
    if len({v["source_id"] for v in values}) != 3 or len({v["request"]["request_id"] for v in values}) != 3:
        raise ValueError("distinct_source_and_request_identities_required")
    if [v["request"]["operation"] for v in values] != ["read", "stage", "read"]:
        raise ValueError("read_stage_read_operations_required")
    pre, ack, post = [v["observation"]["outcome"] for v in values]
    args = stage["request"]["arguments"]
    if pre["status"] != "OBSERVED" or pre["staged_value"] is not None or pre["staged_base"] is not None:
        raise ValueError("clean_observed_pre_read_required")
    x, v, r = pre["value"], pre["version"], pre["stage_revision"]
    integer(x)
    if r >= I64_MAX or args["token"] not in before["context"]["tokens"]:
        raise ValueError("registered_token_and_stage_successor_required")
    if (any(value["request"]["arguments"]["object_key"] != args["object_key"] for value in (before, after))
            or args["expected_version"] != v or args["expected_stage_revision"] != r
            or ack != dict(status="ACCEPTED", version=v, stage_revision=r+1)):
        raise ValueError("object_both_cas_counters_and_stage_ack_must_agree")
    if post.get("staged_value") is None or post != dict(status="OBSERVED", value=x, version=v,
            stage_revision=r+1, staged_value=post["staged_value"], staged_base=v):
        raise ValueError("exact_original_input_and_successor_staged_read_required")
    return dict(source_id=stage["source_id"], body_sha256=pins[1], world_id=stage["world_id"],
        request_id=stage["request"]["request_id"], token=args["token"], input=x, actual_value=post["staged_value"],
        evidence_kind="stage_read_window", window_public_body_sha256=list(pins))


def checkpoint(raw_sources, stage_windows):
    if type(stage_windows) is not list or len(stage_windows) > 128:
        raise ValueError("bounded complete stage window list required")
    encoded = [_window(value) for value in stage_windows]
    if len(set(encoded)) != len(encoded):
        raise ValueError("duplicate window cannot become another observation")
    windows = [dict(schema=WINDOW, public_body_sha256=list(value["public_body_sha256"]))
        for value in sorted(stage_windows, key=lambda value: tuple(value["public_body_sha256"]))]
    base = probe_checkpoint(raw_sources)
    by_sha = {sha(raw.encode("ascii")): parse(raw.encode("ascii")) for raw in base["sources"]}
    if len(by_sha) != len(base["sources"]):
        raise ValueError("distinct source bytes share one digest")
    if any(pin not in by_sha for window in windows for pin in window["public_body_sha256"]):
        raise ValueError("window digest cannot replace a complete original public source")
    derived = base["derived"]
    quarantined = {(q["context_id"], q["world_id"], q["request_id"]) for q in derived["quarantined_requests"]}
    ambiguous = set(derived["ambiguous_source_ids"])
    stage_counts = Counter(w["public_body_sha256"][1] for w in windows)
    additions, rejected = {}, []
    for window in windows:
        pins = window["public_body_sha256"]
        try:
            if stage_counts[pins[1]] != 1:
                raise ValueError("multiple_windows_for_one_stage_source")
            values = [by_sha[pin] for pin in pins]
            fact = _relation(values, pins, quarantined, ambiguous)
            additions.setdefault(values[0]["context"]["context_id"], []).append(fact)
        except ValueError as error:
            rejected.append(dict(window=window, reason=str(error)))
    probe_count, arithmetic, nodes = derived["functional_facts"], derived["arithmetic_function_evaluations"], derived["enumeration_nodes"]
    failed = []
    for belief in derived["contexts"]:
        support = [dict(fact, evidence_kind="probe") for fact in belief["support"]]
        extra = additions.get(belief["context"]["context_id"], [])
        support += extra
        support.sort(key=lambda fact: (fact["source_id"], fact["evidence_kind"], fact["body_sha256"]))
        if extra:
            recomputed = possibilities(belief["context"]["tokens"], support)
            arithmetic += recomputed["arithmetic_function_evaluations"]
            nodes += recomputed["enumeration_nodes"]
            belief.update(recomputed)
        belief["support"] = support
        belief["identified_token_mappings"] = sum(len(v) == 1 for v in belief["possibilities"].values())
        if not belief["compatible_bijections"]:
            failed.append(dict(context_id=belief["context"]["context_id"], revision=belief["context"]["revision"]))
    stage_count = sum(map(len, additions.values()))
    derived.update(derivation_profile=RULE, functional_probe_facts=probe_count, functional_stage_facts=stage_count,
        functional_facts=probe_count+stage_count, stage_window_records=len(windows), rejected_stage_windows=rejected,
        failed_contexts=failed, status="INCONSISTENT_UNKNOWN" if failed else "CONDITIONAL_COMPATIBLE",
        arithmetic_function_evaluations=arithmetic, enumeration_nodes=nodes,
        statement_scope="conditional exact mappings from full public probe and externally owner-bound stage-window sources; no custody or permission granted")
    return dict(schema=SCHEMA, sources=base["sources"], stage_windows=windows, derived=derived)


def restore(saved):
    fields(saved, ("schema", "sources", "stage_windows", "derived"))
    if saved["schema"] != SCHEMA or type(saved["sources"]) is not list or any(type(s) is not str for s in saved["sources"]):
        raise ValueError("complete versioned public checkpoint required")
    sources = [raw.encode("ascii") for raw in saved["sources"]]
    rebuilt = checkpoint(sources, saved["stage_windows"])
    if canonical(rebuilt) != canonical(saved):
        raise ValueError("complete original sources, stage windows or exact derived state changed")
    return sources, rebuilt["stage_windows"]


def update(prior, raw_sources, stage_windows):
    """Append facts or explicitly migrate a fully recomputed legacy checkpoint."""
    if type(prior) is not dict or type(raw_sources) is not list or type(stage_windows) is not list:
        raise ValueError("complete checkpoint and current source/window lists required")
    if prior["schema"] == LEGACY_SCHEMA:
        previous, old_windows = probe_restore(prior), []
    else:
        previous, old_windows = restore(prior)
    if not set(previous) <= set(raw_sources) or not set(map(_window, old_windows)) <= set(map(_window, stage_windows)):
        raise ValueError("append update cannot silently withdraw original sources or windows")
    return checkpoint(raw_sources, stage_windows)
