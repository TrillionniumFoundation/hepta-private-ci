"""Exact frozen-gate box analysis; no labels, model or HIA execution."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
from critic_inference import decide

HERE = Path(__file__).resolve().parent
GATE_SHA = "884172fe7077d7e44ed56ce828d0c2d9826078013f719293b741231768eb1447"
DOMAIN = [(F(1),F(1)),(F(0),F(1)),(F(-1),F(1))]+[(F(0),F(1))]*4
INPUT_SCALE, WEIGHT_SCALE = 4096, 8192


def nearest(value):
    sign = -1 if value < 0 else 1
    value = abs(value)
    return sign*((2*value.numerator+value.denominator)//(2*value.denominator))


def box(coefficients, domain=DOMAIN):
    lower = sum(min(w*low,w*high) for w,(low,high) in zip(coefficients,domain))
    upper = sum(max(w*low,w*high) for w,(low,high) in zip(coefficients,domain))
    return lower, upper


def main():
    gate_raw = (HERE/"actual_fit_v1/ONLINE_GATE.json").read_bytes()
    assert hashlib.sha256(gate_raw).hexdigest() == GATE_SHA
    gate = json.loads(gate_raw)
    weights = {a:[F.from_float(float(w)) for w in gate["heads"][a]["weights"]] for a in ("stop","refine")}
    difference = [a-b for a,b in zip(weights["stop"],weights["refine"])]
    ranges = {a:box(w) for a,w in weights.items()}
    real_inactive = ranges["stop"][0] > -1 and ranges["stop"][1] < 0 and ranges["refine"][0] > -1 and ranges["refine"][1] < F(1,4)
    advantage = box(difference)
    quantized = {a:[nearest(w*WEIGHT_SCALE) for w in row] for a,row in weights.items()}
    int_domain = [(lo*INPUT_SCALE,hi*INPUT_SCALE) for lo,hi in DOMAIN]
    int_ranges = {a:box(row,int_domain) for a,row in quantized.items()}
    int_advantage = box([a-b for a,b in zip(quantized["stop"],quantized["refine"])],int_domain)
    scale = INPUT_SCALE*WEIGHT_SCALE
    int_inactive = int_ranges["stop"][0] > -scale and int_ranges["stop"][1] < 0 and int_ranges["refine"][0] > -scale and int_ranges["refine"][1] < scale//4
    partial_bounds = {a:INPUT_SCALE*sum(abs(q) for q in row) for a,row in quantized.items()}
    errors = {a:sum(abs(w-F(q,WEIGHT_SCALE))*max(abs(lo),abs(hi))+abs(F(q,WEIGHT_SCALE))/(2*INPUT_SCALE)
                   for w,q,(lo,hi) in zip(weights[a],quantized[a],DOMAIN)) for a in weights}
    vertices = []
    for rest in itertools.product(*[(lo,hi) for lo,hi in DOMAIN[1:]]):
        point = [F(1)]+list(rest)
        observed = decide([float(x) for x in point],int(point[6]*64),gate["heads"],"ndu",1/256,128)
        exact = sum(w*x for w,x in zip(difference,point))
        vertices.append({"features":[float(x) for x in point],"action":observed["action"],
                         "exact_advantage":str(exact),"observed_advantage":observed["refine_advantage"],
                         "absolute_arithmetic_error":str(abs(F.from_float(observed["refine_advantage"])-exact))})
    result = {"schema":"hepta.ndu.frozen-gate-domain-analysis.v1","gate_sha256":GATE_SHA,
              "real_dot_ranges":{a:list(map(str,v)) for a,v in ranges.items()},"real_advantage_range":list(map(str,advantage)),
              "real_advantage_max_float":float(advantage[1]),"real_clipping_inactive":real_inactive,
              "real_gate_uniformly_stops":real_inactive and advantage[1] < 0,
              "input_scale":INPUT_SCALE,"weight_scale":WEIGHT_SCALE,"quantized_weights":quantized,
              "integer_dot_ranges":{a:list(map(str,v)) for a,v in int_ranges.items()},"integer_advantage_range":list(map(str,int_advantage)),
              "integer_clipping_inactive":int_inactive,"integer_gate_uniformly_stops":int_inactive and int_advantage[1] < 0,
              "partial_sum_abs_bounds":partial_bounds,"signed_i32_arithmetic_admissible":max(partial_bounds.values()) < 2**31,
              "quantization_error_bounds":{a:str(v) for a,v in errors.items()},"advantage_error_bound":str(sum(errors.values())),
              "real_margin_exceeds_quantization_bound":-advantage[1] > sum(errors.values()),"floating_corner_checks":vertices,
              "floating_corner_count":len(vertices),"all_corners_stop":all(v["action"] == "initial" for v in vertices),
              "universal_floating_formal_proof":False,"hia_executions":0,"model_calls":0,"scoring_targets_read":False,
              "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    assert result["real_gate_uniformly_stops"] and result["integer_gate_uniformly_stops"] and result["signed_i32_arithmetic_admissible"]
    assert result["real_margin_exceeds_quantization_bound"] and result["all_corners_stop"]
    (HERE/"GATE_DOMAIN_RESULT.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({key:value for key,value in result.items() if key != "floating_corner_checks"}))


if __name__ == "__main__":
    main()
