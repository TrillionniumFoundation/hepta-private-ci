"""Paired scenario inputs with the unsmoothed-head numerical probability floor."""
from dataclasses import dataclass
from fractions import Fraction

MAX_MODELS = 4
MAX_MODALITIES = 4
MAX_CONTEXTS = 4
MAX_LABELS = 256
MAX_NODES = 257
MAX_EDGES = 512
MAX_EVALUATIONS = 8
FLOOR = Fraction(585, 1 << 22)


@dataclass(frozen=True)
class Modality:
    modality_id: str
    label_ids: tuple
    context_ids: tuple
    predictions: tuple


@dataclass(frozen=True)
class JointLogLeaf:
    scenario_id: str
    contexts: tuple
    outcomes: tuple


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
    utility_id: str
    model_ids: tuple
    modalities: tuple
    eta: tuple
    nodes: tuple
    supports: tuple
    information_scope: str = "OFFLINE_FIXED_MATRIX"

    def record(self):
        """Serialize an admitted input; this method is not an invalid-input parser."""
        ratio = lambda x: [str(x.numerator), str(x.denominator)]
        nodes = []
        for node in self.nodes:
            if type(node) is JointLogLeaf:
                nodes.append(dict(kind="joint_log_leaf", scenario_id=node.scenario_id,
                    contexts=list(node.contexts), outcomes=list(node.outcomes)))
            else:
                nodes.append(dict(kind="chance", children=list(node.children),
                    probabilities=[ratio(x) for x in node.probabilities]))
        return dict(task_id=self.task_id, law_id=self.law_id,
            fee_catalog_id=self.fee_catalog_id, utility_id=self.utility_id,
            model_ids=list(self.model_ids), eta=[ratio(x) for x in self.eta],
            information_scope=self.information_scope,
            law_semantics="FIXED_PAIRED_SCENARIOS_NOT_A_PRODUCT_OF_MARGINALS",
            modalities=[dict(modality_id=m.modality_id,
                label_ids=list(m.label_ids), context_ids=list(m.context_ids),
                predictions=[[[ratio(x) for x in row] for row in table]
                             for table in m.predictions]) for m in self.modalities],
            nodes=nodes, supports=[dict(mask=s.mask,
                fees=[ratio(x) for x in s.fees]) for s in self.supports])


def rational(value, work, label):
    work.take("admission")
    if type(value) is not Fraction:
        raise TypeError(label + ": exact Fraction required")
    if abs(value.numerator).bit_length() > 32 or value.denominator.bit_length() > 32:
        raise ValueError(label + ": rational input exceeds 32 bits")
    return value


def _name(value, maximum):
    return type(value) is str and 0 < len(value) <= maximum and value.isascii()


def _names(values, low, high, label):
    if type(values) is not tuple or not low <= len(values) <= high:
        raise ValueError(label + ": bounded tuple required")
    if any(not _name(x, 64) for x in values) or len(set(values)) != len(values):
        raise ValueError(label + ": distinct bounded names required")


def _probability_row(row, length, floor, work, label):
    if type(row) is not tuple or len(row) != length:
        raise ValueError(label + ": complete probability axis required")
    total = Fraction(0)
    for p in row:
        rational(p, work, label)
        if not floor <= p <= 1:
            raise ValueError(label + ": probability outside the declared range")
        work.take("normalization_add")
        total += p
    if total != 1:
        raise ValueError(label + ": row must already sum to one")


def validate(problem, work):
    if type(problem) is not Problem:
        raise TypeError("the exact multimodal Problem type is required")
    work.take("admission")
    if any(not _name(x, 96) for x in
           (problem.task_id, problem.law_id, problem.fee_catalog_id, problem.utility_id)):
        raise ValueError("bounded task, paired law, fee, and utility identities required")
    if type(problem.information_scope) is not str or problem.information_scope != "OFFLINE_FIXED_MATRIX":
        raise ValueError("unobserved online predictions are outside this interface")
    _names(problem.model_ids, 1, MAX_MODELS, "complete model bundles")
    k = len(problem.model_ids)
    if type(problem.modalities) is not tuple or not 1 <= len(problem.modalities) <= MAX_MODALITIES:
        raise ValueError("one to four complete declared modalities required")
    count = len(problem.modalities)
    if type(problem.eta) is not tuple or len(problem.eta) != count:
        raise TypeError("complete externally frozen utility tuple required")
    total = Fraction(0)
    for eta in problem.eta:
        rational(eta, work, "modality utility")
        if not 0 <= eta <= 1:
            raise ValueError("modality utility must be nonnegative and at most one")
        work.take("utility_sum")
        total += eta
    if total > 1:
        raise ValueError("modality utility sum must not exceed one")
    modality_names = set()
    for modality in problem.modalities:
        work.take("admission")
        if type(modality) is not Modality:
            raise TypeError("the exact Modality type is required")
        if not _name(modality.modality_id, 64) or modality.modality_id in modality_names:
            raise ValueError("distinct bounded modality identities required")
        modality_names.add(modality.modality_id)
        _names(modality.label_ids, 2, MAX_LABELS, "modality labels")
        _names(modality.context_ids, 1, MAX_CONTEXTS, "modality contexts")
        if type(modality.predictions) is not tuple or len(modality.predictions) != len(modality.context_ids):
            raise ValueError("every declared context needs a complete prediction table")
        for table in modality.predictions:
            if type(table) is not tuple or len(table) != k:
                raise ValueError("same complete model bundle axis at every modality/context required")
            for row in table:
                _probability_row(row, len(modality.label_ids), FLOOR, work, "prediction")
    if type(problem.nodes) is not tuple or not 1 <= len(problem.nodes) <= MAX_NODES:
        raise ValueError("one to 257 ordered DAG nodes required")
    edges, scenarios = 0, set()
    for index, node in enumerate(problem.nodes):
        work.take("admission")
        if type(node) is JointLogLeaf:
            if not _name(node.scenario_id, 96) or node.scenario_id in scenarios:
                raise ValueError("distinct bounded joint scenario identities required")
            scenarios.add(node.scenario_id)
            if (type(node.contexts) is not tuple or type(node.outcomes) is not tuple
                    or len(node.contexts) != count or len(node.outcomes) != count):
                raise TypeError("each scenario needs every modality context and outcome")
            for modality, context, outcome in zip(problem.modalities, node.contexts, node.outcomes):
                work.take("leaf_term_admission")
                if (type(context) is not int or type(outcome) is not int
                        or not 0 <= context < len(modality.context_ids)
                        or not 0 <= outcome < len(modality.label_ids)):
                    raise ValueError("joint leaf indices outside the declared modality axes")
        elif type(node) is ChanceNode:
            if type(node.children) is not tuple or not 1 <= len(node.children) <= 256:
                raise ValueError("bounded nonempty child tuple required")
            if any(type(c) is not int or not 0 <= c < index for c in node.children):
                raise ValueError("children must be strictly earlier node indices")
            if len(set(node.children)) != len(node.children):
                raise ValueError("duplicate child indices are not canonical")
            edges += len(node.children)
            if edges > MAX_EDGES:
                raise ValueError("DAG exceeds 512 edges")
            _probability_row(node.probabilities, len(node.children), Fraction(0),
                             work, "conditional law")
        else:
            raise TypeError("unknown multimodal node type")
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
            if type(node) is JointLogLeaf and fee != 0:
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
