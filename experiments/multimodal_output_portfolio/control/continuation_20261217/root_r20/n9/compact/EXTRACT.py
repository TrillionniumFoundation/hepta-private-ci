"""Read the exact old N8 native input bundle once and emit private compact material.
Stdlib only. No model, torch, NumPy, solver, job submission, install or ref change.
The caller alone chooses the new output path and supplies the original pinned INPUT.
Original files are only opened for reading; the new 0600 output must not exist.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
import stat
import struct
import sys
import time

INPUT_BYTES = 4445
INPUT_SHA256 = "5e538b5807dce41e67c384736cf50b17528686974fad8526c3d280d9b8466168"
INPUT_GIT_BLOB = "93b9e96c0d92c79320e8beead5434b059fd25ff1"
CURRENT = "730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
CORE = "6ae7c4acf611cb07c0042fc02e143035b063e71257d60b943192d31c1ad45419"
PARAMETERS = 827123
CPU_SECONDS = 30.0
WALL_SECONDS = 45.0
MAX_INPUT_FILE_BYTES = 4 * 1024 * 1024
MAX_OUTPUT_BYTES = 256 * 1024
START_CPU = time.process_time()
START_WALL = time.monotonic()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def check():
    if time.process_time() - START_CPU > CPU_SECONDS:
        raise TimeoutError("extractor own 30 CPU second work bound")
    if time.monotonic() - START_WALL > WALL_SECONDS:
        raise TimeoutError("extractor own 45 wall second work bound")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def rational(value):
    need(type(value) is list and len(value) == 2 and
         all(type(v) is str for v in value), "complete canonical rational")
    q = F(int(value[0]), int(value[1]))
    need(pair(q) == value, "canonical rational representation")
    return q

def parse_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)

def read_pinned(pin):
    check()
    need(type(pin["path"]) is str and os.path.isabs(pin["path"]),
         "explicit original absolute input path")
    need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= MAX_INPUT_FILE_BYTES,
         "bounded whole pinned input")
    with open(pin["path"], "rb") as handle:
        data = handle.read(pin["bytes"] + 1)
    need(len(data) == pin["bytes"] and sha(data) == pin["sha256"],
         "whole original input byte count and SHA256")
    check()
    return data

def at149(value):
    need(math.isfinite(value) and abs(value) <= 4,
         "whole original finite F32 box4")
    numerator, denominator = value.as_integer_ratio()
    need((1 << 149) % denominator == 0, "exact F32 integer unit")
    return numerator * ((1 << 149) // denominator)

def decode_policy(raw):
    need(len(raw) == 460, "whole115 original F32 policy words")
    values = struct.unpack("<115f", raw)
    need(all(math.isfinite(v) and abs(v) <= 4 for v in values),
         "whole finite bounded original policy")
    return tuple(tuple(F.from_float(values[22*a+j]) for j in range(22)) +
                 (F.from_float(values[110+a]),) for a in range(5))

def counts(raw):
    need(len(raw) == 20, "whole actual five F32 actor words")
    values = struct.unpack("<5f", raw)
    need(all(math.isfinite(v) and v > 0 for v in values),
         "actual positive finite represented F32 actor")
    exact = tuple(F.from_float(v) for v in values)
    total = sum(exact, F(0))
    p = tuple(v/total for v in exact)
    quota = tuple(11*v for v in p)
    floor = [v.numerator // v.denominator for v in quota]
    left = 11 - sum(floor)
    need(0 <= left < 5, "complete original Hamilton16 remainder")
    for a in sorted(range(5), key=lambda j: (-(quota[j]-floor[j]), j))[:left]:
        floor[a] += 1
    answer = tuple(v+1 for v in floor)
    need(sum(answer) == 16 and min(answer) >= 1, "complete legal Hamilton16")
    return answer

def exact_budget(current, origin, layout):
    need(len(current) == len(origin) == 4*PARAMETERS and
         sha(current) == CURRENT and sha(origin) == ORIGIN,
         "whole fixed theta7 and original theta0")
    need(layout["sha256"] == CURRENT and layout["parameters"] == PARAMETERS and
         layout["static_output_feedback"] is False, "whole original current layout")
    blocks = {r["name"]: r for r in layout["layout"]}
    need(len(blocks) == len(layout["layout"]), "unique original layout blocks")
    need(blocks["policy_w"] ==
         {"name":"policy_w","shape":[5,22],"offset":57088,"bytes":440} and
         blocks["policy_b"] ==
         {"name":"policy_b","shape":[5],"offset":57528,"bytes":20},
         "original noninterleaved110 weights then five biases")
    fixed_integer = 0
    total_integer = 0
    for i, ((a,), (b,)) in enumerate(zip(struct.iter_unpack("<f",current),
                                        struct.iter_unpack("<f",origin))):
        if i % 4096 == 0:
            check()
        difference = at149(a) - at149(b)
        square = difference * difference
        total_integer += square
        if not 14272 <= i < 14387:
            fixed_integer += square
    denominator = 1 << 298
    need(total_integer <= denominator//64 and fixed_integer < denominator//64,
         "current original ball and nonempty original policy radius")
    return F(denominator//64-fixed_integer,denominator), \
           F(total_integer,denominator), F(fixed_integer,denominator)

def extract(request):
    need(request["schema"] == "N8.fixed-four-policy-child-input.v1" and
         request["target_labels"] == ["joint_catalog_winner",
             "mean_preferred_witness","ndu_preferred_witness",
             "resource_catalog_tie_reference"] and len(request["trees"]) == 8,
         "same complete old N8 request")
    core_raw = read_pinned(request["core"])
    need(sha(core_raw) == CORE and len(core_raw) == 28275,
         "whole reviewed original core; read only and never imported")
    current = read_pinned(request["checkpoint"])
    origin = read_pinned(request["origin"])
    layout = parse_json(read_pinned(request["layout"]))
    remaining, current_norm, fixed = exact_budget(current, origin, layout)
    need(remaining == rational(request["remaining_policy_ball_squared"]),
         "same exact original N8 remaining policy radius")
    current_raw = current[57088:57548]
    origin_raw = origin[57088:57548]
    cp, op = decode_policy(current_raw), decode_policy(origin_raw)
    policy_norm = sum(((a-b)**2 for r,o in zip(cp,op)
                      for a,b in zip(r,o)), F(0))
    need(fixed+remaining == F(1,64) and fixed+policy_norm == current_norm,
         "exact whole theta0 radius decomposition")
    nodes, public, features, groups = [], {}, {}, {}
    actual_tree_pins = []
    for c, pin in enumerate(request["trees"]):
        check()
        need(pin["name"] == "anchor_metadata/%02d_TREE.json" % c,
             "all eight original ordered anchor trees")
        raw = read_pinned(pin)
        tree = parse_json(raw)
        need(tree["checkpoint_sha256"] == CURRENT and
             tree["decoder_route"] == "text-initial-memory-v1" and
             tree["requested_modalities"] == [True]*4 and
             len(tree["policy_nodes"]) == 9,
             "same complete actual N8 theta7 actor tree")
        actual_tree_pins.append(dict(name=pin["name"],bytes=len(raw),
                                    sha256=sha(raw),path=pin["path"]))
        for j, node in enumerate(tree["policy_nodes"]):
            remaining_steps = 2 if j == 0 else 1
            need(node["legal_actions"] == list(range(5)) and
                 node["completed_modalities"] == [True]*4 and
                 node["remaining_refines"] == remaining_steps,
                 "all five legal actions and unchanged original two stages")
            h_raw = bytes.fromhex(node["state_f32_hex"])
            p_raw = bytes.fromhex(node["policy_f32_hex"])
            need(len(h_raw) == 64, "whole actual represented16 public state")
            h = struct.unpack("<16f", h_raw)
            x = tuple(h)+(remaining_steps/2,(2-remaining_steps)/2)+(1.0,)*5
            need(len(x) == 23 and
                 all(math.isfinite(v) and abs(v) <= 1 for v in x),
                 "whole original h16,t,1-t,const5 feature vector")
            actual_counts = counts(p_raw)
            need(actual_counts == tuple(node["integer_counts"]),
                 "exact original actual Hamilton counts")
            history = node["public_history_sha256"]
            need(type(history) is str and len(history) == 64 and
                 all(v in "0123456789abcdef" for v in history),
                 "whole public-history identity")
            need(public.setdefault(history,p_raw) == p_raw and
                 features.setdefault((h_raw,remaining_steps),p_raw) == p_raw,
                 "shared public states and identical features have one actual actor")
            group = groups.setdefault((h_raw,remaining_steps),len(groups))
            nodes.append(dict(context=c,node=j,feature_group=group,
                remaining=remaining_steps,state_f32_hex=h_raw.hex(),
                features_23_f32_hex=struct.pack("<23f",*x).hex(),
                public_history_sha256=history,
                anchor_policy_f32_hex=p_raw.hex(),
                anchor_counts=list(actual_counts)))
    need(len(nodes) == 72 and all(n["context"] == i//9 and n["node"] == i%9
                                 for i,n in enumerate(nodes)),
         "whole ordered72 actor nodes")
    return dict(schema="PRIVATE.compact-policy-material-not-a-job.v1",
        current_checkpoint_sha256=CURRENT,original_theta0_sha256=ORIGIN,
        reviewed_original_core_sha256=CORE,
        original_layout=dict(policy_w_byte_offset=57088,policy_b_byte_offset=57528,
            policy_bytes=460,ordering="110 weights row-major then five biases"),
        current_policy_f32_hex=current_raw.hex(),
        origin_policy_f32_hex=origin_raw.hex(),
        current_policy_contiguous_f32=list(struct.unpack("<115f",current_raw)),
        origin_policy_contiguous_f32=list(struct.unpack("<115f",origin_raw)),
        original_radius_squared=pair(F(1,64)),
        fixed_generator_distance_squared=pair(fixed),
        remaining_policy_ball_squared=pair(remaining),
        actual_current_full_distance_squared=pair(current_norm),
        current_policy_distance_squared=pair(policy_norm),
        nodes=nodes,node_count=72,exact_feature_groups=len(groups),
        structural_effective_columns=18,structural_effective_parameters=90,
        null_parameters_removed_in_real_chart=25,
        full72_node_law_and_multiplicity_must_remain=True,
        raw_numeric_bytes=2*460+72*(64+20),
        complete_original_feature_bytes=72*23*4,
        data_classification="private-model-derived",
        actual_N8_native_evidence_bound=False,
        native_input_bundle_checked=True,
        original_input_pin=dict(bytes=INPUT_BYTES,sha256=INPUT_SHA256,
                                git_blob=INPUT_GIT_BLOB),
        whole_native_input_pins={k:request[k]
            for k in ("checkpoint","origin","layout","core")},
        whole_actual_anchor_tree_pins=actual_tree_pins,
        frozen_new_solver_version=None,
        independent_F32_and96_gate_required=True,executable_cloud_job=False,
        extraction_counters=dict(checkpoint_words_each=PARAMETERS,
            policy_words_each=115,actual_tree_files=8,actual_nodes=72,
            model_calls=0,solver_calls=0,torch_imports=0,NumPy_imports=0,
            actor_recomputations=0,parameter_changes=0))

def create_private(path, data):
    need(os.path.isabs(path) and 0 < len(data) <= MAX_OUTPUT_BYTES,
         "one bounded new absolute private output")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        need(stat.S_IMODE(os.fstat(fd).st_mode) == 0o600,
             "private output mode0600")
    finally:
        os.close(fd)
    with open(path, "rb") as handle:
        readback = handle.read(MAX_OUTPUT_BYTES+1)
    need(readback == data, "whole new private compact readback")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    request_raw = read_pinned(dict(path=args.input,bytes=INPUT_BYTES,
                                  sha256=INPUT_SHA256))
    compact = extract(parse_json(request_raw))
    check()
    output = (json.dumps(compact, sort_keys=True, separators=(",",":"),
                         ensure_ascii=True, allow_nan=False)+"\n").encode("ascii")
    create_private(args.out, output)
    check()
    summary = dict(schema="N9.private-compact-extraction-result.v1",
        success=True,output=dict(path=args.out,bytes=len(output),sha256=sha(output)),
        node_count=72,exact_feature_groups=compact["exact_feature_groups"],
        remaining_policy_ball_squared=compact["remaining_policy_ball_squared"],
        whole_input_files_verified=13,source_core_imported=False,
        current_policy_distance_squared=compact["current_policy_distance_squared"],
        actual_current_full_distance_squared=compact["actual_current_full_distance_squared"],
        counters=compact["extraction_counters"],
        CPU_seconds=time.process_time()-START_CPU,
        wall_seconds=time.monotonic()-START_WALL,
        model_or_numerical_feasibility_claimed=False,automatic_adoption=False)
    print(json.dumps(summary, sort_keys=True, separators=(",",":"),allow_nan=False))

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps(dict(schema="N9.private-compact-extraction-result.v1",
            success=False,error=dict(type=type(error).__name__,message=str(error)[:2048]),
            model_calls=0,solver_calls=0,automatic_adoption=False),
            sort_keys=True,separators=(",",":"),allow_nan=False))
        sys.exit(1)
