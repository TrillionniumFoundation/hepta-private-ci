"""Read-only table backend; the old graph entry and dispatch are unchanged."""
from .contract import TableGraphEvidence

__all__ = ("TableGraphEvidence", "evaluate_graph")


def evaluate_graph(controller, *, expected_source_generation, work, trace):
    from .producer import evaluate_graph as run
    return run(controller, expected_source_generation=expected_source_generation,
               work=work, trace=trace)
