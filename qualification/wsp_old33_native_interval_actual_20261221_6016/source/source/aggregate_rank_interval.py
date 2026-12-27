"""Fixed old33_08 sufficient Bellman interval; source only until admission.
No DP, model, native callback or test is performed by importing this module.
"""
LOWER, UPPER, STATES = 1134692051, 1134696389, 319
MAX_QUERIES, MAX_STEPS, MAX_MEMBERSHIPS = 28, 13, 20 * STATES

def need(value, message):
    if not value:
        raise ValueError(message)

class AggregateSafeInterval:
    def __init__(self, safe_sets, query, event, budget):
        need(type(safe_sets) in (list, tuple) and len(safe_sets) == STATES,
             "frozen 319 safe-action rows")
        self.safe = []
        for row in safe_sets:
            need(type(row) in (list, tuple) and row and
                 all(type(a) is int and 0 <= a < 6 for a in row),
                 "nonempty legal-identifier safe set")
            need(list(row) == sorted(set(row)), "canonical safe-action set")
            self.safe.append(frozenset(row))
        self.query, self.event, self.budget = query, event, budget
        self.cache, self.attempted, self.trace = {}, set(), []
        self.failed, self.completed = False, False
        self.counts = dict(query_intents=0, callback_started=0, callback_completed=0,
                           cache_reads=0, membership_checks=0,
                           right_steps=0, left_steps=0)

    def policy(self, rank, phase, cached_only=False):
        need(not self.failed, "failed or unknown query poisons planner")
        need(type(rank) is int and LOWER <= rank <= UPPER, "frozen rank domain")
        self.budget()
        if rank in self.cache:
            self.counts["cache_reads"] += 1
            return self.cache[rank]
        need(not cached_only, "boundary rank must already be observed")
        need(rank not in self.attempted, "no retry of an attempted rank")
        need(len(self.attempted) < MAX_QUERIES, "28 complete policies maximum")
        ordinal = len(self.attempted)
        self.attempted.add(rank)
        self.counts["query_intents"] += 1
        try:
            self.event(dict(kind="RANK_POLICY_QUERY_INTENT", rank=rank,
                            ordinal=ordinal, phase=phase))
            self.counts["callback_started"] += 1
            p = self.query(rank=rank, ordinal=ordinal, phase=phase)
            need(type(p) in (bytes, bytearray, tuple, list) and len(p) == STATES
                 and all(type(a) is int and 0 <= a < 6 for a in p),
                 "one complete validated policy")
            p = tuple(p)
            self.counts["callback_completed"] += 1
            self.cache[rank] = p
            self.event(dict(kind="RANK_POLICY_QUERY_COMPLETED", rank=rank,
                            ordinal=ordinal, phase=phase))
            return p
        except BaseException as exc:
            self.failed = True
            try:
                self.event(dict(kind="RANK_POLICY_QUERY_FAILED_OR_UNKNOWN",
                                rank=rank, ordinal=ordinal,
                                error_type=type(exc).__name__, message=str(exc)[:2000]))
            except BaseException:
                pass
            raise

    def is_safe(self, state, action):
        self.counts["membership_checks"] += 1
        need(self.counts["membership_checks"] <= MAX_MEMBERSHIPS,
             "bounded integer memberships")
        return action in self.safe[state]

    def aggregate(self, side, rank, states, phase, cached_only=False):
        p = self.policy(rank, phase, cached_only)
        bad = [s for s in states if not self.is_safe(s, p[s])]
        self.trace.append(dict(side=side, rank=rank, phase=phase,
                               states_checked=len(states), failed_states=bad,
                               value=not bad))
        return not bad

    def boundary(self, side, states):
        if not states:
            return LOWER if side == "R" else UPPER
        lo, hi = LOWER, UPPER
        # R endpoint invariants: false,true. L: true,false.
        while hi - lo > 1:
            self.budget()
            name = "right_steps" if side == "R" else "left_steps"
            self.counts[name] += 1
            need(self.counts[name] <= MAX_STEPS, "13 steps per binary search")
            mid = (lo + hi) // 2
            good = self.aggregate(side, mid, states, "binary_search")
            if (side == "R" and good) or (side == "L" and not good):
                hi = mid
            else:
                lo = mid
        return hi if side == "R" else lo

    def run(self):
        need(not self.completed and not self.attempted, "one planner invocation")
        try:
            lp = self.policy(LOWER, "left_endpoint")
            rp = self.policy(UPPER, "right_endpoint")
            classes, plus, minus, empty = [], [], [], []
            for s in range(STATES):
                l, r = self.is_safe(s, lp[s]), self.is_safe(s, rp[s])
                kind = ("all" if l and r else "empty" if not l and not r
                        else "prefix" if l else "suffix")
                classes.append(dict(state=s, left_action=lp[s], right_action=rp[s],
                                    left_safe=l, right_safe=r, preimage=kind))
                if kind == "empty": empty.append(s)
                elif kind == "prefix": minus.append(s)
                elif kind == "suffix": plus.append(s)
            alpha = beta = interval = None
            if empty:
                reason = "both_endpoint_actions_outside_fixed_sufficient_set"
            else:
                alpha, beta = self.boundary("R", plus), self.boundary("L", minus)
                if plus:
                    need(self.aggregate("R", alpha, plus, "boundary_recheck", True),
                         "R(alpha) true")
                    need(alpha > LOWER and not self.aggregate(
                        "R", alpha-1, plus, "adjacent_recheck", True),
                        "R(alpha-1) false")
                if minus:
                    need(self.aggregate("L", beta, minus, "boundary_recheck", True),
                         "L(beta) true")
                    need(beta < UPPER and not self.aggregate(
                        "L", beta+1, minus, "adjacent_recheck", True),
                        "L(beta+1) false")
                if alpha <= beta:
                    for rank in sorted({alpha, beta}):
                        p = self.policy(rank, "all_state_boundary_recheck", True)
                        bad = [s for s in range(STATES) if not self.is_safe(s, p[s])]
                        need(not bad, "all boundary actions satisfy fixed safe sets")
                    interval = dict(lower=alpha, upper=beta, words=beta-alpha+1)
                    reason = "complete_sufficient_safe_interval"
                else:
                    reason = "first_true_exceeds_last_true"
            need(len(self.cache) == len(self.attempted) <= MAX_QUERIES and
                 self.counts["callback_started"] ==
                 self.counts["callback_completed"] == len(self.cache),
                 "every intended callback completed exactly once")
            self.budget()
            self.completed = True
            return dict(domain=dict(lower=LOWER, upper=UPPER, words=4339,
                                    coordinate=56, states=STATES),
                        interval=interval, alpha=alpha, beta=beta, reason=reason,
                        classifications=classes, empty_state_preimages=empty,
                        suffix_states_Dplus=plus, prefix_states_Dminus=minus,
                        queried_ranks=sorted(self.cache), aggregate_trace=self.trace,
                        counts=dict(self.counts),
                        scope="exact preimage of fixed sufficient Bellman action sets",
                        all_value_feasible_ranks_computed=False,
                        global_value_infeasibility_claimed=False,
                        necessary_outer_DP_called=False,
                        optimized_or_deployment_candidate_selected=False,
                        iid17_unknown_result_reused=False)
        except BaseException:
            self.failed = True
            raise
