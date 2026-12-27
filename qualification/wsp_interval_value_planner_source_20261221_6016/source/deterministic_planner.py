"""SOURCE ONLY. No default adapters, CLI, execution request or active writer.

Deterministic Q-only finite rank branch-and-bound. Endpoint/point failures are
retained; unknown effects never trigger a retry or another model selection.
"""
from dataclasses import dataclass

from planner_contracts import need
from exact_objective import storage_word
from exact_interval_bounds import (endpoint_action_sets,bound_node,floor_verdict,
                                   complete_policy_constant,constant_exact_values)


@dataclass(frozen=True)
class Node:
    family: object
    lo: int
    hi: int
    parent_bounds: object

    @property
    def key(self):
        return self.family.coordinate,self.lo,self.hi


class EndpointOracle:
    def __init__(self,context,provenance,native,meter,journal):
        self.context,self.provenance,self.native = context,provenance,native
        self.meter,self.journal = meter,journal
        self.cache,self.attempted = {},set()

    def get(self,family,rank):
        c = self.context
        need(family.lower_rank <= rank <= family.upper_rank, "endpoint inside original family")
        word = storage_word(family,rank)
        key = (c.context_digest,c.parent.checkpoint.sha256,family.coordinate,rank,word,
               c.native_implementation.sha256)
        if key in self.cache:
            self.meter.take("endpoint_cache_hits")
            return self.cache[key]
        need(key not in self.attempted, "failed/unknown endpoint is not retried")
        counts = [len(w.masks) for w in c.worlds]
        need(all(0 < n <= 13452 for n in counts), "actual native total extent per frozen world")
        expected_calls = sum((n+2047)//2048 for n in counts)
        expected_rows = sum(counts)
        self.meter.take("endpoint_query_reservations")
        self.meter.take("native_target_call_reservations",expected_calls)
        self.meter.take("native_target_row_reservations",expected_rows)
        self.meter.take("endpoint_action_cache_reservations",expected_rows)
        self.attempted.add(key)
        self.journal.event({"stage":"endpoint","phase":"ENTER","coordinate":family.coordinate,
                            "rank":rank,"F32_word":f"{word:08x}","context_digest":c.context_digest,
                            "expected_native_calls":expected_calls,"expected_native_rows":expected_rows})
        # This adapter is intentionally absent in the source release. It must
        # write/read back the full inactive checkpoint and preserve every call
        # prefix, including a failure before the first native invocation.
        result = self.native.evaluate_once(c,family,rank,word,self.journal,self.meter)
        need(result.context_digest == c.context_digest and result.family == family.coordinate and
             result.rank == rank and result.word == word, "exact endpoint identity")
        need(result.native_calls == expected_calls and result.native_rows == expected_rows and
             len(result.native_receipts) == expected_calls, "actual all-world native call/row closure")
        need(tuple(w for w,_ in result.actions) == tuple(w.world_id for w in c.worlds),
             "complete ordered world policy receipt")
        for world,(_,actions) in zip(c.worlds,result.actions):
            need(len(actions) == len(world.masks), "all saved states, not one policy closure")
            for i,a in enumerate(actions):
                need(type(a) is int and 0 <= a < 6 and world.masks[i][a], "finite qualified first-legal action")
        self.provenance.verify_endpoint(c,family,result)
        self.meter.take("native_target_calls_returned",expected_calls)
        self.meter.take("native_target_rows_returned",expected_rows)
        self.meter.take("endpoint_queries_returned")
        self.journal.event({"stage":"endpoint","phase":"RETURN","coordinate":family.coordinate,
                            "rank":rank,"checkpoint_sha256":result.checkpoint.sha256,
                            "policy_receipt_sha256":result.policy_receipt.sha256})
        self.cache[key] = result
        return result


class Planner:
    def __init__(self,context,objective,provenance,native,point_gate,meter,journal):
        need(context.policy_semantics == "hia_saved_head_f64_seq48_v1_first_legal",
             "declared native semantics; not original BLAS whole-family semantics")
        self.context,self.objective = context,objective
        self.provenance,self.point_gate = provenance,point_gate
        self.meter,self.journal = meter,journal
        self.oracle = EndpointOracle(context,provenance,native,meter,journal)
        self.queue = [Node(f,f.lower_rank,f.upper_rank,None) for f in reversed(context.families)]
        self.closed,self.unresolved,self.split,self.point_attempted = [],[],set(),set()
        self.closed_keys = set()
        self.best = None             # no external model may be inserted here
        self.failure = None
        self.started = False

    def close(self,node,reason,details):
        record = {"coordinate":node.family.coordinate,"ranks":[node.lo,node.hi],
                  "reason":reason,"details":details}
        artifact = self.journal.save("coverage/"+str(node.family.coordinate)+"/"+
                                     str(node.lo)+"_"+str(node.hi)+".json",record)
        record["artifact_sha256"] = artifact.sha256
        self.closed.append(record)
        self.closed_keys.add(node.key)
        self.meter.take("intervals_closed")

    def point(self,node,rank,values,allowed):
        family = node.family
        key = family.coordinate,rank,storage_word(family,rank)
        need(key not in self.point_attempted, "single admission per fixed point")
        self.point_attempted.add(key)
        endpoint = self.oracle.get(family,rank)
        for wid,actions in endpoint.actions:
            need(all((a,) == aset for a,aset in zip(actions,allowed[wid])),
                 "representative matches the complete constant native policy cell")
        self.meter.take("point_gate_intents")
        self.journal.event({"stage":"point_gate","phase":"ENTER","coordinate":family.coordinate,
                            "rank":rank,"checkpoint_sha256":endpoint.checkpoint.sha256})
        acceptance = self.point_gate.check_once(self.context,family,endpoint,values,self.journal,self.meter)
        self.provenance.verify_point(self.context,family,endpoint,acceptance)
        need(acceptance.context_digest == self.context.context_digest and
             acceptance.family == family.coordinate and acceptance.rank == rank and
             acceptance.word == endpoint.word and acceptance.checkpoint == endpoint.checkpoint,
             "point admission binds actual whole checkpoint")
        need(acceptance.verdict in ("accepted","rejected","unknown"), "typed point outcome")
        need(set(acceptance.passed_gate_names) <= set(self.context.hard_gate_names) and
             set(acceptance.failed_gate_names) <= set(self.context.hard_gate_names) and
             not (set(acceptance.passed_gate_names) & set(acceptance.failed_gate_names)),
             "typed gate names, no pass/fail contradiction")
        if acceptance.verdict == "rejected":
            need(acceptance.failed_gate_names, "rejection requires an actual failed hard gate")
        if acceptance.verdict == "accepted":
            need(not acceptance.failed_gate_names and
                 set(acceptance.passed_gate_names) == set(self.context.hard_gate_names),
                 "every declared point hard gate passed, no omitted NDU condition")
        self.meter.take("point_gate_returns")
        self.journal.event({"stage":"point_gate","phase":"RETURN","coordinate":family.coordinate,
                            "rank":rank,"verdict":acceptance.verdict,"receipt_sha256":acceptance.receipt.sha256})
        return endpoint,acceptance

    def assess(self,node):
        self.meter.take("interval_nodes_started")
        self.journal.event({"stage":"interval","phase":"ENTER","coordinate":node.family.coordinate,
                            "ranks":[node.lo,node.hi]})
        left = self.oracle.get(node.family,node.lo)
        right = left if node.lo == node.hi else self.oracle.get(node.family,node.hi)
        allowed = endpoint_action_sets(self.context,node.family,left,right,self.meter)
        bounds = bound_node(self.context,node.family,node.lo,node.hi,allowed,node.parent_bounds,
                            self.meter,self.journal)
        floor = floor_verdict(self.context,bounds,self.meter)
        proof = {"bounds_sha256":[b.artifact.sha256 for b in bounds.values()],"floor":floor}
        if floor["whole_interval_infeasible"]:
            self.close(node,"upper_value_below_fixed_floor",proof)
            return
        upper = self.objective.upper_bound(node.family,node.lo,node.hi,bounds,self.meter)
        proof["objective_upper_exact"] = str(upper)
        if self.best is not None and upper < self.best["score"]:
            proof["incumbent_point_receipt_sha256"] = self.best["point_receipt_sha256"]
            proof["incumbent_score_exact"] = str(self.best["score"])
            self.close(node,"strictly_below_domain_incumbent",proof)
            return
        # Equality is deliberately NOT pruned by an incumbent: full declared
        # deterministic ties must still be evaluated or separately bounded.
        threshold = self.objective.external_threshold
        if threshold is not None and upper <= threshold:
            proof["external_threshold_exact"] = str(threshold)
            self.close(node,"cannot_strictly_beat_external_threshold",proof)
            return
        if complete_policy_constant(allowed):
            values = constant_exact_values(bounds)
            need(floor["whole_interval_value_floors_pass"], "constant policy resolves all value floors")
            rank = self.objective.cell_representative(node.family,node.lo,node.hi,self.meter)
            endpoint,acceptance = self.point(node,rank,values,allowed)
            if acceptance.verdict != "accepted":
                detail = dict(proof,representative_rank=rank,point_verdict=acceptance.verdict,
                              point_receipt_sha256=acceptance.receipt.sha256,
                              failed_gates=acceptance.failed_gate_names)
                if node.lo == node.hi and acceptance.verdict == "rejected":
                    self.close(node,"singleton_rejected_by_actual_point_gate",detail)
                else:
                    # Parameter-dependent or BLAS policy gates need not be
                    # constant on a native cell. A failed best representative
                    # is not permission to drop the other points or try more.
                    self.unresolved.append({"coordinate":node.family.coordinate,"ranks":[node.lo,node.hi],
                                            "reason":"constant_cell_other_gates_unresolved","details":detail})
                return
            score = self.objective.score(node.family,rank,values,self.meter)
            tie = self.objective.tie_key(node.family,rank,self.meter)
            candidate = {"coordinate":node.family.coordinate,"rank":rank,"word":endpoint.word,
                         "checkpoint_sha256":endpoint.checkpoint.sha256,"score":score,"tie":tie,
                         "point_receipt_sha256":acceptance.receipt.sha256}
            # Only an actual admitted point INSIDE the declared family union
            # may update the incumbent; no implicit external fallback exists.
            if self.best is None or score > self.best["score"] or (score == self.best["score"] and tie < self.best["tie"]):
                self.best = candidate
                self.journal.event({"stage":"incumbent","phase":"COMMIT","candidate":candidate})
            proof.update({"representative":candidate,"all_other_points_objective_or_tie_no_better":True})
            self.close(node,"constant_cell_qualified_optimum",proof)
            return
        need(node.lo < node.hi, "singleton cannot contain different endpoint policies")
        mid = (node.lo+node.hi)//2
        self.meter.take("interval_splits")
        self.journal.event({"stage":"interval","phase":"SPLIT","coordinate":node.family.coordinate,
                            "parent":[node.lo,node.hi],"left":[node.lo,mid],"right":[mid+1,node.hi],
                            "bounds_sha256":proof["bounds_sha256"],"objective_upper_exact":str(upper)})
        # Right first on LIFO -> deterministic left-first. Changes at a single
        # rank are atomic because only complete endpoint policies are queried.
        self.queue.append(Node(node.family,mid+1,node.hi,bounds))
        self.queue.append(Node(node.family,node.lo,mid,bounds))
        self.split.add(node.key)

    def coverage(self):
        """Leaf ledger partitions every selected closed rank interval. Split
        nodes are not leaves. Unknown leaves remain visible, not failed/pruned.
        """
        leaves = list(self.closed)+list(self.unresolved)
        leaves.extend({"coordinate":n.family.coordinate,"ranks":[n.lo,n.hi],
                       "reason":"not_started_budget_or_failure"} for n in self.queue)
        report = []
        for family in self.context.families:
            rows = sorted((r for r in leaves if r["coordinate"] == family.coordinate),key=lambda r:r["ranks"])
            cursor = family.lower_rank
            for row in rows:
                lo,hi = row["ranks"]
                need(lo == cursor and lo <= hi <= family.upper_rank, "coverage has neither gaps nor overlaps")
                cursor = hi+1
            need(cursor == family.upper_rank+1, "complete declared family coverage ledger")
            report.append({"coordinate":family.coordinate,"original_ranks":[family.lower_rank,family.upper_rank],
                           "leaf_intervals":rows})
        return report

    def run_once(self):
        need(not self.started, "planner object cannot restart or resume implicitly")
        self.started = True
        current = None
        try:
            self.journal.event({"stage":"planner","phase":"ENTER","plan_sha256":self.context.plan.sha256,
                                "context_digest":self.context.context_digest,
                                "ordered_coordinates":[f.coordinate for f in self.context.families],
                                "initial_incumbent":None,"external_threshold":self.objective.external_threshold})
            while self.queue:
                current = self.queue.pop()
                self.assess(current)
                self.meter.take("interval_nodes_returned")
                current = None
        except Exception as error:
            self.failure = {"type":type(error).__name__,"message":str(error),"retry_performed":False}
            known = {(r["coordinate"],*r["ranks"]) for r in self.unresolved}
            if current is not None and current.key not in self.closed_keys and current.key not in self.split and current.key not in known:
                self.unresolved.append({"coordinate":current.family.coordinate,"ranks":[current.lo,current.hi],
                                        "reason":"incomplete_current_node","failure":self.failure})
            try:
                self.journal.event({"stage":"planner","phase":"FAILURE_PREFIX","failure":self.failure,
                                    "counts":dict(self.meter.counts)})
            except Exception as sink_error:
                self.failure["failure_event_sink_error"] = type(sink_error).__name__+":"+str(sink_error)
        # If the evidence sink failed, this save may fail as well. The future
        # process wrapper must retain actual streams/exit and partial files.
        # No terminal record is fabricated after loss of durable output.
        coverage = self.coverage()
        complete = not self.failure and not self.queue and not self.unresolved
        outside = self.objective.external_threshold
        if not complete:
            status = "INCOMPLETE_NO_GLOBAL_CONCLUSION"
        elif outside is not None and (self.best is None or self.best["score"] <= outside):
            status = "DOMAIN_CANNOT_STRICTLY_BEAT_EXTERNAL_THRESHOLD"
        elif self.best is None:
            status = "DECLARED_DOMAIN_HAS_NO_QUALIFIED_FEASIBLE_POINT"
        else:
            status = "DOMAIN_ARGMAX_UNDER_QUALIFIED_NATIVE_SEMANTICS"
        result = {"schema":"hepta-interval-planner-result-source-v1","status":status,
                  "plan_sha256":self.context.plan.sha256,"context_digest":self.context.context_digest,
                  "complete_coverage":complete,"coverage_ledger":coverage,"incumbent":self.best,
                  "external_model_returned_as_incumbent":False,"failure":self.failure,
                  "counts":dict(self.meter.counts),"endpoint_parameter_hypotheses":len(self.oracle.attempted),
                  "point_admission_hypotheses":len(self.point_attempted),
                  "BLAS_whole_family_optimality_claimed":False,"full95_coverage_automatically_claimed":False,
                  "global_Q_B_body_or_NDU_optimality_claimed":False,"production_pointer_changed":False,
                  "new_training_or_optimizer_used":False}
        pin = self.journal.save("PLANNER_RESULT.json",result)
        self.journal.event({"stage":"planner","phase":"RETURN","result_sha256":pin.sha256,"status":status})
        return result
