"""Recomputable conditional v2 state, preserving every admitted or unknown exposure."""

from collections import Counter, defaultdict

from .common import FUNCTIONS, PROFILE, canonical, fields, function_values, sha
from .exposure import parse


SCHEMA = "hepta.public-tool-conditional-memory.v2"


def possibilities(tokens, facts):
    allowed = {token: set(FUNCTIONS) for token in tokens}
    for fact in facts:
        allowed[fact["token"]].intersection_update(
            f for f, y in function_values(fact["input"]).items() if y == fact["actual_value"])
    compatible, nodes, assignment = 0, 0, []
    supported = {token: set() for token in tokens}
    def visit(index, remaining):
        nonlocal compatible, nodes
        nodes += 1
        if index == len(tokens):
            compatible += 1
            for token, function in zip(tokens, assignment, strict=True):
                supported[token].add(function)
            return
        for function in sorted(remaining & allowed[tokens[index]]):
            assignment.append(function)
            visit(index+1, remaining - {function})
            assignment.pop()
    visit(0, set(FUNCTIONS))
    return dict(status="CONDITIONAL_COMPATIBLE" if compatible else "INCONSISTENT_UNKNOWN",
        compatible_bijections=compatible, possibilities={t: sorted(supported[t]) for t in tokens},
        arithmetic_function_evaluations=8*len(facts), enumeration_nodes=nodes)


def checkpoint(raw_sources):
    if type(raw_sources) is not list or len(raw_sources) > 256:
        raise ValueError("bounded complete public source list required")
    unique = {raw: parse(raw) for raw in raw_sources}
    records = sorted(unique.items(), key=lambda pair: (pair[1]["source_id"], pair[0]))
    contexts, variants, requests = {}, defaultdict(list), defaultdict(list)
    for raw, value in records:
        context, observation = value["context"], value["observation"]
        key = context["context_id"]
        if key in contexts and contexts[key] != context:
            raise ValueError("one context cannot denote incompatible public metadata")
        contexts[key] = context
        variants[value["source_id"]].append((raw, value))
        if observation["resolution"] != "scope_rejected":
            requests[(key, value["world_id"], value["request"]["request_id"])].append((raw, value))
    if len(contexts) > 16:
        raise ValueError("bounded declared contexts required")
    ambiguous = {key for key, rows in variants.items() if len(rows) != 1}
    quarantined, facts = [], defaultdict(list)
    for key, rows in sorted(requests.items()):
        values = [value for _, value in rows]
        observations = [value["observation"] for value in values]
        reasons = []
        if any(value["source_id"] in ambiguous for value in values):
            reasons.append("source_identity_has_different_bytes")
        if len({canonical(value["request"]) for value in values}) != 1:
            reasons.append("request_identity_has_different_semantics")
        if any(o["resolution"] in ("conflicted", "quarantined") for o in observations):
            reasons.append("observed_request_quarantine")
        if sum(o["resolution"] == "new" for o in observations) > 1:
            reasons.append("multiple_new_resolutions_for_one_request")
        resolved = [o for o in observations if o["resolution"] in ("new", "replayed")]
        if len({canonical(o["outcome"]) for o in resolved}) > 1:
            reasons.append("inconsistent_original_and_replayed_outcomes")
        if reasons:
            quarantined.append(dict(context_id=key[0], world_id=key[1], request_id=key[2], reasons=reasons))
            continue
        for raw, value in rows:
            request, observation = value["request"], value["observation"]
            if observation["resolution"] == "new" and request["operation"] == "probe" and observation["outcome"]["status"] == "OBSERVED":
                facts[key[0]].append(dict(source_id=value["source_id"], body_sha256=sha(raw),
                    world_id=key[1], request_id=key[2], token=request["arguments"]["token"],
                    input=request["arguments"]["input"], actual_value=observation["outcome"]["staged_value"]))
    beliefs = []
    for key, context in sorted(contexts.items()):
        rows = [value for _, value in records if value["context"]["context_id"] == key]
        support = sorted(facts[key], key=lambda f: f["source_id"])
        beliefs.append(dict(context=context, **possibilities(context["tokens"], support), support=support,
            exposure_body_variants=len(rows), resolution_counts=dict(sorted(Counter(
                value["observation"]["resolution"] for value in rows).items())),
            status_counts=dict(sorted(Counter(value["observation"]["outcome"]["status"] for value in rows).items()))))
    derived = dict(hypothesis_profile=PROFILE, contexts=beliefs, quarantined_requests=quarantined,
        ambiguous_source_ids=sorted(ambiguous), source_identities=len(variants), exposure_body_variants=len(records),
        functional_facts=sum(len(b["support"]) for b in beliefs),
        arithmetic_function_evaluations=sum(b["arithmetic_function_evaluations"] for b in beliefs),
        enumeration_nodes=sum(b["enumeration_nodes"] for b in beliefs),
        statement_scope="conditional deterministic bijections supported by supplied public v2 probe bodies",
        native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION", independent_science_n=0)
    return dict(schema=SCHEMA, sources=[raw.decode("ascii") for raw, _ in records], derived=derived)


def restore(value):
    fields(value, ("schema", "sources", "derived"))
    if value["schema"] != SCHEMA or type(value["sources"]) is not list or any(type(s) is not str for s in value["sources"]):
        raise ValueError("complete public v2 checkpoint required")
    raw_sources = [s.encode("ascii") for s in value["sources"]]
    if canonical(checkpoint(raw_sources)) != canonical(value):
        raise ValueError("checkpoint order, uniqueness or derived state changed")
    return raw_sources
