"""Targeted qualification of mutation, numeric, scope and append-only claims."""

from pathlib import Path
import hashlib
import numpy as np
from .compiler import Network, Q
from .runtime import Executor, TemporalBank
from .schema import ScopedFacts
from .reference import symbolic_closure


def weight_digest(network):
    h = hashlib.sha256()
    for layer in (network.conjunction, network.conclusion):
        h.update(str(layer.inputs).encode())
        for array in (layer.row_ptr, layer.columns, layer.values, layer.bias):
            h.update(array.tobytes())
    return h.hexdigest()


def patch_certificate(parent, candidate, path):
    old, new = parent.conjunction, candidate.conjunction
    count = len(old.bias)
    if candidate.atoms != parent.atoms or candidate.ground_rules[:count] != parent.ground_rules:
        raise AssertionError("append-only rule identity changed")
    if not all(np.array_equal(getattr(old, k), getattr(new, k)[:len(getattr(old, k))])
               for k in ("row_ptr", "columns", "values", "bias")):
        raise AssertionError("predecessor conjunction weights changed")
    added_rows, added_cols, added_values = [], [], []
    for i in range(len(parent.atoms)):
        oc, ov = parent.conclusion.row(i)
        nc, nv = candidate.conclusion.row(i)
        mask = nc < parent.conclusion.inputs
        if not np.array_equal(oc, nc[mask]) or not np.array_equal(ov, nv[mask]):
            raise AssertionError("predecessor conclusion weights changed")
        for c, value in zip(nc[~mask], nv[~mask]):
            added_rows.append(i)
            added_cols.append(int(c))
            added_values.append(int(value))
    if not np.array_equal(parent.conclusion.bias, candidate.conclusion.bias):
        raise AssertionError("predecessor conclusion bias changed")
    offset = int(new.row_ptr[count])
    np.savez_compressed(path, and_row_ptr=new.row_ptr[count:] - offset,
                        and_columns=new.columns[offset:], and_values=new.values[offset:],
                        and_bias=new.bias[count:], or_rows=added_rows, or_columns=added_cols, or_values=added_values)
    return dict(preserved_conjunction_rows=count, appended_conjunction_rows=len(new.bias) - count,
                preserved_old_or_columns=parent.conclusion.inputs,
                added_conclusion_edges=len(added_rows), parent_weights_sha256=weight_digest(parent),
                candidate_weights_sha256=weight_digest(candidate),
                certificate="New conjunctions require the external bridge predicate. If bridge is empty, every new unit is zero at every round; old weights and old state generator are identical.")


def integer_check(executor):
    rng = np.random.default_rng(5151)
    checked = 0
    for layer, size in ((executor.and_layer, executor.network.conjunction.inputs),
                        (executor.or_layer, executor.network.conclusion.inputs)):
        inputs = rng.integers(0, 2, size=size, dtype=np.int64) * Q
        for block in layer.blocks:
            got = executor.bridge.affine(block, inputs)
            matrix = np.frombuffer(block.weights.raw, dtype="<i8").reshape(len(block.rows), -1)
            expected = []
            for row in matrix:
                acc = int(row[-1]) * Q + sum(int(w) * int(x) for w, x in zip(row[:-1], inputs[block.columns]))
                expected.append(acc // Q if acc >= 0 else -((-acc) // Q))
            if got.tolist() != expected:
                raise AssertionError("HIA affine differs from arbitrary-precision integer accumulation")
            if np.any(np.abs(got) < Q // 2):
                raise AssertionError("Boolean threshold lost its half-unit margin")
            checked += len(got)
    return dict(exact_integer_outputs=checked, minimum_boolean_margin_q=Q // 2)


def contract_checks(program, network, bridge, case, adopted_path):
    executor = Executor(network, bridge)
    store = ScopedFacts(program, case["domains"])
    facts = [tuple(f) for f in case["facts"]]
    if any(f[0] == "blocked" for f in facts):
        raise ValueError("contract witness must have no blocked route")
    adds = [(f"a{i}", fact) for i, fact in enumerate(facts)]
    revision = store.update("A", 0, add=adds)
    grant_id, grant = next((i, f) for i, f in adds if f[0] == "grant")
    revision = store.update("A", revision, add=[("duplicate-grant", grant)])
    bank = TemporalBank(bridge)
    gates, _ = bank.advance("A", [0.0, 1.0, 0.0, 0.0], 2.0)
    observations = []
    def infer_scope(scope):
        result, rounds = executor.infer(store.facts(scope), gates)
        if result != symbolic_closure(program, store.facts(scope), gates):
            raise AssertionError("scope/revocation closure differs from reference")
        observations.append(dict(scope=scope, revision=store.revisions.get(scope, 0),
                                 query=case["target"] in result, closure=sorted(result), rounds=len(rounds)))
        return case["target"] in result
    if not infer_scope("A"):
        raise AssertionError("pre-revocation witness must enable target")
    revision = store.update("A", revision, retract=[grant_id])
    if not infer_scope("A"):
        raise AssertionError("one revoked duplicate incorrectly removed remaining support")
    revision = store.update("A", revision, retract=["duplicate-grant"])
    if infer_scope("A") or infer_scope("B"):
        raise AssertionError("revoked/scope-isolated facts leaked into inference")
    rejections = 0
    attempts = [lambda: store.update("B", 0, retract=[grant_id]),
                lambda: store.update("A", revision - 1, add=[("stale", grant)]),
                lambda: store.update("A", revision, add=[("bad", ("history_safe",))]),
                lambda: store.update("A", revision, add=[("bad", ("permit", *grant[1:]))]),
                lambda: store.update("A", revision, add=[("bad", ("at", grant[2], grant[1]))]),
                lambda: executor.infer([("history_safe",)], gates)]
    snapshot = (dict(store.records["A"]), dict(store.revisions))
    for attempt in attempts:
        try:
            attempt()
        except ValueError:
            rejections += 1
        else:
            raise AssertionError("invalid source, revision, scope or type accepted")
    if snapshot != (store.records["A"], store.revisions):
        raise AssertionError("rejected transaction changed state")
    bank = TemporalBank(bridge)
    bank.advance("history-A", [1.0, 1.0, 0.0, 0.0], 12.0)
    ag, ar = bank.advance("history-A", [0.0, 1.0, 0.0, 0.0], 2.0)
    bg, br = bank.advance("history-B", [0.0, 1.0, 0.0, 0.0], 2.0)
    ax, _ = executor.infer(facts, ag)
    bx, _ = executor.infer(facts, bg)
    if case["target"] in ax or case["target"] not in bx:
        raise AssertionError("identical final events must differ under the history witness")
    loaded = Network.load(adopted_path)
    if weight_digest(loaded) != weight_digest(network):
        raise AssertionError("saved weights do not reproduce the candidate")
    restored, _ = Executor(loaded, bridge).infer(facts, bg)
    if restored != bx:
        raise AssertionError("cold weight reload changed closure")
    return dict(revocation_scope_snapshots=observations, rejection_checks=rejections,
                history_witness=dict(same_last_event=True, old_risk=ar, no_old_risk=br,
                                     target_with_risk_history=False, target_without_risk_history=True),
                saved_weights_reload_exact=True)
