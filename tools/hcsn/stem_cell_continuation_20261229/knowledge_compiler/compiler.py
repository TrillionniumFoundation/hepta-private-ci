"""Compile explicit typed rules, without examples, into sparse Q24 matrices."""

from dataclasses import dataclass
from itertools import product
from pathlib import Path
import hashlib
import json
import numpy as np
from .schema import atoms_for, digest

Q = 1 << 24


def frozen(array):
    array = np.asarray(array, dtype="<i8")
    return np.frombuffer(array.tobytes(), dtype="<i8").reshape(array.shape)


@dataclass(frozen=True)
class Layer:
    inputs: int
    row_ptr: np.ndarray
    columns: np.ndarray
    values: np.ndarray
    bias: np.ndarray

    @classmethod
    def rows(cls, inputs, rows, biases):
        ptr, cols, values = [0], [], []
        for row in rows:
            for col, value in sorted(row.items()):
                if value:
                    cols.append(col)
                    values.append(value)
            ptr.append(len(cols))
        return cls(inputs, frozen(ptr), frozen(cols), frozen(values), frozen(biases))

    def row(self, index):
        a, b = self.row_ptr[index:index + 2]
        return self.columns[a:b], self.values[a:b]

    def prepare(self, bridge, mode="compact"):
        if mode not in ("compact", "sequential"):
            raise ValueError("unknown sparse packing plan")
        order = list(range(len(self.bias)))
        if mode == "compact":
            order.sort(key=lambda row: (int(self.columns[self.row_ptr[row]])
                                       if self.row_ptr[row] < self.row_ptr[row + 1] else -1, row))
        max_columns = 128 if mode == "compact" else 512
        groups, rows, support = [], [], set()
        for row in order:
            cols, _ = self.row(row)
            combined = support | set(map(int, cols))
            if rows and (len(rows) >= 128 or len(combined) > max_columns):
                groups.append((rows, sorted(support)))
                rows, support = [], set()
            rows.append(row)
            support.update(map(int, cols))
        if rows:
            groups.append((rows, sorted(support)))
        blocks = []
        for rows, columns in groups:
            if not columns:
                columns = [0]
            positions = {col: index for index, col in enumerate(columns)}
            packed = np.zeros((len(rows), len(columns) + 1), dtype="<i8")
            for out, row in enumerate(rows):
                cols, values = self.row(row)
                for col, value in zip(cols, values):
                    packed[out, positions[int(col)]] = value
                packed[out, -1] = self.bias[row]
            blocks.append(bridge.prepare(packed, rows, columns))
        return PreparedLayer(len(self.bias), blocks)


@dataclass(frozen=True)
class PreparedLayer:
    outputs: int
    blocks: list

    @property
    def dense_cells(self):
        return sum(b.rows.size * b.columns.size for b in self.blocks)

    def apply(self, bridge, features):
        result = np.empty(self.outputs, dtype="<i8")
        for block in self.blocks:
            result[block.rows] = bridge.affine(block, features)
        return result


@dataclass(frozen=True)
class Network:
    atoms: tuple
    sources: tuple
    domains: dict
    program_digest: str
    rule_names: tuple
    ground_rules: tuple
    conjunction: Layer
    conclusion: Layer

    def save(self, path):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=False)
        arrays = {}
        for name, layer in (("and", self.conjunction), ("or", self.conclusion)):
            for key in ("row_ptr", "columns", "values", "bias"):
                arrays[name + "_" + key] = getattr(layer, key)
        np.savez_compressed(path / "weights.npz", **arrays)
        manifest = dict(schema="hepta.hcsn.typed-horn-weights.q24.v1", atoms=self.atoms,
                        sources=self.sources, domains=self.domains, program_digest=self.program_digest,
                        rule_names=self.rule_names, ground_rules=self.ground_rules,
                        weight_sha256=hashlib.sha256((path / "weights.npz").read_bytes()).hexdigest(),
                        optimizer_steps=0, backward_calls=0, pretrained_model=False,
                        conjunction_inputs=self.conjunction.inputs, conclusion_inputs=self.conclusion.inputs,
                        parameter_count=sum(len(l.values) + len(l.bias) for l in (self.conjunction, self.conclusion)),
                        nonzero_edge_count=sum(len(l.values) for l in (self.conjunction, self.conclusion)))
        manifest["model_id"] = digest(manifest)
        (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        return manifest

    @classmethod
    def load(cls, path):
        path = Path(path)
        info = json.loads((path / "manifest.json").read_text())
        identity = info.pop("model_id")
        if info["schema"] != "hepta.hcsn.typed-horn-weights.q24.v1" or digest(info) != identity:
            raise ValueError("invalid network manifest")
        if hashlib.sha256((path / "weights.npz").read_bytes()).hexdigest() != info["weight_sha256"]:
            raise ValueError("weight artifact does not match manifest")
        with np.load(path / "weights.npz", allow_pickle=False) as data:
            layers = [Layer(info[field + "_inputs"], *(frozen(data[prefix + "_" + key]) for key in
                       ("row_ptr", "columns", "values", "bias")))
                      for prefix, field in (("and", "conjunction"), ("or", "conclusion"))]
        return cls(tuple(tuple(a) for a in info["atoms"]), tuple(info["sources"]), info["domains"],
                   info["program_digest"], tuple(info["rule_names"]), tuple(info["ground_rules"]), *layers)


def compile_program(program, domains, *, max_atoms=20000, max_ground_rules=200000):
    """The API deliberately has no fact, target, example, or evaluation argument."""
    relations = program.validate(domains)
    atoms = atoms_for(program, domains)
    if len(atoms) > max_atoms:
        raise ValueError("atom capacity exceeded")
    index = {atom: i for i, atom in enumerate(atoms)}
    rows, biases, conclusions, provenance = [], [], [], []
    for rule in program.rules:
        types = {}
        for literal in (*rule.body, rule.head):
            for term, kind in zip(literal.terms, relations[literal.relation].types):
                if term.startswith("?"):
                    types[term] = kind
        variables = sorted(types)
        for values in product(*(domains[types[v]] for v in variables)):
            binding = dict(zip(variables, values))
            row = {}
            for literal in rule.body:
                atom = (literal.relation, *(binding.get(term, term) for term in literal.terms))
                col = index[atom]
                row[col] = row.get(col, 0) + (-Q if literal.negative else Q)
            head = (rule.head.relation, *(binding.get(term, term) for term in rule.head.terms))
            rows.append(row)
            biases.append(Q // 2 - Q * sum(not p.negative for p in rule.body))
            conclusions.append(index[head])
            provenance.append(rule.name)
            if len(rows) > max_ground_rules:
                raise ValueError("ground-rule capacity exceeded")
    if not rows:
        raise ValueError("at least one grounded rule required")
    n = len(atoms)
    output_rows = [{i: Q} for i in range(n)]
    for neuron, conclusion in enumerate(conclusions):
        output_rows[conclusion][n + neuron] = Q
    sources = tuple(relations[a[0]].source for a in atoms)
    return Network(atoms, sources, {k: tuple(v) for k, v in domains.items()}, digest(program.data()),
                   tuple(r.name for r in program.rules), tuple(provenance),
                   Layer.rows(n, rows, biases), Layer.rows(n + len(rows), output_rows, [-Q // 2] * n))
