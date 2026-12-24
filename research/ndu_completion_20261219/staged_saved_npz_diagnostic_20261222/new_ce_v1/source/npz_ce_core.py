"""Original fresh-pair CE graph on pinned words; no model or host exp/log."""
from fractions import Fraction as F
import struct
from exact_cost import need
from hard_mac_actual import FAMILIES,from_tables
from staged_payload_saved import from_saved_tables,identity
from interval_math import ZERO,ce
from saved_ce_functions import interval_score,actual_moment
from npz_ce_budget import snapshot,difference

ROLES=("baseline","candidate")
D=1<<208


def packets(index,identifier,local,values,count_words,cheap,payload_work):
    tables={}
    for role in ROLES:
        table={}
        for family,(length,width) in FAMILIES.items():
            words=count_words[role+"_"+family+"_counts.npy"];begin=local*length*width
            table[family]=[words[begin+j*width:begin+(j+1)*width] for j in range(length)]
        tables[role]=table
    payload_work.bump("cost_proof_attempts",1)
    proof=from_tables(index,identifier,tables["baseline"],tables["candidate"])
    payload_work.bump("cost_proof_completed",1)
    need(proof==cheap["integer_MAC_identity"],"same_new_cheap_integer_cost_proof")
    answer={}
    for role in ROLES:
        reward=values[role+"_reward.npy"][local*2560:(local+1)*2560]
        words=values[role+"_qplus_numerators_u64.npy"][local*10240:(local+1)*10240]
        expected=from_saved_tables(tables[role],reward,payload_work)
        need(identity(words)==expected["numerators"] and identity(reward)==expected["reward"]
             and all(cheap["saved_array_payloads"][role][key]==pin for key,pin in expected.items()),
             "same_cheap_and_CE_reward_integer_law_payloads")
        n=tuple(sum(v<<(64*j) for j,v in enumerate(group)) for group in struct.iter_unpack("<4Q",words))
        numbers=tuple(v[0] for v in struct.iter_unpack("<d",reward))
        need(len(n)==len(numbers)==320 and all(0<=v<=D for v in n) and sum(n)==D
             and all(-1.0<=v<=1.0 for v in numbers),"fixed_finite_saved_CE_domain")
        answer[role]=dict(n=n,rewards=numbers,payload=expected)
    return answer


class CEFold:
    def __init__(self,seed,k,ids,budget,checkpoint):
        self.seed,self.k,self.ids,self.budget,self.checkpoint=seed,k,ids,budget,checkpoint
        self.rows=0;self.moments={role:ZERO for role in ROLES};self.conditional=ZERO
        self.negatives={"CE_upper_negative":[],"CE_lower_nonpositive":[]}
        self.saved_moments=[]

    def add(self,index,identifier,packet):
        need(index==self.rows<512 and identifier==self.ids[index],"new_CE_complete_original_row_order")
        cache={};endpoints={};moments={};intervals={}
        proof_before=dict(self.budget.proof)
        with self.budget.block("pair",self.seed,index) as event:
            for role in ROLES:
                self.checkpoint();part=packet[role];before=snapshot();keys_before=len(cache)
                rewards=[]
                for value in part["rewards"]:
                    self.budget.conversion("caller_attempted")
                    exact=F.from_float(value)
                    self.budget.conversion("caller_returned")
                    need(max(abs(exact.numerator).bit_length(),exact.denominator.bit_length())<=1075,
                         "finite_reward_exact_fraction_bit_bound")
                    rewards.append(exact)
                interval=interval_score(part["n"],tuple(rewards),cache,self.budget.proof)
                metrics=dict(law=((),part["n"]),interval=interval)
                self.budget.conversion("legacy_actual_moment_attempted")
                moment=actual_moment(dict(reward=part["rewards"]),metrics,cache)
                self.budget.conversion("legacy_actual_moment_completed")
                need(max(abs(moment.lo).bit_length(),abs(moment.hi).bit_length(),
                         abs(interval.lo).bit_length(),abs(interval.hi).bit_length())<=4096,
                     "bounded_new_interval_result_words")
                intervals[role],moments[role]=interval,moment
                endpoints[role]=dict(qplus_CE=interval.record(),root_mixture_row_moment=moment.record(),
                    payload=part["payload"],new_exp_keys=len(cache)-keys_before,
                    original_COUNTS_delta=difference(before,snapshot()))
            gain=intervals["candidate"]-intervals["baseline"]
            for role in ROLES:self.moments[role]=self.moments[role]+moments[role]
            self.conditional=self.conditional+gain
            flags=dict(CE_upper_negative=gain.hi<0,CE_lower_nonpositive=gain.lo<=0)
            need(len(cache)<=640 and self.budget.proof["new_reward_exp_keys"]-
                 proof_before["new_reward_exp_keys"]==len(cache)
                 and self.budget.proof["new_qplus_CE_interval_calls"]-
                 proof_before["new_qplus_CE_interval_calls"]==2,"fresh_pair_cache_and_two_score_CEs")
        for key,value in flags.items():
            if value:self.negatives[key].append(dict(input_index=index,identifier=identifier))
        self.saved_moments.append(dict(input_index=index,identifier=identifier,
            baseline=moments["baseline"].record(),candidate=moments["candidate"].record()))
        self.rows+=1
        return dict(schema="hepta.new-saved-NPZ.CE-pair.v1",seed=self.seed,k=self.k,input_index=index,
            identifier=identifier,complete=True,CE_evaluation_status="newly_evaluated",endpoints=endpoints,
            paired_CE_gain=gain.record(),negative_or_unresolved=flags,new_exp_keys=len(cache),
            original_COUNTS_delta=event["delta"],fresh_pair_cache=True,original_trace_restored=False)

    def finish(self,old_summary,old_decision):
        need(self.rows==512 and len(self.saved_moments)==512,"all_fixed_contexts_before_new_root_CE")
        with self.budget.block("root",self.seed) as event:
            moments={role:value.over(512) for role,value in self.moments.items()}
            roots={role:ce(value) for role,value in moments.items()}
            gain=roots["candidate"]-roots["baseline"]
            conditional=self.conditional.over(512)
        fields=dict(root_moment={role:value.record() for role,value in moments.items()},
            root_net_CE={role:value.record() for role,value in roots.items()},
            root_net_CE_gain=gain.record(),mean_conditional_net_CE_gain=conditional.record())
        checks={key:value==old_summary[key] for key,value in fields.items()}
        checks["CE_negative_rows"]=all(old_summary["negative_rows"][k]==v for k,v in self.negatives.items())
        checks["CE_negative_counts"]=all(old_summary["negative_counts"][k]==len(v) for k,v in self.negatives.items())
        checks["old_root_gate"]=(gain.lo>0)==old_decision["checks"]["root_net_CE_strict_increase"]
        status="strict_positive" if gain.lo>0 else "nonpositive" if gain.hi<=0 else "unresolved"
        return dict(schema="hepta.new-saved-NPZ.CE-trial.v1",seed=self.seed,k=self.k,rows=512,input_ids=self.ids,
            **fields,new_root_CE_strict_increase=gain.lo>0,root_gain_classification=status,
            negative_rows=self.negatives,negative_counts={k:len(v) for k,v in self.negatives.items()},
            comparisons_to_retained_SUMMARY=checks,all_requested_saved_value_comparisons_equal=all(checks.values()),
            root_COUNTS_delta=event["delta"],new_reference_Armijo=None,proposal_adopted=False,
            CE_evaluation_status="newly_evaluated",original_trace_restored=False,original_history_gate_released=False)
