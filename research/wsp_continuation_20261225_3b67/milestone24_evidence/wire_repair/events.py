"""Exact PMF events for an externally qualified prefix-stopping family.

No data reads, threshold search, model imports or work on import. The caller
supplies the original complete graph and frozen baseline PMF/occupancy.
"""
from fractions import Fraction as F

import antichain_exact as ae
import composite
from source_graph import need

CONTINUE = (1, 2, 3)
TERMINAL = (0, 4, 5)
MAX_GROUPS = 131072
MAX_GROUP_WIDTH = 4096
MAX_EVENT_ITEMS = 524288


def atom_check(atom):
    need(type(atom) is tuple and len(atom) == 2, "EVENT_ATOM_PAIR")
    reward, calls = atom
    need(type(reward) is F and -3 <= reward <= 1 and type(calls) is int
         and 1 <= calls <= 7, "EVENT_TERMINAL_DOMAIN")
    ae.bounded(reward)


def add_atom(menu, atom, delta, bits, counts):
    atom_check(atom)
    need(type(delta) is F, "EXACT_EVENT_MASS")
    value = ae.bounded(menu.get(atom, F()) + delta, bits)
    if value:
        menu[atom] = value
    else:
        menu.pop(atom, None)
    counts["signed_event_atom_accumulations"] += 1


def terminal_atoms(graph, k, action):
    i, fee = graph["keys"][k]
    need(action in TERMINAL and graph["masks"][i][action], "LEGAL_FIXED_TERMINAL")
    calls = graph["ticks"][i] + 1
    if action == 0:
        return (((-fee, calls), F(1)),)
    p = graph["posterior"][i]
    correct = 1 - p if action == 4 else p
    return (((1 - fee, calls), correct), ((-1 - fee, calls), 1 - correct))


def build_events(graph, baseline_pmf, baseline_mu, thresholds, terminal_actions, maximum_word, counts):
    """Propagate baseline paths grouped by their smallest ancestor threshold."""
    counts["event_graph_attempts"] += 1
    composite.checked_graph(graph, counts)
    need(type(maximum_word) is int and 0 <= maximum_word < 1 << 63, "FINITE_WORD_DOMAIN")
    ceiling = maximum_word + 1
    size = len(graph["keys"])
    need(type(baseline_mu) is tuple and len(baseline_mu) == size
         and baseline_mu[0] == 1 and all(type(x) is F and 0 <= x <= 1 for x in baseline_mu),
         "ORIGINAL_OCCUPANCY_DOMAIN")
    ae.checked_pmf(baseline_pmf)
    expected = {k for k, (i, _fee) in enumerate(graph["keys"])
                if baseline_mu[k] and graph["actions"][i] in CONTINUE}
    need(type(thresholds) is dict and type(terminal_actions) is dict
         and all(type(k) is int for k in thresholds) and all(type(k) is int for k in terminal_actions)
         and set(thresholds) == expected == set(terminal_actions), "ALL_POSITIVE_CONTINUATION_THRESHOLDS")
    for k in expected:
        threshold, terminal = thresholds[k], terminal_actions[k]
        i, _fee = graph["keys"][k]
        need(type(threshold) is int and 1 <= threshold <= ceiling, "FIRST_TERMINAL_WORD")
        need(type(terminal) is int and terminal in TERMINAL and graph["masks"][i][terminal],
             "FROZEN_TERMINAL_WINNER")
        counts["threshold_assignments_validated"] += 1
    partitions = sorted({0, ceiling, *thresholds.values()})
    events = {word: {} for word in partitions}
    groups = [{} for _ in range(size)]
    groups[0][ceiling] = F(1)
    group_count = 1
    intervals = []

    def interval(k, left, right, mass, action):
        need(0 <= left <= right <= ceiling and mass > 0, "STOPPING_INTERVAL_DOMAIN")
        if left == right:
            counts["empty_terminal_intervals"] += 1
            return
        counts["nonempty_terminal_intervals"] += 1
        intervals.append((k, left, right, action, mass))
        for atom, chance in terminal_atoms(graph, k, action):
            if not chance:
                counts["zero_terminal_atoms_skipped"] += 1
                continue
            value = ae.bounded(mass * chance)
            add_atom(events[left], atom, value, ae.LOCAL_BITS, counts)
            add_atom(events[right], atom, -value, ae.LOCAL_BITS, counts)
            counts["terminal_interval_atoms"] += 1

    recovered = []
    for k, (i, _fee) in enumerate(graph["keys"]):
        menu = groups[k]
        need(len(menu) <= MAX_GROUP_WIDTH, "ANCESTOR_GROUP_WIDTH_CAP")
        counts["maximum_ancestor_group_width"] = max(counts["maximum_ancestor_group_width"], len(menu))
        occupancy = ae.bounded(sum(menu.values(), F()))
        recovered.append(occupancy)
        need(occupancy == baseline_mu[k], "BASELINE_OCCUPANCY_FROM_THRESHOLD_GROUPS")
        old_action = graph["actions"][i]
        for prior, mass in sorted(menu.items()):
            need(type(prior) is int and 1 <= prior <= ceiling and type(mass) is F and mass > 0,
                 "POSITIVE_ANCESTOR_GROUP")
            counts["ancestor_groups_processed"] += 1
            if old_action in TERMINAL:
                interval(k, 0, prior, mass, old_action)
                continue
            need(k in thresholds, "REACHED_CONTINUATION_HAS_THRESHOLD")
            threshold = thresholds[k]
            interval(k, min(threshold, prior), prior, mass, terminal_actions[k])
            next_prior = min(prior, threshold)
            for chance, child in graph["aug_edges"][k][old_action]:
                counts["group_edge_visits"] += 1
                if not chance:
                    counts["zero_group_edges_skipped"] += 1
                    continue
                child_menu = groups[child]
                if next_prior not in child_menu:
                    group_count += 1
                    need(group_count <= MAX_GROUPS, "TOTAL_ANCESTOR_GROUP_CAP")
                child_menu[next_prior] = ae.bounded(child_menu.get(next_prior, F()) + mass * chance)
                need(len(child_menu) <= MAX_GROUP_WIDTH, "ANCESTOR_GROUP_WIDTH_CAP")
                counts["positive_group_edge_propagations"] += 1
    event_items = sum(len(v) for v in events.values())
    need(event_items <= MAX_EVENT_ITEMS, "SIGNED_EVENT_ITEM_CAP")
    need(events[0] == baseline_pmf, "ORIGINAL_BASELINE_PMF_EVENT_ZERO")
    for word, menu in events.items():
        expected_mass = F(1) if word == 0 else F(-1) if word == ceiling else F()
        need(sum(menu.values(), F()) == expected_mass, "COMPLETE_EVENT_MASS_BALANCE")
    counts["event_graphs_completed"] += 1
    counts["generated_event_endpoints"] += len(events)
    counts["generated_net_event_items"] += event_items
    return {"maximum_word": maximum_word, "events": events,
            "baseline_occupancy": tuple(recovered), "intervals": tuple(intervals),
            "ancestor_group_count": group_count}


def pool_events(world_events, world_count, maximum_word, counts):
    """Equal-world pooling preserves a common parameter word, not cell number."""
    need(type(world_count) is int and 1 <= world_count <= 128
         and type(world_events) is tuple and len(world_events) == world_count,
         "COMPLETE_EQUAL_WORLD_POOL")
    need(type(maximum_word) is int and 0 <= maximum_word < 1 << 63, "POOL_WORD_DOMAIN")
    events = {0: {}, maximum_word + 1: {}}
    weight = F(1, world_count)
    for item in world_events:
        need(type(item) is dict and "maximum_word" in item and "events" in item
             and type(item["maximum_word"]) is int and item["maximum_word"] == maximum_word
             and type(item["events"]) is dict, "SHARED_PARAMETER_WORD_DOMAIN")
        need(0 in item["events"] and maximum_word + 1 in item["events"], "WORLD_EVENT_ENDPOINTS")
        for word, menu in item["events"].items():
            need(type(word) is int and 0 <= word <= maximum_word + 1, "POOL_EVENT_WORD")
            need(type(menu) is dict, "WORLD_EVENT_MENU")
            target = events.setdefault(word, {})
            for atom, mass in menu.items():
                need(type(mass) is F and mass != 0, "WORLD_EXACT_NONZERO_EVENT_MASS")
                add_atom(target, atom, mass * weight, ae.POOL_BITS, counts)
                counts["world_event_terms_pooled"] += 1
    need(sum(len(v) for v in events.values()) <= MAX_EVENT_ITEMS, "POOLED_EVENT_ITEM_CAP")
    return events


class TailIndex:
    """Exact order-statistic sums; queried only after an entire event batch."""
    def __init__(self, losses, bits, counts):
        need(type(losses) is tuple and losses == tuple(sorted(set(losses), reverse=True))
             and 1 <= len(losses) <= 65536 and all(type(x) is F for x in losses), "TAIL_INDEX_AXIS")
        self.losses, self.bits, self.counts = losses, bits, counts
        self.positions = {loss: i for i, loss in enumerate(losses)}
        self.mass = [F()] * (len(losses) + 1)
        self.weighted = [F()] * (len(losses) + 1)

    def add(self, loss, delta):
        need(type(loss) is F and loss in self.positions and type(delta) is F, "TAIL_UPDATE_DOMAIN")
        k = self.positions[loss] + 1
        while k < len(self.mass):
            self.mass[k] = ae.bounded(self.mass[k] + delta, self.bits)
            self.weighted[k] = ae.bounded(self.weighted[k] + loss * delta, self.bits)
            self.counts["tail_tree_nodes_updated"] += 1
            k += k & -k

    def total(self):
        mass = weighted = F()
        k = len(self.losses)
        while k:
            mass = ae.bounded(mass + self.mass[k], self.bits)
            weighted = ae.bounded(weighted + self.weighted[k], self.bits)
            self.counts["tail_total_nodes_visited"] += 1
            k -= k & -k
        return mass, weighted

    def cvar(self, alpha=F(1, 20)):
        need(type(alpha) is F and 0 < alpha <= 1, "TAIL_MASS_DOMAIN")
        mass = weighted = F()
        position = 0
        step = 1 << (len(self.losses).bit_length() - 1)
        while step:
            candidate = position + step
            if candidate <= len(self.losses):
                candidate_mass = ae.bounded(mass + self.mass[candidate], self.bits)
                self.counts["tail_search_nodes_visited"] += 1
                if candidate_mass < alpha:
                    mass = candidate_mass
                    weighted = ae.bounded(weighted + self.weighted[candidate], self.bits)
                    position = candidate
            step >>= 1
        need(position < len(self.losses) and 0 <= mass < alpha, "TAIL_CROSSING_EXISTS")
        self.counts["exact_tail_queries"] += 1
        return ae.bounded((weighted + (alpha - mass) * self.losses[position]) / alpha, self.bits)


def scan_events(events, maximum_word, baseline_pmf, counts, *, bits=ae.LOCAL_BITS, retain_pmfs=False):
    """One exact signed-event sweep; does not select or evaluate actual weights."""
    need(type(events) is dict and type(maximum_word) is int and 0 <= maximum_word < 1 << 63,
         "EVENT_SCAN_DOMAIN")
    ae.checked_pmf(baseline_pmf, bits, 65536)
    ceiling = maximum_word + 1
    need(0 in events and ceiling in events and all(type(k) is int and 0 <= k <= ceiling for k in events),
         "EVENT_ENDPOINT_CLOSURE")
    atom_axis = set()
    for word, menu in events.items():
        need(type(menu) is dict, "EVENT_MENU_SCHEMA")
        for atom, delta in menu.items():
            atom_check(atom)
            need(type(delta) is F and delta != 0, "CANONICAL_NONZERO_EVENT_ITEM")
            ae.bounded(delta, bits)
            atom_axis.add(atom)
        need(sum(menu.values(), F()) == (F(1) if word == 0 else F(-1) if word == ceiling else F()),
             "INPUT_EVENT_MASS_BALANCE")
    need(atom_axis and len(atom_axis) <= 65536 and sum(len(v) for v in events.values()) <= MAX_EVENT_ITEMS,
         "EVENT_SCAN_SUPPORT_CAP")
    index = TailIndex(tuple(sorted({-x for x, _n in atom_axis}, reverse=True)), bits, counts)
    pmf, reports = {}, []
    total_mass = mean = calls = F()
    endpoints = sorted(events)
    for position, word in enumerate(endpoints):
        menu = events[word]
        # menu already contains the complete net change at this parameter word.
        for atom, delta in sorted(menu.items()):
            value = ae.bounded(pmf.get(atom, F()) + delta, bits)
            need(value >= 0, "EVENT_RESULTING_ATOM_NONNEGATIVE")
            if value:
                pmf[atom] = value
            else:
                pmf.pop(atom, None)
            reward, count = atom
            total_mass = ae.bounded(total_mass + delta, bits)
            mean = ae.bounded(mean + reward * delta, bits)
            calls = ae.bounded(calls + count * delta, bits)
            index.add(-reward, delta)
            counts["event_atom_updates_applied"] += 1
        mass_check, loss_check = index.total()
        need(mass_check == total_mass and loss_check == -mean, "TREE_GLOBAL_SUM_IDENTITY")
        counts["complete_event_batches"] += 1
        if word == ceiling:
            need(not pmf and total_mass == mean == calls == 0, "TOP_SENTINEL_REMOVES_ALL_MASS")
            continue
        need(total_mass == 1 and 1 <= calls <= 7, "COMPLETE_POLICY_DISTRIBUTION")
        if word == 0:
            need(pmf == baseline_pmf, "SCAN_SAVED_BASELINE_IDENTITY")
        risk = index.cvar()
        report = {"word_start": word, "word_end_exclusive": endpoints[position + 1],
                  "mean": mean, "risk": risk, "calls": calls,
                  "J": ae.bounded(mean - risk / 4 - calls / 100, bits), "atoms": len(pmf)}
        if retain_pmfs:
            report["pmf"] = dict(pmf)
        reports.append(report)
        counts["projected_policy_cells_evaluated"] += 1
    need(len(reports) == len(endpoints) - 1, "ALL_PROJECTED_CELLS_RETAINED")
    return tuple(reports)
