"""Immutable finite trees and probability rows with exact saved-value semantics."""
from dataclasses import dataclass
from .arithmetic import ONE, ZERO, PROFILE, identity, require

MAX_NODES, MAX_TOKENS, MAX_DEPTH, MAX_BRANCH, MAX_COMPONENTS = 131071, 65536, 8, 32, 8


@dataclass(frozen=True, slots=True)
class Tree:
    children: tuple
    deltas: tuple
    tokens: tuple
    parent: tuple
    internal: tuple
    slots: tuple
    leaves: tuple
    depth: int
    identity: str

    @classmethod
    def build(cls, children, deltas, tokens, budget):
        require(type(children) in (list, tuple), "tree sequence")
        size = len(children)
        require(3 <= size <= MAX_NODES, "tree size")
        require(type(deltas) in (list, tuple) and type(tokens) in (list, tuple), "tree vectors")
        require(len(deltas) == len(tokens) == size, "tree vector shape")
        require(all(type(row) in (list, tuple) and (len(row) == 0 or 2 <= len(row) <= MAX_BRANCH)
                    for row in children), "children sequences")
        children, tokens = tuple(tuple(row) for row in children), tuple(tokens)
        parent, depths, slots = [None] * size, [0] * size, [-1] * size
        floors, internal, token_nodes = [], [], {}
        for node, row in enumerate(children):
            require(node == 0 or parent[node] is not None, "unreachable node")
            require(depths[node] <= MAX_DEPTH, "tree depth")
            if row:
                require(2 <= len(row) <= MAX_BRANCH and tokens[node] is None, "internal shape")
                floor = budget.value(deltas[node], input_value=True)
                require(floor > ZERO and budget.compare(budget.mul(floor, len(row)), ONE) < 0,
                        "node floor")
                slots[node] = len(internal)
                internal.append(node)
                for edge, child in enumerate(row):
                    require(type(child) is int and node < child < size, "canonical child order")
                    require(parent[child] is None, "duplicate child or multiple parents")
                    parent[child], depths[child] = (node, edge), depths[node] + 1
            else:
                require(deltas[node] is None, "leaf floor must be absent")
                token = tokens[node]
                require(type(token) is int and 0 <= token < MAX_TOKENS, "token id")
                require(token not in token_nodes, "duplicate token")
                token_nodes[token], floor = node, None
            floors.append(floor)
        require(children[0] and 2 <= len(token_nodes) <= MAX_TOKENS, "root or vocabulary")
        require(set(token_nodes) == set(range(len(token_nodes))), "contiguous token mapping")
        parts = [PROFILE, "tree", size]
        for row, floor, token in zip(children, floors, tokens):
            parts.extend((len(row), *row, floor, token))
        return cls(children, tuple(floors), tokens, tuple(parent), tuple(internal),
                   tuple(slots), tuple(token_nodes[t] for t in range(len(token_nodes))),
                   max(depths), identity(parts))

    def path_to_node(self, node):
        require(type(node) is int and 0 <= node < len(self.children), "node index")
        result = []
        while node:
            node, edge = self.parent[node]
            result.append((node, edge))
        return tuple(reversed(result))

    def token_path(self, token):
        require(type(token) is int and 0 <= token < len(self.leaves), "unknown token")
        return self.path_to_node(self.leaves[token])


@dataclass(frozen=True, slots=True)
class Model:
    tree: Tree
    rows: tuple
    identity: str

    @classmethod
    def build(cls, tree, rows, budget):
        require(type(tree) is Tree and type(rows) in (list, tuple), "model input")
        require(1 <= len(rows) <= MAX_COMPONENTS, "component count")
        checked, parts = [], [PROFILE, "model", tree.identity, len(rows)]
        for component in rows:
            require(type(component) in (list, tuple) and len(component) == len(tree.internal),
                    "component row count")
            block = []
            for node, row in zip(tree.internal, component):
                require(type(row) in (list, tuple) and len(row) == len(tree.children[node]),
                        "probability row shape")
                values = tuple(budget.value(v, input_value=True) for v in row)
                require(budget.total(values) == ONE, "probability row sum")
                require(all(budget.compare(v, tree.deltas[node]) >= 0 for v in values),
                        "probability floor")
                block.append(values)
                parts.extend(values)
            checked.append(tuple(block))
        return cls(tree, tuple(checked), identity(parts))

    def node_mass(self, component, node, budget):
        require(type(component) is int and 0 <= component < len(self.rows), "component index")
        mass = ONE
        for ancestor, edge in self.tree.path_to_node(node):
            mass = budget.mul(mass, self.rows[component][self.tree.slots[ancestor]][edge])
        return mass

    def leaf_probability(self, component, token, budget):
        self.tree.token_path(token)
        return self.node_mass(component, self.tree.leaves[token], budget)
