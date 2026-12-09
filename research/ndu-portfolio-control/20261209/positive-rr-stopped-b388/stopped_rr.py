"""Positive capped RR with actions and STOP INSIDE each child expectation.

This independent pure profile does not execute Hepta, alter a frozen source,
or assign a payoff to numerical failure. Every active clock has c=1/16,beta=1;
delivered STOP leaves have identity continuation and no subsequent income.
"""

from dataclasses import dataclass
from fractions import Fraction as F


def require(value, message):
    if not value:
        raise ValueError(message)


def harmonic(value):
    return value / (1 + F(1, 16) * value)


@dataclass(frozen=True)
class Profile:
    horizon: int = 3
    cap: int = 4

    def __post_init__(self):
        require(type(self.horizon) is int and 1 <= self.horizon <= 3, "A fixed one-to-three active clock horizon is required")
        require(type(self.cap) is int and 0 <= self.cap <= 4, "A declared finite cap from zero to four is required")

    @property
    def active_upper(self):
        return F(16, 17)

    @property
    def continue_coin(self):
        return F(1, 17)

    def specification(self):
        return {"schema": "hepta.positive-RR.random-STOP.profile.v1", "maximum_active_clocks": self.horizon,
                "cap_L": self.cap, "income_each_active_clock": "1/16", "beta_each_active_clock": "1",
                "preference_before_each_independent_child_action": True,
                "STOP_terminal_income": "0", "STOP_terminal_beta": "1",
                "terminal_inverse_bounds": ["1/2", "1"], "child_upper_including_STOP": "1",
                "active_upper": "16/17", "positive_geometric_continue_probability": "1/17",
                "auxiliary_counts_independent_of_model_parameters_and_innovations": True,
                "actual_topology_depends_on_actor_STOP": True,
                "numerical_failure_absorbing_profile_included": False}

    def child_count_law(self):
        r = self.continue_coin
        return tuple((n, (1-r)*r**(n-1)) for n in range(1, self.cap+1)) + ((self.cap+1, r**self.cap),)

    def envelopes(self):
        sample, population, children = [None]*self.horizon, [None]*self.horizon, [None]*self.horizon
        lipschitz, half_curvature, tails = [None]*self.horizon, [None]*self.horizon, [None]*self.horizon
        B = [F()] * (self.horizon+1)
        for d in range(self.horizon-1, -1, -1):
            child_lower = F(1, 2) if d+1 == self.horizon else min(F(1, 2), sample[d+1])
            population_child = F(1, 2) if d+1 == self.horizon else min(F(1, 2), population[d+1])
            children[d] = child_lower
            sample[d] = self.active_upper * child_lower
            population[d] = harmonic(population_child)
            lipschitz[d] = 1 / (1 + child_lower/16)**2
            half_curvature[d] = F(1, 16) / (1 + child_lower/16)**3
            tails[d] = self.active_upper * (self.continue_coin * (1-child_lower))**(self.cap+1)
            B[d] = lipschitz[d]*B[d+1] + tails[d]
        return {"active_sample_lower": sample, "active_upper": [self.active_upper]*self.horizon,
                "child_sample_lower": children, "child_upper_including_STOP": [F(1)]*self.horizon,
                "active_population_lower": population, "lipschitz": lipschitz,
                "half_curvature_not_needed_by_RR_bias": half_curvature,
                "local_cap_tail_upper": tails, "population_minus_capped_expectation_upper": B,
                "root_sample_width": self.active_upper-sample[0], "root_bias_upper": B[0]}

    def cost(self):
        r = self.continue_coin
        mu = (1-r**(self.cap+1))/(1-r)
        uncapped_mu = 1/(1-r)
        potential_edges = sum(mu**k for k in range(1, self.horizon+1))
        uncapped_edges = sum(uncapped_mu**k for k in range(1, self.horizon+1))
        maximum_edges = sum((self.cap+1)**k for k in range(1, self.horizon+1))
        maximum_leaves = (self.cap+1)**self.horizon
        active_positions = sum((self.cap+1)**k for k in range(self.horizon))
        coins_per_node = (1-r**self.cap)/(1-r)
        return {"mean_children": mu, "expected_actual_leaf_lower": mu,
                "expected_actual_leaf_upper": mu**self.horizon,
                "expected_actual_active_action_upper": potential_edges,
                "expected_actual_core_upper": potential_edges,
                "expected_uncapped_actual_leaf_upper": uncapped_mu**self.horizon,
                "expected_uncapped_actual_active_action_upper": uncapped_edges,
                "uncapped_full_potential_leaf_geometric_success": (1-r)**self.horizon,
                "actual_stopped_leaf_law_is_always_geometric": False,
                "maximum_terminal_outputs": maximum_leaves, "maximum_active_actions": maximum_edges,
                "maximum_stochastic_actor_factors": maximum_edges, "maximum_core_calls": maximum_edges,
                "maximum_potential_auxiliary_coins": self.cap*active_positions,
                "expected_full_potential_auxiliary_coin_count": coins_per_node*sum(mu**k for k in range(self.horizon)),
                "one_root_original_tariff_upper": 10+40*maximum_edges+55*maximum_leaves,
                "four_roots_one_encoder_original_tariff_upper": 10+4*(40*maximum_edges+55*maximum_leaves),
                "uncapped_hard_work_bound": False, "hardware_walltime_bound_claimed": False}

    def child_anchor(self, depth):
        require(type(depth) is int and 1 <= depth <= self.horizon, "Unknown affected child depth")
        return (self.envelopes()["child_sample_lower"][depth-1]+1)/2


def capped_mean(z, profile):
    return harmonic(z) * (1-(profile.continue_coin*(1-z))**(profile.cap+1))


@dataclass(frozen=True)
class Edge:
    selected_action: str
    stochastic_actor: bool
    core_executed: bool
    forced_stop_after_action: bool = False

    def __post_init__(self):
        require(isinstance(self.selected_action, str) and self.selected_action,
                "An original registered selected action is required")
        require(all(type(x) is bool for x in (self.stochastic_actor, self.core_executed, self.forced_stop_after_action)),
                "Actual event flags are Boolean")


@dataclass(frozen=True)
class Node:
    address: tuple
    status: str
    children: tuple = ()
    edge: object = None
    observation: object = None

    def __post_init__(self):
        require(self.status in ("active", "delivered"), "Only active prefixes or truly delivered STOP leaves exist")
        require(type(self.children) is tuple, "The recorded child collection must be immutable")
        require(type(self.address) is tuple and all(type(i) is int and i >= 0 for i in self.address), "Invalid tree address")
        require((not self.address and self.edge is None) or (self.address and isinstance(self.edge, Edge)),
                "Every actual nonroot node owns one original action event")
        if self.status == "delivered":
            require(not self.children and self.observation is not None, "STOP needs its true terminal outcome and no descendants")
        else:
            require(self.children and self.observation is None, "An active prefix needs its complete child population")


def inventory(tree, profile):
    nodes, leaves, counts = {}, {}, {"active_actions": 0, "stochastic_actor_factors": 0, "core_calls": 0,
                                    "terminal_outputs": 0, "forced_stop_calls": 0}
    def visit(node):
        require(node.address not in nodes, "A realized prefix was counted twice")
        nodes[node.address] = node
        depth = len(node.address)
        require(depth <= profile.horizon, "Original decision horizon exceeded")
        if depth:
            counts["active_actions"] += 1
            counts["stochastic_actor_factors"] += int(node.edge.stochastic_actor)
            counts["core_calls"] += int(node.edge.core_executed)
            counts["forced_stop_calls"] += int(node.edge.forced_stop_after_action)
            require(not node.edge.forced_stop_after_action or node.status == "delivered",
                    "A completed forced STOP cannot have further active descendants")
            if node.edge.selected_action == "stop":
                require(node.status == "delivered" and not node.edge.core_executed
                        and not node.edge.forced_stop_after_action,
                        "The original STOP action must deliver without a core or a second STOP")
            elif node.status == "delivered":
                require(node.edge.forced_stop_after_action,
                        "A non-STOP terminal action must retain its actual forced STOP event")
        if node.status == "delivered":
            leaves[node.address] = node.observation
            counts["terminal_outputs"] += 1
            return
        require(depth < profile.horizon and 1 <= len(node.children) <= profile.cap+1,
                "Wrong actual capped-RR child count or unexecuted forced STOP")
        for i, child in enumerate(node.children):
            require(child.address == node.address+(i,), "A reached child is missing or reordered")
            visit(child)
    require(tree.address == () and tree.status == "active", "Start before the first action and preference")
    visit(tree)
    return nodes, leaves, counts


def tree_value(tree, profile, leaf_values, constant=lambda x:x, replacement=None):
    nodes, leaves, _ = inventory(tree, profile)
    require(set(leaf_values) == set(leaves), "Every actual STOP leaf must be retained once")
    if replacement is not None:
        require(replacement[0] in nodes and replacement[0], "Replace one entire actual nonroot child")
    def visit(node):
        if replacement is not None and node.address == replacement[0]:
            return replacement[1]
        if node.status == "delivered":
            return leaf_values[node.address]
        complement = 1
        for child in node.children:
            complement *= 1-visit(child)
        return constant(profile.active_upper)*(1-complement)
    return visit(tree)


def terminal_weights(node, mass=F(1)):
    if node.status == "delivered":
        return {node.address: mass}
    result = {}
    for child in node.children:
        for address, value in terminal_weights(child, mass/len(node.children)).items():
            require(address not in result, "Duplicate complete terminal output")
            result[address] = value
    require(sum(result.values(), F()) == mass, "The actual stopped terminal measure lost mass")
    return result


def first_path(node):
    path = []
    while node.status != "delivered":
        require(node.children and node.children[0].address == node.address+(0,), "Missing predetermined child0")
        node = node.children[0]
        path.append(node.address)
    return node, tuple(path)


def factor_bindings(tree, profile, include_core=True, terminal_families=("text", "raw_media")):
    nodes, leaves, _ = inventory(tree, profile)
    require(len(terminal_families) == len(set(terminal_families))
            and set(terminal_families) <= {"text", "raw_media"}, "Unknown emission factor family")
    result = {}
    for address, node in nodes.items():
        if not address:
            continue
        suffix = ".".join(map(str, address))
        if node.edge.stochastic_actor:
            result["actor:"+suffix] = ("actor", address)
        if include_core and node.edge.core_executed:
            result["core_H:"+suffix] = ("core_H", address)
        if address in leaves:
            for family in terminal_families:
                result[family+":"+suffix] = (family, address)
    return result


def whole_tree_score_surrogate(primal, factors, expected):
    """Tensor-compatible first-order API; each factor appears once.

The source of each score, conditional zero-mean identities and legitimate
outside-child baselines require the actual adapter's scientific qualification.
Auxiliary counts have no parameter score in this fixed-constant profile.
"""
    require(len(factors) == len(expected) and {row["edge_id"] for row in factors} == set(expected),
            "The complete actual stochastic factor population changed")
    result = primal
    for row in factors:
        require(expected[row["edge_id"]] == (row["family"], row["subtree"]), "Factor/subtree semantic identity changed")
        score, baseline = row["log_factor"], row["outside_subtree_baseline"]
        result = result + (primal-baseline).detach()*(score-score.detach())
    return result


def draw_potential_geometry(profile, coin):
    """Draw all finite potential counts BEFORE model calls, without state/target.

The returned potential tree is exogenous. Its actually executed, STOP-pruned
subtree is endogenous and must not be called parameter-independent geometry.
"""
    def visit(address):
        if len(address) == profile.horizon:
            return {"address": address, "potential_terminal": True}
        count, receipts = 1, []
        for trial in range(profile.cap):
            continued, receipt = coin(address, trial, profile.continue_coin)
            require(type(continued) is bool and isinstance(receipt, dict), "Owned exact auxiliary coin contract required")
            receipts.append({"trial": trial, "continued": continued, "receipt": receipt})
            if not continued:
                break
            count += 1
        return {"address": address, "coins": tuple(receipts),
                "children": tuple(visit(address+(j,)) for j in range(count))}
    return visit(())


def validate_potential_geometry(geometry, profile):
    """Reject incomplete/changed geometry before any model callback.

Receipts and correct independent rational coin generation remain a separately
qualified caller obligation. Merely matching this schema does not prove IID.
"""
    counts = {"potential_edges": 0, "potential_terminal_positions": 0, "auxiliary_coin_records": 0}
    def visit(node, address):
        require(isinstance(node, dict) and tuple(node.get("address", ())) == address,
                "Changed potential address")
        if len(address) == profile.horizon:
            require(set(node) == {"address", "potential_terminal"} and node["potential_terminal"] is True,
                    "A potential terminal is incomplete or has invented descendants")
            counts["potential_terminal_positions"] += 1
            return
        require(set(node) == {"address", "coins", "children"}, "Unknown potential active geometry fields")
        coins, children = node["coins"], node["children"]
        require(type(coins) is tuple and type(children) is tuple and 1 <= len(children) <= profile.cap+1,
                "Immutable potential children and coin receipts required")
        require(len(coins) == min(len(children), profile.cap), "Wrong geometric stopping-record count")
        for i, row in enumerate(coins):
            require(set(row) == {"trial", "continued", "receipt"} and row["trial"] == i
                    and type(row["continued"]) is bool and isinstance(row["receipt"], dict),
                    "Malformed auxiliary draw record")
            require(row["continued"] == (i < len(children)-1), "Coin outcomes disagree with the capped child count")
        counts["auxiliary_coin_records"] += len(coins)
        for i, child in enumerate(children):
            counts["potential_edges"] += 1
            visit(child, address+(i,))
    visit(geometry, ())
    return counts


@dataclass(frozen=True)
class Transition:
    state: object
    edge: Edge
    stopped: bool


def grow_actual_tree(profile, geometry, initial_state, clone, advance, deliver, state_identity):
    """Pure callback API for a future separately qualified neural adapter.

advance(parent_clone, depth, child_address) returns Transition; at the last
active decision it bundles any original deterministic forced STOP. deliver
returns a true canonical observation and a real receipt, never a payoff or
target. The entire tree is returned before leaf utilities are attached.
The address is only an RNG/audit namespace. Neither the actor nor the model
may consume child index, auxiliary count, potential geometry or total fork
budget as policy information; every child uses the same original K(.|state).
Numerical/I/O failures propagate; this is not the new absorbing-failure law.
"""
    validate_potential_geometry(geometry, profile)
    receipts = {}
    def visit(state, potential, edge=None):
        address = tuple(potential["address"])
        require(len(address) < profile.horizon and "children" in potential, "Incomplete reached potential geometry")
        parent_pin, children = state_identity(state), []
        require(1 <= len(potential["children"]) <= profile.cap+1, "Auxiliary count outside the frozen cap")
        for index, child_geometry in enumerate(potential["children"]):
            following = address+(index,)
            require(tuple(child_geometry["address"]) == following, "Geometry changed its child namespace")
            child_state = clone(state)
            require(state_identity(child_state) == parent_pin,
                    "A fork changed its retained full initial state before choosing an action")
            transition = advance(child_state, len(address), following)
            require(isinstance(transition, Transition) and type(transition.stopped) is bool
                    and isinstance(transition.edge, Edge),
                    "Original actual action/STOP result required")
            if transition.edge.selected_action == "stop":
                require(transition.stopped and not transition.edge.core_executed
                        and not transition.edge.forced_stop_after_action,
                        "The original STOP transition cannot execute a core or remain active")
            require(not transition.stopped or transition.edge.selected_action == "stop"
                    or transition.edge.forced_stop_after_action,
                    "Terminal delivery lacks an actual STOP/forced-STOP event")
            require(not transition.edge.forced_stop_after_action or transition.stopped,
                    "A forced STOP cannot remain active")
            require(state_identity(state) == parent_pin, "A realized child mutated its retained parent")
            if transition.stopped:
                observation, receipt = deliver(transition.state, following)
                require(observation is not None and isinstance(receipt, dict), "A complete actual terminal outcome is required")
                receipts[following] = receipt
                child = Node(following, "delivered", edge=transition.edge, observation=observation)
            else:
                require(len(following) < profile.horizon, "The original final forced STOP was omitted")
                child = visit(transition.state, child_geometry, transition.edge)
            children.append(child)
            require(state_identity(state) == parent_pin, "Delivery or descendants changed an original prefix")
        return Node(address, "active", tuple(children), edge=edge)
    tree = visit(initial_state, geometry)
    _, leaves, counts = inventory(tree, profile)
    require(set(receipts) == set(leaves), "A stopped terminal receipt was lost")
    return tree, receipts, counts
