"""Qualification models derived from complete fixed-request atom tables."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from vector_contracts import Continue, Family, Model, Node, Stop, exact


@dataclass(frozen=True)
class Atom:
    mass: Fraction
    target: int
    observations: tuple
    terminal_factors: tuple


@dataclass(frozen=True)
class AtomLaw:
    law_id: str
    atoms: tuple


def atom_payload(laws):
    return [{"law_id": law.law_id, "atoms": [
        {"mass": str(a.mass), "fixed_target": a.target, "potential_observations": a.observations,
         "complete_stop_net_factors": [str(v) for v in a.terminal_factors]} for a in law.atoms]}
        for law in laws]


def checked_atoms(laws, depth):
    if type(laws) is not tuple or not 1 <= len(laws) <= 4 or type(depth) is not int or not 0 <= depth <= 4:
        raise ValueError("At most four laws and four potential observations are supported")
    if any(type(law) is not AtomLaw for law in laws):
        raise ValueError("Checked complete atom-law inputs are required")
    if len({law.law_id for law in laws}) != len(laws):
        raise ValueError("Atom law ids repeat")
    for law in laws:
        if type(law) is not AtomLaw or type(law.atoms) is not tuple or not 1 <= len(law.atoms) <= 16:
            raise ValueError("At most16 complete atoms per law are supported")
        total = Fraction(0)
        for atom in law.atoms:
            if (type(atom) is not Atom or type(atom.target) is not int or atom.target not in (0, 1)
                    or type(atom.observations) is not tuple or len(atom.observations) != depth
                    or any(type(bit) is not int or bit not in (0, 1) for bit in atom.observations)
                    or type(atom.terminal_factors) is not tuple or len(atom.terminal_factors) != 2):
                raise ValueError("Each atom fixes one target, all observations and both STOP factors")
            total += exact(atom.mass, "atom mass", positive=True)
            for value in atom.terminal_factors:
                exact(value, "complete net terminal factor", positive=True)
        if total != 1:
            raise ValueError("Each complete atom table must have exact mass one")


def matching(law, history):
    return tuple(a for a in law.atoms if a.observations[:len(history)] == history)


def build_model(laws, initial_weights, depth, *, factors=(Fraction(1), Fraction(1)),
                ndu_fee=0.01, stop_work=None):
    """Conditionals come from one whole table; Y is never an execution argument."""
    checked_atoms(laws, depth)
    if type(initial_weights) is not tuple or len(initial_weights) != len(laws):
        raise ValueError("Every complete law requires exactly one initial nominal weight")
    digests = tuple(hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
                    for row in atom_payload(laws))
    family = Family(tuple(law.law_id for law in laws), digests,
                    tuple((law.law_id, weight) for law, weight in zip(laws, initial_weights)))
    nodes = []
    stop_work = {} if stop_work is None else dict(stop_work)

    def node_name(history):
        return "h" + "".join(str(bit) for bit in history)

    def visit(history):
        rows = {law.law_id: matching(law, history) for law in laws}
        active = tuple(law.law_id for law in laws if rows[law.law_id])
        masses = {key: sum((a.mass for a in rows[key]), Fraction(0)) for key in active}
        actions = []
        for output in (0, 1):
            moments = tuple((key, sum((a.mass*a.terminal_factors[output] for a in rows[key]),
                                      Fraction(0))/masses[key]) for key in active)
            actions.append(Stop("stop"+str(output), moments, stop_work.get(history, 1)))
        if len(history) < depth:
            probabilities = tuple((key, tuple(sum((a.mass for a in rows[key]
                if a.observations[len(history)] == event), Fraction(0))/masses[key]
                for event in (0, 1))) for key in active)
            children = tuple(node_name(history+(event,)) if any(row[event] for _, row in probabilities)
                             else None for event in (0, 1))
            last = 0.0 if not history else float(2*history[-1]-1)
            features = (len(history)/4, last, 0.25, 0.5, 0.0, 0.0, 0.0, 0.0)
            actions.append(Continue("query", children, probabilities, factors, features, ndu_fee, 1))
            for event, child in enumerate(children):
                if child is not None:
                    visit(history+(event,))
        nodes.append(Node(node_name(history), active, tuple(actions)))

    visit(())
    return Model(family, "h", tuple(nodes))


def traverse_atom(model, plan, atom):
    """Independent atom execution; never reads compiled vector backups."""
    nodes = {n.node_id: n for n in model.nodes}
    node_id, depth, units, factor = model.root, 0, 0, Fraction(1)
    while True:
        action = next(a for a in nodes[node_id].actions if a.action_id == plan[0])
        units += action.work
        if type(action) is Stop:
            if plan[1]:
                raise ValueError("An atom execution STOP has children")
            return factor*atom.terminal_factors[int(action.action_id[-1])], units
        event = atom.observations[depth]
        factor *= action.cost_factors[event]
        child = action.children[event]
        if child is None or plan[1][event] is None:
            raise ValueError("A positive atom has no executable public child")
        node_id, plan, depth = child, plan[1][event], depth+1


def atom_moments(model, plan, laws):
    values, all_work = [], []
    for law in laws:
        total = Fraction(0)
        for atom in law.atoms:
            factor, units = traverse_atom(model, plan, atom)
            total += atom.mass*factor
            all_work.append(units)
        values.append(total)
    return tuple(values), max(all_work)
