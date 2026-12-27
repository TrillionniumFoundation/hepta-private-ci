"""Exact saved-value row operations; no policy/value recurrence or model calls."""
from fractions import Fraction as F
import math
TERMINAL=(0,4,5)
def need(ok,message):
    if not ok:raise ValueError(message)
class ObservedRationals:
    """Observe normalized Fraction inputs/results in their existing operations."""
    def __init__(self):
        self.where=None
        self.counts={"input":0,"add":0,"sub":0,"mul":0,"div":0,"neg":0}
        self.max_numerator_bits=0;self.max_denominator_bits=0
        self.max_numerator_where=None;self.max_denominator_where=None
        self.max_row_degree=0;self.max_degree_where=None
    def observe(self,q,kind):
        need(type(q) is F,"actual normalized Fraction")
        self.counts[kind]+=1
        nb=abs(q.numerator).bit_length();db=q.denominator.bit_length()
        if nb>self.max_numerator_bits:self.max_numerator_bits=nb;self.max_numerator_where=[self.where,kind]
        if db>self.max_denominator_bits:self.max_denominator_bits=db;self.max_denominator_where=[self.where,kind]
        return q
    def value(self,x):return self.observe(F(x),"input")
    def add(self,a,b):return self.observe(a+b,"add")
    def sub(self,a,b):return self.observe(a-b,"sub")
    def mul(self,a,b):return self.observe(a*b,"mul")
    def div(self,a,b):return self.observe(a/b,"div")
    def neg(self,a):return self.observe(-a,"neg")
    def degree(self,n):
        if n>self.max_row_degree:self.max_row_degree=n;self.max_degree_where=self.where
    def snapshot(self):
        return {"scope":"normalized Fraction inputs and actual operator results in this finite diagnostic",
            "operation_counts":dict(self.counts),"max_numerator_bits":self.max_numerator_bits,
            "max_denominator_bits":self.max_denominator_bits,"max_numerator_where":self.max_numerator_where,
            "max_denominator_where":self.max_denominator_where,"max_row_degree":self.max_row_degree,
            "max_degree_where":self.max_degree_where,"second_scan_for_capacity":False,
            "internal_unreduced_integer_temporaries_measured":False,"general_domain_capacity_proof":False,
            "F64_PAIR_qualification_reused_as_Fraction_qualification":False}
def stored_word(x,ops):
    need(type(x) in (int,float) and math.isfinite(x),"finite original stored numeric word")
    f=float(x)
    need(type(x) is not int or int(f)==x,"exact original integer conversion")
    return ops.value(f)
def prepare_law_observed(raw,states,masks,counter,ops,case_id,lawname):
    """Original b98f3c44 prepare_law semantics with in-line observation only."""
    need(type(raw) is dict and set(raw)=={"posterior","terminal_rewards","edges",
        "probability_sum_error_max"},"complete original raw law")
    n=len(states)
    need(0<n<=25000 and len(masks)==len(raw["posterior"])==
        len(raw["terminal_rewards"])==len(raw["edges"])==n,"complete law extent")
    rewards=[];edges=[];all_edges=0;continuation_rows=0
    ops.where=[case_id,lawname,"probability_sum_error_max"]
    stored_word(raw["probability_sum_error_max"],ops)
    for i in range(n):
        ops.where=[case_id,lawname,i,"law_parse"]
        need(type(states[i]["tick"]) is int and 0<=states[i]["tick"]<=6,"frozen clock domain")
        need(len(masks[i])==6 and all(type(x) is bool for x in masks[i]) and any(masks[i]),"full legal mask")
        need(0<=stored_word(raw["posterior"][i],ops)<=1,"original evaluator posterior domain")
        need(len(raw["terminal_rewards"][i])==6 and len(raw["edges"][i])==3,"original action axes")
        rewards.append(tuple(stored_word(x,ops) for x in raw["terminal_rewards"][i]))
        out=[None]*6
        for a in (1,2,3):
            row=raw["edges"][i][a-1]
            need(type(row) is list,"stored continuation row")
            ops.degree(len(row))
            if not masks[i][a]:
                need(not row,"illegal continuation has no edges");continue
            need(0<len(row)<=64,"bounded complete legal continuation")
            words=[]
            for item in row:
                need(type(item) is list and len(item)==3,"probability/child/fee")
                p,child,fee=item
                need(type(child) is int and i<child<n and states[child]["tick"]==states[i]["tick"]+1,"strict original DAG")
                p,fee=stored_word(p,ops),stored_word(fee,ops)
                need(p>=0 and fee>=0,"nonnegative stored mass and fee")
                words.append((p,child,fee))
            total=ops.value(0)
            for p,_,_ in words:total=ops.add(total,p)
            need(total>0,"positive original row mass")
            out[a]=tuple((ops.div(p,total),ch,f) for p,ch,f in words)
            all_edges+=len(words);continuation_rows+=1
        edges.append(tuple(out))
    counter["law_graphs_parsed"]+=1;counter["all_action_edges_validated"]+=all_edges
    return dict(n=n,rewards=tuple(rewards),edges=tuple(edges),
        masks=tuple(tuple(m) for m in masks),continuation_rows=continuation_rows)
def saved_row(law,actions,i,values,ops):
    """Direct substitution in a fully saved vector; no recursive construction."""
    a=actions[i]
    need(type(a) is int and 0<=a<6 and law["masks"][i][a],"legal saved fixed action")
    if a in TERMINAL:return law["rewards"][i][a]
    value=ops.value(0)
    for p,ch,fee in law["edges"][i][a]:
        value=ops.add(value,ops.mul(p,ops.sub(values[ch],fee)))
    return value
def f64_word_fraction(raw,ops):
    need(type(raw) is bytes and len(raw)==8,"one actual saved F64 word")
    word=int.from_bytes(raw,"little");sign=-1 if word>>63 else 1
    e=(word>>52)&2047;m=word&((1<<52)-1)
    need(e!=2047,"finite saved F64")
    if e:m|=1<<52;shift=e-1075
    else:shift=-1074
    return ops.observe(F(sign*m*(1<<shift),1) if shift>=0 else F(sign*m,1<<(-shift)),"input")
def negative_path(law,states,old_actions,new_actions,delta,adv,e0,e1,root,ops,counter,case_id,lawname):
    need(all(x==0 for x in e0) and all(x==0 for x in e1),"both complete residual gates before witness")
    need(delta[root]<0,"actual fixed negative root")
    nodes=[];chosen=[];s=root;path_probability=ops.value(1);seen=set()
    for _ in range(7):
        need(s not in seen and delta[s]<0,"strict negative state and no revisits");seen.add(s)
        ops.where=[case_id,lawname,s,"negative_path"]
        node={"state_id":[case_id,s],"state_index":s,"tick":states[s]["tick"],
            "old_action":old_actions[s],"new_action":new_actions[s],"delta_exact":str(delta[s]),
            "advantage_exact":str(adv[s]),"epsilon_old_exact":str(e0[s]),"epsilon_new_exact":str(e1[s])}
        nodes.append(node);counter["witness_nodes"]+=1
        if adv[s]<0:
            need(old_actions[s]!=new_actions[s],"negative advantage with exact old residual requires changed action")
            return {"case_id":case_id,"law":lawname,"root":root,"nodes":nodes,"chosen_edges":chosen,
                "one_path_probability_exact":str(path_probability),"negative_advantage_state":s,
                "existence_witness_only":True,"complete_occupancy_attribution":False,
                "repairing_one_state_proves_all_losses_removed":False,"universally_bad_action_claimed":False}
        need(new_actions[s] not in TERMINAL,"terminal negative delta cannot have nonnegative advantage and zero residual")
        row=law["edges"][s][new_actions[s]];value=ops.value(0);choices=[]
        for k,(p,ch,fee) in enumerate(row):
            value=ops.add(value,ops.mul(p,delta[ch]));counter["witness_Pdelta_edge_products"]+=1
            if p>0 and delta[ch]<0:choices.append((ch,k,p,fee))
        counter["witness_Pdelta_rows"]+=1
        rhs=ops.add(adv[s],ops.add(value,e1[s]))
        need(delta[s]==rhs and value<0 and choices,"exact identity and negative positive-probability successor")
        ch,k,p,fee=min(choices,key=lambda x:(x[0],x[1]))
        need(ch>s and states[ch]["tick"]==states[s]["tick"]+1,"strict index/tick rank")
        chosen.append({"parent_state_id":[case_id,s],"edge_index":k,"child_state_id":[case_id,ch],
            "probability_exact":str(p),"fee_exact":str(fee),"Pdelta_exact":str(value),
            "selection":"minimum fixed child state index, then original edge index; no magnitude selection"})
        path_probability=ops.mul(path_probability,p);s=ch
    raise ValueError("strict six-tick DAG witness failed to terminate")
