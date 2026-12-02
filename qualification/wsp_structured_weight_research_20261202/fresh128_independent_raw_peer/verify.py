"""Independent read-only audit of the existing complete fresh128 experiment.

Uses stored graphs, values and original native requests/responses. It never
imports the producer, loads a neural runtime, redraws seeds, constructs worlds,
evaluates a neural network, or solves a policy value recursion.
"""
from __future__ import annotations
from fractions import Fraction as F
import copy
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time

KEEP = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
EDIT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
NATIVE = "355e00b254891d42012c8ae027b8fd5bff2bf422fbf3cf309417aa38be5a998b"
NATIVE_SOURCE = "fa3b36a301f059790c7e1a7400bbc37aaa1dccc09879575e97616395c59a7c63"
FIXED = "b29cbe29a5783ef86bd8370ad72b3e9f295b048e2f51593ec1fa389b8ab0076d"
PRODUCER = "37d84afb5b664729857ed764b453b104bdd6d1c721dec7d992498f35d35c9c3b"
METHOD = "663067a155ef5e4bb72b5a29b5a0294037f8eb64392281ccd2d0b3669ea282bc"
TERMINALS = (0, 4, 5)
START = (0.0, 0.0)
WORK = dict(worlds=0, states=0, local_value_equations=0, local_gross_equations=0,
            local_fee_equations=0, gross_minus_fee_identities=0, local_edge_terms=0,
            exact_value_trace_states=0, root_comparisons=0, native_payloads=0,
            native_final_byte_checks=0, request_program_word_checks=0,
            seed_derivations_checked=0, stored_public_schedule_bindings=0,
            prefix_records_checked=0, complete_files_hashed=0, complete_bytes_hashed=0,
            optimizer_calls=0, neural_forwards=0, RN_replays=0, policy_DP_solves=0,
            new_entropy_calls=0, new_seed_draws=0, world_constructions=0, model_edits=0)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def guard():
    need(time.process_time()-START[0] < 40, "40 CPU second cooperative audit budget")
    need(time.monotonic()-START[1] < 60, "60 wall second audit budget")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def unique(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON " + x)))


def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def pinned(spec):
    raw = Path(spec["path"]).read_bytes()
    need(pin(raw) == {k:spec[k] for k in ("bytes", "sha256")}, "absolute input pin")
    return raw


def save(path, value):
    raw = canonical(value) + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
    need(Path(path).read_bytes() == raw, "peer output complete readback")
    return pin(raw)


def scalar(x):
    need(type(x) in (int, float) and math.isfinite(x), "finite F64 scalar")
    return F.from_float(float(x))


def unpack(x):
    need(type(x) is dict and set(x) == {"numerator_hex", "denominator_hex"}, "exact Fraction schema")
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))


def pack(x):
    return dict(numerator_hex=format(x.numerator, "x"), denominator_hex=format(x.denominator, "x"))


def native_fraction(x):
    need(type(x["exponent"]) is int, "native dyadic exponent")
    c, e = int(x["coefficient_hex"], 16), x["exponent"]
    return F(c << e) if e >= 0 else F(c, 1 << -e)


def show(x):
    return dict(exact=pack(x), display=float(x))


def fword(x):
    return struct.pack(">d", float(x)).hex()


def typed(x):
    if type(x) is float:
        need(math.isfinite(x), "finite model float")
        return ("f64", fword(x))
    if type(x) is list:
        return ("list", tuple(typed(v) for v in x))
    if type(x) is dict:
        return ("dict", tuple((k, typed(v)) for k, v in sorted(x.items())))
    need(x is None or type(x) in (str, int, bool), "closed typed model tree")
    return (type(x).__name__, x)


def protected(model):
    m = copy.deepcopy(model)
    for row in range(3):
        m["network"]["w2"][row] = m["network"]["b2"][row] = None
    return typed(m)


def qwords(model):
    net = model["network"]
    need(len(net["w2"]) == len(net["b2"]) == 4 and all(len(r) == 48 for r in net["w2"]), "4x49 readout")
    return [float(v) for j in range(3) for v in net["w2"][j] + [net["b2"][j]]]


def framed(domain, parts):
    d = domain.encode()
    h = hashlib.sha256(struct.pack("<Q", len(d)) + d + struct.pack("<Q", len(parts)))
    for part in parts:
        h.update(struct.pack("<Q", len(part)))
        h.update(part)
    return h.hexdigest()


def method_hash(p):
    return sha(canonical({k:v for k,v in p.items() if k not in ("qualification_receipt", "draw_receipt")}))


class Evidence:
    def __init__(self, manifest):
        self.root = Path(manifest["root"])
        self.files = {}
        self.seen = set()
        for item in manifest["files"]:
            rel = item["path"]
            need(rel not in self.files and not Path(rel).is_absolute() and ".." not in Path(rel).parts,
                 "unique confined evidence path")
            self.files[rel] = item
        need(sum(x["bytes"] for x in self.files.values()) == manifest["total_bytes"], "complete manifest byte total")

    def raw(self, relative):
        item = self.files[relative]
        raw = (self.root / relative).read_bytes()
        need(pin(raw) == {k:item[k] for k in ("bytes", "sha256")}, "manifest file " + relative)
        WORK["complete_bytes_hashed"] += len(raw)
        if relative not in self.seen:
            self.seen.add(relative)
            WORK["complete_files_hashed"] += 1
        return raw

    def json(self, relative):
        return parse(self.raw(relative))

    def verify_remaining(self):
        for rel, item in self.files.items():
            if rel in self.seen:
                continue
            guard()
            digest, size = hashlib.sha256(), 0
            with (self.root / rel).open("rb") as stream:
                while chunk := stream.read(1024*1024):
                    digest.update(chunk)
                    size += len(chunk)
            need(size == item["bytes"] and digest.hexdigest() == item["sha256"], "remaining complete file pin " + rel)
            self.seen.add(rel)
            WORK["complete_files_hashed"] += 1
            WORK["complete_bytes_hashed"] += size


def native_response(raw, request):
    obj = parse(raw)
    unsigned = dict(obj)
    saved = unsigned.pop("complete_result_payload_sha256")
    need(sha(canonical(unsigned)) == saved and obj["request_sha256"] == sha(request),
         "complete native response and request binding")
    need(obj["named_source_binding_sha256"] == NATIVE_SOURCE, "native named source")
    WORK["native_payloads"] += 1
    return obj


def exact_trace(values, ids):
    records = []
    for index, value in enumerate(values):
        denominator = value.denominator
        need(denominator & (denominator-1) == 0, "stored exact value is dyadic")
        if value == 0:
            coefficient, exponent = "0", 0
        else:
            c = value.numerator
            trailing = (abs(c) & -abs(c)).bit_length()-1
            exponent = trailing - (denominator.bit_length()-1)
            coefficient = format(c >> trailing, "x")
            need(int(coefficient,16) & 1, "normalized odd exact coefficient")
        records.append(framed("hepta.weight.exact-policy-value-state.v1", [
            struct.pack("<Q",index), ids[index].encode(), coefficient.encode(), struct.pack("<q",exponent)
        ]).encode())
    WORK["exact_value_trace_states"] += len(values)
    return framed("hepta.weight.exact-policy-values.v1", records)


def graph_wire(g, actions):
    n = len(g["states"])
    out = bytearray(b"HNDAG001" + struct.pack("<IIB3x",n,g["initial"],1))
    out.extend(struct.pack("<" + str(n) + "I", *g["order"]))
    for s in range(n):
        mask = sum(int(v) << i for i,v in enumerate(g["masks"][s]))
        out.extend(struct.pack("<BB2x",g["states"][s]["tick"],mask))
        out.extend(struct.pack("<6d",*g["terminal"][s]))
        for links in g["edges"][s]:
            out.extend(struct.pack("<B3x",len(links)))
            for probability, child, fee in links:
                out.extend(struct.pack("<dId",probability,child,fee))
    out.extend(bytes(actions))
    return bytes(out)


def graph_admit(g, public):
    n = len(g["states"])
    need(1 <= n <= 1317 and type(g["initial"]) is int and 0 <= g["initial"] < n, "bounded graph and root")
    need(typed(g["public"]) == typed(public), "sealed complete public schedule bound to graph")
    need(sorted(g["order"]) == list(range(n)), "complete topological order")
    need(all(len(g[key]) == n for key in ("keys","edges","terminal","masks")), "full graph arrays")
    rank = {s:i for i,s in enumerate(g["order"])}
    edges, terminal = [], []
    for s in range(n):
        tick, mask = g["states"][s]["tick"], g["masks"][s]
        need(type(tick) is int and 0 <= tick <= 6, "bounded tick")
        need(len(mask) == 6 and all(type(v) is bool for v in mask) and all(mask[a] for a in TERMINALS), "complete legal mask")
        need(len(g["edges"][s]) == 3 and len(g["terminal"][s]) == 6, "all action slots")
        tv = [scalar(v) for v in g["terminal"][s]]
        need(all(abs(v) <= 1 for v in tv), "terminal absolute utility bound")
        terminal.append(tv)
        er = []
        for action, links in enumerate(g["edges"][s],1):
            need(len(links) <= 255 and (mask[action] or not links), "wire-sized legal edges")
            parsed = []
            for p, child, fee in links:
                probability, charge = scalar(p), scalar(fee)
                need(probability >= 0 and 0 <= charge <= F(1,4) and type(child) is int and 0 <= child < n,
                     "nonnegative bounded exact edge")
                need(rank[child] > rank[s] and g["states"][child]["tick"] == tick+1, "finite forward-time DAG")
                parsed.append((probability, child, charge))
            if mask[action]:
                need(abs(sum((p for p,_,_ in parsed),F())-1) <= F(1,10**10), "original admitted mass bound")
            er.append(parsed)
        edges.append(er)
    need(F(7,2)*(1+F(1,10**10))**6 < 4, "paired value support [-4,4]")
    return edges, terminal


def check_local(g, edges, terminal, vectors, label):
    n = len(g["states"])
    actions = vectors[label + "_actions"]
    values, gross, fees = [list(map(unpack,vectors[label+"_"+key])) for key in ("values","gross","fees")]
    need(len(actions) == len(values) == len(gross) == len(fees) == n, "complete stored policy certificate")
    # State-index order, not reverse topological: these are local equations in
    # saved vectors, not a dynamic-programming solve or new value construction.
    for s in range(n):
        if s % 128 == 0:
            guard()
        action = actions[s]
        need(type(action) is int and 0 <= action < 6 and g["masks"][s][action], "actual legal stored action")
        if action in TERMINALS:
            need(values[s] == gross[s] == terminal[s][action] and fees[s] == 0, "terminal V/G/C")
        else:
            v, gg, cc = F(), F(), F()
            for probability, child, charge in edges[s][action-1]:
                v += probability*(values[child]-charge)
                gg += probability*gross[child]
                cc += probability*(fees[child]+charge)
                WORK["local_edge_terms"] += 1
            need(values[s] == v and gross[s] == gg and fees[s] == cc, "all stored local Bellman V/G/C")
        need(values[s] == gross[s]-fees[s], "all stored exact gross minus fees")
        WORK["local_value_equations"] += 1
        WORK["local_gross_equations"] += 1
        WORK["local_fee_equations"] += 1
        WORK["gross_minus_fee_identities"] += 1
    return actions, values, gross, fees


def seed_identity(schedule, entropy):
    need(len(entropy) == 4096 and len(schedule) == 128, "complete sealed128 entropy and schedules")
    counts, seed_keys = {"IID":0,"OOD":0}, []
    for position, row in enumerate(schedule):
        domain = ("IID","OOD")[(position//16) % 2]
        index = counts[domain]
        label = domain + "_" + format(index,"03d")
        need(row["position"] == position and row["domain"] == domain and row["index"] == index and row["label"] == label,
             "original predeclared interleaved family")
        digest = hashlib.sha256(entropy[32*position:32*(position+1)] + canonical([
            "hepta-value-retention-20261121/own-law-confirmation/v1", EDIT, 11, domain])).hexdigest()
        need(row["seed_hex"] == digest, "every stored seed bound to its original entropy block and model")
        need(row["public"]["id"] == "fit11_fixed_0cc_fresh128_20261202_v1_" + label, "fixed public identifier")
        seed_keys.append((domain,digest))
        counts[domain] += 1
        WORK["seed_derivations_checked"] += 1
    need(counts == {"IID":64,"OOD":64}, "whole64/domain")
    return dict(duplicate_domain_seed_occurrences=len(seed_keys)-len(set(seed_keys)),
                no_entropy_quality_or_uniqueness_proof=True,
                public_schedule_rng_reexecuted=False)


def check_statistics(worlds, saved):
    need(saved["deployment_acceptance"] is False and saved["one_percent_tail_certification"] is False,
         "no deployment or one-percent-tail claim")
    need(saved["four_endpoint_family_error_bound"] == "< 1/20", "four endpoint union bound")
    # 2 exp(-5.1) < 1/80; two mean endpoints are strict, the two
    # one-sided binomial endpoints are each at most1/80.
    exp_lower = sum((F(51,10)**i/F(math.factorial(i)) for i in range(40)),F())
    need(exp_lower > 160, "rational conservative Hoeffding log bound")
    summaries = {}
    for domain in ("IID","OOD"):
        rows = [w for w in worlds if w["domain"] == domain]
        need(len(rows) == 64, "statistical family not a selected prefix")
        x = [unpack(w["root_gain"]) for w in rows]
        mean, minimum, maximum = sum(x,F())/64, min(x), max(x)
        item = saved["domains"][domain]
        severe = sum(v < -F(1,20) for v in x)
        expected = dict(n=64,severe_root_losses=severe,positive_roots=sum(v>0 for v in x),
                        negative_roots=sum(v<0 for v in x),
                        meaningful_roots_at_least_1e4_inverse=sum(v>=F(1,10000) for v in x),
                        worlds_with_any_state_loss=sum(w["negative_states"]>0 for w in rows))
        need(all(item[k] == v for k,v in expected.items()), "all original statistical counts")
        need(unpack(item["mean"]) == mean and item["mean_f64"] == float(mean) and
             unpack(item["minimum_root_gain"]) == minimum and unpack(item["maximum_root_gain"]) == maximum,
             "exact mean and extrema include rejected raw candidate results")
        radius = item["mean_radius_upward_f64"]
        radius2 = F(51,5)*16/64
        need(scalar(radius)**2 >= radius2 and scalar(math.nextafter(radius,-math.inf))**2 < radius2,
             "least binary64 upper mean radius")
        low, high = mean-scalar(radius), mean+scalar(radius)
        need(list(map(unpack,item["simultaneous_mean_interval_exact"])) == [low,high], "all exact mean interval endpoints")
        need(item["simultaneous_mean_interval"] == [math.nextafter(float(low),-math.inf),math.nextafter(float(high),math.inf)],
             "conservative displayed mean bounds")
        need(item["severe_threshold_exact"] == "-1/20", "predeclared strict severe loss threshold")
        upper = unpack(item["severe_probability_upper_exact"])
        if severe == 64:
            need(upper == 1, "all-loss binomial boundary")
        else:
            step = F(1,2**80)
            need(0 < upper <= 1 and (upper/step).denominator == 1, "fixed80-step binomial grid")
            def cdf(prob):
                return sum((F(math.comb(64,j))*prob**j*(1-prob)**(64-j) for j in range(severe+1)),F())
            need(cdf(upper) <= F(1,80) < cdf(upper-step), "unique exact conservative binomial bracket")
        upper_display = item["severe_probability_upper_f64"]
        need(scalar(upper_display) >= upper and scalar(math.nextafter(upper_display,-math.inf)) < upper,
             "outward exact-binomial display")
        summaries[domain] = {**expected,"mean":show(mean),"severe_probability_upper":show(upper),
                             "mean_interval_exact":[pack(low),pack(high)],
                             "minimum":show(minimum),"maximum":show(maximum)}
    return summaries


def main():
    global START
    START = (time.process_time(),time.monotonic())
    plan_raw = Path(sys.argv[1]).read_bytes()
    plan = parse(plan_raw)
    need(plan["status"] == "FROZEN_AFTER_PARENT_REVIEW", "parent review before sole audit")
    need(sha(Path(__file__).read_bytes()) == plan["source"]["sha256"], "frozen independent source")
    output = Path(plan["output"])
    output.mkdir(parents=True,exist_ok=False)
    signal.signal(signal.SIGALRM,lambda a,b: (_ for _ in ()).throw(TimeoutError("60 wall second peer budget")))
    signal.setitimer(signal.ITIMER_REAL,60)
    try:
        manifest = parse(pinned(plan["manifest"]))
        evidence = Evidence(manifest)
        need(str(evidence.root) == plan["source_root"], "fixed original owner root")
        p0 = evidence.json("PROTOCOL_FOR_REVIEW.json")
        pd = evidence.json("PROTOCOL_DRAW_v1.json")
        pe = evidence.json("PROTOCOL_EVALUATE_v1.json")
        need(method_hash(p0) == method_hash(pd) == method_hash(pe) == METHOD, "unchanged whole method through draw/evaluation")
        need(sha(evidence.raw("fresh128_native.py")) == PRODUCER, "original producer source")
        for spec in pe["sources"].values():
            pinned(spec)
        need(pe["native"]["sha256"] == NATIVE, "same original native executable")
        pinned(pe["native"])
        pinned(pe["reference_sigmoid"])
        raw_models = {k:pinned(pe["models"][k]) for k in ("KEEP","EDIT")}
        need(sha(raw_models["KEEP"]) == KEEP and sha(raw_models["EDIT"]) == EDIT, "same complete frozen models")
        models = {k:parse(v) for k,v in raw_models.items()}
        need(protected(models["KEEP"]) == protected(models["EDIT"]), "all protected model fields exact")
        qk, qe = list(map(scalar,qwords(models["KEEP"]))), list(map(scalar,qwords(models["EDIT"])))
        radius = sum((v*v for v in qk),F())/4
        distance = sum(((a-b)**2 for a,b in zip(qe,qk)),F())
        need(distance <= radius, "original full exact Q147 radius")
        expected_qwords = [fword(v) for v in qwords(models["EDIT"])]
        need(all(int(w,16)&0x7fffffffffffffff for w in expected_qwords), "nonzero target words preserve signed-zero identity")
        qualification = evidence.json("qualification_v1/RESULT.json")
        draw = evidence.json("draw_v1/RESULT.json")
        actual = evidence.json("evaluation_v1/RESULT.json")
        for mode, protocol, result in (("qualify",p0,qualification),("draw",pd,draw),("evaluate",pe,actual)):
            directory = {"qualify":"qualification_v1","draw":"draw_v1","evaluate":"evaluation_v1"}[mode]
            claim = evidence.json(directory+"/CLAIM.json")
            protocol_file = {"qualify":"PROTOCOL_FOR_REVIEW.json","draw":"PROTOCOL_DRAW_v1.json","evaluate":"PROTOCOL_EVALUATE_v1.json"}[mode]
            need(claim["mode"] == mode and claim["source_sha256"] == PRODUCER and claim["method_sha256"] == METHOD
                 and claim["protocol_sha256"] == sha(evidence.raw(protocol_file)) and claim["single_execution_no_resume_or_replacement"] is True,
                 "all stage claims and source/protocol hashes")
            need(result["method_sha256"] == METHOD and result["profile"] == qualification["profile"], "same recorded qualified numeric profile")
            need(unpack(result["norm"]["radius_squared"]) == radius and unpack(result["norm"]["edit_squared"]) == distance,
                 "all stage exact norm reports")
        need(qualification["status"] == "PASS_FIXED_FIT11_573_QUALIFICATION" and
             draw["status"] == "SEALED128_BEFORE_ANY_NEW_GRAPH" and actual["status"] == "COMPLETE_FIXED128_DIAGNOSTIC",
             "complete qualification, seal and endpoint statuses")
        need(pd["qualification_receipt"] == pe["qualification_receipt"] == draw["qualification_receipt"], "qualification chain")
        need(pin(evidence.raw("qualification_v1/RESULT.json")) == {k:pd["qualification_receipt"][k] for k in ("bytes","sha256")},
             "qualified result pin")
        need(pin(evidence.raw("draw_v1/RESULT.json")) == {k:pe["draw_receipt"][k] for k in ("bytes","sha256")}, "sealed draw result pin")
        need(len(actual["worlds"]) == 128 and actual["same_candidate_every_world"] == EDIT and actual["no_candidate_refit_after_any_new_result"] is True,
             "unchanged candidate through all outcomes")
        intent = evidence.json("draw_v1/ENTROPY_INTENT.json")
        need(intent == dict(one_call_bytes=4096,method_sha256=METHOD,no_retry_after_uncertain_draw=True), "pre-draw one-call intent")
        need(draw["entropy_calls"] == 1 and draw["new_graphs"] == 0 and draw["work"]["completed_worlds"] == 0, "draw-stage claimed scope")
        entropy = evidence.raw("draw_v1/ENTROPY_PRIVATE.bin")
        schedule_raw = evidence.raw("draw_v1/ALL128_PUBLIC_SCHEDULES_PRIVATE.json")
        need(pin(entropy) == {k:draw["entropy"][k] for k in ("bytes","sha256")} and
             pin(schedule_raw) == {k:draw["schedules"][k] for k in ("bytes","sha256")}, "sealed complete raw entropy and schedules")
        schedules = parse(schedule_raw)
        seed_result = seed_identity(schedules,entropy)
        canonical_models = {}
        for label in ("KEEP","EDIT"):
            request = evidence.raw("qualification_v1/inspect_"+label+".stdin")
            response = native_response(evidence.raw("qualification_v1/inspect_"+label+".stdout"),request)
            need(evidence.raw("qualification_v1/inspect_"+label+".stderr") == b"", "qualified inspect clean stderr")
            parsed_request = parse(request)
            need(parsed_request == {"operation":"inspect_neuron_charge244","checkpoint":{"sha256":sha(raw_models[label]),
                 "bytes_hex":raw_models[label].hex()}}, "qualification actual inspected model bytes")
            serialized = bytes.fromhex(response["serialized_checkpoint_hex"])
            need(sha(serialized) == response["serialized_checkpoint_sha256"] ==
                 qualification["inspections"][label]["canonical_sha256"] and typed(parse(serialized)) == typed(models[label]),
                 "qualified canonical model complete bytes and all typed fields")
            canonical_models[label] = serialized
        # The qualification RESULT profile is the Python/NumPy owner profile.
        # The actual native fingerprint is instead in each retained qualified
        # transaction response; the inspected-model responses have no profile.
        qualified_native_profiles = []
        for case, qualified_world in zip(pe["qualification_cases"], qualification["worlds"]):
            need(case["id"] == qualified_world["label"], "qualified native case order")
            prefix = "qualification_v1/" + case["id"] + "/"
            request_raw = evidence.raw(prefix+"native_fixed_EDIT.stdin")
            response = native_response(evidence.raw(prefix+"native_fixed_EDIT.stdout"),request_raw)
            need(response["gate"]["graph_sha256"] == qualified_world["graph_sha256"] and
                 response["candidate_sha256"] == sha(canonical_models["EDIT"]),
                 "qualified native fingerprint bound to its original case and model")
            profile = response["numeric_profile"]
            need(type(profile) is dict and set(profile) == {"fused_word","mxcsr_control","separated_word",
                                                           "tiny_add_word","underflow_word"},
                 "observed actual native fingerprint schema")
            qualified_native_profiles.append(profile)
        need(len(qualified_native_profiles) == 2 and
             qualified_native_profiles[0] == qualified_native_profiles[1], "same native fingerprint on both qualification cases")
        qualified_native_profile = qualified_native_profiles[0]
        expected_program = [
            {"target":"readout","rect":[0,3,0,49],"operation":{"opcode":"scale","factor_word":"0000000000000000"}},
            {"target":"readout","rect":[0,3,0,49],"operation":{"opcode":"add","alpha_word":"3ff0000000000000","delta_words":expected_qwords}}]
        world_audit, native_profiles = [], set()
        native_child_cost = F()
        for position, row in enumerate(schedules):
            guard()
            label, prefix = row["label"], "evaluation_v1/"+row["label"]+"/"
            g = parse(gzip.decompress(evidence.raw(prefix+"GRAPH_PRIVATE.json.gz")))
            stored = parse(gzip.decompress(evidence.raw(prefix+"VALUES_PRIVATE.json.gz")))
            report = evidence.json(prefix+"RESULT.json")
            need(report == actual["worlds"][position] and report["label"] == label and report["domain"] == row["domain"],
                 "complete unselected per-world result sequence")
            edges, terminal = graph_admit(g,row["public"])
            n, root = len(g["states"]), g["initial"]
            WORK["stored_public_schedule_bindings"] += 1
            keep = check_local(g,edges,terminal,stored,"keep")
            edit = check_local(g,edges,terminal,stored,"candidate")
            ka, kv, kg, kc = keep
            ca, cv, cg, cc = edit
            gains = [a-b for a,b in zip(cv,kv)]
            negative = [(i,v) for i,v in enumerate(gains) if v<0]
            expected_accept = gains[root]>0 and not negative
            request_raw = evidence.raw(prefix+"native_fixed_EDIT.stdin")
            request = parse(request_raw)
            need(set(request) == {"operation","parent","anchor","program","gate"} and
                 request["operation"] == "transact_neuron_charge244" and request["program"] == expected_program,
                 "same exact two-instruction Q147 program")
            for key in ("parent","anchor"):
                need(request[key] == {"sha256":KEEP,"bytes_hex":raw_models["KEEP"].hex()}, "complete current anchor/parent bytes")
            WORK["request_program_word_checks"] += 147
            ids = [sha(canonical(["hepta-fit11-fixed128-state-v1",label,i,key])) for i,key in enumerate(g["keys"])]
            need(len(set(ids)) == n, "all unique ordered state identities")
            state_sha = framed("hepta.weight.state-sequence.v1",[v.encode() for v in ids])
            wire = graph_wire(g,ka)
            features = evidence.raw(prefix+"FEATURES.f64le")
            hidden = evidence.raw(prefix+"REFERENCE_H.f64le")
            need(len(features) == n*85*8 and len(hidden) == n*49*8, "complete stored feature/hidden words")
            need(all(math.isfinite(x[0]) and abs(x[0])<=8192 for x in struct.iter_unpack("<d",features)), "captured feature enclosure")
            for s in range(n):
                hr = struct.unpack_from("<49d",hidden,s*392)
                need(hr[-1] == 1 and all(math.isfinite(v) and abs(v)<=1 for v in hr), "captured H49 enclosure")
            binding = framed("hepta.weight.native-full-hidden-x85.v1",[
                b"hepta.renewal.bound-supplied-x85.native-hidden.v1",KEEP.encode(),KEEP.encode(),FIXED.encode(),
                sha(wire).encode(),state_sha.encode(),sha(features).encode(),struct.pack("<Q",n)])
            expected_gate = dict(graph_wire_hex=wire.hex(),graph_sha256=sha(wire),
                                 feature_f64_le_hex=features.hex(),feature_sha256=sha(features),
                                 state_ids=ids,state_order_sha256=state_sha,feature_binding_sha256=binding,
                                 minimum_gain_word="0000000000000000",require_all_states_nondecreasing=True)
            need(request["gate"] == expected_gate, "complete actual request graph/X/state identity and strict acceptance rule")
            response_raw = evidence.raw(prefix+"native_fixed_EDIT.stdout")
            response = native_response(response_raw,request_raw)
            need(evidence.raw(prefix+"native_fixed_EDIT.stderr") == b"", "successful original native clean stderr")
            cost = evidence.json(prefix+"native_fixed_EDIT.COST.json")
            need(cost["binary_sha256"] == NATIVE and cost["request"] == pin(request_raw) and cost["exit_code"] == 0 and cost["reaped"] is True,
                 "original native dispatch receipt")
            native_child_cost += scalar(cost["child_CPU_seconds"])
            gate = response["gate"]
            need(response["candidate_sha256"] == sha(canonical_models["EDIT"]) == report["native_canonical_candidate_sha256"] and
                 report["source_candidate_sha256"] == EDIT and response["session_parent_sha256"] == KEEP and
                 response["anchor_checkpoint_sha256"] == KEEP, "fixed models in original native result")
            need(native_fraction(response["candidate_anchor_squared_distance"]) == distance and
                 native_fraction(response["candidate_parent_squared_distance"]) == distance,
                 "native exact whole candidate distances")
            cb = response["candidate_budget"]
            need(native_fraction(cb["head_anchor_squared_distance"]) == distance and
                 native_fraction(cb["structure_anchor_squared_distance"]) == 0 and
                 native_fraction(cb["head_budget_squared"]) == radius, "native exact protected-domain budget")
            need(all(response[k] is True for k in ("anchor_budget_pass","head_budget_pass","structure_budget_pass",
                                                   "noneditable_complete_model_semantics_preserved")), "original budget gates")
            need(response["source_modified"] is False and response["live_pointer_changed"] is False and
                 response["optimizer_steps"] == response["gradient_steps"] == 0, "no original live modification or optimization")
            need(gate["parent_actions"] == ka and gate["candidate_actions"] == ca, "all actual native policies equal stored certificate")
            need(gate["graph_sha256"] == sha(wire) == report["graph_sha256"] and gate["state_order_sha256"] == state_sha and
                 gate["feature_sha256"] == sha(features) and gate["feature_binding_sha256"] == binding, "native task bindings")
            need(gate["parent_hidden_f64_le_sha256"] == gate["candidate_hidden_f64_le_sha256"] == sha(hidden), "stored native/reference hidden identities")
            before_trace, after_trace = exact_trace(kv,ids), exact_trace(cv,ids)
            need(gate["parent_exact_values_trace_sha256"] == before_trace and gate["candidate_exact_values_trace_sha256"] == after_trace,
                 "all native exact value trace states independently reconstructed")
            need([(x["state_index"],native_fraction(x)) for x in gate["negative_states"]] == negative and
                 all(x["state_id"] == ids[x["state_index"]] for x in gate["negative_states"]), "all native negative states and exact differences")
            need(native_fraction(gate["root_gain"]) == gains[root] and native_fraction(gate["parent_root_value"]) == kv[root] and
                 native_fraction(gate["candidate_root_value"]) == cv[root], "native root values and exact difference")
            need(gate["positive_states"] == sum(v>0 for v in gains) and gate["equal_states"] == sum(v==0 for v in gains) and
                 gate["all_states_nondecreasing"] is (not negative) and gate["strict_root_gain"] is (gains[root]>0),
                 "native full-state and strict root predicates")
            need(response["accepted"] is expected_accept and gate["accepted"] is expected_accept and
                 report["native_accepted"] is expected_accept, "exact mathematical transaction disposition")
            final = bytes.fromhex(response["final_checkpoint_hex"])
            need(sha(final) == response["final_sha256"], "complete final model hash")
            if expected_accept:
                need(final == canonical_models["EDIT"], "accepted final complete canonical EDIT bytes")
            else:
                need(final == raw_models["KEEP"] and response["rollback_words_verified"] is True and
                     response["rollback_complete_source_bytes_verified"] is True, "rejected final exact original KEEP bytes")
            WORK["native_final_byte_checks"] += 1
            need(gate["hidden_forwards"] == n and gate["head_forwards"] == 2*n and gate["exact_policy_evaluations"] == 2 and
                 gate["candidate_hidden_reused_from_current_parent"] is True and gate["model_gradients"] == gate["new_worlds_generated"] == 0,
                 "original recorded work scope")
            need(response["numeric_profile"] == qualified_native_profile,
                 "each actual fresh native fingerprint equals the original qualified native fingerprint")
            native_profiles.add(sha(canonical(response["numeric_profile"])))
            expected_fields = dict(states=n,negative_states=len(negative),positive_states=sum(v>0 for v in gains),
                                   action_changes=sum(a!=b for a,b in zip(ka,ca)),candidate_quality_preserved_before_rollback=True)
            need(all(report[k] == v for k,v in expected_fields.items()), "all reported endpoint counts")
            root_fields = dict(root_gain=gains[root],root_keep_value=kv[root],root_candidate_value=cv[root],
                               root_keep_gross=kg[root],root_candidate_gross=cg[root],
                               root_keep_fees=kc[root],root_candidate_fees=cc[root])
            need(all(unpack(report[k]) == v for k,v in root_fields.items()) and report["root_gain_f64"] == float(gains[root]),
                 "all exact reported root V/G/C and raw attempted gain")
            need(abs(gains[root]) <= 4, "actual prespecified support bound")
            WORK["root_comparisons"] += 1
            WORK["worlds"] += 1
            WORK["states"] += n
            world_audit.append(dict(label=label,states=n,root_gain=pack(gains[root]),negative_states=len(negative),
                                    positive_states=sum(v>0 for v in gains),accepted=expected_accept,
                                    final_sha256=sha(final),native_response_sha256=sha(response_raw),
                                    graph_wire_sha256=sha(wire),parent_exact_trace_sha256=before_trace,
                                    candidate_exact_trace_sha256=after_trace))
            need(evidence.json("evaluation_v1/PREFIX_"+format(position+1,"03d")+".json") == actual["worlds"][:position+1],
                 "every retained prefix matches the same complete frozen ordering")
            WORK["prefix_records_checked"] += position+1
        need(WORK["worlds"] == 128 and WORK["states"] == 55413 and len(native_profiles) == 1, "full128 stable recorded native profile")
        need(actual["work"]["independent_exact_state_equations"] == WORK["local_value_equations"] == 110826 and
             actual["work"]["native_hidden_rows"] == WORK["states"] and actual["work"]["native_head_rows"] == 2*WORK["states"],
             "original complete work counts")
        need(actual["work"]["independent_exact_edge_terms"] == WORK["local_edge_terms"] and
             actual["work"]["candidate_updates"] == actual["work"]["neural_backpropagations"] == actual["work"]["neural_optimizer_steps"] == 0,
             "original all-policy edge work and no fitting")
        statistics = check_statistics(actual["worlds"],actual["statistics"])
        evidence.verify_remaining()
        guard()
        result = dict(schema="hepta.fresh128.independent_full_evidence_peer.v1",status="PASS",
                      source=plan["source"],protocol_sha256=sha(plan_raw),manifest=plan["manifest"],
                      original_method_sha256=METHOD,original_producer_sha256=PRODUCER,
                      original_KEEP_sha256=KEEP,original_attempted_EDIT_sha256=EDIT,
                      independent_of_GPI2=True,GPI2_not_evaluated_or_modified=True,
                      seed_identity=seed_result,statistics=statistics,work=WORK,
                      statistical_scope=dict(original_reported_arithmetic_verified=True,all_observed_graph_support_bounds_verified=True,
                          whole_pushforward_law_support_proved_here=False,coverage_conditional_on_completion_proved=False),
                      accepted_worlds=sum(w["accepted"] for w in world_audit),
                      rollback_worlds=sum(not w["accepted"] for w in world_audit),
                      all_final_bytes_verified=True,native_numeric_profile_sha256=next(iter(native_profiles)),
                      qualified_native_numeric_profile=qualified_native_profile,
                      qualified_python_owner_profile_sha256=sha(canonical(qualification["profile"])),
                      original_native_child_CPU_sum_display=float(native_child_cost),
                      worlds=world_audit,
                      scope=[
                          "All complete original manifest files checked, including every original raw request/response.",
                          "Local equations in saved vectors plus acyclic graph uniqueness; no new policy DP.",
                          "Native exact V trace hashes independently rebuilt; native NN/RN not replayed.",
                          "Every rejected transaction keeps original attempted EDIT metrics and restores exact original KEEP bytes.",
                          "Stored entropy/seed/schedule identities verified; OS entropy independence and absence of every historical collision are assumptions, not proven.",
                          "Public PCG64 pushforward is not rerun; sealed schedule is bound exactly to each graph.",
                          "Population coverage additionally requires the stated sampling assumptions and whole-law support bound; checking128 realized graph bounds alone does not prove the latter. No completion-conditional coverage, deployment or1%tail certificate.",
                          "No conclusion about GPI2 or use of fresh data to tune it."])
        save(output/"RESULT.json",result)
        print(json.dumps(dict(status="PASS",worlds=128,states=55413,accepted=result["accepted_worlds"],
                              rolled_back=result["rollback_worlds"],statistics=statistics,work=WORK),sort_keys=True),flush=True)
    except BaseException as exc:
        save(output/"FAILURE.json",dict(type=type(exc).__name__,message=str(exc),work=WORK))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        save(output/"COMPLETE_COST.json",dict(cpu_seconds=time.process_time()-START[0],
             wall_seconds=time.monotonic()-START[1],maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             scope="Independent read-only evidence audit, including incomplete phases and final artifact writes. No child process.",work=WORK))


if __name__ == "__main__":
    main()
