"""Re-read original graphs and verify a norm exclusion without an optimizer."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


def reference_optimal(graph, fixed_terminal):
    order = sorted(range(len(graph["states"])), key=lambda i: (graph["states"][i]["tick"],i))
    values = [None]*len(order)
    unique = {}
    for i in order[::-1]:
        alternatives = {}
        for action in range(6):
            if not graph["masks"][i][action]:
                continue
            if action in (0,4,5):
                if action != fixed_terminal[i]:
                    continue
                alternatives[action] = F(graph["terminal"][i][action])
            else:
                acc = F(0)
                for probability, child, charge in graph["edges"][i][action-1]:
                    assert graph["states"][child]["tick"] > graph["states"][i]["tick"]
                    assert values[child] is not None and probability >= 0
                    acc += F(probability)*(values[child]-F(charge))
                alternatives[action] = acc
        values[i] = max(alternatives.values())
        best = [a for a,v in alternatives.items() if v == values[i]]
        if len(best) == 1:
            unique[i] = best[0]
    return unique


def run(candidates, confirmation, diagnostic):
    start = time.process_time()
    certificate = json.loads((diagnostic/"DUAL_CERTIFICATE.private.json").read_text())
    assert certificate is not None and certificate["excludes_shared_ball"]
    seal = json.loads((candidates/"CANDIDATE_SEAL.json").read_text())
    rsq = seal["results"]["REPAIR_EDIT"]["exact_radius"]["radius_squared"]
    radius_sq = F(int(rsq["numerator"]), int(rsq["denominator"]))
    radius_upper = F(float(np.nextafter(math.sqrt(float(radius_sq)),np.inf)))
    assert radius_upper**2 >= radius_sq and radius_upper < 1
    model = json.loads(gzip.decompress((candidates/"KEEP.MODEL.json.gz").read_bytes()))
    head = [list(row)+[bias] for row,bias in zip(model["network"]["w2"],model["network"]["b2"])]
    gamma = F(100,2**53-100)
    error = gamma*(max(sum(abs(F(w)) for w in row) for row in head[:3])+49*radius_upper)+F(100,2**1075)
    allowance = F(1,2**30)
    assert allowance > 4*error
    observations = [json.loads(line) for line in (confirmation/"OBSERVATIONS.jsonl").read_text().splitlines()]
    packed = np.load(diagnostic/"LINEAR_INPUT.private.npz",allow_pickle=False)
    cache, total, vector, row_receipts = {}, F(0), [F(0)]*147, []
    for row_id, weight in zip(certificate["row_ids"],certificate["weights"]):
        weight = F(weight)
        assert weight > 0
        world, state, action, opponent = map(int,packed["row_contexts"][row_id])
        if world not in cache:
            folder = confirmation/f"world_{world:03}"
            raw = gzip.decompress((folder/"graph.private.json.gz").read_bytes())
            assert hashlib.sha256(raw).hexdigest() == observations[world]["graph_sha256"]
            graph = json.loads(raw)
            with np.load(folder/"arrays.private.npz",allow_pickle=False) as a:
                hidden, scores = a["hidden"].copy(),a["KEEP_scores"].copy()
            assert hashlib.sha256(hidden.tobytes()).hexdigest() == observations[world]["hidden_sha256"]
            terminal = [max((0,4,5),key=lambda a:(scores[i,a],-a)) for i in range(len(hidden))]
            choices = reference_optimal(graph,terminal)
            cache[world] = (graph,hidden,scores,choices)
        graph,hidden,scores,choices = cache[world]
        assert choices[state] == action and graph["masks"][state][opponent]
        h = [F(float(x)) for x in hidden[state]]
        assert max(map(abs,h)) <= 1
        index = int(packed["row_states"][row_id])
        assert np.array_equal(packed["hidden"][index],hidden[state])
        assert action == packed["desired"][row_id] and opponent == packed["other"][row_id]
        for a in (action,opponent):
            if a in (1,2,3):
                exact_logit = sum((F(w)*v for w,v in zip(head[a-1],h)),F(0))
                assert abs(exact_logit-F(float(scores[state,a]))) <= error
        lower = F(float(packed["lower"][row_id]))
        assert lower <= F(float(scores[state,opponent]))-F(float(scores[state,action]))-allowance
        total += weight*lower
        for a,sign in ((action,1),(opponent,-1)):
            if a in (1,2,3):
                for j,v in enumerate(h):
                    vector[(a-1)*49+j] += sign*weight*v
        row_receipts.append({"row_id":row_id,"world":world,"state":state,"desired":action,"opponent":opponent})
    norm_sq = sum(v*v for v in vector)
    assert total > 0 and total*total > radius_sq*norm_sq
    decode = lambda x:F(int(x["numerator"]),int(x["denominator"]))
    assert total == decode(certificate["exact_b_dot_lambda"])
    assert norm_sq == decode(certificate["exact_transpose_norm_squared"])
    assert total*total-radius_sq*norm_sq == decode(certificate["exact_gap"])
    result = {"status":"INDEPENDENT_EXACT_EXCLUSION_VERIFIED","supported_constraints":len(row_receipts),
        "original_graphs_reloaded_and_solved":len(cache),"original_graph_states":sum(len(x[0]["states"]) for x in cache.values()),
        "minimum_radius_lower_bound":math.sqrt(float(total*total/norm_sq)),
        "shared_radius":math.sqrt(float(radius_sq)),"required_budget_multiplier_lower_bound":math.sqrt(float(total*total/(norm_sq*radius_sq))),
        "full_float64_error_allowance_verified":True,"exact_source_halfspaces_verified":True,
        "independent_optimizer_calls":0,"new_candidates":0,"cpu_seconds":time.process_time()-start}
    (diagnostic/"INDEPENDENT_CERTIFICATE_VERIFICATION.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
