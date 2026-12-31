#!/usr/bin/env python3
"""Finite exact controls for trajectory causality and imitation limits.

Synthetic algebra only. This module captures no real agent events, consumes no
owner authorization, performs no model forwards, and trains no parameters.
"""
from fractions import Fraction as F
import json, resource, sys, time, unittest
from pathlib import Path

def teacher_bound(deltas):
    prefix = F(0)
    total = F(0)
    for delta in deltas:
        assert 0 <= delta <= 1
        prefix += delta
        total += min(F(1), prefix)
    return total

def occupancy_and_cost(policy, transition, costs, horizon):
    state = [F(1), F(0)]
    occupancy = []
    loss = F(0)
    for _ in range(horizon):
        occupancy.append(tuple(state))
        nxt = [F(0), F(0)]
        for s in range(2):
            for a, chance in enumerate((1-policy[s], policy[s])):
                mass = state[s] * chance
                loss += mass * costs[s][a]
                nxt[transition[s][a]] += mass
        state = nxt
    return occupancy, loss

def bad_chain(horizon, epsilon):
    good = F(1)
    losses = []
    for _ in range(horizon):
        good *= 1-epsilon
        losses.append(1-good)
    return sum(losses, F(0))

def known_consumed_state(cohort, consumption, observations):
    if cohort not in consumption:
        return None
    receipt = consumption[cohort]
    if receipt is None:
        return None
    selected = []
    for key in receipt:
        if key not in observations:
            raise ValueError("unknown observed item")
        selected.append(observations[key])
    return tuple(selected)

RESULTS = {}

class TrajectoryControls(unittest.TestCase):
    def test_exact_finite_mdp_teacher_occupancy_bound(self):
        policies = [(F(0),F(0)),(F(0),F(1,2)),(F(1,2),F(0)),
                    (F(1,2),F(1,2)),(F(1),F(0)),(F(1),F(1))]
        transitions = [((0,1),(1,1)),((0,1),(1,0)),((1,0),(0,1))]
        costs = [((F(0),F(1)),(F(1),F(0))),
                 ((F(0),F(1)),(F(0),F(1))),
                 ((F(0),F(0)),(F(1),F(1))),
                 ((F(1),F(0)),(F(1,2),F(1)))]
        checked = 0
        for expert in policies:
            for learner in policies:
                for transition in transitions:
                    for cost in costs:
                        for horizon in (1,2,4):
                            occ, je = occupancy_and_cost(expert, transition, cost, horizon)
                            _, jl = occupancy_and_cost(learner, transition, cost, horizon)
                            deltas = [sum((row[s]*abs(expert[s]-learner[s])
                                           for s in range(2)), F(0)) for row in occ]
                            self.assertLessEqual(abs(jl-je), teacher_bound(deltas))
                            checked += 1
        self.assertEqual(checked, 1296)
        RESULTS["finite_mdp_cases"] = checked

    def test_small_step_error_can_accumulate_quadratically(self):
        h, epsilon = 100, F(1,100)
        actual = bad_chain(h, epsilon)
        upper = epsilon*h*(h+1)/2
        self.assertGreater(actual, h*epsilon)
        self.assertLessEqual(actual, upper)
        small = F(1,1000000)
        ratio = bad_chain(h,small)/(small*h*(h+1)/2)
        self.assertGreaterEqual(ratio, 1-small*(h-1)/3)
        self.assertLessEqual(ratio, 1)
        RESULTS["bad_chain"] = {"horizon":h,"step_error":"1/100",
                               "expected_total_loss":float(actual),
                               "linear_bound_disproved":str(h*epsilon),
                               "valid_quadratic_bound":str(upper),
                               "small_error_ratio":float(ratio)}

    def test_clipped_bound_and_zero_error_endpoints(self):
        self.assertEqual(teacher_bound([F(0)]*10), 0)
        self.assertEqual(teacher_bound([F(1)]*10), 10)
        self.assertEqual(teacher_bound([F(0),F(1),F(0)]), 2)
        self.assertEqual(bad_chain(5,F(0)), 0)
        self.assertEqual(bad_chain(5,F(1)), 5)

    def test_equal_action_marginals_do_not_replace_common_causal_kernel(self):
        # Z is hidden from the recorded history. Expert sees Z and selects A=Z.
        # Learner uses an independent fair coin. Both observed action marginals
        # are Bernoulli(1/2), while reward 1{A=Z} is 1 vs 1/2.
        expert_action_one = F(1,2)
        learner_action_one = F(1,2)
        observed_tv = abs(expert_action_one-learner_action_one)
        expert_reward = F(1)
        learner_reward = F(1,2)
        self.assertEqual(observed_tv,0)
        self.assertGreater(expert_reward-learner_reward,0)
        # On a history that actually includes the observable Z, the proper
        # teacher-vs-learner TV is 1/2, matching the one-step reward gap.
        full_history_tv = F(1,2)*F(1,2)+F(1,2)*F(1,2)
        self.assertEqual(full_history_tv,expert_reward-learner_reward)
        RESULTS["hidden_context_counterexample"] = {
            "recorded_action_tv":"0","reward_gap":"1/2",
            "common_recorded_history_causal_kernel":False,
            "full_context_tv":"1/2"}

    def test_joint_cohort_tv_cannot_be_replaced_by_call_marginals(self):
        teacher={(0,0):F(1,2),(1,1):F(1,2),(0,1):F(0),(1,0):F(0)}
        learner={(0,0):F(0),(1,1):F(0),(0,1):F(1,2),(1,0):F(1,2)}
        for j in (0,1):
            te=sum((p for a,p in teacher.items() if a[j]==1),F(0))
            le=sum((p for a,p in learner.items() if a[j]==1),F(0))
            self.assertEqual(abs(te-le),0)
        joint_tv=sum((abs(teacher[a]-learner[a]) for a in teacher),F(0))/2
        gap=sum((teacher[a]-learner[a] for a in teacher if a[0]==a[1]),F(0))
        self.assertEqual(joint_tv,1)
        self.assertEqual(gap,1)
        conditional_second_tv=F(1,2)*1+F(1,2)*1
        self.assertEqual(conditional_second_tv,joint_tv)
        RESULTS["joint_cohort_counterexample"]={
            "both_call_marginal_tv":"0","joint_tv":"1","reward_gap":"1",
            "teacher_prefix_conditional_tv_sum":"1"}

    def test_unobserved_action_two_world_minimax_regret(self):
        # Both worlds give action 0 reward 1/2. Only unseen action 1 differs.
        worst = []
        for k in range(101):
            q = F(k,100)
            plus = F(1,2)*(1-q)
            minus = F(1,2)*q
            self.assertGreaterEqual(max(plus,minus), F(1,4))
            worst.append(max(plus,minus))
        self.assertEqual(min(worst), F(1,4))
        RESULTS["uncovered_action_minimax_regret"] = "1/4"

    def test_more_identical_observed_users_do_not_identify_other_action(self):
        for n in (1,2,10,1000):
            plus_log = tuple((0,F(1,2)) for _ in range(n))
            minus_log = tuple((0,F(1,2)) for _ in range(n))
            self.assertEqual(plus_log, minus_log)
        # Perfect action imitation equals the demonstrator, not the optimal world.
        self.assertEqual(F(1)-F(1,2), F(1,2))

    def test_marginal_propensity_does_not_remove_hidden_selection(self):
        # Z~Bernoulli(1/2), behavior A=Z, potential reward Y(a)=Z for both a.
        # Marginal P(A=1)=1/2; naive marginal IPS returns 1, intervention is 1/2.
        selected_weighted = F(1,2)*F(1)/F(1,2)
        intervention = F(1,2)*0 + F(1,2)*1
        self.assertEqual(selected_weighted, 1)
        self.assertEqual(intervention, F(1,2))
        self.assertNotEqual(selected_weighted, intervention)

    def test_positive_known_randomization_recovers_one_step_mean(self):
        for propensity in (F(1,8),F(1,2),F(7,8)):
            for reward in (F(0),F(1,3),F(1)):
                expectation = propensity*(reward/propensity)+(1-propensity)*0
                self.assertEqual(expectation,reward)
        # This algebra assumes random assignment conditional on the recorded state.
        self.assertEqual(F(1,8)*(1/F(1,8))**2-1, 7)

    def test_parallel_decision_cohort_keeps_generation_input_fixed(self):
        observations = {"request":"request-visible","reply-A":"result-A",
                        "reply-B":"result-B"}
        consumed = {"batch-D":("request",),"next-E":("request","reply-A","reply-B")}
        a_state = known_consumed_state("batch-D",consumed,observations)
        b_state = known_consumed_state("batch-D",consumed,observations)
        self.assertEqual(a_state,b_state)
        self.assertNotIn("result-A",b_state)
        self.assertEqual(known_consumed_state("next-E",consumed,observations),
                         ("request-visible","result-A","result-B"))
        # A reply can be delivered before B starts, although B was already chosen.
        delivered_before_b = ("request-visible","result-A")
        self.assertNotEqual(delivered_before_b,b_state)

    def test_delivery_without_consumption_remains_unknown(self):
        observations = {"request":"request-visible","reply-A":"result-A"}
        self.assertIsNone(known_consumed_state("batch-D",{},observations))
        self.assertIsNone(known_consumed_state("batch-D",{"batch-D":None},observations))
        with self.assertRaises(ValueError):
            known_consumed_state("batch-D",{"batch-D":("unseen",)},observations)

    def test_complete_session_key_prevents_cross_session_join(self):
        outcomes = {("s1","t","call-1"):F(1),("s2","t","call-1"):F(0)}
        self.assertEqual(len(outcomes),2)
        lossy = {key[2]:value for key,value in outcomes.items()}
        self.assertEqual(len(lossy),1)
        self.assertNotEqual(lossy["call-1"],outcomes[("s1","t","call-1")])

    def test_conflicting_teacher_average_requires_contextual_routing(self):
        # For equal hard labels 0 and 1, Bernoulli cross-entropy derivative:
        # (q-1/2)/(q(1-q)); the minimizer is the mixture q=1/2.
        for k in range(1,100):
            q=F(k,100)
            derivative=(q-F(1,2))/(q*(1-q))
            self.assertEqual((derivative>0)-(derivative<0),
                             (q>F(1,2))-(q<F(1,2)))
        mixture_success=F(1,2)
        router_success=F(1)
        for cost in (F(1,10),F(1,2),F(3,5)):
            gain=router_success-cost-mixture_success
            self.assertEqual((gain>0)-(gain<0),
                             (cost<F(1,2))-(cost>F(1,2)))

    def test_lossy_feature_alias_cannot_fit_both_required_actions(self):
        # Two equally common observable histories map to one compressed feature.
        # Their correct actions differ. Every fixed q has average success 1/2.
        for k in range(101):
            q=F(k,100)
            self.assertEqual(F(1,2)*(1-q)+F(1,2)*q,F(1,2))
        # Retaining the distinguishing observable bit makes the two actions separable.
        self.assertEqual(F(1,2)*1+F(1,2)*1,1)

if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU,(20,25))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    start=time.monotonic()
    before=resource.getrusage(resource.RUSAGE_SELF)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(TrajectoryControls)
    result=unittest.TextTestRunner(stream=sys.stdout,verbosity=2).run(suite)
    after=resource.getrusage(resource.RUSAGE_SELF)
    record={"schema":"hepta.trajectory-causality-controls.v3",
            "tests_run":result.testsRun,"failures":len(result.failures),
            "errors":len(result.errors),"skipped":len(result.skipped),
            "passed":result.wasSuccessful(),"wall_seconds":time.monotonic()-start,
            "cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            "maximum_rss":after.ru_maxrss,
            "maximum_rss_unit":"bytes" if sys.platform=="darwin" else "KiB",
            "model_forwards":0,"parameter_writes":0,"real_agent_events":0,
            "native_compilations":0,"owner_authorizations":0,
            "finite_control_results":RESULTS}
    Path("RESULT.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps(record,sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
