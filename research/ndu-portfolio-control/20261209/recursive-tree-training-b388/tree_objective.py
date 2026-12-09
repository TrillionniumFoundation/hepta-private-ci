"""Whole-tree harmonic training objective and hybrid-score surrogate.

This module is tensor-library agnostic: scalar objects must implement ordinary
arithmetic and detach(). It never samples, mutates a model, or invents a score.
The caller supplies the already qualified Hepta event-H score, with survival-V
implicit transport preserved in the live state graph.
"""

from dataclasses import dataclass


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class Node:
    address: tuple
    children: tuple = ()
    inverse: object = None
    income: object = None
    beta: object = None


def validate_tree(root):
    seen = set()

    def visit(node):
        require(isinstance(node.address, tuple) and node.address not in seen, "Tree address collision")
        seen.add(node.address)
        if node.children:
            require(node.inverse is None and node.income is not None and node.beta is not None,
                    "Internal node fields")
            require(tuple(child.address for child in node.children)
                    == tuple(node.address + (j,) for j in range(len(node.children))), "Child order")
            for child in node.children:
                visit(child)
        else:
            require(node.inverse is not None and node.income is None and node.beta is None,
                    "Terminal node fields")
    require(root.address == (), "Root address")
    visit(root)
    return seen


def root_inverse(root, replacement=None):
    """Evaluate the declared tree; replacement is (subtree address, constant)."""
    def value(node):
        if replacement is not None and node.address == replacement[0]:
            return replacement[1]
        if not node.children:
            return node.inverse
        mean = sum(value(child) for child in node.children) / len(node.children)
        return mean / (node.income * mean + node.beta)
    return value(root)


@dataclass(frozen=True)
class ScoreTerm:
    edge_id: str
    family: str
    subtree: tuple
    log_factor: object
    # A root-level baseline must be independent of this edge innovation given
    # its pre-edge information. Whole-subtree replacement is one valid source.
    baseline: object


@dataclass(frozen=True)
class GaussianProxy:
    # Both are the SAME numerical whole-tree smooth function. Only raw Gaussian
    # media are transported in the first and fixed in the second expression.
    transported: object
    fixed_raw: object


FAMILIES = {"core_H", "actor", "text", "raw_media"}


def build_surrogate(root, terms, expected_edges, gaussian_proxy=None):
    """Preserve the true root primal, replacing only its first-order gradient.

    expected_edges maps every realized stochastic-factor ID to its exact family
    and affected subtree address. It comes from a frozen executable plan, not
    from inspecting gradients after seeing an outcome. These checks do not prove
    conditional score identities or the independence of a supplied baseline.
    """
    addresses = validate_tree(root)
    require(len({term.edge_id for term in terms}) == len(terms), "Duplicate score factor")
    require({term.edge_id for term in terms} == set(expected_edges), "Missing or extra stochastic factor")
    primal = root_inverse(root)
    result = primal
    for term in terms:
        require(term.family in FAMILIES, "Unknown or double-counted base-innovation score")
        require(expected_edges[term.edge_id] == (term.family, term.subtree), "Factor binding mismatch")
        require(term.subtree in addresses and term.subtree != (), "Unknown affected subtree")
        coefficient = primal - term.baseline
        if gaussian_proxy is not None and term.family == "raw_media":
            coefficient = coefficient - gaussian_proxy.transported
        centered_log = term.log_factor - term.log_factor.detach()
        result = result + coefficient.detach() * centered_log
    if gaussian_proxy is not None:
        require(any(term.family == "raw_media" for term in terms), "Proxy has no Gaussian factor")
        correction = gaussian_proxy.transported - gaussian_proxy.fixed_raw
        result = result + correction - correction.detach()
    return result
