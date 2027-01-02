"""The empirical response is obtained inside a real admitted JointForward member."""
import time

from shared_capture_conditional_selector_v1.paid_decision import PaidDecisionAdapter, strict_json
from shared_capture_conditional_selector_v1.return_contract import canonical, digest
from state_codec import clone_tree, tree_digest

from response_contract import query_for, require_fresh, snapshot, validate_value


class ContentDecisionAdapter(PaidDecisionAdapter):
    """Reuse the existing two-ticket/raw-past checks, with a new result schema."""
    def __init__(self, binding, capture_id, past_sha, version, predictor, past_provider):
        super().__init__(binding, capture_id, past_sha, version.bank.model_generation,
                         version.source_generation, predictor, past_provider)
        self.version, self.predictor = version, predictor

    def initial_payload(self):
        return dict(schema="hepta.content-dominance-decision-state.v1", phase="NEW",
                    adapter_digest=self.identity, action_index=0,
                    value_json=None, value_digest=None)

    def validate(self, payload):
        if type(payload) is not dict or set(payload) != set(self.initial_payload()):
            raise ValueError("exact content decision payload")
        if (payload["schema"] != "hepta.content-dominance-decision-state.v1"
                or payload["adapter_digest"] != self.identity or type(payload["action_index"]) is not int):
            raise ValueError("bound content decision generation")
        phase, count = payload["phase"], payload["action_index"]
        if payload["value_json"] is None:
            if payload["value_digest"] is not None or (phase, count) not in (("NEW", 0), ("TERMINAL", 1)):
                raise ValueError("unplanned decision state")
        else:
            raw = payload["value_json"]
            if type(raw) is not str or len(raw.encode()) > 65536 or (phase, count) not in (
                    ("READY", 1), ("TERMINAL", 2)):
                raise ValueError("bounded single prediction state")
            value = strict_json(raw)
            query, _, paid = validate_value(self.version, value)
            if (digest(value) != payload["value_digest"] or paid.capture_id != self.capture_id
                    or paid.past_rgb_sha256 != self.past_sha256):
                raise ValueError("saved content response identity")
        clone_tree(payload)
        return tree_digest(payload)

    def execute_admitted(self, action, payload, raw_input=None):
        quote = self.quote(action, payload)
        if raw_input is not None:
            raise ValueError("no caller-fed future or generated prefix")
        started = time.perf_counter()
        output = clone_tree(payload)
        record = dict(action=action, completed=False, native_calls=0, neural_calls=0,
                      past_query_read_attempts=0, past_query_read_completions=0,
                      past_query_host_seconds=[])
        self.history.append(record)
        try:
            if action == "plan":
                self.attempts += 1
                if self.predictor is None:
                    raise ValueError("recovery cannot re-run a predictor")
                record["past_query_read_attempts"] += 1
                read_started = time.perf_counter()
                paid = self._paid_query()
                record["past_query_read_completions"] += 1
                record["past_query_host_seconds"].append(time.perf_counter()-read_started)
                query = query_for(self.version, paid, snapshot(self.joint)[0])
                value = self.predictor.predict(query, self.joint.pending[0])
                record["past_query_read_attempts"] += 1
                read_started = time.perf_counter()
                live = self._paid_query()
                record["past_query_read_completions"] += 1
                record["past_query_host_seconds"].append(time.perf_counter()-read_started)
                require_fresh(self.version, query, live, snapshot(self.joint)[0])
                checked, response, _ = validate_value(self.version, value)
                if checked != query:
                    raise ValueError("predictor substituted the actual query")
                output.update(phase="READY", value_json=canonical(value).decode("ascii"),
                              value_digest=digest(value))
                record.update(query=query.identity(), response=response.identity(),
                    actual_two_ticket_admission_verified=True, complete_owner_freshness_verified=True,
                    predictor_history=self.predictor.history)
            else:
                output["phase"] = "TERMINAL"
            output["action_index"] += 1
            self.validate(output)
            record["completed"] = True
            return dict(payload=output, emission=None, observed_cost=quote,
                        elapsed_seconds=time.perf_counter()-started, state_digest=tree_digest(output))
        except BaseException as error:
            self.poisoned = True
            record.update(error_type=type(error).__name__, error=str(error)[:1024],
                          automatic_retry=False, failure_work_not_assumed_zero=True)
            if self.predictor is not None:
                record["predictor_history"] = self.predictor.history
            raise
        finally:
            record["host_seconds"] = time.perf_counter()-started

