"""Closed NPZ words to exact saved-law rows; reads retain the original byte/EOF reservations."""
import hashlib
import struct
from types import SimpleNamespace
from bounded_npz import integers
from hard_mac_actual import FAMILIES,LEAF_MACS,from_tables
from exact_cost import need
from staged_payload_saved import from_saved_tables,identity
from npz_cheap_math import DENOMINATOR,FLOAT_METRICS

ROLES=("baseline","candidate")
BASE={"physical_p0":(10,),"physical_pt":(10,10),"physical_pit":(10,10),
      "actor_0":(10,3),"actor_1":(10,10,3),"actor_2":(10,3)}
KEYS={name+"_"+kind for name in BASE for kind in ("probability","counts")}
KEYS|={name+"_logits" for name in ("actor_0","actor_1","actor_2")}
KEYS|={"feature_0","feature_1","feature_2","images","leaf_token","leaf_macs",
       "leaf_image_index","leaf_route","h","text0_logits","image0_logits",
       "quality","reward","correct","pixel_error","qplus_numerators_u64"}
INVENTORY={"input_index.npy","ids.npy"}|{role+"_"+name+".npy" for role in ROLES for name in KEYS}
LAYOUTS={"input_index.npy":("<i8",(32,)),"ids.npy":("<i8",(32,))}
for role in ROLES:
    for name,shape in BASE.items():LAYOUTS[role+"_"+name+"_counts.npy"]=("<i8",(32,)+shape)
    for name in FLOAT_METRICS:LAYOUTS[role+"_"+name+".npy"]=("<f8",(32,320))
    LAYOUTS[role+"_leaf_macs.npy"]=("<i8",(32,320))
    LAYOUTS[role+"_qplus_numerators_u64.npy"]=("<u8",(32,320,4))
CAPS=dict(saved_CE_payloads_checked=3072,saved_law_integer_products=1443840,
          full_law_MAC_integer_products=983040,cost_proof_attempts=1536,cost_proof_completed=1536,
          rows_completed=1536,volumes_completed=48)


class Work:
    def __init__(self):
        self.boot=SimpleNamespace(need=need)
        self.actual=dict.fromkeys(CAPS,0)

    def bump(self,key,value):
        need(key in CAPS and type(value) is int and value>=0 and self.actual[key]+value<=CAPS[key],
             "new_saved_value_registered_work_cap")
        self.actual[key]+=value

    def report(self):
        return dict(actual=dict(self.actual),caps=CAPS,
            legacy_cost_Fraction_constructors_complete=2*self.actual["cost_proof_completed"],
            legacy_cost_Fraction_constructor_upper_bound_attempted=2*self.actual["cost_proof_attempts"],
            legacy_cost_Fraction_bit_bound=170,legacy_import_Fraction_constants=1,
            exact_partial_legacy_constructor_count_claimed=False,new_exp_log_calls=0,new_model_calls=0,
            old_execution_costs_recomputed=False)


def volume(raw,reads,ids,start,checkpoint):
    values,members=reads.selected(raw,INVENTORY,LAYOUTS,checkpoint)
    need(len(LAYOUTS)==26 and len(INVENTORY)==64,"fixed_original_NPZ_inventory_and_selected_26")
    need(integers(values["input_index.npy"])==list(range(start,start+32))
         and integers(values["ids.npy"])==ids[start:start+32],"full_fixed_volume_indices_and_IDs")
    count_words={name:integers(payload) for name,payload in values.items() if name.endswith("_counts.npy")}
    for role in ROLES:
        need(integers(values[role+"_leaf_macs.npy"])==LEAF_MACS*32,"original_registered_leaf_MAC_contract")
    return values,members,count_words


def row(index,identifier,local,values,count_words,arithmetic,work):
    tables={}
    for role in ROLES:
        table={}
        for family,(length,width) in FAMILIES.items():
            words=count_words[role+"_"+family+"_counts.npy"]
            begin=local*length*width
            table[family]=[words[begin+j*width:begin+(j+1)*width] for j in range(length)]
        tables[role]=table
    work.bump("cost_proof_attempts",1)
    proof=from_tables(index,identifier,tables["baseline"],tables["candidate"])
    work.bump("cost_proof_completed",1)
    means={};payloads={}
    for role in ROLES:
        reward=values[role+"_reward.npy"][local*2560:(local+1)*2560]
        expected=from_saved_tables(tables[role],reward,work)
        words=values[role+"_qplus_numerators_u64.npy"][local*10240:(local+1)*10240]
        need(identity(words)==expected["numerators"] and identity(reward)==expected["reward"],
             "actual_saved_qplus_and_reward_word_binding")
        n=[sum(v<<(64*j) for j,v in enumerate(group)) for group in struct.iter_unpack("<4Q",words)]
        need(len(n)==320 and all(0<=v<=DENOMINATOR for v in n) and sum(n)==DENOMINATOR,
             "whole_joint_integer_probability_law")
        endpoint={}
        for metric in FLOAT_METRICS:
            payload=values[role+"_"+metric+".npy"][local*2560:(local+1)*2560]
            numbers=[v[0] for v in struct.iter_unpack("<d",payload)]
            endpoint[metric]=arithmetic.expectation(n,numbers)
        work.bump("full_law_MAC_integer_products",320)
        endpoint["macs"]=arithmetic.ratio(sum(a*b for a,b in zip(n,LEAF_MACS)),DENOMINATOR)
        means[role]=endpoint
        payloads[role]=dict(expected,score_words={key:identity(values[role+"_"+key+".npy"][
            local*2560:(local+1)*2560]) for key in FLOAT_METRICS})
    return means,proof,payloads
