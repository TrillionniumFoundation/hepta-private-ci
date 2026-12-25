"""Chronological, offline adoption bookkeeping; no runtime or filesystem authority."""
from fractions import Fraction
from exact_metrics import complete_seed_chain_gains, integer, numeric_selection, require
from chain_records import (ARMS, SEEDS, FrozenSet, checked_head, evaluation,
                           fresh_claims, keys, next_use, owner_load, row_digest, sha, token)

OUTCOMES = {"NO_UPDATE", "FAILED_NO_CANDIDATE", "NO_ADOPTION", "REJECT",
            "ACCEPT", "NOT_RUN_BLOCKED"}
FAILURES = {"FAILED_NO_CANDIDATE", "NO_ADOPTION", "NOT_RUN_BLOCKED"}

class StudyChain:
    def __init__(self, initial_heads, fixed_profile_sha256, evaluation_sets):
        self.profile = sha(fixed_profile_sha256, "shared fixed profile")
        require(type(initial_heads) is dict and set(initial_heads) == set(SEEDS),
                "all eight original initial heads, no replacement seeds")
        require(type(evaluation_sets) is dict and set(evaluation_sets) == {"V1", "V2", "E"},
                "three fixed evaluation sets")
        require(all(type(v) is FrozenSet and v.role == k for k, v in evaluation_sets.items()),
                "original frozen set objects")
        require(not set(evaluation_sets["V1"].ids) & set(evaluation_sets["V2"].ids),
                "validation generations must use different fixed windows")
        subject_sets = [set(evaluation_sets[k].subjects) for k in ("V1", "V2", "E")]
        require(all(not subject_sets[a] & subject_sets[b] for a, b in ((0, 1), (0, 2), (1, 2))),
                "validation and E subjects must be disjoint")
        self.sets = dict(evaluation_sets)
        self.initial = {s: checked_head(initial_heads[s], self.profile) for s in SEEDS}
        self.states = {(a, s): {"heads": [self.initial[s]], "closed": [], "blocked": False, "e": []}
                       for a in ARMS for s in SEEDS}
        self.phase, self.events = "SELECTIONS", []
        self.seen_invocations, self.seen_receipts = set(), set()

    def state(self, arm, seed):
        require(type(arm) is str and arm in ARMS, "fixed arm")
        require(type(seed) is int and seed in SEEDS, "fixed seed")
        return self.states[(arm, seed)]

    def _commit_claims(self, claims):
        invocations, receipts = fresh_claims(claims, self.seen_invocations, self.seen_receipts)
        self.seen_invocations.update(invocations)
        self.seen_receipts.update(receipts)

    def close_generation(self, arm, seed, generation, record):
        require(self.phase == "SELECTIONS", "no selection or tuning after E release")
        state = self.state(arm, seed)
        integer(generation, 1, 2, "two fixed generations")
        require(generation == len(state["closed"]) + 1, "original generation order, once each")
        keys(record, ("outcome", "parent", "candidate", "parent_load", "parent_evaluation",
                      "candidate_evaluation", "next_use", "failure_receipt_sha256",
                      "failure_invocation_id", "failure_completion"), "generation schema")
        outcome = record["outcome"]
        require(type(outcome) is str and outcome in OUTCOMES, "generation outcome")
        parent = checked_head(record["parent"], self.profile)
        require(parent == state["heads"][-1], "generation must use actual previously retained full head")
        candidate = None if record["candidate"] is None else checked_head(record["candidate"], self.profile)
        if candidate is not None:
            require(candidate.qk24_sha256 == parent.qk24_sha256, "fixed Q/K parameters changed")
        require(not state["blocked"] or outcome == "NOT_RUN_BLOCKED",
                "unresolved operation blocks new work for this unit")
        require(outcome != "NOT_RUN_BLOCKED" or state["blocked"], "blocked closure needs earlier unknown")
        failed = outcome in FAILURES
        if failed:
            sha(record["failure_receipt_sha256"], "retained original failure")
            require(type(record["failure_completion"]) is str and
                    record["failure_completion"] in {"CONFIRMED_FAILURE", "UNRESOLVED", "NOT_STARTED"},
                    "explicit original failure completion")
        else:
            require(record["failure_receipt_sha256"] is None and record["failure_completion"] is None and
                    record["failure_invocation_id"] is None,
                    "successful or numeric-reject closure is not a failure receipt")
        claims, parent_metric, candidate_metric = [], None, None
        if failed and record["failure_completion"] != "NOT_STARTED":
            operation = token(record["failure_invocation_id"], "original failed operation")
            claims.append((operation, record["failure_receipt_sha256"]))
        else:
            require(record["failure_invocation_id"] is None, "no invented operation for NOT_STARTED")
        if record["parent_load"] is not None:
            claims.append(owner_load(record["parent_load"], parent))
        absent_work = all(record[k] is None for k in ("candidate", "parent_load",
                          "parent_evaluation", "candidate_evaluation", "next_use"))
        require(not failed or record["failure_completion"] != "NOT_STARTED" or absent_work,
                "NOT_STARTED cannot contain scientific work")
        require(generation == 1 or record["parent_load"] is not None or
                outcome in {"FAILED_NO_CANDIDATE", "NOT_RUN_BLOCKED"} and absent_work,
                "generation2 requires a new actual accepted-payload owner read")
        expected = self.sets["V" + str(generation)]
        if record["parent_evaluation"] is not None:
            parent_metric, ids = evaluation(record["parent_evaluation"], parent, expected)
            claims.extend(ids)
        if record["candidate_evaluation"] is not None:
            require(candidate is not None, "candidate evaluation without candidate")
            candidate_metric, ids = evaluation(record["candidate_evaluation"], candidate, expected)
            claims.extend(ids)
        gate = None
        if parent_metric is not None and candidate_metric is not None:
            gate = numeric_selection(parent_metric, candidate_metric)
        if outcome == "NO_UPDATE":
            require(arm == "frozen" and candidate is None and parent_metric is not None and
                    candidate_metric is None and record["next_use"] is None,
                    "frozen reads actual V and never counts automatic acceptance")
        elif outcome == "FAILED_NO_CANDIDATE":
            require(candidate is None and candidate_metric is None and record["next_use"] is None,
                    "failed optimizer has no invented candidate or use")
        elif outcome == "NO_ADOPTION":
            require(arm != "frozen" and candidate is not None and record["next_use"] is None,
                    "retained failed candidate, no confirmed accepted next-use")
        elif outcome == "NOT_RUN_BLOCKED":
            require(record["failure_completion"] == "NOT_STARTED" and candidate is None and
                    all(record[k] is None for k in ("parent_load", "parent_evaluation",
                        "candidate_evaluation", "next_use")), "blocked closure performs zero new work")
        else:
            require(arm != "frozen" and candidate is not None and gate is not None,
                    "one complete candidate and both original validation runs")
            if outcome == "REJECT":
                require(gate["status"] == "NUMERIC_REJECT" and record["next_use"] is None,
                        "rejection retains parent and cannot claim candidate use")
            else:
                require(gate["status"] == "NUMERIC_ADMISSIBLE" and
                        candidate.numeric49_sha256 != parent.numeric49_sha256,
                        "accept requires strict gate and changed actual numeric parameters")
                require(record["next_use"] is not None, "accept requires original next-use")
                claims.append(next_use(record["next_use"], candidate,
                                       set(self.sets["V1"].ids) | set(self.sets["V2"].ids)))
        if arm == "frozen":
            require(candidate is None and outcome in {"NO_UPDATE", "FAILED_NO_CANDIDATE", "NOT_RUN_BLOCKED"},
                    "frozen never submits a candidate")
        fresh_claims(claims, self.seen_invocations, self.seen_receipts)
        record_sha = row_digest(record)
        selected = candidate if outcome == "ACCEPT" else parent
        entry = {"ordinal": len(self.events), "kind": "GENERATION_CLOSED", "arm": arm,
                 "seed": seed, "generation": generation, "outcome": outcome,
                 "record_sha256": record_sha, "parent": parent.to_json(),
                 "candidate": None if candidate is None else candidate.to_json(),
                 "retained": selected.to_json(), "numeric_gate": gate,
                 "next_use_confirmed_in_projection": outcome == "ACCEPT",
                 "failure_receipt_sha256": record["failure_receipt_sha256"],
                 "failure_invocation_id": record["failure_invocation_id"],
                 "failure_completion": record["failure_completion"]}
        self._commit_claims(claims)
        state["closed"].append(entry)
        state["heads"].append(selected)
        state["blocked"] |= record["failure_completion"] == "UNRESOLVED"
        self.events.append(entry)
        return dict(entry)

    def release_e(self, coordinator_receipt_sha256):
        require(self.phase == "SELECTIONS", "E may be released exactly once")
        require(all(len(s["closed"]) == 2 for s in self.states.values()),
                "all 56 planned units need both closures or retained failures")
        sha(coordinator_receipt_sha256, "original coordinator release receipt")
        entry = {"ordinal": len(self.events), "kind": "E_RELEASED",
                 "closed_units": 56, "closed_generations": 112,
                 "coordinator_receipt_sha256": coordinator_receipt_sha256,
                 "runtime_authority": False}
        self.phase = "E"
        self.events.append(entry)
        return dict(entry)

    def record_e(self, arm, seed, slot, head_record, evidence):
        require(self.phase == "E", "E is unavailable before all selections close")
        state = self.state(arm, seed)
        integer(slot, 0, 2, "theta0/adopted1/adopted2")
        require(slot == len(state["e"]), "each actual E slot exactly once in original order")
        require(not state["blocked"], "unresolved unit cannot dispatch an E replacement")
        head = checked_head(head_record, self.profile)
        require(head == state["heads"][slot], "unadopted candidate or different full payload on E")
        metric, claims = evaluation(evidence, head, self.sets["E"])
        fresh_claims(claims, self.seen_invocations, self.seen_receipts)
        evidence_sha = row_digest(evidence)
        entry = {"ordinal": len(self.events), "kind": "E_RECORDED", "arm": arm,
                 "seed": seed, "slot": slot, "head": head.to_json(),
                 "record_sha256": evidence_sha, "metric": metric.to_json()}
        self._commit_claims(claims)
        state["e"].append(metric)
        self.events.append(entry)
        return dict(entry)

    def summary(self):
        arms = {}
        for arm in ARMS:
            values = {s: tuple(self.states[(arm, s)]["e"])
                      if len(self.states[(arm, s)]["e"]) == 3 else None for s in SEEDS}
            gains = complete_seed_chain_gains(values)
            double = sum(len(self.states[(arm, s)]["closed"]) == 2 and
                         all(x["outcome"] == "ACCEPT" for x in self.states[(arm, s)]["closed"])
                         for s in SEEDS)
            def positive(row):
                return row is not None and Fraction(row["numerator"], row["denominator"]) > 0
            arms[arm] = {"gains": gains, "double_accept_chains": double,
                         "planned_seed_denominator": 8,
                         "descriptive_chain_success": gains["status"] == "COMPLETE_DESCRIPTIVE" and
                         double >= 6 and positive(gains["mean_gain01"]) and positive(gains["mean_gain12"])}
        return {"schema": "hepta.learn.chain.structural-summary.v1", "phase": self.phase,
                "planned_units": 56, "planned_generations": 112,
                "closed_generations": sum(len(s["closed"]) for s in self.states.values()),
                "complete_E_units": sum(len(s["e"]) == 3 for s in self.states.values()),
                "unresolved_units": sum(s["blocked"] for s in self.states.values()),
                "distinct_projected_operations": len(self.seen_invocations),
                "events": len(self.events), "arms": arms,
                "actual_runtime_provenance_verified": False, "cost_limits_verified": False,
                "new_model_calls_by_this_checker": 0, "rsi_verified": False,
                "scope": "normalized original-record structure; actual A2 raw authentication and cost remain separate"}
