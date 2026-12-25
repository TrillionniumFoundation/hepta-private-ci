"""Twelve fixed synthetic checks. Source only until Root runs the bounded existing outer."""
import copy
import hashlib
import json
import struct
import interval_math as im
from canonical_reward_math import (D, S, CAPS, NETWORK_CAPS, EXP_COUNTS, ROUTE_MAC,
    FEE_NUMERATOR, FEE_DENOMINATOR, Account, new_work, need)
from canonical_reward_fold import leaf_spec, node_spec, score_group
from canonical_reward_compare import compare_contexts, new_compare_work

HALF_IMAGE = tuple((0.5).hex() for _ in range(64))
ZERO_IMAGE = tuple((0.0).hex() for _ in range(64))
ZERO_TARGET = ZERO_IMAGE


def fixture(slots, image=HALF_IMAGE, target=ZERO_TARGET, label=0):
    """Synthetic count/call records test the consumer; they are not model execution evidence."""
    need(len(slots) in (1, 2) and len(set(slots)) == len(slots), "fixture_slots")
    leaf_mass, prefix_mass, edge_mass = D // len(slots), {}, {}
    for k in slots:
        choices = leaf_spec(k)[4]
        for depth, choice in enumerate(choices):
            prefix = choices[:depth]
            prefix_mass[prefix] = prefix_mass.get(prefix, 0) + leaf_mass
            edge_mass[(prefix, choice)] = edge_mass.get((prefix, choice), 0) + leaf_mass
    nodes = []
    for prefix in sorted(prefix_mass):
        name, width, legal = node_spec(prefix)
        counts = []
        for j in range(width):
            numerator = (1 << 52) * edge_mass.get((prefix, j), 0)
            need(numerator % prefix_mass[prefix] == 0, "fixture_integral_counts")
            counts.append(numerator // prefix_mass[prefix])
        nodes.append(dict(prefix=list(prefix), name=name, width=width, legal=list(legal), counts=counts))
    calls, totals = [], {k: 0 for k in NETWORK_CAPS}
    for k in slots:
        route, _, _, _, choices = leaf_spec(k)
        returned = {name: 0 for name in NETWORK_CAPS}
        returned.update(linear_mac=ROUTE_MAC[route], q52_calls=len(choices))
        calls.append(dict(index=len(calls), leaf_index=k, route=route, completed=True,
            internal_tickets_consumed=len(choices), first_error=None, rejected_operation=None,
            returned=returned, attempted=dict(returned),
            root=dict(selected=0, ticket=0, counts=[1 << 32, 0, 0])))
        for name, value in returned.items():
            totals[name] += value
    leaves = []
    for k in range(320):
        route, token, initial, refined, choices = leaf_spec(k)
        positive = k in slots
        leaves.append(dict(leaf_index=k, route=route, token=token, initial_token=initial,
            refined_token=refined, choices=list(choices), numerator_hex=hex(leaf_mass if positive else 0),
            image_hex=list(image) if positive else None, call_index=slots.index(k) if positive else None,
            output_evaluated=positive))
    edges = sum(sum(v > 0 for v in row["counts"]) for row in nodes)
    group = dict(schema="hepta.canonical-single-path-law.group.v1", policy="initial_baseline",
        index=0, identity=1000, status="law_complete", error=None,
        law=dict(schema="hepta.canonical-single-path-law.v1", policy="initial_baseline",
            denominator_hex=hex(D), leaves=leaves, nodes=nodes,
            positive_edges=edges, frontier_items=edges + 1),
        work=dict(schema="hepta.canonical-single-path-law.work.v1", policy="initial_baseline",
            completed=True, first_error=None, network_attempted=dict(totals), network_returned=totals,
            aux_attempted={}, aux_returned={}, calls=calls, positive_mass_leaves=len(calls),
            zero_mass_leaves=320-len(calls), calls_started=len(calls), calls_returned=len(calls)))
    raw_target = b"".join(struct.pack("<d", float.fromhex(v)) for v in target)
    binding = dict(law_sha256=hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest(),
        canonical_freeze_sha256="b"*64, input_archive_sha256="c"*64, public_sha256="d"*64,
        target_sha256=hashlib.sha256(raw_target).hexdigest(),
        label_sha256=hashlib.sha256(struct.pack("<q", label)).hexdigest(), index=0, identity=1000)
    return group, target, label, binding


def equal_ratio(row, n, d=1):
    need(int(row["numerator_hex"], 16) * d == n * int(row["denominator_hex"], 16),
         "independent_exact_ratio")


def new_case_record():
    return dict(schema="hepta.canonical-reward.fixed-cases.v1", passed=False, completed=False,
        cases=[], score_work=[], comparison_work=[], budget_refusal_work=None,
        interval_delta={}, first_error=None, actual_model_calls=0,
        actual_law_or_data_identity_certified=False, synthetic_scope=True)


def _run_cases(deadline, record):
    logs, cached, work_rows = record["cases"], {}, record["score_work"]
    before = dict(im.COUNTS)

    def score(name, packet, check):
        work = new_work()
        work_rows.append(work)
        result = score_group(*packet, work=work, deadline=deadline)
        check(result)
        need(work["completed"], "case_complete_score")
        cached[name] = result
        logs.append(dict(name=name, status="return"))

    def reject(name, packet, code):
        work = new_work()
        work_rows.append(work)
        try:
            score_group(*packet, work=work, deadline=deadline)
        except ValueError as error:
            need(str(error) == code and work["completed"] is False
                 and work["first_error"]["message"] == code
                 and work["reward_moment_exp_started"] == 0, "exact_designated_rejection")
            logs.append(dict(name=name, status="expected_rejection", code=code))
            return
        raise ValueError("missing_designated_rejection")

    def quarter(row):
        equal_ratio(row["expectations"]["pixel"], 1, 4)
        equal_ratio(row["expectations"]["quality"], 3, 4)
        equal_ratio(row["expectations"]["raw_linear_mac"], 6080)
        argument = int(row["leaves"][0]["argument_numerator_hex"], 16)
        denominator = int(row["argument_denominator_hex"], 16)
        need(4 * FEE_DENOMINATOR * argument
             == -5 * (3 * FEE_DENOMINATOR - 4 * FEE_NUMERATOR * 6080) * denominator,
             "exact_binary64_fee_used")
    score("R01_uniform_quarter_and_fee", fixture([0]), quarter)

    def weighted(row):
        equal_ratio(row["expectations"]["pixel"], 4, 67)
        equal_ratio(row["expectations"]["quality"], 63, 67)
    target = ((1.0).hex(),) + ZERO_TARGET[1:]
    score("R02_target_weight_normalizer", fixture([0], image=ZERO_IMAGE, target=target), weighted)

    def wrong(row):
        equal_ratio(row["expectations"]["quality"], 0)
        equal_ratio(row["expectations"]["pixel"], 1, 4)
        need(int(row["reward_moment160"]["lo"]) > (1 << 160), "positive_cost_wrong_token")
    score("R03_wrong_token", fixture([1]), wrong)

    def ti(row):
        equal_ratio(row["expectations"]["quality"], 1)
        equal_ratio(row["expectations"]["raw_linear_mac"], 14496)
        need(row["leaves"][122]["branch_linear_mac"] == 8416, "TI_branch_cost")
    score("R04_TI_cost_and_token", fixture([122], image=ZERO_IMAGE, label=2), ti)

    def two(row):
        equal_ratio(row["expectations"]["pixel"], 1, 4)
        equal_ratio(row["expectations"]["quality"], 3, 8)
        need((1 << 159) < int(row["reward_moment160"]["lo"])
             <= int(row["reward_moment160"]["hi"]) < 3 * (1 << 158), "two_leaf_moment_bracket")
    score("R05_two_leaf_physical_expectation", fixture([0, 1]), two)

    cw = new_compare_work()
    record["comparison_work"].append(cw)
    paired = compare_contexts([cached["R03_wrong_token"]], [cached["R01_uniform_quarter_and_fee"]],
                              [1000], work=cw, deadline=deadline)
    need(paired["all_local_four_hard_upper_bounds_nonpositive"]
         and int(paired["uniform_CE_gain_bounds"]["lower"]["numerator_hex"], 16) > 0,
         "one_context_strict_improvement")
    logs.append(dict(name="R06_same_input_comparison", status="return"))

    old, new = [], []
    for i, (b, a) in enumerate(((1, 3), (3, 1))):
        pair = []
        for value in (b, a):
            row = copy.deepcopy(cached["R01_uniform_quarter_and_fee"])
            row["index"], row["identity"] = i, 1000 + i
            row["binding"]["index"], row["binding"]["identity"] = i, 1000 + i
            row["reward_moment160"] = dict(lo=str(value * (1 << 158)),
                                          hi=str(value * (1 << 158)), denominator_power=160)
            pair.append(row)
        old.append(pair[0])
        new.append(pair[1])
    # These are synthetic comparison packets, not rewards from a new model call.
    cw2 = new_compare_work()
    record["comparison_work"].append(cw2)
    paired2 = compare_contexts(old, new, [1000, 1001], work=cw2, deadline=deadline)
    equal_ratio(paired2["supports"]["moment"]["lower"], 1, 1024)
    equal_ratio(paired2["supports"]["moment"]["upper"], 1, 1024)
    equal_ratio(paired2["same_mu_ratio_max_lower"], 1025, 1023)
    equal_ratio(paired2["same_mu_ratio_max_upper"], 1025, 1023)
    equal_ratio(paired2["uniform_moment_ratio_upper"], 1)
    need(not paired2["all_local_four_hard_upper_bounds_nonpositive"], "same_mu_not_separate_worsts")
    logs.append(dict(name="R07_shared_mu_vertex_counterexample", status="return"))

    packet = fixture([0])
    packet[0]["law"]["leaves"][0]["numerator_hex"] = "0x1"
    reject("R08_wrong_mass", packet, "reward_leaf_mass")
    packet = fixture([1])
    packet[0]["law"]["leaves"][0]["image_hex"] = list(HALF_IMAGE)
    reject("R09_zero_support_image", packet, "zero_mass_has_no_output")
    packet = fixture([0])
    for key in ("attempted", "returned"):
        packet[0]["work"]["calls"][0][key]["linear_mac"] = 6081
    reject("R10_unbound_route_cost", packet, "observed_path_operation_counts")
    packet = list(fixture([0]))
    packet[2] = 1
    reject("R11_wrong_label_binding", tuple(packet), "reward_target_label_words")

    cap_work = new_work()
    record["budget_refusal_work"] = cap_work
    cap_account = Account(cap_work, deadline)
    called = []
    try:
        cap_account.block("must_not_run", dict(word_decodes=CAPS["word_decodes"] + 1),
                          lambda: called.append(True))
    except ValueError as error:
        need(str(error) == "reward_work_cap" and not called
             and cap_work["attempted"] == {k: 0 for k in CAPS}, "precharged_cap_refusal")
        logs.append(dict(name="R12_preoperation_budget", status="expected_rejection",
                         code="reward_work_cap"))
    need(len(logs) == 12 and sum(r["status"] == "return" for r in logs) == 7,
         "fixed_twelve_outcomes")
    after = dict(im.COUNTS)
    keys = set(before) | set(after)
    delta = {k: after.get(k, 0) - before.get(k, 0) for k in keys
             if after.get(k, 0) != before.get(k, 0)}
    need(delta == {k: 6 * v for k, v in EXP_COUNTS.items()}, "all_six_new_exp_counted")
    return dict(schema="hepta.canonical-reward.fixed-cases.v1", passed=True, cases=logs,
        score_work=work_rows, comparison_work=[cw, cw2], budget_refusal_work=cap_work,
        interval_delta=delta, actual_model_calls=0, actual_law_or_data_identity_certified=False,
        synthetic_scope=True)


def run_cases(deadline, *, record):
    need(type(record) is dict and record == new_case_record(), "fresh_reward_case_record")
    before = dict(im.COUNTS)
    try:
        result = _run_cases(deadline, record)
        record.update(result)
        record["completed"] = True
        return record
    except BaseException as error:
        record["passed"], record["completed"] = False, False
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
    finally:
        keys = set(before) | set(im.COUNTS)
        record["interval_delta"] = {k: im.COUNTS.get(k, 0) - before.get(k, 0) for k in keys
            if im.COUNTS.get(k, 0) != before.get(k, 0)}
