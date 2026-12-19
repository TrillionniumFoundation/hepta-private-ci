#!/usr/bin/env python3
"""Pinned Q3 saved-tree affine reference; no archived source or model execution."""
import zipfile
import hashlib
import json
from fractions import Fraction as F

ZIP_BYTES = 28672408
ZIP_SHA = "2a06e048ebf102e8e2687eff79dee5c80e7cab041aff2fa475ff2b02b4c9f4ac"
OUTER = "ARTIFACT_MANIFEST.json"
OUTER_BYTES = 17128
OUTER_SHA = "5154238070f4d852691fb9976aed8045073f94b9ba2ea6314a66c92d8dd0bdca"
ACCEPTED = "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
PROPOSAL = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
PREFIX = "calculation/"
COHORTS = ("reference/baseline_train", "candidate_train", "reference/baseline_eval", "retained_eval")
TRAIN = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
EVAL = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21", "P04_26", "P07_18")
MODES = ("text", "image", "audio", "video")
PROFILES = ((0, F(0)), (0, F(1, 4)), (1, F(0)), (1, F(1, 4)))
Q, BITS, WORK_CAP = 1 << 32, 4096, 2000000
OUTPUT_CAP, RESERVE, MEMBER_CAP = 8 << 20, 8192, 4 << 20
COUNTERS = {"checks": 0, "fraction_results": 0, "trees": 0, "tree_profiles": 0, "steps": 0}
TREE_PINS = {
    "calculation/candidate_train/tree_00.json": (100251, "89e2e143181080de10668ccbe45e0a60df271aceea6cac4da1b74c18d1fa8a9b"),
    "calculation/candidate_train/tree_01.json": (100313, "c6fd898fbafc75cd8366e26e94a629df3187f0ec59df1378407844bc82031281"),
    "calculation/candidate_train/tree_02.json": (100339, "090358efcf791b763929c7bdf09c42b4d0c2c5ea7d15dbd153171d1843ffa2f8"),
    "calculation/candidate_train/tree_03.json": (100318, "638fc2bf9bfa83c107222f4650340c42cd947a82a3570f4aa0510712a1b11635"),
    "calculation/candidate_train/tree_04.json": (100449, "07ebc5576279100793bd3eb40af5a8ef758220349426bca0f88b22b2fb922604"),
    "calculation/candidate_train/tree_05.json": (100451, "e657fc7e8436a0162cfb1b2259d2616bbf6a4a4d623f8e07d1dc90abbb7ebda8"),
    "calculation/candidate_train/tree_06.json": (100491, "79e66788f5549442ea6036a0c1fd0989956a34eb35094d5953dfeb274e34e560"),
    "calculation/candidate_train/tree_07.json": (100211, "d1b38450a14cab60452f8dab9b4473ae9c32ce631bcbba4e35123d2a6680eaa8"),
    "calculation/reference/baseline_eval/tree_00.json": (71379, "ab6da861b3b37722613facb916d131026419ac5c91405cf0e83ada3fbb116b10"),
    "calculation/reference/baseline_eval/tree_01.json": (71559, "3a0ac16729bbce03b4d3ff49fd0ed6371c5dd7362266a5552d1f6a808ad33487"),
    "calculation/reference/baseline_eval/tree_02.json": (71274, "e70969df8f7305fab4e9eb04a463378ce429384a3399977d4d70537a454b1d9e"),
    "calculation/reference/baseline_eval/tree_03.json": (71584, "32dd63654eeb95c0efd29a4e892737ae4f997a6cc15b08c0c1d022df0309b01e"),
    "calculation/reference/baseline_eval/tree_04.json": (71321, "376ceadb6b40e9e9c297e8b4857cc22d4cdc9a85bf1bd3c418ab6f86776cf3a2"),
    "calculation/reference/baseline_eval/tree_05.json": (71528, "e8f9dedf899693182673a2df17964fcafcc83afa424571fb32a9ef7fb71cfa31"),
    "calculation/reference/baseline_eval/tree_06.json": (71525, "38368e868db93e48fe3722fa6221c8f782a730c8d5a6fde0cd994573186424b7"),
    "calculation/reference/baseline_eval/tree_07.json": (71409, "077a041953dada8a2306c4286e52edd924033a0793fd5cdcd8fac2ac44468080"),
    "calculation/reference/baseline_train/tree_00.json": (71420, "a14e05473e0608bef2d0a8962622ddb8980962d571aac5845e8b9d2f104a9033"),
    "calculation/reference/baseline_train/tree_01.json": (71388, "e2da1c5eba11dbfc9326954b316c71ebc6d6cd0a0e9e3d575fc71e918450fb84"),
    "calculation/reference/baseline_train/tree_02.json": (71376, "59a61092f6ef8f73665d12f4f9856bd06b3279c0085b1d4c9c441076cb50eb4a"),
    "calculation/reference/baseline_train/tree_03.json": (71592, "d32f761a8f213f88411bd3f37e0eebeeb100e4b315dd95e3e05acf1bcf7926f3"),
    "calculation/reference/baseline_train/tree_04.json": (71387, "8acf76363ca6ff8c1b0e770c5ae7324293ac63020183290460cb946f5c2c111b"),
    "calculation/reference/baseline_train/tree_05.json": (71493, "436ff635475c072956cf4ec79ff908b4e5d40434de55e16f291101a005835f61"),
    "calculation/reference/baseline_train/tree_06.json": (71398, "5dfdb51def4a904f6df0d6e5ca63743252d8799f3ed225c14a9332189beec386"),
    "calculation/reference/baseline_train/tree_07.json": (71506, "b357e69f3f416c6f184f9901408c9e9db3bd5afc1e7a1256253787cf5f959aaf"),
    "calculation/retained_eval/tree_00.json": (100790, "595698b894756a6937ea6519ae1e24cb424f9c22b5f5bc13b0be70a7681bdddb"),
    "calculation/retained_eval/tree_01.json": (100341, "5a7452e61825b8d89a9346de3c5b02bcafa68d9f3ecbcbac224e9afea38072b7"),
    "calculation/retained_eval/tree_02.json": (100347, "e586a4d1d305fb80bd3dd9edec2a6b511413052dad4da500a16aa37719853dba"),
    "calculation/retained_eval/tree_03.json": (100319, "fa9f1f2442a9172a4193ba8e923f41085ec2998d033d299d01ecc2a54424b2a6"),
    "calculation/retained_eval/tree_04.json": (100265, "bf20b8dd70d787a4c3c55bd29dc2fe9c2c02c4a38e1866dcc01d77b4048da5f0"),
    "calculation/retained_eval/tree_05.json": (100269, "723048028079f92734585c5870d81af9e1eca02087257f22af4a1238361cc801"),
    "calculation/retained_eval/tree_06.json": (100453, "f2a698dd1ce2c80d2fc62d12b96cc95e92367945fee7096d741370c70c96df27"),
    "calculation/retained_eval/tree_07.json": (100483, "6baf93641e31534e73c851782fe80a6f228d937e46fceac147b7479be0a5b9d9"),
}


def need(condition, message):
    COUNTERS["checks"] += 1
    if not condition:
        raise ValueError(message)


def integer(value, low, high):
    need(type(value) is int and low <= value <= high, "integer domain")
    return value


def bounded(q):
    COUNTERS["fraction_results"] += 1
    need(type(q) is F and q.numerator.bit_length() <= BITS
         and q.denominator.bit_length() <= BITS, "retained Fraction exceeds 4096 bits")
    need(COUNTERS["fraction_results"] <= WORK_CAP, "Fraction work limit")
    return q


def add(x, y):
    return bounded(x + y)


def sub(x, y):
    return bounded(x - y)


def mul(x, y):
    return bounded(x * y)


def mean(xs):
    total = F(0)
    for x in xs:
        total = add(total, x)
    return bounded(total / len(xs))


def rational(pair):
    need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
         "saved rational pair")
    need(all(1 <= len(x) <= 1235 for x in pair), "rational decimal length")
    n, d = (int(x) for x in pair)
    need(str(n) == pair[0] and str(d) == pair[1] and d > 0, "canonical rational integers")
    q = bounded(F(n, d))
    need(q.numerator == n and q.denominator == d, "reduced saved rational")
    return q


def packed(q):
    bounded(q)
    return [str(q.numerator), str(q.denominator)]


def interval(q):
    bounded(q)
    n, d = q.numerator * Q, q.denominator
    lo = n // d
    need(-(1 << 63) <= lo and lo + int(n % d != 0) < (1 << 63), "Q32 i64 endpoints")
    return (lo, lo + int(n % d != 0))


def contained(q, bounds):
    need(type(bounds) is tuple and len(bounds) == 2 and bounds[0] <= bounds[1],
         "ordered Q32 interval")
    need(F(bounds[0], Q) <= q <= F(bounds[1], Q), "true value must be enclosed")


def encoded_interval(bounds):
    return [str(bounds[0]), str(bounds[1])]


def exact_shape(value, expected):
    if type(value) is not type(expected):
        return False
    if type(expected) is list:
        return len(value) == len(expected) and all(exact_shape(a, b) for a, b in zip(value, expected))
    return value == expected


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def document(raw):
    def reject_constant(_):
        raise ValueError("nonfinite JSON token")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def hex_string(value, length=64):
    return type(value) is str and len(value) == length and all(c in "0123456789abcdef" for c in value)


def round_q32(q):
    n, d = q.numerator * Q, q.denominator
    whole, remainder = divmod(n, d)
    return whole + int(2 * remainder > d or (2 * remainder == d and whole % 2 != 0))


def validate_tree(t, cohort, index, files, public):
    expected_id = (TRAIN if cohort in COHORTS[:2] else EVAL)[index]
    memory = cohort in ("candidate_train", "retained_eval")
    schema = "neural-media-actual-tree-text-initial-memory-v1" if memory else "neural-media-actual-tree-completion-v1"
    need(type(t) is dict and t["schema"] == "neural-media-complete-tree-payload-v1"
         and t["source_record_schema"] == schema and t["video_id"] == expected_id,
         "actual Q3 W record schema, route and context")
    ps, ns, ls, bs = (t[k] for k in ("payloads", "policy_nodes", "leaves", "first_branches"))
    need(all(type(x) is list for x in (ps, ns, ls, bs))
         and [len(ps), len(ns), len(ls), len(bs)] == [76, 9, 73, 8], "complete H2 shape")
    need(t["all_canonical_paths_constructed"] is True and t["payloads_fully_saved"] is True
         and t["integer_total"] == 1024 and t["failure_probability_count"] == 0
         and exact_shape(t["failure_net_reward"], ["-1", "1"]), "complete original law")
    for name, value in (("actual_head_outputs", 76), ("actual_byte_decodes", 76),
                        ("policy_calls", 9), ("leaf_scores", 73), ("rng_calls", 0)):
        need(type(t[name]) is int and t[name] == value, "saved source counters")
    requested = t["requested_modalities"]
    need(exact_shape(requested, [True] * 4), "fixed Q3 all-modalities request mask")
    legal = [i for i, wanted in enumerate(requested) if wanted] + [4]
    need(exact_shape(t["root_legal_actions"], legal), "root legal menu")
    if memory:
        c = t["encoder_memory"]
        need(t["decoder_route"] == "text-initial-memory-v1" and hex_string(c["f32_hex"], 128)
             and c["f32_hex"] == ns[0]["state_f32_hex"]
             and hashlib.sha256(bytes.fromhex(c["f32_hex"])).hexdigest() == c["sha256"]
             and c["policy_reads_memory_as_extra_feature"] is False
             and t["memory_is_not_a_cached_head_or_payload"] is True
             and t["head_argument_is_before_innovation"] is True, "saved persistent c identity")
    qualities, offsets, cursor = [], [], 0
    for i, p in enumerate(ps):
        mode = i if i < 4 else ((i - 4) // 9 // 2 if (i - 4) % 9 == 0 else ((i - 4) % 9 - 1) // 2)
        need(p["mode"] == MODES[mode] and p["structural_complete"] is True
             and p["decoded_valid"] is True and hex_string(p["sha256"])
             and hex_string(p["head_f32_sha256"]) and hex_string(p["feedback_f64_hex"], 256),
             "saved complete payload metadata")
        if memory:
            node = 0 if i < 4 or (i - 4) % 9 == 0 else 1 + (i - 4) // 9
            public_h = ns[node]["state_f32_hex"]
            need(p["emission_public_state_f32_hex"] == public_h
                 and p["model_head_argument_state_f32_hex"] == (c["f32_hex"] if mode == 0 else public_h)
                 and p["text_uses_encoder_memory"] is (mode == 0), "saved pre-innovation head route")
        quality = rational(p["quality"])
        need(0 <= quality <= 1, "payload quality in unit interval")
        qualities.append(quality)
        offsets.append(cursor)
        cursor += integer(p["bytes"], 0, 32768)
    legacy = "train_initial" if cohort == COHORTS[0] else "eval_initial"
    bundle_cohort = cohort if memory else "generator_joint_gated/" + legacy
    storage, bundle_name = t["payload_storage"], bundle_cohort + f"/tree_{index:02d}.payloads.bin"
    bundle = storage["bundle"]
    need(storage["schema"] == "concatenated-codec-bytes.v1" and storage["count"] == 76
         and storage["deduplicated"] is False and exact_shape(storage["offsets"], offsets)
         and bundle["name"] == bundle_name and bundle["bytes"] == cursor
         and hex_string(bundle["sha256"]), "pinned original bundle metadata; no codec replay")
    if memory:
        need(files[PREFIX + bundle_name] == {"bytes": cursor, "sha256": bundle["sha256"]},
             "new Q3 bundle is in this archive")
    else:
        need(PREFIX + bundle_name not in files, "old Q1 bundle is external; metadata fixed by original tree SHA")
    counts = []
    for i, node in enumerate(ns):
        if memory:
            need(node["encoder_memory_f32_sha256"] == t["encoder_memory"]["sha256"], "node memory identity")
        c = node["integer_counts"]
        need(type(c) is list and len(c) == 5 and sum(integer(x, 0, 16) for x in c) == 16,
             "integer policy denominator")
        need(all((c[a] >= 1 if a in legal else c[a] == 0) for a in range(5))
             and exact_shape(node["legal_actions"], legal)
             and exact_shape(node["completed_modalities"], [True] * 4)
             and type(node["remaining_refines"]) is int and node["remaining_refines"] == (2 if i == 0 else 1),
             "saved legal support and remaining budget")
        need(hex_string(node["state_f32_hex"], 128) and hex_string(node["policy_f32_hex"], 40)
             and hex_string(node["public_history_sha256"]), "saved public actor words")
        pp = node["normalized_represented_probabilities"]
        need(type(pp) is list and len(pp) == 5, "saved represented probability shape")
        pp = [rational(v) for v in pp]
        need(mean(pp) == F(1, 5) and all((pp[a] > 0 if a in legal else pp[a] == 0) for a in range(5)),
             "normalized represented probabilities")
        signature = (node["state_f32_hex"], node["policy_f32_hex"], tuple(c),
                     tuple(legal), node["remaining_refines"], tuple(pp))
        key = node["public_history_sha256"]
        need(public.setdefault(key, signature) == signature, "same public history same saved actor")
        counts.append(c)
    need(t["initial_public_sha256"] == ns[0]["public_history_sha256"], "initial history binding")
    specs = [(0, ["STOP"], [0, 1, 2, 3], 64 * counts[0][4])]
    for j, branch in enumerate(bs):
        a, sigma, stop = j // 2, (-1 if j % 2 == 0 else 1), 1 + 9 * j
        refine = [[stop + 1 + 2 * b, stop + 2 + 2 * b] for b in range(4)]
        need(type(branch["first_action"]) is int and branch["first_action"] == a
             and branch["public_key"] == ns[j + 1]["public_history_sha256"]
             and exact_shape(branch["legal_actions"], legal)
             and type(branch["stop_leaf"]) is int and branch["stop_leaf"] == stop
             and exact_shape(branch["refine_leaves"], refine), "first branch source order")
        current = [0, 1, 2, 3]
        current[a] = 4 + 9 * j
        specs.append((1, [a, sigma, "STOP"], current, 2 * counts[0][a] * counts[j + 1][4]))
        for b in range(4):
            for sign_index, tau in enumerate((-1, 1)):
                terminal = list(current)
                terminal[b] = 5 + 9 * j + 2 * b + sign_index
                specs.append((2, [a, sigma, b, tau], terminal, counts[0][a] * counts[j + 1][b]))
    gs, expected_reward = [], F(0)
    for leaf, (depth, path, ids, count) in zip(ls, specs):
        need(type(leaf["depth"]) is int and leaf["depth"] == depth and exact_shape(leaf["path"], path)
             and exact_shape(leaf["payload_ids"], ids) and type(leaf["count"]) is int
             and leaf["count"] == count and leaf["structural_complete"] is True
             and leaf["terminal_status"] == "complete", "all canonical leaf bindings; no FAIL substitution")
        qs = [qualities[i] for i in ids]
        g = add(mul(mean(qs), F(1, 2)), mul(min(qs), F(1, 2)))
        fee, reward = F((10, 15, 19)[depth], 64), rational(leaf["reward"])
        need(rational(leaf["quality"]) == g and rational(leaf["fee"]) == fee
             and reward == sub(g, fee), "joint quality and exact original fee/reward")
        need(type(leaf["reward_q32_raw"]) is int and leaf["reward_q32_raw"] == round_q32(reward),
             "original nearest-even Q32 reward")
        gs.append(g)
        expected_reward = add(expected_reward, mul(F(count, 1024), reward))
    need(len(specs) == 73 and sum(x["count"] for x in ls) == 1024, "full physical mass")
    COUNTERS["trees"] += 1
    return {"g": gs, "counts": counts, "expected_reward": expected_reward,
            "nodes": ns, "video_id": expected_id}


def outward(lo, hi):
    need(lo <= hi, "ordered exact interval")
    return (interval(lo)[0], interval(hi)[1])


def actor_mix(counts, values):
    truth, lo, hi = F(0), F(0), F(0)
    for c, (v, iv) in zip(counts, values):
        p = F(c, 16)
        truth = add(truth, mul(p, v))
        lo = add(lo, mul(p, F(iv[0], Q)))
        hi = add(hi, mul(p, F(iv[1], Q)))
    iv = outward(lo, hi)
    contained(truth, iv)
    return truth, iv


def generation(neg, pos, fee, beta, kappa, label, sink):
    dt, w, discount = F(1, 64), F(1, 8), F(64, 64 + beta)
    ell_m, ell_p = sub(F(1), mul(kappa, w)), add(F(1), mul(kappa, w))
    xm, xp = sub(neg[0], fee), sub(pos[0], fee)
    z = mul(F(4), sub(xp, xm))
    central = mean([xm, xp])
    numerator = mean([mul(ell_m, xm), mul(ell_p, xp)])
    need(numerator == add(central, mul(mul(dt, kappa), z)), "affine yz identity")
    need(sub(sub(xm, central), mul(z, -w)) == 0
         and sub(sub(xp, central), mul(z, w)) == 0, "two-atom exact remainder")
    value = mul(discount, numerator)
    mlo, mhi = (sub(F(v, Q), fee) for v in neg[1])
    plo, phi = (sub(F(v, Q), fee) for v in pos[1])
    vlo = mul(discount, mean([mul(ell_m, mlo), mul(ell_p, plo)]))
    vhi = mul(discount, mean([mul(ell_m, mhi), mul(ell_p, phi)]))
    vi = outward(vlo, vhi)
    zi = outward(mul(F(4), sub(plo, mhi)), mul(F(4), sub(phi, mlo)))
    contained(value, vi)
    contained(z, zi)
    sink.emit({"kind": "generation_step", **label, "right_fee": packed(fee),
               "continuation_q32": [encoded_interval(neg[1]), encoded_interval(pos[1])],
               "xi": [packed(xm), packed(xp)], "U": packed(value), "Z": packed(z),
               "U_q32": encoded_interval(vi), "Z_q32": encoded_interval(zi),
               "exact_remainder_zero": True})
    COUNTERS["steps"] += 1
    return value, vi


def evaluate(t, cohort, index, profile, sink):
    beta, kappa = PROFILES[profile]
    gs, counts = t["g"], t["counts"]
    terminal = [(g, interval(g)) for g in gs]
    for v, iv in terminal:
        contained(v, iv)
    label = {"cohort": cohort, "tree_index": index, "profile": profile}
    next_values, before = [], COUNTERS["steps"]
    for j in range(8):
        stop, alternatives = 1 + 9 * j, []
        for b in range(4):
            alternatives.append(generation(terminal[stop + 1 + 2 * b], terminal[stop + 2 + 2 * b],
                F(4, 64), beta, kappa, {**label, "node": j + 1, "action": b}, sink))
        next_values.append(actor_mix(counts[j + 1], alternatives + [terminal[stop]]))
    alternatives = []
    for a in range(4):
        alternatives.append(generation(next_values[2 * a], next_values[2 * a + 1],
            F(5, 64), beta, kappa, {**label, "node": 0, "action": a}, sink))
    value, iv = actor_mix(counts[0], alternatives + [terminal[0]])
    value, iv = sub(value, F(10, 64)), (iv[0] - 10 * Q // 64, iv[1] - 10 * Q // 64)
    contained(value, iv)
    need(COUNTERS["steps"] - before == 36, "exactly 36 conditional steps")
    if profile == 0:
        need(value == t["expected_reward"], "zero profile exactly original full-law E[R]")
    COUNTERS["tree_profiles"] += 1
    sink.emit({"kind": "tree_profile", **label, "video_id": t["video_id"],
               "value": packed(value), "value_q32": encoded_interval(iv),
               "original_unquantized_expected_reward": packed(t["expected_reward"]),
               "zero_profile_exact_check": True if profile == 0 else None})
    return value, iv


class Sink:
    def __init__(self, stream):
        self.stream, self.total, self.digest = stream, 0, hashlib.sha256()

    def emit(self, row, final=False):
        raw = (json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        need(len(raw) <= 65536 and self.total + len(raw) <= OUTPUT_CAP - (0 if final else RESERVE),
             "bounded output; completed rows remain a failure prefix")
        need(self.stream.write(raw) == len(raw), "complete output write")
        self.stream.flush()
        self.total += len(raw)
        self.digest.update(raw)


def hash_file(stream, size):
    stream.seek(0, 2)
    need(stream.tell() == size, "pinned file size")
    stream.seek(0)
    h, count = hashlib.sha256(), 0
    while True:
        raw = stream.read(65536)
        if not raw:
            break
        count += len(raw)
        need(count <= size, "read bound")
        h.update(raw)
    need(count == size, "complete file read")
    return h.hexdigest()


def read_member(zf, name, size, digest):
    integer(size, 0, MEMBER_CAP)
    info = zf.getinfo(name)
    need(info.file_size == size and not info.is_dir() and not info.flag_bits & 1, "ZIP member shape")
    with zf.open(info, "r") as stream:
        raw = stream.read(size + 1)
        need(len(raw) == size and stream.read(1) == b"", "complete bounded ZIP member")
    need(hashlib.sha256(raw).hexdigest() == digest, "original member SHA256")
    return document(raw)


def inventory(zf):
    infos = zf.infolist()
    names = [i.filename for i in infos]
    need(len(names) == len(set(names)) == 124, "exact ZIP inventory without duplicate names")
    manifest = read_member(zf, OUTER, OUTER_BYTES, OUTER_SHA)
    need(set(manifest) == {"schema", "files", "manifest_excludes_itself", "external_input_and_source_originals_excluded"}
         and manifest["schema"] == "hepta.neural-media.encoder-memory-q3.parent-artifacts.v1"
         and manifest["manifest_excludes_itself"] is True
         and manifest["external_input_and_source_originals_excluded"] is True, "actual outer manifest")
    files = manifest["files"]
    need(type(files) is dict and len(files) == 123 and set(names) == set(files) | {OUTER}, "outer exact file set")
    for name, item in files.items():
        need(type(name) is str and not name.startswith("/") and "\\" not in name
             and all(p not in ("", ".", "..") for p in name.split("/")), "relative original name")
        need(type(item) is dict and set(item) == {"bytes", "sha256"} and hex_string(item["sha256"]),
             "original member identity")
        integer(item["bytes"], 0, MEMBER_CAP)
        need(zf.getinfo(name).file_size == item["bytes"] and not zf.getinfo(name).is_dir(), "directory size pin")
    need(sum(item["bytes"] for item in files.values()) + OUTER_BYTES == 28652308, "raw inventory bytes")
    for name, (size, digest) in TREE_PINS.items():
        need(files[name] == {"bytes": size, "sha256": digest}, "all 32 frozen tree pins")
    return files


def run(zf, files, sink):
    v = read_member(zf, PREFIX + "verification.json", 83203,
                    "a36f3e2fb9e0c89ba2ce0ec5ec4e300c80942702b723a04c96c4ef968887f82e")
    d = read_member(zf, PREFIX + "decision.json", 3845,
                    "e855c2a3534a97182e26f3d78e9f5cd9ba8686b9943296c9b3ab3569a77fa021")
    f = read_member(zf, PREFIX + "functional_models.json", 2565,
                    "88f477ffd3157709d4c550ef8792f09ce23a88bfe1063a4431e274023db0dd03")
    need(v["completed"] is True and v["actual_tree_count"] == 16 and v["cached_tree_records_reused"] == 24
         and v["decision"] == d and d["schema"] == "encoder-memory-q3-decision.v1"
         and d["committed"] is True and d["old_checkpoint_sha256"] == ACCEPTED
         and d["seed_checkpoint_sha256"] == d["proposed_checkpoint_sha256"]
         == d["retained_checkpoint_sha256"] == PROPOSAL, "original Q3 COMMIT; no new acceptance")
    need(f["accepted"] == d["old_functional_model"] == v["functional_models"]["accepted"]
         and f["candidate"] == f["retained"] == d["retained_functional_model"]
         == d["proposed_functional_model"] == v["functional_models"]["candidate"]
         and f["accepted"]["identity_sha256"] == "11326eb1873725c2bdff2df6990e4b23c34a7492c22e497c8d0cf354b673a086"
         and f["candidate"]["identity_sha256"] == "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664",
         "pinned route-model identities; full environment remains outside this identifier")
    need(v["source_sha256"] == {
        "empirical_entropic_interval.py": "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
        "neural_media_codecs.py": "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36",
        "neural_media_model.py": "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8",
        "neural_media_tree.py": "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d",
        "neural_media_worker.py": "b4d6d2da046dd36c3c6870b910f07d6b01f9d7f4734ed5b797fc4fd4343037d2"},
        "saved five-source binding; no source import")
    need(v["final_checkpoint"]["sha256"] == PROPOSAL and d["retained_text_memory_route"] is True
         and v["evaluation"]["used_for_selection"] is False, "retained memory route; retrospective dev evaluation")
    sink.emit({"kind": "saved_decision_metadata", "committed": True, "train_gate": d["gate"],
               "train_content_gate": d["content_gate"], "dev_evaluation_original": v["evaluation"],
               "native_rust_replayed": False, "acceptance_recomputed": False})
    need(mean([F(-1, 8), F(1, 8)]) == 0 and mean([F(1, 64), F(1, 64)]) == F(1, 64),
         "declared innovation mean and covariance")
    totals = {}
    for cohort in COHORTS:
        public, values = {}, [[] for _ in PROFILES]
        for i in range(8):
            name = PREFIX + cohort + f"/tree_{i:02d}.json"
            size, digest = TREE_PINS[name]
            tree = validate_tree(read_member(zf, name, size, digest), cohort, i, files, public)
            sink.emit({"kind": "tree_input", "cohort": cohort, "tree_index": i, "name": name,
                       "bytes": size, "sha256": digest, "video_id": tree["video_id"]})
            for profile in range(4):
                result = evaluate(tree, cohort, i, profile, sink)
                values[profile].append(result)
        for profile in range(4):
            value, iv = actor_mix([2] * 8, values[profile])
            totals[cohort, profile] = value, iv
            sink.emit({"kind": "cohort_mean", "cohort": cohort, "profile": profile,
                       "value": packed(value), "value_q32": encoded_interval(iv), "contexts": 8})
    for split, before, after in (("train", COHORTS[0], COHORTS[1]), ("dev_eval", COHORTS[2], COHORTS[3])):
        for profile in range(4):
            old, new = totals[before, profile], totals[after, profile]
            delta, iv = sub(new[0], old[0]), (new[1][0] - old[1][1], new[1][1] - old[1][0])
            contained(delta, iv)
            sink.emit({"kind": "cohort_difference", "split": split, "profile": profile, "value": packed(delta),
                       "value_q32": encoded_interval(iv), "changes_old_acceptance": False})
    need(COUNTERS["trees"] == 32 and COUNTERS["tree_profiles"] == 128 and COUNTERS["steps"] == 4608,
         "complete fixed diagnostic cardinality")


def main(request):
    need(type(request) is dict and set(request) == {"zip", "output", "source_sha256"}
         and all(type(v) is str for v in request.values()) and hex_string(request["source_sha256"])
         and request["zip"].startswith("/") and request["output"].startswith("/"), "fixed three-field I/O request")
    with open(__file__, "rb") as stream:
        source = stream.read(65537)
    need(len(source) <= 65536 and hashlib.sha256(source).hexdigest() == request["source_sha256"], "source binding")
    failed = False
    with open(request["output"], "xb") as stream:
        sink = Sink(stream)
        try:
            sink.emit({"kind": "header", "schema": "q3.saved-h2.affine-yz.reference.v1",
                       "source_sha256": request["source_sha256"], "zip_sha256": ZIP_SHA,
                       "outer_sha256": OUTER_SHA, "dt_seconds": ["1", "64"], "duration_micros": 15625,
                       "profiles": [{"beta": b, "kappa": packed(k)} for b, k in PROFILES],
                       "draft_kappa_4_rejected_before_execution": True,
                       "native_rust_executed": False, "model_executed": False,
                       "payload_codec_rescored": False, "authority": "DENY_ALL"})
            with open(request["zip"], "rb") as original:
                need(hash_file(original, ZIP_BYTES) == ZIP_SHA, "complete original ZIP SHA before")
                with zipfile.ZipFile(original, "r") as zf:
                    files = inventory(zf)
                    run(zf, files, sink)
                need(hash_file(original, ZIP_BYTES) == ZIP_SHA, "complete original ZIP SHA after")
            sink.emit({"kind": "final", "passed": True, "counts_before_final_write": dict(COUNTERS),
                       "output_bytes_before_final": sink.total,
                       "continuous_model_error": None, "critic_error": None, "owner_evidence_error": None,
                       "train_and_dev_differences_preserved": True, "new_acceptance_decision": None}, final=True)
        except Exception as error:
            failed = True
            sink.emit({"kind": "final", "passed": False, "partial_prefix_only": True,
                       "error_type": type(error).__name__, "error": str(error)[:1024],
                       "counts_before_failure_write": dict(COUNTERS)}, final=True)
    with open(request["output"], "rb") as result:
        need(hash_file(result, sink.total) == sink.digest.hexdigest(), "complete output readback")
    print(json.dumps({"passed": not failed, "output_bytes": sink.total,
                      "output_sha256": sink.digest.hexdigest()}, sort_keys=True))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    request_bytes = open(0, "rb", closefd=False).read(4097)
    need(len(request_bytes) <= 4096, "bounded input request")
    main(document(request_bytes))
