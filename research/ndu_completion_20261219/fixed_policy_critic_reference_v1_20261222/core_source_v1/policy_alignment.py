"""Explicit same-physics semantic alignment; native IDs and policy frames are retained."""
from mp1_graph import TERMINAL, canonical, digest_bytes, require
from fixed_policy import admit_fixed_policy, work

SEMANTIC_TERMINAL = "semantic.terminal"

def physical_contract(graph):
    return dict(config={k:v for k,v in graph["config"].items() if k != "policy"},
        context=graph["context"], eta_bits_hex=graph["eta_bits_hex"],
        terminal_state_id=graph["terminal_state_id"],
        terminal_value_raw_q32=graph["terminal_value_raw_q32"])

def _side(graph, admission, contract, budget):
    require(digest_bytes(canonical(graph)) == admission["graph_sha256"], "ALIGNMENT_GRAPH_CHANGED")
    by_key, native_to_key = {}, {TERMINAL:SEMANTIC_TERMINAL}
    for sid in admission["index"]["order"]:
        work(budget,"semantic_state_bindings")
        node = admission["index"]["nodes"][sid]
        payload = dict(physical_contract=contract, snapshot=node["snapshot"])
        raw = canonical(payload)
        key = "semantic."+digest_bytes(raw)
        require(key not in by_key, "DUPLICATE_SEMANTIC_STATE")
        by_key[key] = dict(native_id=sid, payload=payload, canonical_payload=raw,
                           rank=node["rank"])
        native_to_key[sid] = key
    return by_key,native_to_key

def _align_admitted(graph0, admission0, graph1, admission1, budget):
    """Both graph and full fixed-policy tables were admitted by the original validator."""
    work(budget,"semantic_graph_alignments")
    contract0,contract1 = physical_contract(graph0),physical_contract(graph1)
    require(canonical(contract0) == canonical(contract1), "ALIGNMENT_PHYSICAL_CONTRACT_CHANGED")
    left,left_keys = _side(graph0,admission0,contract0,budget)
    right,right_keys = _side(graph1,admission1,contract1,budget)
    require(left and set(left) == set(right), "ALIGNMENT_COMPLETE_BIJECTION_REQUIRED")
    require(left_keys[graph0["root_state_id"]] == right_keys[graph1["root_state_id"]],
            "ALIGNMENT_ROOT_MISMATCH")
    old_to_new,new_to_old = {TERMINAL:TERMINAL},{TERMINAL:TERMINAL}
    rows=[]
    for key in sorted(left):
        work(budget,"semantic_pair_checks")
        old,new = left[key],right[key]
        require(old["canonical_payload"] == new["canonical_payload"]
                and old["rank"] == new["rank"], "ALIGNMENT_PAYLOAD_OR_RANK_MISMATCH")
        old_to_new[old["native_id"]] = new["native_id"]
        new_to_old[new["native_id"]] = old["native_id"]
        rows.append(dict(semantic_key=key,old_native_id=old["native_id"],
            new_native_id=new["native_id"],rank=old["rank"],snapshot=old["payload"]["snapshot"]))
    require(set(old_to_new) == set(admission0["index"]["nodes"])|{TERMINAL}
            and set(new_to_old) == set(admission1["index"]["nodes"])|{TERMINAL},
            "ALIGNMENT_NATIVE_COVERAGE")
    return dict(schema="hepta.fixed-policy.semantic-alignment.v1",
        physical_contract=contract0,old_policy_frame=graph0["config"]["policy"],
        new_policy_frame=graph1["config"]["policy"],
        old_graph_sha256=admission0["graph_sha256"],new_graph_sha256=admission1["graph_sha256"],
        old_to_new=old_to_new,new_to_old=new_to_old,old_semantic_keys=left_keys,
        new_semantic_keys=right_keys,root_semantic_key=left_keys[graph0["root_state_id"]],
        pairs=rows,complete_bijection=True,
        scope="same physical config/context/snapshot; policy frame alone may differ",
        arbitrary_encoder_or_generator_alignment_verified=False)

def align_policy_graphs(graph0, policy0, graph1, policy1, budget):
    old=admit_fixed_policy(graph0,policy0,budget)
    new=admit_fixed_policy(graph1,policy1,budget)
    return _align_admitted(graph0,old,graph1,new,budget)
