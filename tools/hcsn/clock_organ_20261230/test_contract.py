"""Hand-authored software checks, not the new-seed performance evaluation."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from .model import ClockOrgan, UnknownBayesBank
from .qualify import canonical_hash, consume, sha, sources, write_json


def event(value):
    x = np.zeros(32)
    x[0] = value
    return x


def semantic_snapshot(organ):
    """Execution cost is deliberately excluded from semantic rollback checks."""
    state = dict(last=organ.last, total=organ.total, observations=organ.observations,
        closed=organ.closed, pending=organ.pending is not None, margins=organ.margins.tolist(),
        ewma=organ.ewma.tolist(), core={name: dict(core=st.core_id, cursor=st.cursor,
        time=st.physical_time, b=st.boundary.tolist(), a=st.ready.tolist(), q=st.memory.tolist(),
        receipt=st.receipt, receipt_cursor=st.receipt_cursor) for name, st in organ.states.items()})
    for name, obj in (("hcsn", organ.hcsn_gate), ("ewma_gate", organ.ewma_gate), ("bayes", organ.bayes)):
        state[name] = {key: value.tolist() if isinstance(value, np.ndarray) else value
                       for key, value in obj.__dict__.items() if not callable(value)}
    return canonical_hash(state)


def rejected(action):
    try:
        action()
    except (ValueError, RuntimeError):
        return
    raise AssertionError("expected a rejected operation")


def run(output):
    frozen, checks = sources(), {}
    a, b = ClockOrgan(), ClockOrgan()
    for value in (1, -1):
        assert a.predict() == b.predict()
        a.observe(event(value)); b.observe(event(value))
    assert a.predict() == b.predict()
    a.observe(event(1)); b.observe(event(-1))
    ta, tb = a.terminal_query(), b.terminal_query()
    checks["same_prefix_same_committed_forecast"] = True
    checks["query_does_not_learn"] = ta["gate_weights_unchanged_by_query"] and tb["gate_weights_unchanged_by_query"]
    rejected(lambda: a.predict())
    c = ClockOrgan()
    rejected(lambda: c.observe(event(1)))
    forecast = c.predict()
    rejected(lambda: c.predict())
    rejected(lambda: c.terminal_query())
    rejected(lambda: c.observe(np.ones(32, dtype=complex)))
    forecast["probabilities"]["hcsn_fast"] = .99
    first = c.observe(event(1))
    assert abs(first["losses"]["hcsn_fast"]-math.log(2)) < 1e-14
    checks["phase_validation_and_returned_forecast_isolation"] = True
    c.predict()
    def fail(*args):
        raise RuntimeError("deliberate proposal failure")
    c.ewma_gate.observe = fail
    before = semantic_snapshot(c)
    rejected(lambda: c.observe(event(-1)))
    assert semantic_snapshot(c) == before and c.forward_calls == 4
    del c.ewma_gate.observe
    c.observe(event(-1))
    c.bayes.latent_score = fail
    before = semantic_snapshot(c)
    rejected(lambda: c.terminal_query())
    assert semantic_snapshot(c) == before and c.forward_calls == 8
    del c.bayes.latent_score
    terminal = c.terminal_query()
    assert c.forward_calls == 10 and all(v == 3 for v in terminal["core_cursors"].values())
    checks["failed_gate_and_query_proposals_preserve_semantic_state"] = True
    checks["complete_terminal_state_recorded"] = all(
        set(("boundary", "ready", "memory", "core_id", "cursor", "physical_time", "receipt", "receipt_cursor")) <= set(s)
        for s in terminal["complete_core_states"].values())
    rejected(lambda: consume(np.ones((2, 32), dtype=complex)))
    checks["cold_input_rejects_complex_before_cast"] = True
    bank = UnknownBayesBank()
    for value in [1]*96+[-1]*96:
        bank.observe(bank.forecast(), value)
    assert float(np.max(abs(bank.log_odds[bank.h == 0]))) < 1e-10
    checks["h0_log_odds_recovers_after_opposite_hand_evidence"] = True
    assert frozen == sources() and all(checks.values())
    result = dict(scope="Hand-authored software checks only; no evaluation seeds generated or evaluated.",
        checks=checks, actual_core_forward_calls=a.forward_calls+b.forward_calls+c.forward_calls,
        per_instance_forward_calls=[a.forward_calls,b.forward_calls,c.forward_calls],
        hand_sequences=[[1,-1,1],[1,-1,-1],[1,-1]],
        h0_bank_only_observations=192, source_sha256=frozen,
        check_script_sha256=sha(Path(__file__).read_bytes()),
        semantic_rollback_scope="Ordinary proposal exceptions in one Python process; execution cost may increase.",
        population_or_performance_claim=False)
    write_json(output, result)
    print(json.dumps(dict(output=str(output), checks=checks,
                          actual_core_forward_calls=result["actual_core_forward_calls"]), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
