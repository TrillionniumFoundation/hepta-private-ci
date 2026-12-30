"""Exact fixed-path audit graphs; no solver, model or policy selection."""
from fractions import Fraction
import hashlib
import json
import re

TICKS_PER_CU = 10000000000
NATIVE_MAX_OPERATIONS = 10000000
POLICY_GAP_CU = 1e-8
PROFILE = dict(delta=1.0,rho=0.02,lambda_=0.005,beta=0.1,bound=4.0,reward_bound=0.02)
PROFILE_WORDS = ("3ff0000000000000","3f947ae147ae147b","3f747ae147ae147b",
                 "3fb999999999999a","4010000000000000","3f947ae147ae147b")


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha_word(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}",value) is None:
        raise ValueError("exact lower-case identity digest required")
    return value


def tick(value, bound):
    if type(value) is not int or value < 0 or Fraction(value,TICKS_PER_CU) > Fraction.from_float(bound):
        raise ValueError("exact integer fee or terminal outside the frozen binary64 domain")
    return value


def prepare_batch(records, profile_words, binding3):
    if type(records) is not list or len(records) != 9 or tuple(profile_words) != PROFILE_WORDS:
        raise ValueError("nine complete fixed paths under the unchanged six-word profile")
    if type(binding3) not in (list,tuple) or len(binding3) != 3:
        raise ValueError("explicit common objective, model generation and cost-schema bindings")
    objective,generation,cost_schema = map(sha_word,binding3)
    names = set()
    for row in records:
        if (type(row) is not dict or set(row) != {"policy","setup_fee_ticks","slots","terminal_loss_ticks","trajectory_sha256"}
                or type(row["policy"]) is not str or re.fullmatch(r"[a-z_]{1,96}",row["policy"]) is None
                or row["policy"] in names or type(row["slots"]) is not list or len(row["slots"]) != 36):
            raise ValueError("bounded distinct fixed-policy records")
        names.add(row["policy"]); sha_word(row["trajectory_sha256"])
        tick(row["setup_fee_ticks"],PROFILE["reward_bound"])
        tick(row["terminal_loss_ticks"],PROFILE["bound"])
        for index,slot in enumerate(row["slots"]):
            if type(slot) is not dict or set(slot) != {"slot","fee_ticks"} or type(slot["slot"]) is not int or slot["slot"] != index:
                raise ValueError("complete ordered actual slot fees")
            tick(slot["fee_ticks"],PROFILE["reward_bound"])
    nodes = [dict(id=0,layer=0,terminal_value_ticks=None)]
    actions = [dict(state_id=0,local_index=i,fee_ticks=row["setup_fee_ticks"],next_state_id=1+i,count=1)
               for i,row in enumerate(records)]
    layout = []
    for i,row in enumerate(records):
        layout.append(dict(root_action=i,policy=row["policy"],generation_state_id=1+i,
            terminal_state_id=325+i,trajectory_sha256=row["trajectory_sha256"]))
    # Layer-major order is required by the qualified native parser.
    for k in range(37):
        for i,row in enumerate(records):
            state = 1+9*k+i
            nodes.append(dict(id=state,layer=1+k,
                terminal_value_ticks=-row["terminal_loss_ticks"] if k == 36 else None))
            if k < 36:
                actions.append(dict(state_id=state,local_index=0,fee_ticks=row["slots"][k]["fee_ticks"],
                                    next_state_id=state+9,count=1))
    state_map = dict(schema="hepta.four-baseline-fixed-path-audit-map.v1",
        layer_major_formula="1+9*k+i; k=0..36, i=0..8",records=records,layout=layout,
        profile_words=list(PROFILE_WORDS),setup_cost_frozen_before_audit=True,
        audit_cost_not_returned_into_setup=True,objective_digest=objective,model_generation=generation,
        cost_schema_digest=cost_schema)
    bindings = dict(objective_digest=objective,model_generation=generation,cost_schema_digest=cost_schema,
                    state_map_digest=digest(state_map))
    graph = dict(bindings=bindings,profile_words=list(PROFILE_WORDS),ticks_per_cu=TICKS_PER_CU,
        layer_count=38,initial_state_id=0,nodes=nodes,actions=actions)
    if (len(nodes),len(actions),max(sum(n["layer"]==k for n in nodes) for k in range(38))) != (334,333,9):
        raise ValueError("fixed audit graph cardinality changed")
    from .audit_codec import encode
    raw = encode(graph)
    return raw,dict(graph=graph,layout=layout,state_map=state_map),bindings
