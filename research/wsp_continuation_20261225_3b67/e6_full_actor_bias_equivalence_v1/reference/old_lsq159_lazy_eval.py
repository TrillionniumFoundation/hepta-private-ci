"""Full positive-mass PMFs; policies never read evaluation-law identity."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import math
import time
from common import require, bounded, wire
from exact import features, decode
from graph import actor_features

class ReachableWorld:
    def __init__(self, np, public, interfaces, actor, parameters, eta, independent=None):
        self.np,self.public,self.interfaces,self.actor = np,public,interfaces,actor
        self.parameters,self.eta = parameters,F(eta)
        self.counts,self.phases = Counter(),defaultdict(float)
        own = interfaces.planning["OwnTableLaw"](actor,interfaces.ctx)
        laws = {"learned":own}
        if independent is not None:
            laws["independent"] = independent
        self.oracles = {k:interfaces.ctx.Oracle(public,v,actor.artifact["confusion"])
                        for k,v in laws.items()}
        self.states,self.augmented,self.actor_cache,self.phi_cache = {},set(),{},{}
        self.actions,self.posteriors,self.edge_cache = {},{},{}
        self.zero = np.zeros((3,53),dtype="<f8")
        self.root = self.register(interfaces.ctx.initial(public))

    def register(self,state):
        key = wire(state)
        if key not in self.states:
            require(len(self.states) < 5461,"PHYSICAL_STATE_CAP")
            self.states[key] = state
            self.counts["unique_physical_states"] += 1
        return key

    def augment_key(self,key,fee):
        require(0 <= fee <= 2,"EXACT_FEE_DOMAIN")
        if (key,fee) not in self.augmented:
            self.augmented.add((key,fee))
            self.counts["unique_augmented_states"] += 1
        require(len(self.augmented) <= 32768,"AUGMENTED_STATE_CAP")

    def posterior(self,law,key):
        k = law,key
        if k not in self.posteriors:
            value = float(self.oracles[law].posterior(self.states[key]))
            require(math.isfinite(value) and 0 <= value <= 1,"POSTERIOR_DOMAIN")
            self.posteriors[k] = F(value)
            self.counts[law+"_posterior_calls"] += 1
        return self.posteriors[k]

    def action(self,label,key,fee):
        cache_key = label,key,fee
        self.augment_key(key,fee)
        if cache_key in self.actions:
            self.counts["action_cache_hits"] += 1
            return self.actions[cache_key]
        start = time.process_time()
        state = self.states[key]
        mask = self.interfaces.ctx.legal(self.public,state)
        if key not in self.actor_cache:
            self.actor_cache[key] = actor_features(self.np,self.public,[state],[mask],
                                                   self.actor,self.counts)
        hidden,parent,e6_actions = self.actor_cache[key]
        self.phases["original_Actor_and_checked_head"] += time.process_time()-start
        start = time.process_time()
        if label == "e6":
            selected = int(e6_actions[0])
        else:
            if (key,fee) not in self.phi_cache:
                _,x = features(self.np,hidden,[state],[(0,fee)],self.eta)
                self.phi_cache[key,fee] = x[0]
                self.counts["feature53_rows"] += 1
            delta = self.zero if label == "zero159" else self.parameters[label]
            selected,_ = decode(self.np,parent[0,:3],self.phi_cache[key,fee],
                                self.posterior("learned",key),mask,delta)
            self.counts["residual_decoder_calls"] += 1
        require(mask[selected],"LEGAL_SELECTED_ACTION")
        self.actions[cache_key] = selected
        self.counts["unique_policy_state_fee_actions"] += 1
        self.phases["learned_belief_feature_decoder"] += time.process_time()-start
        return selected

    def edges(self,law,key,action):
        cache_key = law,key,action
        if cache_key in self.edge_cache:
            self.counts["selected_edge_cache_hits"] += 1
            return self.edge_cache[cache_key]
        state = self.states[key]
        raw = self.interfaces.ctx.outcomes(self.public,state,action,self.oracles[law])
        require(0 < len(raw) <= 3,"RAW_OUTCOME_CAP")
        converted = []
        float_total,total = 0.,F()
        for probability,completion in raw:
            v = float(probability)
            require(math.isfinite(v) and v >= 0,"RAW_PROBABILITY")
            converted.append((F(v),completion))
            total += F(v)
            float_total += probability
        require(total > 0 and abs(float_total-1) < 2e-11,"SOURCE_ROW_MASS")
        result = []
        for mass,completion in converted:
            self.counts["raw_selected_outcome_branches"] += 1
            if not mass:
                self.counts["zero_probability_branches_excluded"] += 1
                continue
            after = self.interfaces.ctx.successor(self.public,state,action,completion)
            cost = float(after["charges"]-state["charges"])
            require(after["tick"] == state["tick"]+1 and math.isfinite(cost) and cost >= 0,
                    "SOURCE_EDGE_FEE")
            result.append((bounded(mass/total),self.register(after),F(cost)))
            self.counts["positive_branches_constructed"] += 1
        require(sum((p for p,_,_ in result),F()) == 1,"NORMALIZED_SELECTED_EDGES")
        self.edge_cache[cache_key] = result
        return result

    def evaluate(self,law,label):
        require(law in self.oracles and (label in ("e6","zero159") or label in self.parameters),
                "FIXED_EVALUATION_LABEL")
        levels = [defaultdict(F) for _ in range(7)]
        levels[0][self.root,F()] = F(1)
        payoff = defaultdict(F)
        calls=fees=completion=F()
        for tick,entries in enumerate(levels):
            for (key,fee),mass in sorted(entries.items()):
                require(mass > 0 and self.states[key]["tick"] == tick,"POSITIVE_FLOW")
                selected = self.action(label,key,fee)
                calls = bounded(calls+mass)
                if selected == 0:
                    payoff[-fee] = bounded(payoff[-fee]+mass)
                elif selected in (4,5):
                    p = self.posterior(law,key)
                    correct = p if selected == 5 else 1-p
                    payoff[1-fee] = bounded(payoff[1-fee]+mass*correct)
                    payoff[-1-fee] = bounded(payoff[-1-fee]+mass*(1-correct))
                    completion = bounded(completion+mass)
                else:
                    require(tick < 6,"DEADLINE_NO_CONTINUATION")
                    for p,child,cost in self.edges(law,key,selected):
                        next_fee = bounded(fee+cost)
                        self.augment_key(child,next_fee)
                        levels[tick+1][child,next_fee] = bounded(levels[tick+1][child,next_fee]+mass*p)
                        fees = bounded(fees+mass*p*cost)
                        self.counts["positive_flow_edge_visits"] += 1
                self.counts["positive_decision_visits"] += 1
        payoff = {r:p for r,p in payoff.items() if p}
        require(sum(payoff.values(),F()) == 1 and 1 <= calls <= 7
                and all(-3 <= r <= 1 for r in payoff),"FULL_CONDITIONAL_PMF")
        self.counts["complete_conditional_PMFs"] += 1
        return dict(payoff=payoff,mean=bounded(sum((r*p for r,p in payoff.items()),F())),
                    calls=calls,fees=fees,completion=completion)
