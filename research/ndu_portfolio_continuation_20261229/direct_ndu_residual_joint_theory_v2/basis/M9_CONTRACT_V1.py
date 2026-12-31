"""Bounded exact inputs for one fixed task, label space, law, and paid catalog."""
from dataclasses import dataclass
from fractions import Fraction

MAX_MODELS = 4
MAX_CONTEXTS = 4
MAX_LABELS = 256
MAX_NODES = 257
MAX_EDGES = 512
MAX_EVALUATIONS = 8
FLOOR = Fraction(1, 4096)


@dataclass(frozen=True)
class LogLeaf:
    context: int
    outcome: int


@dataclass(frozen=True)
class ChanceNode:
    children: tuple
    probabilities: tuple


@dataclass(frozen=True)
class PaidSupport:
    mask: int
    fees: tuple


@dataclass(frozen=True)
class Problem:
    task_id: str
    law_id: str
    fee_catalog_id: str
    label_ids: tuple
    model_ids: tuple
    predictions: tuple
    nodes: tuple
    supports: tuple
    information_scope: str = "OFFLINE_FIXED_MATRIX"

    def record(self):
        ratio = lambda x: [str(x.numerator), str(x.denominator)]
        nodes = []
        for node in self.nodes:
            if type(node) is LogLeaf:
                nodes.append(dict(kind="log_leaf", context=node.context, outcome=node.outcome))
            else:
                nodes.append(dict(kind="chance", children=list(node.children),
                    probabilities=[ratio(x) for x in node.probabilities]))
        return dict(task_id=self.task_id, law_id=self.law_id,
            fee_catalog_id=self.fee_catalog_id, label_ids=list(self.label_ids),
            model_ids=list(self.model_ids), information_scope=self.information_scope,
            predictions=[[[ratio(x) for x in row] for row in table]
                         for table in self.predictions], nodes=nodes,
            supports=[dict(mask=s.mask, fees=[ratio(x) for x in s.fees])
                      for s in self.supports])


def rational(value, work, label):
    work.take("admission")
    if type(value) is not Fraction:
        raise TypeError(label + ": exact Fraction required")
    if abs(value.numerator).bit_length() > 32 or value.denominator.bit_length() > 32:
        raise ValueError(label + ": rational input exceeds 32 bits")
    return value


def _name(value, maximum):
    return type(value) is str and 0 < len(value) <= maximum and value.isascii()


def validate(problem, work):
    if type(problem) is not Problem:
        raise TypeError("the exact Problem type is required")
    work.take("admission")
    if any(not _name(x, 96) for x in
           (problem.task_id, problem.law_id, problem.fee_catalog_id)):
        raise ValueError("bounded declared task, law, and fee identities required")
    if type(problem.information_scope) is not str or problem.information_scope != "OFFLINE_FIXED_MATRIX":
        raise ValueError("unobserved online predictions are outside this interface")
    for names, low, high in ((problem.label_ids, 2, MAX_LABELS),
                             (problem.model_ids, 1, MAX_MODELS)):
        if type(names) is not tuple or not low <= len(names) <= high:
            raise ValueError("bounded common label and model dimensions required")
        if any(not _name(x, 64) for x in names) or len(set(names)) != len(names):
            raise ValueError("distinct bounded label and model names required")
    k, labels = len(problem.model_ids), len(problem.label_ids)
    if type(problem.predictions) is not tuple or not 1 <= len(problem.predictions) <= MAX_CONTEXTS:
        raise ValueError("bounded tuple of fixed contexts required")
    for table in problem.predictions:
        if type(table) is not tuple or len(table) != k:
            raise ValueError("same complete model axis at every context required")
        for row in table:
            if type(row) is not tuple or len(row) != labels:
                raise ValueError("same complete label axis at every context required")
            for p in row:
                rational(p, work, "prediction")
                if not FLOOR <= p <= 1:
                    raise ValueError("prediction must lie in [1/4096,1]")
            if sum(row, Fraction(0)) != 1:
                raise ValueError("prediction row must already sum to one")
    if type(problem.nodes) is not tuple or not 1 <= len(problem.nodes) <= MAX_NODES:
        raise ValueError("one to257 ordered DAG nodes required")
    edges = 0
    for index, node in enumerate(problem.nodes):
        work.take("admission")
        if type(node) is LogLeaf:
            if (type(node.context) is not int or type(node.outcome) is not int
                    or not 0 <= node.context < len(problem.predictions)
                    or not 0 <= node.outcome < labels):
                raise ValueError("log leaf indices outside the common axes")
        elif type(node) is ChanceNode:
            if type(node.children) is not tuple or not 1 <= len(node.children) <= 256:
                raise ValueError("bounded nonempty child tuple required")
            if any(type(c) is not int or not 0 <= c < index for c in node.children):
                raise ValueError("children must be strictly earlier node indices")
            if len(set(node.children)) != len(node.children):
                raise ValueError("duplicate child indices are not canonical")
            if type(node.probabilities) is not tuple or len(node.probabilities) != len(node.children):
                raise ValueError("complete probability axis required")
            for p in node.probabilities:
                rational(p, work, "conditional probability")
                if not 0 <= p <= 1:
                    raise ValueError("conditional probabilities must be nonnegative")
            if sum(node.probabilities, Fraction(0)) != 1:
                raise ValueError("conditional law must already sum to one")
            edges += len(node.children)
        else:
            raise TypeError("unknown node type")
    if edges > MAX_EDGES:
        raise ValueError("DAG exceeds512 edges")
    seen, pending = set(), [len(problem.nodes) - 1]
    while pending:
        index = pending.pop()
        if index in seen:
            continue
        seen.add(index)
        node = problem.nodes[index]
        if type(node) is ChanceNode:
            pending.extend(node.children)
    if len(seen) != len(problem.nodes):
        raise ValueError("every node must belong to the root DAG, including zero-mass edges")
    if type(problem.supports) is not tuple or not 1 <= len(problem.supports) <= (1 << k) - 1:
        raise ValueError("bounded nonempty legal paid-support catalog required")
    previous = 0
    for support in problem.supports:
        if (type(support) is not PaidSupport or type(support.mask) is not int
                or not previous < support.mask < (1 << k)):
            raise ValueError("strictly ordered unique nonempty support masks required")
        previous = support.mask
        if type(support.fees) is not tuple or len(support.fees) != len(problem.nodes):
            raise TypeError("every support needs a complete node-fee tuple")
        for node, fee in zip(problem.nodes, support.fees):
            rational(fee, work, "declared paid fee")
            if not 0 <= fee <= Fraction(1, 32):
                raise ValueError("fee outside the invariant-domain allowance")
            if type(node) is LogLeaf and fee != 0:
                raise ValueError("terminal fees need an explicit internal charging node")
    work.check()
    return k


def weights_on_face(weights, k, mask, work):
    if type(weights) is not tuple or len(weights) != k:
        raise TypeError("complete exact weight tuple required")
    for index, weight in enumerate(weights):
        rational(weight, work, "weight")
        if not 0 <= weight <= 1 or (not (mask & (1 << index)) and weight != 0):
            raise ValueError("weights must belong to the declared closed face")
    if sum(weights, Fraction(0)) != 1:
        raise ValueError("weights must already sum to one")
