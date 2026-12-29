"""Evaluation-only reference: relational joins, never compiled network weights."""

from .runtime import GATE_NAMES

Q = 1 << 24


def symbolic_closure(program, facts, temporal=()):
    known = set(facts) | set(temporal)
    while True:
        tables = {rel.name: set() for rel in program.relations}
        for fact in known:
            tables[fact[0]].add(fact[1:])
        additions = set()
        for rule in program.rules:
            substitutions = [{}]
            for literal in (p for p in rule.body if not p.negative):
                following = []
                for binding in substitutions:
                    for values in tables[literal.relation]:
                        candidate = dict(binding)
                        valid = True
                        for term, value in zip(literal.terms, values):
                            if term.startswith("?"):
                                if term in candidate and candidate[term] != value:
                                    valid = False
                                    break
                                candidate[term] = value
                            elif term != value:
                                valid = False
                                break
                        if valid:
                            following.append(candidate)
                substitutions = following
            for binding in substitutions:
                if any(tuple(binding.get(term, term) for term in p.terms) in tables[p.relation]
                       for p in rule.body if p.negative):
                    continue
                additions.add((rule.head.relation, *(binding.get(t, t) for t in rule.head.terms)))
        following = known | additions
        if following == known:
            return frozenset(known)
        known = following


def integer_step(record, expected_previous=None):
    """Arbitrary precision recurrence from supplied host-quantized coefficients."""
    before = record["before_q"]
    if expected_previous is not None and before != expected_previous:
        raise AssertionError("temporal state was not carried forward independently")
    b, a, memory = before[:4], before[4:8], before[8:]
    bnew, anew, mnew = [], [], []
    for j, (db, gain, rb, da, ra) in enumerate(record["coefficients_q"]):
        bnew.append((db * b[j] + gain * a[j] + rb * Q) // Q)
        anew.append((da * a[j] + ra * Q) // Q)
        source = round(record["signals"][j] * Q)
        for k in range(3):
            decay = record["decay_q"][j][k]
            mnew.append((decay * memory[j * 3 + k] + (Q - decay) * source) // Q)
    output = bnew + anew + mnew
    margins = [round(.30 * Q) - output[10], output[12] - round(.60 * Q), output[4] - round(.45 * Q)]
    gates = frozenset((name,) for name, margin in zip(GATE_NAMES, margins) if margin > 0)
    if output != record["after_q"] or margins != record["margins_q"]:
        raise AssertionError("native temporal recurrence or gate differs from independent integer reference")
    return gates, output
