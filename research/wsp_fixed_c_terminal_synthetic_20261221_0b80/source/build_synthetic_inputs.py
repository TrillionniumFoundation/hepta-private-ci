"""Deterministic synthetic fixture preparation, not solver qualification.

No real archive, graph, model, calibration datum, or cloud interface is read.
The abstract path fixtures test the declared collector contract; they are not
claimed to be outputs of the original full-history physical task producer.
"""
from pathlib import Path
import copy
import hashlib
import json


def row(key, mass, fee, correct, can=True):
    return dict(key=key, mass=mass, fee=fee, correct=correct, can_commit=can)


def terminal_cases():
    specs = [
        ("one_fractional", "19/20", "1/2", [row("0", "1", "0", "3/4")]),
        ("negative_d_negative_budget", "19/20", "1", [row("0", "1", "2", "1")]),
        ("signed_resource_mixture", "19/20", "6/5", [row("0", "1/2", "2", "1"), row("1", "1/2", "0", "1/2")]),
        ("positive_risk_floor_infeasible", "19/20", "1/2", [row("0", "1", "2", "1")]),
        ("all_stop_feasible", "19/20", "1/5", [row("0", "3/10", "1/10", "0", False), row("1", "7/10", "1/5", "1", False)]),
        ("all_stop_infeasible", "19/20", "19/100", [row("0", "3/10", "1/10", "0", False), row("1", "7/10", "1/5", "1", False)]),
        ("own_zero_default", "19/20", "1/2", [row("0", "1", "0", "3/4"), row("1", "0", "1/2", "1/100")]),
        ("mixed_fixed_stop", "19/20", "1/5", [row("0", "1/2", "0", "0", False), row("1", "1/2", "0", "3/4")]),
        ("ratio_tie", "19/20", "1/2", [row("0", "1/2", "0", "3/4"), row("1", "1/2", "0", "3/4")]),
        ("negative_cap_feasible", "19/20", "-1", [row("0", "1", "0", "1")]),
        ("negative_cap_infeasible", "19/20", "-1/10", [row("0", "1", "0", "1/2")]),
        ("alpha_zero", "0", "0", [row("0", "1", "1/5", "3/5")]),
        ("zero_gain_tie", "19/20", "0", [row("0", "1", "0", "1/2")]),
        ("certain_success", "19/20", "-1/2", [row("0", "1", "0", "1")]),
        ("four_nonuniform_cells", "19/20", "1/2", [row("0", "1/10", "0", "3/5"), row("1", "1/5", "1/10", "7/10"), row("2", "3/10", "1/4", "9/10"), row("3", "2/5", "1", "1")]),
        ("loose_cap", "19/20", "5", [row("0", "1/3", "0", "5/8"), row("1", "2/3", "1/4", "7/8"), row("2", "0", "3", "0")]),
        ("small_tail", "999/1000", "-1/5", [row("0", "1", "0", "1999/2000")]),
        ("overlapping_loss_atoms", "19/20", "3/2", [row("0", "1/3", "0", "3/4"), row("1", "1/3", "1", "3/4"), row("2", "1/3", "2", "3/4")]),
        ("only_fixed_stop_zero_fee", "0", "0", [row("0", "1", "0", "1/2", False)]),
        ("zero_mass_zero_gain", "1/2", "1/2", [row("0", "1/2", "0", "1/2"), row("1", "1/2", "1/4", "1"), row("2", "0", "4", "0")]),
    ]
    return [dict(id=name, alpha=alpha, cap=cap, rows=rows) for name, alpha, cap, rows in specs]


def skeleton(states, actions, posterior):
    world = dict(public=dict(schema="joint-current-at-due-fixed-deadline-v1", deadline=6,
                            target_tick=6, initial_budget=3),
                 root=0, states=states,
                 masks=[[True, s["tick"] < 6, s["tick"] < 6, s["tick"] < 6, True, True] for s in states])
    graph = dict(edges=[[[], [], []] for _ in states], posterior=posterior,
                 terminal_rewards=[[0., 0., 0., 0., 1.-2.*p, 2.*p-1.] for p in posterior],
                 probability_sum_error_max=0.)
    return dict(world=world, own=graph, actions=actions)


def state(tick, budget, charges):
    return dict(tick=tick, budget=budget, pending=None, charges=charges)


def path_cases():
    cases=[]
    f=skeleton([state(0,3,0.),state(1,2,.25),state(1,2,.25),state(1,2,.25)],
               [2,5,4,0],[.5,.75,.25,.5])
    f["own"]["edges"][0][1]=[[.5,1,.25],[0.,2,.25],[.5,3,.25]]
    f["audit"]=copy.deepcopy(f["own"])
    f["audit"]["edges"][0][1]=[[.25,1,.25],[.25,2,.25],[.5,3,.25]]
    f.update(id="own_zero_audit_positive", expected_cells=3, expected_histories=3,
             expected_primary_nodes=4, expected_tree_nodes=4, cap="2")
    cases.append(f)
    g=copy.deepcopy(f);g["id"]="own_positive_audit_zero"
    g["own"]["edges"][0][1]=[[.25,1,.25],[.25,2,.25],[.5,3,.25]]
    g["audit"]["edges"][0][1]=[[0.,1,.25],[.5,2,.25],[.5,3,.25]]
    cases.append(g)
    for different in (False, True):
        f=skeleton([state(0,3,0.),state(1,2,.25),state(1,2,.25),state(1,2,.25),state(2,2,1. if different else .75)],
                   [2,1,1,1,5],[.5,.5,.5,.5,.75])
        f["own"]["edges"][0][1]=[[.25,1,.25],[.25,2,.25],[.5,3,.25]]
        for i in (1,2,3):
            f["own"]["edges"][i][0]=[[1.,4,(.25+.25*i) if different else .5]]
        f["audit"]=copy.deepcopy(f["own"])
        f.update(id="same_state_different_fee" if different else "three_histories_one_cell",
                 expected_cells=3 if different else 1, expected_histories=3,
                 expected_primary_nodes=7 if different else 5, expected_tree_nodes=7, cap="3")
        cases.append(f)
    # Maximal six-step prefix tree, including all own-zero branches. Only the
    # first child of each of the first three READs has nonzero own mass.
    states=[state(0,3,0.)];levels=[[0]];edge_rows=[]
    for depth in range(6):
        nxt=[]
        for i in levels[depth]:
            count=3 if depth<3 else 1
            children=[]
            for j in range(count):
                child=len(states);nxt.append(child)
                states.append(state(depth+1,3-min(depth+1,3),(depth+1)/8))
                children.append([1. if j==0 else 0.,child,.125])
            edge_rows.append((i,2 if depth<3 else 1,children))
        levels.append(nxt)
    actions=[2 if s["tick"]<3 else 1 if s["tick"]<6 else 5 for s in states]
    f=skeleton(states,actions,[.75]*len(states))
    for i,a,edges in edge_rows:f["own"]["edges"][i][a-1]=edges
    f["audit"]=copy.deepcopy(f["own"])
    for rows in f["audit"]["edges"]:
        for edges in rows:
            if len(edges)==3:
                for edge in edges:edge[0]=1./3.
    f.update(id="all_121_prefixes_27_terminals",expected_cells=27,expected_histories=27,
             expected_primary_nodes=121,expected_tree_nodes=121,cap="3")
    cases.append(f)
    # True binary64 subtraction/accumulation residual: F_canonical=2^54+1,
    # while the saved Owner charges word is 2^54.
    f=skeleton([state(0,3,0.),state(1,3,1.),state(2,3,18014398509481984.)],
               [1,1,5],[.75,.75,.75])
    f["own"]["edges"][0][0]=[[1.,1,1.]]
    f["own"]["edges"][1][0]=[[1.,2,18014398509481984.]]
    f["audit"]=copy.deepcopy(f["own"])
    f.update(id="owner_canonical_residual_one",expected_cells=1,expected_histories=1,
             expected_primary_nodes=3,expected_tree_nodes=3,cap="18014398509481986")
    cases.append(f)
    return cases


def main():
    obj=dict(schema="fixed-C-synthetic-fixtures-v1", origin="hand-specified rational rows and deterministic abstract graphs; no actual305 data",
        terminal_cases=terminal_cases(), path_cases=path_cases(),
        incomplete_cases=[dict(id="zero_eta_budget",source="one_fractional",eta_limit=0),
                          dict(id="two_eta_budget",source="one_fractional",eta_limit=2)],
        rejection_cases=["short_witness", "long_witness", "float_witness", "integer_witness",
                         "non_bool_feasibility", "two_fractional_tie_witness", "float_reference_alpha",
                         "float_reference_decision", "float_reference_row", "alternate_fee_structure",
                         "missing_zero_branch", "oversized_fraction"])
    b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    p=Path(__file__).resolve().parent/"SYNTHETIC_INPUTS.json"
    with p.open("xb") as f:f.write(b)
    print(json.dumps(dict(path=p.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
        terminal_cases=len(obj["terminal_cases"]),path_cases=len(obj["path_cases"]),
        solver_calls=0,graph_forward_calls=0,actual_world_reads=0)))


if __name__=="__main__":
    main()
