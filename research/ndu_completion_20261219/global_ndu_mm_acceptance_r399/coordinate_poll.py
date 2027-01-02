"""Single finite coordinate poll; no model dispatch and no automatic iteration.

All external proof/currentness and CAS semantics live behind explicit trusted
ports. An unbound port cannot produce a completed failure or an accepted edit.
Each instance accepts serial calls only; external callbacks must not re-enter it.
No concurrent-call safety is provided.
"""
from cell_global_mm_adapter import compare_declared_policies
from cell_terminal_law import identity, require
from poll_evidence import check_observation, join_result
from poll_plan import bounded_source, check_admission, failure_plan, prepare
from poll_protocol import CommitIntent, CommitReceipt, Owner, PollBlocked
from poll_trace import Trace, error_record


class CoordinatePoll:
    def __init__(self, request, accuracy, boundary, sink, journal):
        require(type(journal) is dict and not journal, "fresh controller journal required")
        self.request, self.accuracy, self.boundary = request, accuracy, boundary
        self.journal, self.state = journal, "STARTING"
        self.index, self.intent, self.attempt = 0, None, None
        self.ready, self.observation, self.owner, self.commit_intent = None, None, None, None
        self.current_checkpoint, self.done, self._recorded_errors = None, [], []
        journal.update(trace={}, freeze_journal={}, steps=[], current_step=None, first_error=None,
                       secondary_errors=[], failure_plan=None, commit_returns=[])
        self.trace = Trace(sink, journal["trace"])
        try:
            self.trace.put("POLL_INPUT", {"request": request, "accuracy": accuracy})
            self.prepared = prepare(request, accuracy, journal["freeze_journal"])
            self.current_checkpoint = request.checkpoint
            self.trace.put("POLL_FROZEN", {"prepared": self.prepared,
                                          "journal": journal["freeze_journal"]})
            self.trace.put("BOUNDARY_INTENT", {"stage": "poll", "subject": self.prepared["identity"]})
            receipt = boundary.admit_poll(self.prepared["identity"], request, accuracy)
            self.trace.put("BOUNDARY_RETURN", receipt)
            check_admission(receipt, "poll", self.prepared["identity"])
            self.state = "POLLING"
        except PollBlocked as blocked:
            self._block(blocked)
        except BaseException as error:
            self._exception(error)
            raise

    def snapshot(self):
        failure = self.journal["failure_plan"]
        return {"status": self.state, "completed_directions": len(self.done),
                "required_directions": 2 * len(self.request.coordinates),
                "checkpoint": bounded_source(self.current_checkpoint, "current checkpoint"),
                "alpha": self.request.alpha,
                "next_alpha": (failure["alpha_next"] if self.state == "COMPLETE_UNSUCCESSFUL"
                               else self.request.alpha if self.state == "ACCEPTED" else None),
                "projected_bound": failure if self.state == "COMPLETE_UNSUCCESSFUL" else None,
                "numeric_accept_ready": self.ready is not None,
                "adapter_actual_coverage_admitted": False,
                "adapter_cost_ledger_admitted": False,
                "module_performed_model_or_provider_call": False,
                "owner_port_supplied": self.owner is not None,
                "physical_owner_verified": False}

    def _exception(self, error):
        if any(error is existing for existing in self._recorded_errors):
            return
        self._recorded_errors.append(error)
        record = error_record(error)
        if self.journal["first_error"] is None:
            self.journal["first_error"] = record
        else:
            self.journal["secondary_errors"].append(record)
        if self.state != "COMMIT_UNKNOWN":
            if isinstance(error, (KeyboardInterrupt, SystemExit)):
                self.state = "CANCELLED"
            elif isinstance(error, ValueError) and not self.trace.failed:
                self.state = ("NUMERIC_LIMIT" if error.args and error.args[0] in
                              ("fraction bit bound", "checked arithmetic operation bound") else "REFUSED")
            else:
                self.state = "ERROR"
        if not self.trace.failed:
            try:
                self.trace.put("ERROR", {"state": self.state, "error": record,
                                         "current_step": self.journal["current_step"],
                                         "freeze_journal": self.journal["freeze_journal"],
                                         "failure_bound_journal": self.journal.get("failure_bound_journal")})
            except BaseException as retention:
                self.journal["secondary_errors"].append(error_record(retention))

    def _block(self, blocked):
        try:
            self.trace.put("BLOCKED", {"state": blocked.state, "reason": blocked.reason,
                                       "evidence": blocked.evidence,
                                       "current_step": self.journal["current_step"]})
        except BaseException as error:
            self._exception(error)
            raise
        self.state = blocked.state
        return self.snapshot()

    def next_intent(self):
        require(self.state == "POLLING", "no new direction outside POLLING")
        self.intent = dict(self.prepared["menu"][self.index])
        try:
            self.trace.put("DIRECTION_INTENT", {"poll": self.prepared["identity"],
                                               "direction": self.intent})
            self.state = "DIRECTION_READY"
            return dict(self.intent)
        except BaseException as error:
            self._exception(error)
            raise

    def begin_attempt(self, original_attempt):
        require(self.state == "DIRECTION_READY", "one intent before an attempt required")
        try:
            bounded_source(original_attempt, "original actual-attempt identity")
            self.trace.put("ATTEMPT_START", {"direction": self.intent,
                                             "original_attempt": original_attempt})
            self.attempt, self.state = original_attempt, "AWAITING_OBSERVATION"
            return self.snapshot()
        except BaseException as error:
            self._exception(error)
            raise

    def report_blocked(self, blocked):
        require(self.state in ("DIRECTION_READY", "AWAITING_OBSERVATION"),
                "blocked report must belong to the outstanding direction")
        require(type(blocked) is PollBlocked, "typed original blocking outcome required")
        try:
            return self._block(blocked)
        except BaseException as error:
            self._exception(error)
            raise

    def observe(self, observation):
        require(self.state == "AWAITING_OBSERVATION", "one outstanding attempt required")
        step = {"intent": dict(self.intent), "attempt": self.attempt, "input": observation,
                "materialization_journal": {}, "adapter_journal": {}, "join_journal": {},
                "adapter_entered": False, "adapter_returned": False,
                "adapter_return": None, "joined": None, "admission": None}
        self.journal["steps"].append(step)
        self.journal["current_step"] = step
        self.state = "PROCESSING"
        try:
            self.trace.put("DIRECTION_INPUT", step)
            check_observation(self.request, self.intent, self.attempt, observation, step["materialization_journal"])
            step["adapter_entered"] = True
            returned = compare_declared_policies(
                self.request.baseline, observation.candidate,
                self.request.parameters, step["adapter_journal"])
            step["adapter_return"], step["adapter_returned"] = returned, True
            self.trace.put("ADAPTER_RETURN", {"result": returned, "journal": step["adapter_journal"]})
            joined = join_result(self.request, self.accuracy, self.prepared, observation,
                                 returned, step["adapter_journal"], step["join_journal"])
            step["joined"] = joined
            self.trace.put("DIRECTION_JOIN", {"result": joined, "journal": step["join_journal"]})
            self.trace.put("BOUNDARY_INTENT", {"stage": "direction", "subject": self.intent["identity"]})
            receipt = self.boundary.admit_direction(
                self.prepared["identity"], dict(self.intent), self.attempt, observation, returned, step["adapter_journal"])
            step["admission"] = receipt
            self.trace.put("BOUNDARY_RETURN", receipt)
            check_admission(receipt, "direction", self.intent["identity"])
            self.done.append({"intent": dict(self.intent), "joined": joined, "receipt": receipt})
            if joined["accept_ready_numerically"]:
                self.trace.put("ACCEPT_READY", {"direction": self.intent, "joined": joined,
                                                "checkpoint": observation.checkpoint})
                self.ready, self.observation, self.state = joined, observation, "ACCEPT_READY"
            else:
                self.trace.put("DIRECTION_COMPLETE", {"direction": self.intent, "joined": joined})
                self.index += 1
                self.state = "MENU_RETURNED" if self.index == len(self.prepared["menu"]) else "POLLING"
            self.journal["current_step"] = None
            return self.snapshot()
        except PollBlocked as blocked:
            return self._block(blocked)
        except BaseException as error:
            self._exception(error)
            raise

    def complete_unsuccessful(self):
        require(self.state in ("POLLING", "MENU_RETURNED"),
                "cannot complete a blocked, outstanding or accepted poll")
        try:
            if self.state != "MENU_RETURNED" or len(self.done) != len(self.prepared["menu"]):
                raise PollBlocked("INCOMPLETE", "full ordered direction menu has not returned")
            for expected, row in zip(self.prepared["menu"], self.done):
                require(row["intent"] == expected and not row["joined"]["accept_ready_numerically"],
                        "one non-accepting return for each frozen direction required")
                proof = row["joined"]["second_order"]
                if proof is None:
                    raise PollBlocked("INCOMPLETE", "second-order source/enclosure is missing")
                if not proof["within_limits"]:
                    raise PollBlocked("NUMERIC_LIMIT", "second-order alpha-squared accuracy not attained")
            self.trace.put("BOUNDARY_INTENT", {"stage": "unsuccessful", "subject": self.prepared["identity"]})
            receipt = self.boundary.close_unsuccessful(
                self.prepared["identity"], tuple(row["receipt"] for row in self.done))
            self.trace.put("BOUNDARY_RETURN", receipt)
            check_admission(receipt, "unsuccessful", self.prepared["identity"])
            self.journal["failure_bound_journal"] = {}
            plan = failure_plan(self.request, self.accuracy, self.prepared,
                                self.journal["failure_bound_journal"])
            self.trace.put("COMPLETE_UNSUCCESSFUL", {"plan": plan, "admission": receipt,
                                                     "journal": self.journal["failure_bound_journal"]})
            self.journal["failure_plan"], self.state = plan, "COMPLETE_UNSUCCESSFUL"
            return self.snapshot()
        except PollBlocked as blocked:
            return self._block(blocked)
        except BaseException as error:
            self._exception(error)
            raise

    def _owner_return(self, returned):
        self.journal["commit_returns"].append(returned)
        self.trace.put("OWNER_RETURN", returned)
        intent = self.commit_intent
        require(type(returned) is CommitReceipt and returned.operation == intent.operation,
                "receipt for the exact original owner operation required")
        bounded_source(returned.receipt, "complete original owner receipt")
        if returned.state == "UNKNOWN":
            return self.snapshot()
        if returned.state in ("STALE", "BUDGET_LIMIT", "INFEASIBLE", "CANCELLED", "REFUSED"):
            return self._block(PollBlocked(returned.state, "original owner did not commit", returned.receipt))
        require(returned.state == "COMMITTED" and
                returned.before_checkpoint == intent.before_checkpoint and
                returned.after_checkpoint == intent.candidate_checkpoint and
                returned.candidate_policy == intent.candidate_policy,
                "verified actual CAS must match the compared old/candidate checkpoints")
        bounded_source(returned.readback, "verified committed owner readback")
        self.trace.put("ACCEPTED", {"intent": intent, "receipt": returned})
        self.current_checkpoint, self.state = returned.after_checkpoint, "ACCEPTED"
        return self.snapshot()

    def commit(self, owner):
        require(self.state == "ACCEPT_READY" and isinstance(owner, Owner),
                "ACCEPT_READY and an explicit actual owner port required")
        operation = identity((self.prepared["identity"], self.intent["identity"],
                              self.ready["candidate_policy"], self.ready["comparison_freeze"]))
        self.commit_intent = CommitIntent(
            operation, self.prepared["identity"], self.request.checkpoint,
            self.observation.checkpoint, self.prepared["preimage"]["baseline"]["policy"],
            self.ready["candidate_policy"], self.ready["comparison_freeze"])
        try:
            self.trace.put("OWNER_CAS_INTENT", self.commit_intent)
            self.owner, self.state = owner, "COMMIT_UNKNOWN"
            return self._owner_return(owner.commit_once(self.commit_intent))
        except BaseException as error:
            self._exception(error)
            raise

    def reconcile_commit(self):
        require(self.state == "COMMIT_UNKNOWN" and self.owner is not None,
                "only the original unknown owner operation may be observed")
        try:
            self.trace.put("OWNER_OBSERVE_INTENT", self.commit_intent)
            return self._owner_return(self.owner.observe_original(self.commit_intent))
        except BaseException as error:
            self._exception(error)
            raise
