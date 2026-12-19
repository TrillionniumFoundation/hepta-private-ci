#!/usr/bin/env python3
"""Exact saved-word necessary bounds. No model, decoder, optimization or imported source."""
import hashlib
import json
import math
import os
import resource
import signal
import stat
import struct
import sys
import time

TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-fixed-feedback-head-20261218-v1"
SOURCE = "/home/qian-qi/HeptaRuntimeTasks/ndu-q2-fixed152-r8-bounds-20261218-v1.py"
OUT = "/home/qian-qi/HeptaRuntimeTasks/ndu-q2-fixed152-r8-bounds-20261218-v1"
UNIT, SCALE2 = 1 << 149, 1 << 298
BIT_CAP, VISIT_CAP, OUTPUT_CAP = 4096, 1000000, 4 << 20
IDS = ("P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105")
LENGTHS = (10,14,13,9,24,21,13,11)
DOMAINS = (("exact_affine_actual_threshold",1 << 290),
           ("exact_affine_generation_threshold",1 << 291),
           ("conditional_F32_actual_E_le_1_8192",15 << 286))
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
T0, C0, VISITS = time.monotonic(), time.process_time(), 0
OBSERVED, OUTPUTS, REPORT = {}, {}, {"complete": False, "actual_F32_infeasibility": None}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def guard():
    if time.monotonic()-T0 >= 105 or time.process_time()-C0 >= 100:
        raise TimeoutError("shared saved-data budget")

def visit(n=1):
    global VISITS
    VISITS += n
    if VISITS > VISIT_CAP:
        raise TimeoutError("fixed constraint/pair visit cap")
    if VISITS % 256 == 0:
        guard()

def bounded(*values):
    need(all(type(v) is int and v.bit_length() <= BIT_CAP for v in values), "integer bit cap")
    return values[0] if len(values) == 1 else values

def ratio(n, d):
    bounded(n, d)
    need(d > 0, "positive exact denominator")
    g = math.gcd(n, d)
    return [str(n//g), str(d//g)]

def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate JSON key")
        result[k] = v
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def stamp(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)

def open_dir(path):
    need(path.startswith("/") and ".." not in path.split("/"), "absolute path")
    fd = os.open("/", D)
    try:
        for part in path.split("/")[1:]:
            need(part, "nonempty path component")
            nxt = os.open(part, D, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise

def read_file(root, name, pin, remember=True):
    guard()
    parts = name.split("/")
    need(parts and all(p and p not in (".","..") for p in parts), "fixed relative path")
    fd = os.dup(root)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, D, dir_fd=fd)
            os.close(fd)
            fd = nxt
        child = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(child, "rb") as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and before.st_size == pin["bytes"] <= 4 << 20, "bounded ordinary input")
            raw = stream.read(pin["bytes"]+1)
            after = os.fstat(stream.fileno())
            current = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        need(stamp(before) == stamp(after) == stamp(current)
             and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "stable full pinned bytes")
        if remember:
            OBSERVED[name] = [str(x) for x in stamp(before)]
        else:
            need(OBSERVED[name] == [str(x) for x in stamp(before)], "input version changed")
        return raw
    finally:
        os.close(fd)

def f32_units(word):
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite saved F32 word")
    value = fraction if exponent == 0 else ((1 << 23)+fraction) << (exponent-1)
    return -value if word >> 31 else value

def words(raw, limit):
    need(len(raw) % 4 == 0, "whole F32 words")
    result = [f32_units(x[0]) for x in struct.iter_unpack("<I", raw)]
    need(all(abs(v) <= limit for v in result), "saved F32 range")
    return result

PINS = json.loads(r'{"run_01/ARTIFACT_MANIFEST.json":{"bytes":20281,"sha256":"c393b7879d53cf2049f22dff49cd335be48acd329ec227b6e1fde881efc0da14"},"run_01/calculation/checkpoints/seed.f32le":{"bytes":3308492,"sha256":"95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"},"run_01/calculation/checkpoints/proposed.f32le":{"bytes":3308492,"sha256":"608512882bcc673eedc111ac096c80ba48948030a7378002a8cd85b92ad647bb"},"run_01/calculation/checkpoints/seed.layout.json":{"bytes":1234,"sha256":"db67440480a445a7e527e8e20c9d05641f20e913bd10c8f6a76004b82d7a002c"},"run_01/calculation/checkpoints/proposed.layout.json":{"bytes":1234,"sha256":"9325b141ac2d95d1071cb2215daddbdb660112bba5614741e471c33d34ece33f"},"run_01/calculation/views/view_map.json":{"bytes":60679,"sha256":"e66c8a70851085883d3b87ba9e849c0c5d618adc84574748fd7a9943fc3f2ea6"},"run_01/calculation/proposal.json":{"bytes":72889,"sha256":"ea8772ee9d63a36c348f33c46ee35f0f5794f81f8508e620b069ab965a98aac5"},"run_01/calculation/distances.json":{"bytes":783,"sha256":"57f36e26c20b661cbf892a05df6babb0ed822b70c4eff6570ec6b8e771a4d4be"},"run_01/calculation/decision.json":{"bytes":2071,"sha256":"7a96eaf486299550b6055d23b9c8f69fcce18c4197fa7935269b1c83e6406292"},"run_01/parent_receipt.json":{"bytes":28675,"sha256":"5d1f65a2c6170c48a39faabcb86be3308c1b0bd871e316a8282298b392ed277c"},"run_01/calculation/seed_invariance.json":{"bytes":5018,"sha256":"bb866dd63aa302de5ed5b14104a75ecd5d57c8110a520d1506f00a882eb53839"},"run_01/calculation/views/packet_00.private.f32le":{"bytes":1216,"sha256":"4ce3fb739c109c4db84893b4ecd580a2c1e5a028448b676605a2214187712be8"},"run_01/calculation/reference/seed_train/tree_00.json":{"bytes":71289,"sha256":"25257bd3d5df48185662d710f357a0246a75e2a8dcccb25d4e13e9a60b4fa0a1"},"run_01/calculation/candidate_train/tree_00.json":{"bytes":71113,"sha256":"acc513a2d8fba73fbfb343be1e9c92b61bfc8e3dc76b6233009317dea7d9f144"},"run_01/calculation/views/packet_01.private.f32le":{"bytes":1216,"sha256":"b9e4bddc956d70f5f98998b5e15ee09b33465c3bf989cc1d8ae94122cc452293"},"run_01/calculation/reference/seed_train/tree_01.json":{"bytes":71407,"sha256":"497219f7b4d658ed28abc65971010c6465f87674d6f111570381fba6bfecbb74"},"run_01/calculation/candidate_train/tree_01.json":{"bytes":71379,"sha256":"3beb1df4c06685db9496d9eef198ca2bf792781f5adf7754fcf7e5aac5f85f7c"},"run_01/calculation/views/packet_02.private.f32le":{"bytes":1216,"sha256":"d509583769efb94d398a5efebcf4a7aa2cd281571ad3e4378e3f0f09a2319031"},"run_01/calculation/reference/seed_train/tree_02.json":{"bytes":71455,"sha256":"33c86230c74fb3d8fa42a8d22680ef86450c57283b66cb35cc0ec9a3727da93a"},"run_01/calculation/candidate_train/tree_02.json":{"bytes":71642,"sha256":"af550b63037d4c8f50284a4ce60cebbfaf319883e0270d9534795408d2dbe6f2"},"run_01/calculation/views/packet_03.private.f32le":{"bytes":1216,"sha256":"5c78d04a2556f41a225296c2f254ca331a1e0e36b0f235c6e4f502f2e352bd98"},"run_01/calculation/reference/seed_train/tree_03.json":{"bytes":71420,"sha256":"e85592a237b1c1a71e67054ff0607624c1a24d43485deb5789e653739d00a87a"},"run_01/calculation/candidate_train/tree_03.json":{"bytes":71692,"sha256":"dec7d9cedde986b4d4591af7b71f1748d02c9fd32c619d2ab33260b6921a9171"},"run_01/calculation/views/packet_04.private.f32le":{"bytes":1216,"sha256":"f662e6023133fc8cf1f31b9684692a9a7570e41ac3336c0db3b74e6862d1280a"},"run_01/calculation/reference/seed_train/tree_04.json":{"bytes":71463,"sha256":"2cbc78bce6c06041fe3eb563e54274c9252d053bf612a5c8ee04147bfe0670bc"},"run_01/calculation/candidate_train/tree_04.json":{"bytes":71359,"sha256":"526fc475dfd7e0c5e7bb549410e487e71a7368cf8ec1a518d694a901b579f85e"},"run_01/calculation/views/packet_05.private.f32le":{"bytes":1216,"sha256":"c89ec9918696cdbe5529c0680e714993cc83a888aba361b76fff539139aebf5f"},"run_01/calculation/reference/seed_train/tree_05.json":{"bytes":71521,"sha256":"3e07c94277d5b596c245a6f0883b83fcf3b9384c001817f580b9ffaa84df15c2"},"run_01/calculation/candidate_train/tree_05.json":{"bytes":71569,"sha256":"b26d0af4222c731bc065b96c8dbb668bb23462042db3a1fdf3ba9b2f4d081f76"},"run_01/calculation/views/packet_06.private.f32le":{"bytes":1216,"sha256":"d2fba0ea6174334515fcad8172067f2db10fb7fdecb9258dad1bb26d423b50e4"},"run_01/calculation/reference/seed_train/tree_06.json":{"bytes":71561,"sha256":"c0bf5f479148edec56aaecff0c7cc723593f7feee0cf4d7b4e5be28dfd3fa1a6"},"run_01/calculation/candidate_train/tree_06.json":{"bytes":71767,"sha256":"38bf5e83b4fbbccab7d4374ed0a5165eedbec16906262655c9a18a8ce7ae9a60"},"run_01/calculation/views/packet_07.private.f32le":{"bytes":1216,"sha256":"c62a10dcc08ec2b1187f1ce5d24e578be21a86a23b215a975c4612e708118987"},"run_01/calculation/reference/seed_train/tree_07.json":{"bytes":71297,"sha256":"34c879704cd62825fe2f30db672f1444ffe7b40e564b9a6fe20df9e0347e1c07"},"run_01/calculation/candidate_train/tree_07.json":{"bytes":71276,"sha256":"2e6e4d5a637890d50f2dfca508c6c289846ff2729517c9c2079f98be0400739c"},"sources/neural_media_model.py":{"bytes":37754,"sha256":"176ce6c07590594e2807421046af5da29f8467efcb1f5cd45fab57af1eb58ce1"},"sources/neural_media_codecs.py":{"bytes":11489,"sha256":"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"},"sources/SOURCE_MANIFEST.json":{"bytes":1221,"sha256":"1b19bcaaafc5d9ca381d489a5c2034450a1c35ca18c37c7b361e65a9bc16f581"},"RUN_BOUND.json":{"bytes":27844,"sha256":"96898fbe764ed0dfd30f2787e59c0e1c8c50b8852438c39f73e35a33aca2378d"}}')

def layout(raw, checkpoint):
    specs = [("adapter_w",[4,4,768]),("adapter_b",[4,4]),("flow1_w",[32,44]),
             ("flow1_b",[32]),("flow2_w",[16,32]),("flow2_b",[16]),
             ("policy_w",[5,22]),("policy_b",[5])]
    for m, d in enumerate((16448,3072,16000,12288)):
        specs += [(f"head{m}_w",[d,16]),(f"head{m}_b",[d])]
    rows, offset = [], 0
    for name, shape in specs:
        size = 4*math.prod(shape)
        rows.append({"name":name,"shape":shape,"offset":offset,"bytes":size})
        offset += size
    need(parse(raw) == {"layout":rows,"parameters":827123,
        "initial_fusion":"typed-text-image-audio-video-4x768-to-4x4-v2",
        "static_output_feedback":False,"sha256":sha(checkpoint)}
        and offset == len(checkpoint) == 3308492, "exact source checkpoint layout")
    return {r["name"]:r for r in rows}

def prepare(data):
    get = lambda n: data["run_01/"+n]
    manifest = parse(get("ARTIFACT_MANIFEST.json"))
    need(manifest["schema"] == "hepta.neural-media.fixed-feedback-head.parent-artifacts.v1"
         and len(manifest["files"]) == 147 and manifest["manifest_excludes_itself"] is True,
         "exact completed Q2 manifest")
    for name, pin in PINS.items():
        if name.startswith("run_01/") and name != "run_01/ARTIFACT_MANIFEST.json":
            need(manifest["files"][name[7:]] == pin, "input is an actual manifest member")
    parent, decision = parse(get("parent_receipt.json")), parse(get("calculation/decision.json"))
    need(parent["passed"] is True and parent["group_absent"] is True
         and decision["committed"] is False, "execution success and scientific HOLD are separate")
    seed, trial = get("calculation/checkpoints/seed.f32le"), get("calculation/checkpoints/proposed.f32le")
    table = layout(get("calculation/checkpoints/seed.layout.json"), seed)
    need(layout(get("calculation/checkpoints/proposed.layout.json"), trial) == table, "same layout")
    w0, b0 = table["head0_w"]["offset"]//4, table["head0_b"]["offset"]//4
    total, changed, outside = 0, 0, 0
    for i, ((a,), (b,)) in enumerate(zip(struct.iter_unpack("<I",seed),struct.iter_unpack("<I",trial))):
        if i % 4096 == 0:
            guard()
        u, v = f32_units(a), f32_units(b)
        need(abs(u) <= 4*UNIT and abs(v) <= 4*UNIT, "whole checkpoint box")
        total += (u-v)**2
        changed += a != b
        outside += (a != b) and not (w0 <= i < w0+25*257*16 or b0 <= i < b0+25*257)
    dist = parse(get("calculation/distances.json"))
    need(str(total) == dist["seed_to_candidate"]["squared_integer_units_2pow_minus298"]
         and changed == dist["seed_to_candidate"]["changed_words"] and outside == 0,
         "actual trial whole distance and fixed edit support")
    f0 = table["flow1_w"]["offset"]
    observation = {}
    for name, body in (("seed",seed),("trial",trial)):
        raw = b"".join(body[f0+4*(r*44+c):f0+4*(r*44+c+1)] for r in range(32) for c in range(21,37))
        vals = words(raw,4*UNIT)
        observation[name] = {"words":512,"numeric_zero":sum(v == 0 for v in vals),
            "raw_positive_zero":sum(w[0] == 0 for w in struct.iter_unpack("<I",raw)),
            "nonzero":sum(v != 0 for v in vals),"max_abs_units_2pow_minus149":str(max(map(abs,vals))),
            "sha256":sha(raw)}
    REPORT["observed_trial"] = {"squared_radius":ratio(total,SCALE2),"R8_passed":total <= 64*SCALE2,
        "changed_words":changed,"outside_edit_support":outside,"not_a_feasibility_proof":True}
    REPORT["observation_columns_21_through_36"] = observation
    heads = []
    for p in range(25):
        a = 4*(w0+p*257*16); b = 4*(b0+p*257)
        w, bias = words(seed[a:a+257*16*4],4*UNIT), words(seed[b:b+257*4],4*UNIT)
        heads.append([w[16*t:16*(t+1)]+[bias[t]] for t in range(257)])
    mapping = parse(get("calculation/views/view_map.json"))
    need(mapping["schema"] == "fixed-seed-public-and-private-view-map.v1"
         and mapping["bias_f32le_hex"] == "0000803f" and mapping["feature_dimension"] == 16
         and mapping["private_features_are_not_inputs_to_head_again"] is True
         and len(mapping["views"]) == 152 and len(mapping["contexts"]) == 8, "fixed view map")
    targets, features, changes = [], [], []
    prior = parse(get("calculation/seed_invariance.json"))
    required = ("state_f32_hex","policy_f32_hex","public_history_sha256",
                "integer_counts","legal_actions","completed_modalities","remaining_refines")
    for i in range(8):
        context = mapping["contexts"][i]
        target = bytes.fromhex(context["target_hex"])
        need(context["packet"] == i and context["video_id"] == IDS[i]
             and len(target) == LENGTHS[i] and all(t < 128 for t in target)
             and sha(target) == context["target_sha256"], "fixed ASCII train target")
        targets.append(tuple(target)+(256,))
        old = parse(get(f"calculation/reference/seed_train/tree_{i:02d}.json"))
        new = parse(get(f"calculation/candidate_train/tree_{i:02d}.json"))
        need(len(old["policy_nodes"]) == len(new["policy_nodes"]) == 9
             and len(old["leaves"]) == len(new["leaves"]) == 73, "full saved tree shape")
        node_rows = []
        for j, (a,b) in enumerate(zip(old["policy_nodes"],new["policy_nodes"])):
            need(all(k in a and k in b for k in required), "actual public node fields")
            for obj in (a,b):
                need(len(bytes.fromhex(obj["state_f32_hex"])) == 64
                     and len(bytes.fromhex(obj["policy_f32_hex"])) == 20, "whole h/p words")
            differing = [k for k in sorted(set(a)|set(b)) if a.get(k) != b.get(k)]
            node_rows.append({"node":j,"changed_fields":differing,
                "h_equal":a["state_f32_hex"] == b["state_f32_hex"],
                "p_equal":a["policy_f32_hex"] == b["policy_f32_hex"],
                "history_equal":a["public_history_sha256"] == b["public_history_sha256"],
                "differences":{k:[a.get(k),b.get(k)] for k in differing}})
        counts_same = [x["count"] for x in old["leaves"]] == [x["count"] for x in new["leaves"]]
        need((old["policy_nodes"] == new["policy_nodes"]) == prior["contexts"][i]["all_nine_node_fields_equal"]
             and counts_same == prior["contexts"][i]["all_leaf_counts_equal"], "saved invariance cross-check")
        changes.append({"packet":i,"nodes":node_rows,"leaf_counts_equal":counts_same})
        raw = get(f"calculation/views/packet_{i:02d}.private.f32le")
        need(len(raw) == 1216, "19 private rows")
        choices = [(0,s,p) for s,p in zip((0,-1,1),(0,4,13))]
        choices += [(b+1,s,5+9*b+j) for b in range(8) for j,s in enumerate((-1,1))]
        for j,(node,sigma,payload) in enumerate(choices):
            view = mapping["views"][19*i+j]; row = raw[64*j:64*(j+1)]
            public = old["policy_nodes"][node]["state_f32_hex"]
            need(view["view"] == 19*i+j and view["packet"] == i and view["node"] == node
                 and view["sigma"] == sigma and view["payload_id"] == payload
                 and view["public_state_f32_hex"] == public
                 and view["private_f32_sha256"] == sha(row), "complete saved-view identity")
            words(bytes.fromhex(public),UNIT)
            if sigma == 0:
                need(row == bytes.fromhex(public), "sigma-zero private is original public")
            features.append(words(row,UNIT)+[UNIT])
    REPORT["saved_node_field_comparison"] = changes
    REPORT["private_tanh_or_head_recomputed"] = False
    return heads, features, targets

def allowed(position):
    # Exact neutral-prefix subset used by fixed ASCII targets; not a new decoder.
    need(0 <= position < 25, "fixed active slots")
    return tuple(range(128))+tuple(range(194,245))+((256,) if position else ())

def dot(a,b):
    return bounded(sum(x*y for x,y in zip(a,b)))

def accumulator(kind):
    return {"kind":kind,"C":0,"Y":{},"terms":0,"ids":hashlib.sha256()}

def add_pair(acc, a, b, diff, rhs, i, k):
    acc["C"] += rhs
    for token, sign in ((a,1),(b,-1)):
        row = acc["Y"].setdefault(token,[0]*17)
        for j,d in enumerate(diff):
            row[j] += sign*d
    acc["terms"] += 1
    acc["ids"].update(struct.pack("<HH",i,k))

def witness(acc, head):
    c = bounded(acc["C"])
    y = {t:row for t,row in acc["Y"].items() if any(row)}
    for row in y.values():
        bounded(*row)
    m = bounded(sum(v*v for row in y.values() for v in row))
    support = bounded(sum(v*((4*UNIT if v > 0 else -4*UNIT)-head[t][j])
                          for t,row in y.items() for j,v in enumerate(row)))
    detail = {"kind":acc["kind"],"positive_terms":acc["terms"],
        "term_ids_sha256":acc["ids"].hexdigest(),"explicit_views":acc.get("views"),
        "explicit_tokens":acc.get("tokens"),"C_units_2pow_minus298":str(c),
        "Y_units_2pow_minus149":{str(t):list(map(str,row)) for t,row in sorted(y.items())},
        "M_integer":str(m),"box_support_units_2pow_minus298":str(support),
        "box_infeasible":c > support,"zero_normal_positive_rhs":m == 0 and c > 0}
    if c <= 0 or m == 0:
        return 0, 1, detail
    clipping = 0
    for t,row in y.items():
        for j,v in enumerate(row):
            cy = c*v
            x = min(max(cy,m*(-4*UNIT-head[t][j])),m*(4*UNIT-head[t][j]))
            clipping += (x-cy)**2
    n, d = bounded(c*c*m+clipping, m*m)
    detail.update(cauchy_squared_lower=ratio(c*c,m*SCALE2),
                  boxed_dual_squared_lower=ratio(n,d*SCALE2),
                  alpha=ratio(c,m),clip_extra_numerator=str(clipping))
    return n, d, detail

def best_update(best, c, m, meta):
    if c > 0 and m > 0 and bounded(c*c*best[1]) > bounded(best[0]*m):
        return c*c, m, meta
    return best

def singleton(meta, kind):
    c,a,b,z,i,k = meta
    acc = accumulator(kind)
    add_pair(acc,a,b,z,c,i,k)
    acc["views"], acc["tokens"] = [i,None if k == 65535 else k], [a,b]
    return acc

def scan(heads, features, targets, emit):
    sums = [0,0,0]; box_any = [False]*3; counts = {"single_constraints":0,"mutual_pairs":0}
    for p, head in enumerate(heads):
        guard()
        group = [(i,targets[i//19][p]) for i in range(152) if p < len(targets[i//19])]
        legal = allowed(p); need(all(a in legal for i,a in group), "legal target")
        states = [{"single":(0,1,None),"pair":(0,1,None),"box":None,
                   "all":accumulator("all_positive_mutual_pairs"),"labels":{}} for _ in DOMAINS]
        scores = {}
        for i,a in group:
            z = features[i]; m = 2*dot(z,z)
            scores[i] = {r:dot(head[r],z) for r in legal}
            for r in legal:
                if r == a:
                    continue
                visit(); counts["single_constraints"] += 1
                gap = scores[i][a]-scores[i][r]
                for d,(_name,g) in enumerate(DOMAINS):
                    c = g-gap
                    states[d]["single"] = best_update(states[d]["single"],c,m,(c,a,r,z,i,65535))
        for first,(i,a) in enumerate(group):
            for k,b in group[first+1:]:
                visit()
                if a == b:
                    continue
                need(b in legal and a in legal, "both reciprocal rivals legal")
                counts["mutual_pairs"] += 1
                z = [x-y for x,y in zip(features[i],features[k])]
                m = 2*dot(z,z); cap = 8*UNIT*sum(map(abs,z))
                oldgap = scores[i][a]-scores[i][b]-scores[k][a]+scores[k][b]
                for d,(_name,g) in enumerate(DOMAINS):
                    c = 2*g-oldgap; meta = (c,a,b,z,i,k); state = states[d]
                    state["pair"] = best_update(state["pair"],c,m,meta)
                    if 2*g > cap and state["box"] is None:
                        state["box"] = meta
                    if c > 0:
                        add_pair(state["all"],a,b,z,c,i,k)
                        key = (min(a,b),max(a,b))
                        if key not in state["labels"]:
                            state["labels"][key] = accumulator("positive_pairs_target_"+str(key))
                        add_pair(state["labels"][key],a,b,z,c,i,k)
        for d,(name,g) in enumerate(DOMAINS):
            state = states[d]
            families = [state["all"]]+[state["labels"][k] for k in sorted(state["labels"])]
            for key in ("single","pair"):
                if state[key][2] is not None:
                    families.append(singleton(state[key][2],"max_cauchy_"+key))
            if state["box"] is not None:
                families.append(singleton(state["box"],"first_pair_box_contradiction"))
            best, contradiction = (0,1,None), None
            for acc in families:
                n,den,detail = witness(acc,head)
                if detail["box_infeasible"] and contradiction is None:
                    contradiction = detail
                if bounded(n*best[1]) > bounded(best[0]*den):
                    best = (n,den,detail)
            floor = (best[0] << 64)//(best[1]*SCALE2)
            sums[d] += floor; box_any[d] |= contradiction is not None
            emit({"kind":"slot_bound","slot":p,"domain":name,"margin":ratio(g,SCALE2),
                  "squared_lower":ratio(best[0],best[1]*SCALE2),"squared_lower_floor_Q64":str(floor),
                  "best_witness":best[2],"box_contradiction":contradiction,"family_count":len(families)})
    need(counts["single_constraints"] == 418171, "complete fixed legal constraints")
    return [{"domain":name,"box_infeasible":box_any[d],"squared_lower":ratio(sums[d],1 << 64),
        "affine_R8_excluded":box_any[d] or sums[d] > (64 << 64),
        "conditional_uniform_E_required":d == 2,"sum_floor_loss_less_than":["25",str(1 << 64)],
        "actual_F32_excluded":None,"complete":True} for d,(name,_g) in enumerate(DOMAINS)], counts

def tighten(kind, soft, hard):
    old = resource.getrlimit(kind)
    values = tuple(min(x,y) if y != resource.RLIM_INFINITY else x for x,y in zip((soft,hard),old))
    resource.setrlimit(kind,values)
    return list(values)

def alarm(_sig, _frame):
    raise TimeoutError("110-second outer publication alarm")

def write_output(fd, name, raw, cap):
    need(len(raw) <= cap, "output cap")
    out = os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
    with os.fdopen(out,"wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    child = os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
    with os.fdopen(child,"rb") as stream:
        saved = stream.read(cap+1)
    need(saved == raw, "complete output readback")
    OUTPUTS[name] = {"bytes":len(raw),"sha256":sha(raw)}

def encoded(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def main():
    need(sys.version_info[:3] == (3,12,3) and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and not sys.flags.optimize, "fixed isolated stdlib CPython")
    need(len(sys.argv) == 2 and sys.argv[0] == SOURCE and len(sys.argv[1]) == 64, "source binding")
    signal.signal(signal.SIGALRM,alarm); signal.setitimer(signal.ITIMER_REAL,110)
    limits = {"cpu":tighten(resource.RLIMIT_CPU,100,101),
        "address_space":tighten(resource.RLIMIT_AS,256 << 20,256 << 20),
        "single_file":tighten(resource.RLIMIT_FSIZE,OUTPUT_CAP,OUTPUT_CAP),
        "core":tighten(resource.RLIMIT_CORE,0,0)}
    base = open_dir("/home/qian-qi/HeptaRuntimeTasks")
    root = outfd = None
    try:
        source_name = SOURCE.rsplit("/",1)[1]
        size = os.stat(source_name,dir_fd=base,follow_symlinks=False).st_size
        need(size <= 65536, "source size")
        source_pin = {"bytes":size,"sha256":sys.argv[1]}
        read_file(base,source_name,source_pin)
        os.mkdir(OUT.rsplit("/",1)[1],mode=0o700,dir_fd=base)
        outfd = os.open(OUT.rsplit("/",1)[1],D,dir_fd=base)
        logfd = os.open("bounds.jsonl",os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=outfd)
        with os.fdopen(logfd,"w+b") as log:
            count, digest = 0, hashlib.sha256()
            def emit(obj):
                nonlocal count
                raw = encoded(obj)
                need(len(raw) <= 262144 and count+len(raw) <= OUTPUT_CAP-16384, "bounded report prefix")
                log.write(raw); log.flush(); digest.update(raw); count += len(raw)
            status = 2
            try:
                root = open_dir(TASK)
                data = {n:read_file(root,n,p) for n,p in PINS.items()}
                need(sum(map(len,data.values())) == 8041094, "fixed selected readset")
                heads,features,targets = prepare(data)
                emit({"kind":"input_observations","source_sha256":sys.argv[1],
                    "manifest_sha256":PINS["run_01/ARTIFACT_MANIFEST.json"]["sha256"],
                    "evidence":REPORT,"backend_conformance":None})
                summary,counts = scan(heads,features,targets,emit)
                for n,pin in PINS.items():
                    read_file(root,n,pin,False)
                read_file(base,source_name,source_pin,False)
                current_root = open_dir(TASK)
                try:
                    a,b = os.fstat(root),os.fstat(current_root)
                    need((a.st_dev,a.st_ino) == (b.st_dev,b.st_ino), "same absolute input root")
                finally:
                    os.close(current_root)
                REPORT.update(complete=True,profiles=summary,counts=counts,all_inputs_revalidated=True,
                    claim="necessary bounds only; no not-excluded result proves feasibility")
                status = 0
            except Exception as exc:
                REPORT.update(complete=False,error={"type":type(exc).__name__,"message":str(exc)[:1024]},
                    conclusion="unknown; partial exact bounds retained for independent review")
            final = encoded({"kind":"final","complete":REPORT["complete"],"profiles":REPORT.get("profiles"),
                "error":REPORT.get("error"),"visits":VISITS,"actual_F32_infeasibility":None})
            need(len(final) <= 16384 and count+len(final) <= OUTPUT_CAP, "reserved failure tail")
            log.write(final); log.flush(); os.fsync(log.fileno()); digest.update(final); count += len(final)
            log.seek(0); raw = log.read(OUTPUT_CAP+1)
            need(len(raw) == count and sha(raw) == digest.hexdigest(), "whole bounds readback")
            OUTPUTS["bounds.jsonl"] = {"bytes":count,"sha256":sha(raw)}
        write_output(outfd,"input_observations.json",encoded({"files":PINS,"observed_stat_strings":OBSERVED}),65536)
        REPORT.update(source_sha256=sys.argv[1],visits=VISITS,limits=limits,wall_seconds=time.monotonic()-T0,
            cpu_seconds=time.process_time()-C0,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            actual_F32_infeasibility=None,model_or_solver_executed=False,resource_snapshot_before_publication=True)
        write_output(outfd,"summary.json",encoded(REPORT),262144)
        write_output(outfd,"ARTIFACT_MANIFEST.json",encoded({"schema":"q2-fixed152-exact-bounds.v1",
            "complete":REPORT["complete"],"files":dict(OUTPUTS),"manifest_excludes_itself":True}),65536)
        print(json.dumps({"complete":REPORT["complete"],"files":OUTPUTS,"visits":VISITS}),flush=True)
        return status
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if root is not None: os.close(root)
        if outfd is not None: os.close(outfd)
        os.close(base)

if __name__ == "__main__":
    raise SystemExit(main())
