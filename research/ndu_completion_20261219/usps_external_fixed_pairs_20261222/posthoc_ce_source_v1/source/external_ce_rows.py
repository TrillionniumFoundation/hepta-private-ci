"""Fixed external saved words; rebind integer laws before NEW CE, without a forward."""
import struct
from types import SimpleNamespace
from exact_cost import need,counts
from hard_mac_actual import FAMILIES
from staged_payload_saved import from_saved_tables,identity

TRIALS=((7103,4),(8207,6),(9301,4))
D=1<<208
ROLES=("baseline","candidate")
BASE={"physical_p0":(10,),"physical_pt":(10,10),"physical_pit":(10,10),
      "actor_0":(10,3),"actor_1":(10,10,3),"actor_2":(10,3)}
LAYOUTS={"ids.npy":("<i8",(32,)),"input_index.npy":("<i8",(32,))}
for _role in ROLES:
    LAYOUTS[_role+"_reward.npy"]=("<f8",(32,320))
    LAYOUTS[_role+"_qplus_numerators_u64.npy"]=("<u8",(32,320,4))
    for _name,_shape in BASE.items():
        LAYOUTS[_role+"_"+_name+"_counts.npy"]=("<i8",(32,)+_shape)


class PayloadWork:
    def __init__(self,checkpoint):
        self.boot=SimpleNamespace(need=need)
        self.checkpoint=checkpoint
        self.caps={"saved_CE_payloads_checked":3072,"saved_law_integer_products":1443840,
                   "count_rows_validated":433152,"packet_rows_returned":1536}
        self.actual=dict.fromkeys(self.caps,0)
        self.first_rejection=None

    def bump(self,key,amount=1):
        need(key in self.caps and type(amount) is int and amount>0,"external_payload_counter")
        if self.actual[key]+amount>self.caps[key]:
            self.first_rejection={"field":key,"prior":self.actual[key],"requested":amount}
            raise ValueError("external_payload_work_cap")
        self.actual[key]+=amount

    def report(self):
        return {"caps":dict(self.caps),"actual":dict(self.actual),
                "first_rejection":self.first_rejection,"new_count_law_compilations_from_F64":0,
                "scope":"Saved count rows validated and original 470 integer products per endpoint rebound; no full cheap refold."}

    def complete(self):
        need(self.actual==self.caps and self.first_rejection is None,"all_external_payload_work_complete")


def count_words(values):
    return {role+"_"+name+"_counts.npy":tuple(x[0] for x in
            struct.iter_unpack("<q",values[role+"_"+name+"_counts.npy"]))
            for role in ROLES for name in FAMILIES}


def packet(local,values,words,work):
    need(type(local) is int and 0<=local<32,"one_saved_external_row")
    work.checkpoint()
    answer={};tables={}
    for role in ROLES:
        table={}
        for family,(length,width) in FAMILIES.items():
            part=words[role+"_"+family+"_counts.npy"];begin=local*length*width
            table[family]=[part[begin+j*width:begin+(j+1)*width] for j in range(length)]
            for row in table[family]:
                counts(row,width);work.bump("count_rows_validated")
        need(all(row[1]==0 for row in table["actor_1"])
             and all(row[2]==0 for row in table["actor_2"]),"same_original_action_masks")
        tables[role]=table
        reward=values[role+"_reward.npy"][local*2560:(local+1)*2560]
        raw=values[role+"_qplus_numerators_u64.npy"][local*10240:(local+1)*10240]
        expected=from_saved_tables(table,reward,work)
        need(identity(raw)==expected["numerators"] and identity(reward)==expected["reward"],
             "external_saved_qplus_words_equal_rebound_original_count_law")
        numerators=tuple(sum(v<<(64*j) for j,v in enumerate(group))
                         for group in struct.iter_unpack("<4Q",raw))
        rewards=tuple(v[0] for v in struct.iter_unpack("<d",reward))
        need(len(numerators)==len(rewards)==320 and all(0<=v<=D for v in numerators)
             and sum(numerators)==D and all(-1.0<=v<=1.0 for v in rewards),
             "complete_finite_external_reward_and_integer_law")
        answer[role]={"n":numerators,"rewards":rewards,"payload":expected}
    need(all(tables["baseline"][name]==tables["candidate"][name]
             for name in ("physical_p0","physical_pt","actor_0","actor_1")),
         "same_external_fixed_pair_upstream_counts")
    work.bump("packet_rows_returned")
    return answer
