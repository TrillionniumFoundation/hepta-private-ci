"""Independent exact verification of saved words; no project/model/codec evaluation."""
import time
START = time.monotonic()
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import zipfile
from fractions import Fraction as Q

HERE = Path(__file__).resolve().parent
ROOT = HERE / "inputs"
resource.setrlimit(resource.RLIMIT_AS, (192 << 20, 192 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
allowed = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(allowed)})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
signal.alarm(10)
PINS = {
 "CONTROL.json": (37188, "d25268f86f2efaae10ad34674962b841e4c9913432ebcfa117c1632c066276b4"),
 "PROPOSAL.json": (74911, "ba7f6b82daa77d2a5e15a7cee120c103fc1b3e57a5063b7d96c4f30e8f0a9891"),
 "PEER_GROUPED_RESULT.json": (8029, "7e3e2aabf009a2ef3aa62c99b2af8c678e24f1456a8d31cd34c43629dcc6af11"),
 "PEER_SOURCE_MANIFEST.json": (8264, "9509b2bcf218bc955781b09ef25e12f86701f68ee0b6f9902e1611d665e14934"),
 "PEER_COMPLETE_ORIGINALS.zip": (956418, "9c4403f0917976a27fca317696b194f19733493f931c099a161aae695b2aa5be"),
}
checks = 0
def require(ok, message):
    global checks
    checks += 1
    if not ok:
        raise ValueError(message)
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def ratio(q):
    return [str(q.numerator), str(q.denominator)]
def unratio(a):
    return Q(int(a[0]), int(a[1]))
def from_word(word):
    require(type(word) is str and len(word) == 16 and word == word.lower(), "Canonical saved binary64 word")
    raw = bytes.fromhex(word)
    value, = struct.unpack("<d", raw)
    require(math.isfinite(value), "Finite saved value")
    return Q(*value.as_integer_ratio())
bodies = {}
for name, (size, sha) in PINS.items():
    b = (ROOT / name).read_bytes()
    require(pin(b) == {"bytes": size, "sha256": sha}, "Pinned complete input: " + name)
    bodies[name] = b
mf = json.loads(bodies["PEER_SOURCE_MANIFEST.json"])
with zipfile.ZipFile(io.BytesIO(bodies["PEER_COMPLETE_ORIGINALS.zip"])) as z:
    require(len(z.infolist()) == len(set(z.namelist())) == 53, "Full peer archive namespace")
    require(set(z.namelist()) == set(mf["files"]) | {"SOURCE_MANIFEST.json"}, "All 52 original payloads")
    for name in z.namelist():
        raw = z.read(name)
        wanted = pin(bodies["PEER_SOURCE_MANIFEST.json"]) if name == "SOURCE_MANIFEST.json" else mf["files"][name]
        require(pin(raw) == wanted, "Full peer member CRC, EOF, SHA: " + name)
    require(z.read("GROUPED_PARTITION_RESULT.json") == bodies["PEER_GROUPED_RESULT.json"], "Peer result is original archive member")
    require(z.read("provenance/CONTROL.original.json") == bodies["CONTROL.json"], "CONTROL original join")
    require(z.read("provenance/PROPOSAL.original.json") == bodies["PROPOSAL.json"], "PROPOSAL original join")
c = json.loads(bodies["CONTROL.json"])
p = json.loads(bodies["PROPOSAL.json"])
peer = json.loads(bodies["PEER_GROUPED_RESULT.json"])
betas = [from_word(s) for s in p["candidate_owner"]["bias_f64_le"]]
require(len(betas) == 94 and betas[72] == -Q(1, 16) and betas[64] == Q(1, 16), "Actual saved A owner")
require(all(b == 0 for i,b in enumerate(betas) if i not in (64,72)), "Other 92 actual owner entries zero")
require(p["old_codec_was_not_called"] is True, "Original A did not execute ordinary codec")
require(len(c["public_rows"]) == len(p["deterministic_codec_logit_predictions"]) == 2, "Exactly two fixed observations")
E = Q(1, 2**46)
groupmap = {}
margins = []
terminals = []
for ri, (row, pred) in enumerate(zip(c["public_rows"], p["deterministic_codec_logit_predictions"])):
    require(row["packet_id"] == pred["packet_id"] and len(row["nodes"]) == len(pred["nodes"]) == 9, "Fixed nine-node row")
    for n, saved in zip(row["nodes"], pred["nodes"]):
        require(n["key"] == saved["key"] and n["position"] == saved["position"] == row["missing_positions"][0], "Same first missing coordinate")
        original = n["logit_f64_le"]
        require(original == saved["original_full_logit_f64_le"], "All 94 saved original words")
        x = [from_word(s) for s in original]
        y = [from_word(s) for s in saved["candidate_full_logit_f64_le"]]
        require(len(x) == len(y) == 94 and max(map(abs,x)) <= 255, "Uniform finite rounding domain")
        for j,(a,b,beta) in enumerate(zip(x,y,betas)):
            require(abs(b-a-beta) <= E, "Saved candidate one-round error")
            if beta == 0:
                require(original[j] == saved["candidate_full_logit_f64_le"][j], "Zero-coordinate original word carry")
            else:
                # Independently use correctly rounded rational-to-float conversion
                # solely to compare the already saved A candidate word.
                require(struct.pack("<d", float(a+beta)).hex() == saved["candidate_full_logit_f64_le"][j],
                        "Independent RN-even check of saved candidate word")
        require(max(range(94), key=lambda i: x[i]) == 72, "Zero owner first argmax")
        require(max(range(94), key=lambda i: y[i]) == 64, "Saved A first argmax")
        margin = x[72] - max(x[j] for j in range(94) if j not in (64,72)) - Q(1,8) - 2*E
        require(margin > 0, "Other 92 characters excluded on whole box")
        gamma = x[64]-x[72]
        pair = (original[64],original[72])
        item = groupmap.setdefault(pair, {"gamma":gamma,"nodes":[]})
        require(item["gamma"] == gamma, "Identical original pair comparison")
        item["nodes"].append([ri,n["key"]])
        margins.append(margin)
        terminals.append({"row":ri,"node":n["key"],"threshold":ratio(gamma),"exclusion_margin":ratio(margin)})
groups = sorted(groupmap.items(), key=lambda it: it[1]["gamma"])
require(len(groups) == 6 and len(terminals) == 18, "Six pair groups cover all 18 nodes")
thresholds = [g["gamma"] for _,g in groups]
require(len(set(thresholds)) == 6, "Six distinct group thresholds")
spacing = min(b-a for a,b in zip(thresholds,thresholds[1:]))
require(spacing > 4*E, "At most one uncertain group at any contrast")
require(all(-Q(1,8) < g-2*E < g+2*E < Q(1,8) for g in thresholds), "All bands internal")
require(all(-Q(1,8) < g-2*E and 0 > g+2*E for g in thresholds), "Actual A and zero are extreme patterns")
require(peer["passed"] is True and peer["full_94_owner_box_output_pattern_count_exact"] == 7, "Peer result scope")
require(unratio(peer["min_band_separation"]) == spacing-4*E, "Independent separation equals peer")
for (pair, own), other in zip(groups,peer["groups"]):
    require(list(pair) == other["ascii_97_and_105_words"] and own["nodes"] == other["nodes"], "Exact synchronized group membership")
    require(own["gamma"] == unratio(other["threshold"]), "Threshold independent of peer calculation")
witnesses=[]
edges=[-Q(1,8),*thresholds,Q(1,8)]
for k in range(7):
    lo=edges[k]+(2*E if k else 0)
    hi=edges[k+1]-(2*E if k<6 else 0)
    scaled=(lo+hi)*Q(2**20,2)
    delta=Q(scaled.numerator//scaled.denominator,2**20)
    require(lo < delta < hi, "Robust dyadic witness in each open gap")
    bias=delta/2
    require(abs(bias) <= Q(1,16) and Q(float(bias)) == bias and Q(float(-bias)) == -bias, "Exact representable box witness")
    predicted=[105 if delta > g+2*E else 97 for g in thresholds]
    margin=min(abs(delta-g)-2*E for g in thresholds)
    require(margin > 0 and predicted == [105]*k+[97]*(6-k), "Every prefix pattern is achievable")
    other=peer["representatives_are_only_rational_margin_witnesses"][k]
    require(unratio(other["delta"]) == delta and other["forced_group_characters"] == predicted, "Independent witness agrees")
    witnesses.append({"pattern":k,"delta":ratio(delta),"beta_105":ratio(bias),"beta_97":ratio(-bias),"group_characters":predicted,"band_margin":ratio(margin)})
# Pure IEEE rational arithmetic for the paper counterexample, not an endpoint.
u=Q(1,2**52)
before=(Q(float(1+u-u/4)),Q(float(1+u/4)))
after=(Q(float(1+u-u/4+u/2)),Q(float(1+u/4+u/2)))
require(before[0] > before[1] and after[0] == after[1], "Common shift can change RN argmax at a boundary")
require(min(margins) == Q(5052386866675221,288230376151711744), "Exact minimal exclusion")
require(spacing-4*E == Q(1690685399127,72057594037927936), "Exact minimal separation")
for name,raw in bodies.items():
    require((ROOT/name).read_bytes() == raw, "Inputs unchanged through independent check")
result={
 "schema":"ndu.root.independent-seven-pattern-saved-check.v1",
 "passed":True,"checks":checks,"source_input_pins":{n:pin(b) for n,b in bodies.items()},
 "input_word_count":18*94,"terminal_count":18,"pair_groups":6,"full_box_pattern_count":7,
 "all_94_biases_in_closed_box":True,"only_six_shared_comparisons":True,
 "RN_common_shift_invariance_assumed":False,"RN_boundary_counterexample_checked":True,
 "uniform_rounding_error":ratio(E),"minimum_other_92_exclusion":ratio(min(margins)),
 "minimum_band_separation":ratio(spacing-4*E),
 "groups":[{"words97_105":list(pair),"threshold":ratio(g["gamma"]),"nodes":g["nodes"]} for pair,g in groups],
 "dyadic_witnesses":witnesses,"terminals":terminals,
 "actual_A_saved_candidate_extreme_pattern":0,"old_zero_head_extreme_pattern":6,
 "saved_candidate_words_independently_RN_checked":True,
 "new_head_codec_native_model_target_or_J_calls":0,
 "ordinary_paid_J_values":None,"ordinary_machine_best_pattern":None,"ideal_real_best_pattern":None,
 "claim_scope":"Exact pattern coverage for this saved fixed base and original B head; no whole-model or general-input optimum.",
 "runtime":{"elapsed_seconds":time.monotonic()-START,"cpu_seconds":time.process_time(),
            "CPU_soft_hard_seconds":[4,5],"AS_bytes":192<<20,"wall_limit_seconds":10}
}
out=HERE/"ROOT_SAVED_PARTITION_RESULT.json"
with out.open("x") as f:
    json.dump(result,f,sort_keys=True,ensure_ascii=True,indent=2);f.write("\n")
print(json.dumps({"passed":True,"checks":checks,"full_box_patterns":7,
 "minimum_exclusion":result["minimum_other_92_exclusion"],
 "minimum_band_separation":result["minimum_band_separation"],"new_scientific_calls":0},sort_keys=True))

