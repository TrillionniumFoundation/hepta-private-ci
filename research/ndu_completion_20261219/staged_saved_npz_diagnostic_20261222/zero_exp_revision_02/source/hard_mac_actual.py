"""Exact changed-edge identity in registered selected-path Linear MAC units."""
from fractions import Fraction as F
from exact_cost import Q,need,counts,record,row_cost_delta

LEAF_MACS=[6080]*10+[9568]*100+[14496]*100+[11296]*10+[14496]*100
FAMILIES={"physical_p0":(1,10),"physical_pt":(10,10),"physical_pit":(10,10),
          "actor_0":(10,3),"actor_1":(100,3),"actor_2":(10,3)}


def from_tables(index,identifier,before,after):
    need(type(index) is int and 0<=index<512 and type(identifier) is int
         and set(before)==set(after)==set(FAMILIES),"complete_integer_cost_source")
    for role in (before,after):
        for name,(length,width) in FAMILIES.items():
            need(len(role[name])==length,"complete_cost_family_rows")
            for row in role[name]:
                counts(row,width)
        need(all(row[1]==0 for row in role["actor_1"])
             and all(row[2]==0 for row in role["actor_2"]),"actual_used_action_masks")
    for name in ("physical_p0","physical_pt","actor_0","actor_1"):
        need(before[name]==after[name],"same_actual_upstream_count_family")
    delta,differences=row_cost_delta(before["physical_p0"][0],after["physical_p0"][0],
        before["actor_0"],after["actor_0"],before["actor_2"],after["actor_2"])
    terms=[]
    for i,difference in enumerate(differences):
        p0,first=before["physical_p0"][0][i],before["actor_0"][i][2]
        terms.append(dict(prefix=i,p0_count=p0,actor0_I_count=first,actor2_T_count_delta=difference,
                          weighted_count_delta=str(p0*first*difference)))
    total=sum(int(row["weighted_count_delta"]) for row in terms)
    need(delta==F(3200*total,Q**3),"exact_changed_edge_cost_identity")
    return dict(schema="hepta.hard-mac.actual-row-identity.v1",input_index=index,identifier=identifier,
        per_prefix=terms,weighted_count_delta=str(total),expected_MAC_delta=record(delta),
        changed_edge="I_to_IT",edge_increment=3200,denominator_power=156)


def live(index,identifier,arrays,metrics):
    tables={}
    for role in ("baseline","candidate"):
        value=arrays[role]
        need(value["leaf_macs"].tolist()==LEAF_MACS,"fixed_actual_leaf_MAC_contract")
        tables[role]={name:value[name+"_counts"].reshape(length,width).tolist()
                      for name,(length,width) in FAMILIES.items()}
    proof=from_tables(index,identifier,tables["baseline"],tables["candidate"])
    exact=F(3200*int(proof["weighted_count_delta"]),Q**3)
    need(exact==metrics["candidate"]["means"]["macs"]-metrics["baseline"]["means"]["macs"],
         "integer_cost_equals_actual_full_law_expectation")
    return proof,exact


def trace(endpoint):
    tables={name:[None]*length for name,(length,width) in FAMILIES.items()}
    need(len(endpoint["nodes"])==141,"all_actual_saved_nodes")
    for node in endpoint["nodes"]:
        name,position=node["family"],node["position"]
        need(name in FAMILIES and type(position) is int and 0<=position<FAMILIES[name][0]
             and tables[name][position] is None and node["returned"] is True,"unique_saved_cost_node")
        tables[name][position]=list(counts(node["compiled"]["counts"],FAMILIES[name][1]))
    need(all(all(row is not None for row in values) for values in tables.values()),
         "every_saved_node_family_complete")
    return tables
