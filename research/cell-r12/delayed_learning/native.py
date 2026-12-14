"""Bounded state statistics, compiled to native HIA; ownership stays in the host."""
import hashlib
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 4096


def build(directory):
    source = HERE.parents[1] / "cell-r10/hia/kernel.py"
    expected = "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426"
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError("compiler wrapper differs from the qualified R10 source")
    spec = importlib.util.spec_from_file_location("cell_r12_kernel", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.kernels.clear()

    def choose(compare, select, arithmetic, both, *scores):
        value, position = scores[0], 0
        for index, score in enumerate(scores[1:], 1):
            better = compare("gt", score, value)
            position = select(better, index, position)
            value = select(better, score, value)
        return position

    def credit(compare, select, arithmetic, both, old, vote, label):
        after = arithmetic("add", old, select(compare("eq", vote, label), 1, 0))
        return select(compare("le", after, LIMIT), after, -1)

    module.port("choose6", {f"x{i}": (0, LIMIT) for i in range(6)}, False,
                choose, lambda *values: values.index(max(values)))
    module.port("credit_add", dict(old=(0, LIMIT), vote=(0, 1), label=(0, 1)), False,
                credit, lambda old, vote, label: old + int(vote == label)
                if old + int(vote == label) <= LIMIT else -1)
    # build checks 4096 boundary cases per export, pins all 65 compiler sources,
    # checks actual machine-code hashes, and requires no interpreter fallback.
    return module.build(directory, directory)


class Operations:
    def __init__(self, functions):
        self.functions = functions
        self.calls = 0

    def choose(self, scores):
        self.calls += 1
        value = self.functions["choose6"](*scores)
        if not 0 <= value < 6:
            raise ValueError("invalid HIA selection")
        return value

    def add(self, score, vote, label):
        self.calls += 1
        value = self.functions["credit_add"](score, vote, label)
        if not 0 <= value <= LIMIT:
            raise ValueError("HIA credit budget exhausted")
        return value
