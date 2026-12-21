"""Actual CellOwner component: two prebound arms for each retained sample."""
import json
import time
from bindings import StepResult, PendingExecution, digest, exact
from ledger_contract import canonical, checked_return, identity, partition, ratio, wire
from ledger_store import protocol_digest


class ScoringComponent:
    def __init__(self, ledger, j, spec, scorer):
        self.ledger, self.j = ledger, j
        self.spec = json.loads(canonical(spec))
        self.scorer = scorer
        self.identity = identity(ledger.config_digest, protocol_digest(self.spec))

    def initial_state(self):
        return dict(schema="hepta.adaptive-promotion.scoring-state.v1", j=self.j,
                    protocol_digest=self.identity.bundle_digest, invocations=0)

    def step(self, payload, state, context):
        row = self.ledger.db.execute("SELECT * FROM promotion_attempts WHERE j=?", (self.j,)).fetchone()
        if (row is None or row["state"] != "CLAIMED" or state != self.initial_state()
                or context.partition != partition(self.ledger.config, self.j)
                or context.request_id != "confirmation" or context.identity != self.identity
                or payload != self.ledger._payload(dict(row))
                or context.retrieval_view != {"reservation_digest": json.loads(row["reservation"])["receipt_digest"]}):
            raise PendingExecution("original owner, frozen attempt and full batch required")
        if self.scorer is None or self.scorer.identity != self.spec["scorer_digest"]:
            raise ValueError("bound trusted scorer required")
        batch = json.loads(row["batch"])
        if len(batch["rows"]) != self.spec["expected_n"]:
            raise ValueError("fixed complete batch only")
        all_values, work = [], 1
        for ordinal, sample in enumerate(batch["rows"]):
            paired = {}
            for arm in ("candidate", "baseline"):
                self.ledger._call_start(self.j, ordinal, arm, sample)
                started = time.perf_counter_ns()
                try:
                    raw = self.scorer.score(
                        arm, self.spec[arm + "_digest"], json.loads(canonical(sample["payload"])),
                        dict(j=self.j, request=row["request"], ordinal=ordinal, receipt_id=sample["receipt_id"],
                             protocol_digest=row["protocol_digest"], reservation_digest=sample["reservation_digest"]))
                except BaseException as error:
                    elapsed = time.perf_counter_ns() - started
                    self.ledger._call_finish(self.j, ordinal, arm, "ERROR",
                                             dict(error_type=type(error).__name__), elapsed)
                    raise
                elapsed = time.perf_counter_ns() - started
                try:
                    observed = json.loads(canonical(raw, 16384))
                except BaseException:
                    observed = dict(invalid_return_type=type(raw).__name__)
                self.ledger._call_finish(self.j, ordinal, arm, "RETURNED", observed, elapsed)
                checked = checked_return(observed, self.spec, self.ledger.config)
                if self.scorer.identity != self.spec["scorer_digest"]:
                    raise ValueError("scorer identity changed during execution")
                paired[arm] = checked["metrics_q"]
                work += checked["work_units"]
            all_values.append(tuple(c - b for c, b in zip(paired["candidate"], paired["baseline"])))
        alphas = exact.allocation(ratio(self.ledger.config["delta"], "delta", proper=True), self.j,
                                  tuple(ratio(m["weight"], "weight") for m in self.spec["metrics"]))
        rules = []
        for g, (metric, alpha) in enumerate(zip(self.spec["metrics"], alphas)):
            result = exact.lower_gate(tuple(values[g] for values in all_values),
                                      bound_q=metric["bound_q"], threshold_q=metric["threshold_q"],
                                      expected_count=self.spec["expected_n"], alpha=alpha)
            rules.append(dict(metric=metric["id"], result=wire(result)))
        current = self.ledger.db.execute("SELECT state FROM promotion_attempts WHERE j=?", (self.j,)).fetchone()
        if current["state"] != "CLAIMED":
            raise PendingExecution("attempt was abandoned; numerical facts remain retained")
        output = dict(schema="hepta.adaptive-promotion.rule-result.v1", j=self.j,
                      protocol_digest=row["protocol_digest"], batch_digest=row["batch_digest"],
                      completed_rows=self.spec["expected_n"], arm_callbacks=2 * self.spec["expected_n"],
                      verdict="RULE_PASS" if all(r["result"]["passed"] for r in rules) else "RULE_HOLD",
                      metrics=rules, authority="NONE",
                      scope="conditional-iid assumptions remain external; no production adoption")
        next_state = dict(self.initial_state(), invocations=1, result_digest=digest(output))
        return StepResult(output, next_state, work)
