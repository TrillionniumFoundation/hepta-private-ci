"""Finite visible-tree solver: recursive NDU and external risk stay separate."""
from dataclasses import dataclass
from itertools import product
import math

ETA, PRICE, GUARD = 4., .0005, 1e-12
VERTICES = ((14/16, 1/16, 1/16), (1/16, 14/16, 1/16), (1/16, 1/16, 14/16))
WORDS = tuple(product(range(3), repeat=5))


@dataclass(frozen=True)
class Node:
    key: str
    generation: int
    terminal_ce: float
    readout: tuple
    coefficients: tuple
    original_policy: tuple
    probability_plus: tuple
    children: tuple


@dataclass(frozen=True)
class Context:
    index: int
    root: str
    nodes: dict
    decision_keys: tuple

    def validate(self):
        if self.index not in (0, 1) or len(self.nodes) != 21:
            raise ValueError("this profile requires two 21-node contexts")
        if self.root not in self.nodes or self.nodes[self.root].generation != 0:
            raise ValueError("one actual generation-zero visible root is required")
        decisions = tuple(sorted((key for key, node in self.nodes.items()
            if node.generation < 2), key=lambda key: (self.nodes[key].generation, key)))
        if len(decisions) != 5 or self.decision_keys != decisions:
            raise ValueError("exactly five distinct canonically ordered visible decisions are required")
        incoming = {key: 0 for key in self.nodes}
        for key, node in self.nodes.items():
            if (node.key != key or node.generation not in (0, 1, 2)
                    or not math.isfinite(node.terminal_ce) or not 0 <= node.terminal_ce <= 1
                    or len(node.readout) != 8 or any(not math.isfinite(x) for x in node.readout)
                    or len(node.coefficients) != 3
                    or any(not math.isfinite(x) for x in node.coefficients)):
                raise ValueError("invalid finite physical node metadata")
            rho, cubic, amplitude = node.coefficients
            if not (.05 <= rho <= .125 and .02 <= cubic <= .0625
                    and .1 <= amplitude <= .25 and 2*amplitude*1.35 < 1):
                raise ValueError("the frozen driver domain and monotonicity box are required")
            if len(node.original_policy) != 3 or any(not math.isfinite(x) or x < 0
                    for x in node.original_policy) or abs(math.fsum(node.original_policy)-1) > 2e-13:
                raise ValueError("invalid original actor probability law")
            if node.generation == 2:
                if node.children or node.probability_plus or node.original_policy != (1., 0., 0.):
                    raise ValueError("terminal nodes have only forced Emit")
                continue
            if (len(node.children) != 4 or len(node.probability_plus) != 2
                    or any(not math.isfinite(p) or not 1/16 <= p <= 15/16
                           for p in node.probability_plus)
                    or any(x < 1/16-2e-15 for x in node.original_policy)):
                raise ValueError("two bounded visible binary kernels and floor actions are required")
            for child in node.children:
                if child not in self.nodes or self.nodes[child].generation != node.generation+1:
                    raise ValueError("invalid physical child mapping")
                incoming[child] += 1
        if incoming[self.root] != 0 or any(count != 1 for key, count in incoming.items()
                                          if key != self.root):
            raise ValueError("shared visible decision DAGs are not this strict tree profile")
        return self


@dataclass(frozen=True)
class Point:
    value: float
    moment: float
    work: float
    word: tuple


class FrozenDriver:
    """Use the already frozen original weighted-implicit scalar kernel."""
    def __init__(self, module):
        self.module = module
        self.box = module.ContinuationBox(-.35, 1.)
        self.calls = 0

    def __call__(self, node, minus, plus, probability):
        coefficients = self.module.coefficients_from_features(list(node.readout))
        actual = (coefficients.rho, coefficients.cubic, coefficients.amplitude)
        if actual != node.coefficients:
            raise ValueError("exported coefficients differ from the frozen original readout")
        self.calls += 1
        return self.module.implicit_bernoulli((minus, plus), probability,
                                             coefficients, self.box).value


def parse_export(data):
    if (data["price"] != PRICE or data["eta"] != ETA
            or data["profile"] != "hepta.qvi.observable-floor.lookup.v1.h1.eta4.cap40"
            or data["root_source_manifest_sha256"] != "94708180c32015a1358dcf739fcb205d631cb43662d8f0608813dc1eb97ae0a8"
            or data["execution_batch_size"] != 1
            or any(data[flag] for flag in ("history_paths_used_as_policy_inputs",
                "state_quantization_used", "private_data_or_natural_media_used"))
            or tuple(model["name"] for model in data["models"]) != ("anchor", "selected")):
        raise ValueError("the fixed two-model cap40 export is required")
    if any(data["tariff"][key] != value for key, value in
           (("init", 1), ("emit", 3), ("refine", 18), ("cap", 40))):
        raise ValueError("the initial/refine/emit hard-budget contract differs")
    result = {}
    for model in data["models"]:
        contexts = []
        for item in model["contexts"]:
            nodes = {}
            for key, row in item["nodes"].items():
                if (row["remaining_units"] != 39-18*row["generation"]
                        or row["q_emit"] != row["terminal_ce"]-3*PRICE):
                    raise ValueError("a node clock or original Emit fee differs")
                refinements = row["refinements"]
                children, probabilities = [], []
                if row["generation"] < 2:
                    for action in ("1", "2"):
                        branch = refinements[action]
                        if branch["fee_units"] != 18 or branch["current_fee"] != 18*PRICE:
                            raise ValueError("exported current refinement cost differs")
                        probabilities.append(branch["p_plus"])
                        children.extend((branch["minus"], branch["plus"]))
                elif refinements:
                    raise ValueError("a forced terminal node has a refinement")
                coefficients = row["coefficients"]
                nodes[key] = Node(key, row["generation"], row["terminal_ce"], tuple(row["readout"]),
                    tuple(coefficients[name] for name in ("rho", "cubic", "amplitude")),
                    tuple(row["original_pi"]), tuple(probabilities), tuple(children))
            context = Context(item["index"], item["root_key"], nodes, tuple(item["decision_keys"]))
            contexts.append(context.validate())
        if tuple(c.index for c in contexts) != (0, 1):
            raise ValueError("the two fixed contexts must retain their original order")
        result[model["name"]] = tuple(contexts)
    return result


def blank_word():
    return (-1,)*5


def combine_words(words, position, choice):
    result = [-1]*5
    for word in words:
        for index, value in enumerate(word):
            if value != -1:
                if result[index] != -1:
                    raise ValueError("overlapping subtree decisions: a shared-state DAG was unfolded")
                result[index] = value
    if result[position] != -1:
        raise ValueError("a node decision overlaps its descendants")
    result[position] = choice
    return tuple(result)


def leaf(node):
    value = node.terminal_ce-3*PRICE
    return Point(value, math.exp(-ETA*value), 3., blank_word())


def backup(node, children, probability, driver, word):
    q_values = [node.terminal_ce-3*PRICE]
    task_moments = [math.exp(-ETA*q_values[0])]
    work = [3.]
    for action in range(2):
        minus, plus = children[2*action:2*action+2]
        p = node.probability_plus[action]
        q_values.append(driver(node, minus.value, plus.value, p)-18*PRICE)
        task_moments.append(math.exp(ETA*18*PRICE)*math.fsum(((1-p)*minus.moment, p*plus.moment)))
        work.append(18+math.fsum(((1-p)*minus.work, p*plus.work)))
    value = -math.log(math.fsum(w*math.exp(-ETA*q) for w, q in zip(probability, q_values)))/ETA
    moment = math.fsum(w*m for w, m in zip(probability, task_moments))
    expected_work = math.fsum(w*c for w, c in zip(probability, work))
    if not (math.isfinite(value) and -.0195-2e-13 <= value <= 1+2e-13
            and math.isfinite(moment) and moment > 0 and math.isfinite(expected_work)
            and 3-2e-13 <= expected_work <= 39+2e-13):
        raise FloatingPointError("a finite backup left its declared range")
    return Point(value, moment, expected_work, word)


def conservative_frontier(points, node_key, deletions):
    """Retain near ties; remove only strict two-coordinate dominance."""
    kept = []
    ordered = sorted(points, key=lambda p: p.word)
    for point in ordered:
        dominators = [other for other in ordered
            if other.value > point.value+GUARD and other.moment < point.moment-GUARD]
        if dominators:
            witness = min(dominators, key=lambda p: p.word)
            deletions.append({"node_key": node_key, "deleted_word": point.word,
                "witness_word": witness.word, "deleted_value": point.value,
                "witness_value": witness.value, "deleted_moment": point.moment,
                "witness_moment": witness.moment})
        else:
            kept.append(point)
    if not kept:
        raise AssertionError("finite strict Pareto pruning cannot remove every point")
    return kept


def solve_frontier(context, driver):
    context.validate()
    positions = {key: index for index, key in enumerate(context.decision_keys)}
    deletions, node_records = [], {}

    def visit(key):
        node = context.nodes[key]
        if node.generation == 2:
            node_records[key] = {"generated": 1, "retained": 1}
            return [leaf(node)]
        child_sets = [visit(child) for child in node.children]
        points = []
        for children in product(*child_sets):
            for choice, policy in enumerate(VERTICES):
                word = combine_words([child.word for child in children], positions[key], choice)
                points.append(backup(node, children, policy, driver, word))
        kept = conservative_frontier(points, key, deletions)
        node_records[key] = {"generated": len(points), "retained": len(kept)}
        return kept

    frontier = visit(context.root)
    if any(-1 in point.word for point in frontier):
        raise AssertionError("a complete root policy has an unassigned visible decision")
    return frontier, {"nodes": node_records, "deletions": deletions,
                      "root_frontier_count": len(frontier)}


def evaluate_complete_policy(context, driver, word=None):
    """Full reverse traversal without the subtree frontier construction."""
    context.validate()
    if word is not None and word not in WORDS:
        raise ValueError("the policy word is outside the frozen finite grid")
    positions = {key: index for index, key in enumerate(context.decision_keys)}
    values = {}
    for key in sorted(context.nodes, key=lambda k: (context.nodes[k].generation, k), reverse=True):
        node = context.nodes[key]
        if node.generation == 2:
            values[key] = leaf(node)
        else:
            children = [values[child] for child in node.children]
            choice = -1 if word is None else word[positions[key]]
            policy = node.original_policy if word is None else VERTICES[choice]
            partial = blank_word() if word is None else combine_words(
                [child.word for child in children], positions[key], choice)
            values[key] = backup(node, children, policy, driver, partial)
    return values[context.root]


def full_context_enumeration(context, driver):
    return [evaluate_complete_policy(context, driver, word) for word in WORDS]


def combine_contexts(left, right):
    initial_multiplier = math.exp(ETA*PRICE)
    ndu_moment = initial_multiplier*math.fsum((math.exp(-ETA*left.value),
                                               math.exp(-ETA*right.value)))/2
    moment = initial_multiplier*math.fsum((left.moment, right.moment))/2
    return {"ndu": -math.log(ndu_moment)/ETA, "ndu_order_moment": ndu_moment,
            "moment": moment, "net_ce": -math.log(moment)/ETA,
            "mean_work": 1+math.fsum((left.work, right.work))/2,
            "maximum_work": 40}


def eligibility(candidate, baseline_moment, *, is_baseline=False):
    difference = candidate["moment"]-baseline_moment
    return {"moment_minus_baseline": difference,
            "guard_ambiguous": not is_baseline and abs(difference) <= GUARD,
            "eligible": is_baseline or difference <= -GUARD}


def best_candidate(candidates):
    eligible = [row for row in candidates if row["eligible"]]
    if not eligible:
        raise ValueError("the fixed baseline must always be a candidate")
    return min(eligible, key=lambda row: (row["ndu_order_moment"], row["rank"]))
