"""Exact conditional hypotheses from complete public bodies; no environment access."""

from collections import Counter, defaultdict
import hashlib

from .public_exposure import PROFILE, parse
from .store import FUNCTIONS, canonical, fields


SCHEMA = "hepta.public-tool-conditional-memory.v1"
MAX_SOURCES = 256
MAX_CONTEXTS = 16


def source_records(raw_sources):
    if type(raw_sources) is not list or len(raw_sources) > MAX_SOURCES:
        raise ValueError("bounded complete list of public source bytes required")
    records = {}
    for raw in raw_sources:
        value = parse(raw)
        records[raw] = value
    return [(raw, records[raw]) for raw in sorted(records,
        key=lambda r: (records[r]["source_id"], r))]


def request_key(value):
    return value["context"]["context_id"], value["world_id"], value["request"]["request_id"]


def possibilities(tokens, facts):
    allowed = {token: set(FUNCTIONS) for token in tokens}
    evaluations = 0
    for fact in facts:
        x, y = fact["input"], fact["actual_value"]
        values = (x+1, x-1, 2*x, -x, x*x, x//2, x % 5, x+7)
        allowed[fact["token"]].intersection_update(
            function for function, actual in zip(FUNCTIONS, values, strict=True) if actual == y)
        evaluations += len(FUNCTIONS)
    compatible, nodes = 0, 0
    supported = {token: set() for token in tokens}
    assignment = []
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
        arithmetic_function_evaluations=evaluations, enumeration_nodes=nodes)


def reduce_records(records):
    contexts, variants, requests = {}, defaultdict(list), defaultdict(list)
    for raw, value in records:
        context = value["context"]
        key = context["context_id"]
        if key in contexts and contexts[key] != context:
            raise ValueError("one opaque context cannot denote incompatible public metadata")
        contexts[key] = context
        variants[value["source_id"]].append((raw, value))
        requests[request_key(value)].append((raw, value))
    if len(contexts) > MAX_CONTEXTS:
        raise ValueError("bounded number of declared contexts required")
    ambiguous = {key for key, rows in variants.items() if len(rows) != 1}
    quarantined, facts = [], defaultdict(list)
    for key, rows in sorted(requests.items()):
        reasons = []
        values = [value for _, value in rows]
        observations = [value["observation"] for value in values]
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
            if (observation["resolution"] == "new" and request["operation"] == "probe"
                    and observation["outcome"]["status"] == "OBSERVED"):
                facts[key[0]].append(dict(source_id=value["source_id"], public_body_sha256=hashlib.sha256(raw).hexdigest(),
                    world_id=key[1], request_id=key[2], token=request["arguments"]["token"],
                    input=request["arguments"]["input"], actual_value=observation["outcome"]["staged_value"]))
    beliefs = []
    for key, context in sorted(contexts.items()):
        rows = [value for _, value in records if value["context"]["context_id"] == key]
        support = sorted(facts[key], key=lambda f: f["source_id"])
        beliefs.append(dict(context=context, **possibilities(context["tokens"], support), support=support,
            public_source_identities=len({value["source_id"] for value in rows}), public_body_variants=len(rows),
            resolution_counts=dict(sorted(Counter(value["observation"]["resolution"] for value in rows).items())),
            observation_status_counts=dict(sorted(Counter(value["observation"]["outcome"]["status"] for value in rows).items()))))
    return dict(hypothesis_profile=PROFILE, contexts=beliefs, quarantined_requests=quarantined,
        ambiguous_source_ids=sorted(ambiguous), public_source_identities=len(variants), public_body_variants=len(records),
        functional_facts=sum(len(b["support"]) for b in beliefs),
        arithmetic_function_evaluations=sum(b["arithmetic_function_evaluations"] for b in beliefs),
        enumeration_nodes=sum(b["enumeration_nodes"] for b in beliefs),
        statement_scope="compatible with declared deterministic bijections and supplied public probe bodies only",
        origin="content-bound-external-unanchored", native_authority=False, qualified_risk=None,
        adoption_status="NO_ADOPTION", independent_science_n=0)


def checkpoint(raw_sources):
    """Complete sanitized sources plus recomputable state, with no private owner data."""
    records = source_records(raw_sources)
    return dict(schema=SCHEMA, sources=[raw.decode("ascii") for raw, _ in records], derived=reduce_records(records))


def restore(value):
    fields(value, ("schema", "sources", "derived"))
    if value["schema"] != SCHEMA or type(value["sources"]) is not list or any(type(s) is not str for s in value["sources"]):
        raise ValueError("complete public checkpoint required")
    raw_sources = [s.encode("ascii") for s in value["sources"]]
    if canonical(checkpoint(raw_sources)) != canonical(value):
        raise ValueError("checkpoint source order, source uniqueness or derived state changed")
    return raw_sources


def update(prior, raw_sources):
    """Append actual public bodies; a prior checkpoint never creates native read rights."""
    incoming = [raw for raw, _ in source_records(raw_sources)]
    existing = [] if prior is None else restore(prior)
    return checkpoint(sorted(set(existing + incoming)))
