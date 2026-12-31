"""Twelve bounded controls for new verified-record semantics; no old suite rerun."""
import copy
import dataclasses
import json
import os
import resource
import sys
import time
import traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from handle_test_support import *


def duplicate_paths(out):
    c = context()
    a = arena(c)
    add = batch(c, "a", 3)
    h = admit(a, add)
    rm = admit(a, model.Removal(c, "a"))
    empty = api(a.empty_state)
    full = api(a.apply, empty, h)
    check(api(a.apply, full, h) is full, "duplicate Addition identity")
    no_rebuild(API_LOG[-1]["trace"])
    removed = api(a.apply, full, rm)
    check(api(a.apply, removed, rm) is removed, "duplicate Removal identity")
    no_rebuild(API_LOG[-1]["trace"])
    check(api(a.apply, removed, h) is removed, "late existing Addition identity")
    no_rebuild(API_LOG[-1]["trace"])
    ref = fixture(strict.apply, fixture(strict.empty, c), add)
    check(state_bytes(a, full) == raw(model.state_wire(ref)), "strict full equality")
    ref = fixture(strict.apply, ref, model.Removal(c, "a"))
    check(state_bytes(a, removed) == raw(model.state_wire(ref)), "strict withdrawal equality")
    return dict(true_noops=3)


def tombstone_first(out):
    c, a = context(), arena()
    add = batch(c, "late", 2)
    h = admit(a, add)
    r = admit(a, model.Removal(c, "late"))
    empty = api(a.empty_state)
    tomb = api(a.apply, empty, r)
    check(tomb is not empty, "first unknown Removal lost")
    full = api(a.apply, tomb, h)
    check(full is not tomb, "first tombstoned Addition must be retained")
    wire = json.loads(state_bytes(a, full))
    check(len(wire["additions"]) == 1 and wire["tombstones"] == ["late"], "retained history")
    check(wire["visible"][0][0][2] == ["0", "1"], "removed Addition became active")
    other = admit(a, dataclasses.replace(add, raw_sha256="b"*64))
    before = a._root
    rejected(lambda: api(a.apply, full, other), strict.ConflictRejected)
    check(a._root is before, "conflict committed registry")
    return dict(tombstone_then_first_add_retained=True)


def payload_intern_branches(out):
    c, a = context(), arena()
    value = batch(c, "same", 2)
    first = admit(a, value)
    check(admit(a, value) is first, "equal full payload not interned")
    other = admit(a, dataclasses.replace(value, origin="other"))
    check(other is not first, "origin omitted from full identity")
    third = admit(a, dataclasses.replace(value, raw_sha256="c"*64))
    check(third is not first, "raw digest omitted from full identity")
    empty = api(a.empty_state)
    left = api(a.apply, empty, first)
    right = api(a.apply, empty, other)
    check(left is not right and api(a.usage)["additions"] == 3, "global tag intern restriction")
    rejected(lambda: api(a.apply, left, other), strict.ConflictRejected)
    check(api(a.apply, right, other) is right, "independent branch invalid")
    no_rebuild(API_LOG[-1]["trace"])
    return dict(independent_same_tag_payloads=3)


def restore_intern_and_poison(out):
    c, a = context(), arena()
    va, vb = batch(c, "a", 1), batch(c, "b", 2)
    ha = admit(a, va)
    ref = fixture(strict.empty, c)
    for value in (va, vb):
        ref = fixture(strict.apply, ref, value)
    wire = model.state_wire(ref)
    restored = api(a.admit_state_json, raw(wire))
    check(api(a.usage)["additions"] == 2, "import did not intern retained payloads")
    check(api(a.apply, restored, ha) is restored, "restored index differs")
    no_rebuild(API_LOG[-1]["trace"])
    check(state_bytes(a, restored) == raw(wire), "normalized import changed value")
    poisoned = copy.deepcopy(wire)
    poisoned["visible"][0][0][2] = ["999", "1"]
    before = a._root
    rejected(lambda: api(a.admit_state_json, raw(poisoned)), contains="visible")
    check(a._root is before, "failed external State import published")
    return dict(retained_payloads=2, poisoned_visible_rejected=True)


def invalid_handles_and_close(out):
    c = context()
    a, b = arena(c), arena(c)
    h = admit(a, batch(c, "a"))
    foreign = admit(b, batch(c, "b"))
    s = api(a.empty_state)
    before = a._root
    rejected(lambda: api(a.apply, s, foreign))
    rejected(lambda: api(a.apply, model.State(c, (), (), ()), h))
    fake = object.__new__(StateHandle)
    object.__setattr__(fake, "_owner", a._owner)
    object.__setattr__(fake, "_slot", s._slot)
    rejected(lambda: api(a.apply, fake, h), contains="unregistered")
    object.__setattr__(fake, "_slot", True)
    rejected(lambda: api(a.apply, fake, h), contains="exact int")
    rejected(lambda: copy.copy(s), TypeError)
    check(a._root is before, "invalid handle mutated registry")
    api(a.close)
    rejected(lambda: api(a.export_state_json, s), contains="closed")
    check(API_LOG[-1]["trace"]["status"] == "rejected", "closed failure trace")
    return dict(forged_objects_never_registered=True)


def payload_capacity_atomic(out):
    c = context()
    va, vb = batch(c, "a"), batch(c, "b", 2)
    a = arena(c, ArenaLimits(max_additions=1))
    admit(a, va)
    before = a._root
    rejected(lambda: admit(a, vb), ex.BudgetRejected)
    check(a._root is before, "payload slot failure committed")
    ref = fixture(strict.apply, fixture(strict.apply, fixture(strict.empty, c), va), vb)
    fresh = arena(c, ArenaLimits(max_additions=1))
    before = fresh._root
    rejected(lambda: api(fresh.admit_state_json, raw(model.state_wire(ref))), ex.BudgetRejected)
    check(fresh._root is before and api(fresh.usage)["additions"] == 0,
          "partially staged import payload escaped")
    return dict(message_and_multi_payload_import_atomic=True)


def state_and_byte_capacity(out):
    c = context()
    value = batch(c, "a")
    a = arena(c, ArenaLimits(max_states=1))
    empty = api(a.empty_state)
    h = admit(a, value)
    before = a._root
    rejected(lambda: api(a.apply, empty, h), ex.BudgetRejected, "State slot")
    trace = API_LOG[-1]["trace"]
    check(a._root is before and trace["legacy_calls"][-1]["completed"],
          "late State capacity lost prior registry/cost")
    check(not trace["registry_committed"], "failed State committed")
    tiny_state = arena(c, ArenaLimits(max_state_charge_bytes=1))
    before = tiny_state._root
    rejected(lambda: api(tiny_state.empty_state), ex.BudgetRejected, "byte charge")
    check(tiny_state._root is before, "State byte failure committed")
    tiny_payload = arena(c, ArenaLimits(max_payload_cache_bytes=1))
    before = tiny_payload._root
    rejected(lambda: admit(tiny_payload, value), ex.BudgetRejected, "payload cache")
    check(tiny_payload._root is before, "payload byte failure committed")
    return dict(slot_and_two_byte_caps_rejected_atomically=True)


def late_wrapper_work(out):
    c = context()
    a = arena(c, ArenaLimits(max_wrapper_units=20))
    messages = [admit(a, batch(c, name, i+1)) for i, name in enumerate("abcd")]
    state = api(a.empty_state)
    for handle in messages[:3]:
        state = api(a.apply, state, handle)
    before = a._root
    rejected(lambda: api(a.apply, state, messages[3]), ex.BudgetRejected, "wrapper work")
    trace = API_LOG[-1]["trace"]
    check(a._root is before and not trace["registry_committed"], "late work failure published")
    check(trace["legacy_calls"][-1]["completed"], "partial completed assembly not retained")
    check(trace["wrapper_work"]["units_attempted"] > 20, "work cap attempts missing")
    return dict(cap=20, fourth_new_addition_rejected=True)


def legacy_semantic_budget(out):
    c = context(max_additions=1)
    a = arena(c)
    first, second = batch(c, "a"), batch(c, "b", 2)
    one, two = admit(a, first), admit(a, second)
    state = api(a.apply, api(a.empty_state), one)
    before = a._root
    rejected(lambda: api(a.apply, state, two), ex.BudgetRejected, "history cap")
    trace = API_LOG[-1]["trace"]
    check(a._root is before and trace["legacy_calls"][-1]["call_entered"],
          "legacy rejection lost invariant/cost")
    check(not trace["legacy_calls"][-1]["completed"], "legacy rejection counted complete")
    ref = fixture(strict.apply, fixture(strict.empty, c), first)
    rejected(lambda: fixture(strict.apply, ref, second), ex.BudgetRejected, "history cap")
    return dict(original_history_gate_preserved=True)


def hidden_lines_and_branches(out):
    c, a = context(), arena()
    va, vb = batch(c, "a", 3), batch(c, "b", 1)
    ha, hb = admit(a, va), admit(a, vb)
    empty = api(a.empty_state)
    left_parent = api(a.apply, empty, ha)
    saved_parent = state_bytes(a, left_parent)
    left = api(a.apply, left_parent, hb)
    right = api(a.apply, api(a.apply, empty, hb), ha)
    check(left is not right and state_bytes(a, left) == state_bytes(a, right),
          "pointer/value distinction or commutative content")
    withdrawal = admit(a, model.Removal(c, "a"))
    removed = api(a.apply, left, withdrawal)
    encoded = state_bytes(a, removed)
    trace = API_LOG[-1]["trace"]
    check(trace["wrapper_work"]["output_bytes_encoded"] == len(encoded), "export byte cost")
    check(trace["legacy_calls"][0]["work"].get("envelope_attempted", 0) == 0,
          "export rebuilt envelope")
    check(json.loads(encoded)["visible"][0][0][2] == ["1", "1"],
          "hidden batch failed to reappear")
    check(state_bytes(a, left_parent) == saved_parent, "old immutable parent changed")
    return dict(exact_visible_after_withdrawal="1", distinct_equal_branches=True)


def binding_bytes_trace(out):
    c = context()
    wrong = binding(c)
    original = wrong["wrapper_profile_sha256"]
    wrong["wrapper_profile_sha256"] = ("0" if original[0] != "0" else "1") + original[1:]
    rejected(lambda: api(Arena.open, raw(model.context_wire(c)), binding=wrong))
    rejected(lambda: api(Arena.open, raw(model.context_wire(c)), binding=binding(c),
                         limits=ArenaLimits(max_states=1)), contains="binding")
    a = arena(c)
    before = a._root
    ids = dict(c.identities)
    old = ids["parent_sha256"]
    ids["parent_sha256"] = ("0" if old[0] != "0" else "1") + old[1:]
    foreign = dataclasses.replace(c, identities=tuple(sorted(ids.items())))
    rejected(lambda: admit(a, model.Removal(foreign, "x")), strict.ContextRejected)
    rejected(lambda: api(a.admit_message_json, b" "*(c.budget.max_raw_bytes+1)),
             ex.BudgetRejected, "raw input")
    wire = model.message_wire(batch(c, "a", 1))
    wire["payload"]["columns"][0][0][2] = ["2", "2"]
    rejected(lambda: api(a.admit_message_json, raw(wire)), contains="not reduced")
    held = {"sentinel": 1}
    rejected(lambda: api(a.usage, trace_input=held), contains="empty ordinary dict")
    check(held == {"sentinel": 1} and a._root is before, "input/trace failure mutated owner")
    rejected(lambda: ArenaLimits(max_states=True))
    return dict(context_source_budget_raw_fraction_trace_gates=True)


def real_cli(out):
    c = context()
    value = batch(c, "a", 2)
    request = dict(schema="hepta.verified-handles.cli.v1", context=model.context_wire(c),
        binding=binding(c), limits=dataclasses.asdict(ArenaLimits()),
        messages=[model.message_wire(value)],
        actions=[dict(kind="empty", out="s0"),
                 dict(kind="apply", state="s0", message_index=0, out="s1"),
                 dict(kind="apply", state="s1", message_index=0, out="s2"),
                 dict(kind="export", state="s2", export_id="full")])
    code, reply = cli(request, out, "valid_cli")
    check(code == 0 and reply["completed"], "real CLI success")
    expected = fixture(strict.apply, fixture(strict.empty, c), value)
    exported = reply["exports"][0]
    check(raw(exported["canonical_state"]) == raw(model.state_wire(expected)), "CLI exact export")
    calls = [t for t in reply["calls"] if t["api"] == "Arena.apply"]
    check(len(calls) == 2, "CLI action count")
    no_rebuild(calls[1])
    invalid = copy.deepcopy(request)
    old = invalid["binding"]["context_sha256"]
    invalid["binding"]["context_sha256"] = ("0" if old[0] != "0" else "1") + old[1:]
    code, reply = cli(invalid, out, "invalid_cli")
    check(code != 0 and not reply["completed"] and reply["errors"], "CLI binding fail-closed")
    return dict(real_cli_children=2, valid_and_rejected=True)


CASES = (duplicate_paths, tombstone_first, payload_intern_branches,
    restore_intern_and_poison, invalid_handles_and_close, payload_capacity_atomic,
    state_and_byte_capacity, late_wrapper_work, legacy_semantic_budget,
    hidden_lines_and_branches, binding_bytes_trace, real_cli)


def main():
    out = Path(sys.argv[1]).resolve()
    if not out.is_dir() or (out/"CONTROLS.json").exists() or (out/"CASE_TRACE.jsonl").exists():
        raise RuntimeError("fresh operator-created output directory required")
    start, cpu = time.monotonic(), time.process_time()
    rows = []
    with (out/"CASE_TRACE.jsonl").open("x") as stream:
        for fn in CASES:
            t0, c0 = time.monotonic(), time.process_time()
            row = dict(name=fn.__name__, passed=False)
            try:
                row.update(detail=fn(out), passed=True)
            except BaseException as error:
                row.update(error_type=type(error).__name__, error=str(error),
                           traceback=traceback.format_exc())
            row.update(wall_seconds=time.monotonic()-t0, cpu_seconds=time.process_time()-c0)
            rows.append(row)
            stream.write(json.dumps(encode(row), sort_keys=True)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
    result = dict(schema="hepta.verified-handles.synthetic-controls.v1",
        attempted=len(rows), passed=sum(r["passed"] for r in rows), cases=rows,
        counts=COUNT, api_calls=API_LOG, fixture_legacy_calls=FIXTURE_LOG, cli_children=CLI_LOG,
        all_nested_children_terminal=all(r["terminal_confirmed"] for r in CLI_LOG),
        nested_wall_seconds=time.monotonic()-start, nested_cpu_seconds=time.process_time()-cpu,
        resource_limits=dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
            address_space=resource.getrlimit(resource.RLIMIT_AS),
            cpu_seconds=resource.getrlimit(resource.RLIMIT_CPU),
            file_bytes=resource.getrlimit(resource.RLIMIT_FSIZE)),
        actual_inputs=0, npz_reads=0, model_forwards=0, new_candidates=0,
        old_qualification_suites_rerun=0, physical_network_measured=False)
    with (out/"CONTROLS.json").open("x") as stream:
        json.dump(encode(result), stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(dict(passed=result["passed"], attempted=len(rows), counts=COUNT)))
    return 0 if result["passed"] == len(rows) and result["all_nested_children_terminal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
