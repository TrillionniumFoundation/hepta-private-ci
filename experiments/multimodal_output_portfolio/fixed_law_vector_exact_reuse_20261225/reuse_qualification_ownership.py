"""Indexed choices preserve real complete witnesses and inherited promise ownership."""
from dataclasses import replace
from fractions import Fraction as F
from reuse_dependencies import reference

ref = reference()


def run(root, owners):
    classic, owner = owners["two_stage"]
    baseline = owner.records[-1]
    if baseline.ordinal in {r.ordinal for r in owner.index["r"]}:
        raise AssertionError("The fixed baseline must exercise a record omitted only from the query index")
    parent = owner.commit_baseline(baseline)
    child = owner.follow_visible(parent, 0)
    replanned = owner.replan(child)
    expected = ref.promises._best(owner._complete, child.record.node_id, child.law_ids,
                                  child.bounds, child.remaining_work, child.record.utility)
    rebuilt = owner.replace_child(parent, 0, replanned)
    selection = owner.against_baseline(baseline)
    full = ref.promises.select_root(owner._complete, tuple(zip(baseline.law_ids, baseline.moments)))
    if (replanned.record is not expected or selection.record is not full.record
            or rebuilt.record.children[0] is not replanned.record
            or rebuilt.remaining_work != parent.remaining_work or rebuilt.bounds != parent.bounds
            or replanned.remaining_work != parent.remaining_work - parent.record.local_work):
        raise AssertionError("An index changed an actual child, original winner, risk promise or work remainder")
    zero = owners["nominal_zero"][1]
    zp = zero.commit_baseline(zero.records[-1])
    risk_possible = zero.follow_visible(zp, 1)
    if (risk_possible.law_ids != ("l1",) or risk_possible.bounds != zp.record.children[1].moments
            or not zero.admitted.histories[risk_possible.record.node_id].zero_nominal_extension):
        raise AssertionError("Nominal-zero but possible observations lost their actual child promise")
    other_parent = owner.commit_baseline(baseline)
    terminal = owner.follow_visible(child, 0)
    two = owners["duplicates"][1]
    ep = owners["endpoint_one"][1]
    ep_parent = ep.commit_baseline(ep.records[0])
    counterfeit = replace(owner)
    tests = (
        ("foreign_baseline", lambda: owner.commit_baseline(classic.records[0])),
        ("copied_record", lambda: owner.against_baseline(replace(baseline))),
        ("copied_owner", lambda: counterfeit.select_root((("l0", F(1)),))),
        ("copied_selection", lambda: owner.replan(replace(child))),
        ("foreign_selection", lambda: owner.replan(zp)),
        ("different_parent", lambda: owner.replace_child(other_parent, 0, replanned)),
        ("wrong_event", lambda: owner.replace_child(parent, 1, replanned)),
        ("bool_event", lambda: owner.follow_visible(parent, True)),
        ("impossible_event", lambda: ep.follow_visible(ep_parent, 0)),
        ("event_after_stop", lambda: owner.follow_visible(terminal, 0)),
        ("missing_root_law", lambda: two.select_root((("l0", F(1)),))),
        ("root_law_order", lambda: two.select_root((("l1", F(1)), ("l0", F(1))))),
        ("larger_work_class", lambda: owner.select_root((("l0", F(1)),), 4)),
        ("reset_child_promise", lambda: owner.replan(replace(child, bounds=(F(2),)))),
    )
    trace, refusals = ref.recording.Trace(root / "ownership.jsonl"), []
    for name, call in tests:
        trace.emit("before_ownership_refusal", name=name)
        try:
            call()
        except ValueError as error:
            trace.emit("ownership_refused", name=name, error=repr(error))
            refusals.append({"name": name, "error": repr(error)})
        else:
            raise AssertionError("An invalid owner/promise was accepted: " + name)
    result = {"refusals": refusals, "refusal_count": len(refusals),
              "omitted_baseline_ordinal": baseline.ordinal,
              "replanned": ref.promises.selection_payload(replanned),
              "reassembled": ref.promises.selection_payload(rebuilt),
              "nominal_zero_child": ref.promises.selection_payload(risk_possible)}
    ref.recording.write(root / "OWNERSHIP.json", result)
    if len(refusals) != 14:
        raise AssertionError("The fixed ownership matrix changed")
    return result
