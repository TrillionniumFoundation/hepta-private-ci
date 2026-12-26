"""Artificial records for offline chain qualification; these are not actual model runs."""
import copy
import hashlib
from exact_metrics import Q, InvalidEvidence, measure, stable_digest
from chain_records import ARMS, SEEDS, frozen_set
from chain_ledger import StudyChain

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

class Fixture:
    def __init__(self, name):
        self.name, self.counter, self.trace = name, 0, []
        self.profile = digest("artificial-common-profile")
        self.labels, self.sets = {}, {}
        for role, subjects, start in (("V1", [1, 2, 3], 0), ("V2", [4, 5, 6], 200),
                                       ("E", list(range(7, 16)), 0)):
            rows = []
            prefix = "test" if role == "E" else "train"
            for subject in subjects:
                for target in (0, 1):
                    for _ in range(16):
                        key = prefix + ":" + str(start + 2 * len(rows)).zfill(5)
                        rows.append({"id": key, "subject": subject, "target": target,
                                     "original_label": 2 if target else 3})
            self.labels[role] = rows
            ids = [r["id"] for r in rows]
            predictions = [{"id": r["id"], "reader_score_q24": Q // 2,
                            "committed_score_q24": Q // 2} for r in rows]
            metric = measure(role, ids, subjects, rows, predictions)
            self.sets[role] = frozen_set(role, ids, subjects, metric.evaluation_set_sha256)
        self.quality = {}
        self.heads = {(s, g): self.head(s, g) for s in SEEDS for g in (0, 1, 2)}
        self.ledger = StudyChain({s: self.heads[(s, 0)] for s in SEEDS},
                                 self.profile, self.sets)
        self.setup = {"artificial": True, "profile": self.profile,
                      "initial_heads": {s: self.heads[(s, 0)] for s in SEEDS},
                      "evaluation_sets": {k: {"ids": list(v.ids), "subjects": list(v.subjects),
                              "metric_set_sha256": v.metric_set_sha256} for k, v in self.sets.items()}}

    def head(self, seed, generation):
        key = str(seed) + "/" + str(generation)
        row = {"json_sha256": digest("json/" + key), "semantic_sha256": digest("semantic/" + key),
               "numeric49_sha256": digest("numeric/" + key), "qk24_sha256": digest("qk/" + str(seed)),
               "fixed_profile_sha256": self.profile}
        self.quality[row["numeric49_sha256"]] = generation * (Q // 8)
        return row

    def op(self):
        self.counter += 1
        key = self.name + "/" + str(self.counter)
        return {"invocation_id": "call/" + key, "raw_receipt_sha256": digest("raw/" + key),
                "scope_id": "scope/" + key}

    def owner(self, head):
        row = self.op()
        return dict(row, completion="CONFIRMED_READ", head_json_sha256=head["json_sha256"],
                    current_sha256=digest("CURRENT/" + row["scope_id"]))

    def batch(self, head, labels, quality=None):
        row = self.op()
        quality = self.quality[head["numeric49_sha256"]] if quality is None else quality
        predictions = []
        for label in labels:
            score = Q // 2 + (quality if label["target"] else -quality)
            predictions.append({"id": label["id"], "reader_score_q24": score,
                                "committed_score_q24": score})
        current = digest("CURRENT/" + row["scope_id"])
        return dict(row, completion="CONFIRMED_COMMITTED", head_json_sha256=head["json_sha256"],
                    current_before_sha256=current, current_after_sha256=current,
                    predictions=predictions)

    def evaluation(self, head, role, quality=None):
        labels = copy.deepcopy(self.labels[role])
        return {"labels": labels, "batches": [self.batch(head, labels[i:i+64], quality)
                         for i in range(0, len(labels), 64)]}

    def record(self, arm, seed, generation, outcome=None):
        parent = self.ledger.state(arm, seed)["heads"][-1].to_json()
        outcome = ("NO_UPDATE" if arm == "frozen" else "ACCEPT") if outcome is None else outcome
        record = {"outcome": outcome, "parent": parent, "candidate": None,
                  "parent_load": None, "parent_evaluation": None, "candidate_evaluation": None,
                  "next_use": None, "failure_receipt_sha256": None,
                  "failure_invocation_id": None, "failure_completion": None}
        if outcome in {"FAILED_NO_CANDIDATE", "NOT_RUN_BLOCKED"}:
            record["failure_receipt_sha256"] = digest(self.name + "/failure/" + arm + str(seed) + str(generation))
            record["failure_completion"] = "NOT_STARTED"
            return record
        role = "V" + str(generation)
        if generation == 2:
            record["parent_load"] = self.owner(parent)
        record["parent_evaluation"] = self.evaluation(parent, role)
        if outcome != "NO_UPDATE":
            candidate = copy.deepcopy(self.heads[(seed, generation)])
            record["candidate"] = candidate
            record["candidate_evaluation"] = self.evaluation(candidate, role)
            if outcome == "ACCEPT":
                record["next_use"] = self.batch(candidate, self.labels[role][:1])
        return record

    def invoke(self, method, args):
        item = {"method": method, "arguments": copy.deepcopy(args)}
        self.trace.append(item)
        try:
            result = getattr(self.ledger, method)(*args)
            item["result"] = copy.deepcopy(result)
            return result
        except BaseException as exc:
            item["raised"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def close(self, arm, seed, generation, record=None):
        return self.invoke("close_generation", [arm, seed, generation,
                 self.record(arm, seed, generation) if record is None else record])

    def fill_failures(self):
        for arm in ARMS:
            for seed in SEEDS:
                state = self.ledger.state(arm, seed)
                while len(state["closed"]) < 2:
                    generation = len(state["closed"]) + 1
                    outcome = "NOT_RUN_BLOCKED" if state["blocked"] else "FAILED_NO_CANDIDATE"
                    self.close(arm, seed, generation, self.record(arm, seed, generation, outcome))

    def release(self):
        return self.invoke("release_e", [digest(self.name + "/E-release")])

    def e(self, arm, seed, slot, head=None, evidence=None):
        head = self.ledger.state(arm, seed)["heads"][slot].to_json() if head is None else head
        evidence = self.evaluation(head, "E") if evidence is None else evidence
        return self.invoke("record_e", [arm, seed, slot, head, evidence])

    def snapshot(self):
        return stable_digest({"summary": self.ledger.summary(), "events": self.ledger.events,
                  "heads": [h.to_json() for s in self.ledger.states.values() for h in s["heads"]]})

    def result(self):
        return {"setup": self.setup, "trace": self.trace, "summary": self.ledger.summary(),
                "actual_model_or_native_or_task_calls": 0}

def refused(fixture, action, text):
    before = fixture.snapshot()
    try:
        action()
    except InvalidEvidence as exc:
        assert text in str(exc), (text, str(exc))
    else:
        raise AssertionError("invalid evidence was accepted: " + text)
    assert fixture.snapshot() == before, "refusal changed ledger state"
