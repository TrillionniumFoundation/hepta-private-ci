"""Independent exact-rational reception of saved full-theta outputs. No model/producer imports."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction as F

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
ACTUAL = BASE / "full_theta_recursive_actual_v1/actual_one"
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
ARMS = (("mean", "mean"), ("ndu", "implicit_cubic_q8over9"))
SPLITS = ("train", "eval")
MODES, EXTENSIONS = ("text", "image", "audio", "video"), ("txt", "png", "wav", "avi")
Q32, FINE_N, GRID = 1 << 32, 1 << 60, 1 << 80
CHECKS = 0
BYTES_READ = 0
WORK = {"hot_trees": 0, "policy_nodes": 0, "quality_rows": 0, "local_certificates": 0,
        "implicit_certificates": 0, "endpoint_polynomial_evaluations": 0,
        "legacy_inputs_bound": 0, "legacy_exp_log_recomputations": 0}
START_CPU, START_WALL = time.process_time(), time.monotonic()


def budget():
    if time.process_time() - START_CPU > 90 or time.monotonic() - START_WALL > 150:
        raise RuntimeError("fixed independent rational reception time exceeded")
    if CHECKS > 4000000 or BYTES_READ > 512 << 20:
        raise RuntimeError("fixed independent rational reception menu exceeded")


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        budget()
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(items):
    result = {}
    for key, value in items:
        need(key not in result, "no duplicate JSON key")
        result[key] = value
    return result


def reject(value):
    raise ValueError("nonfinite JSON literal " + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def canonical(obj, newline=True):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")
    return raw + b"\n" if newline else raw


def read(path, pin=None, cap=8 << 20):
    global BYTES_READ
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and 0 <= before.st_size <= cap, "bounded ordinary input")
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    after = path.lstat()
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) and len(raw) == before.st_size, "stable full input bytes")
    BYTES_READ += len(raw)
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "fixed full-byte identity: " + str(path))
    budget()
    return raw


def integer(token):
    need(type(token) is str and 1 <= len(token) <= 4096, "bounded rational integer token")
    value = int(token)
    need(str(value) == token, "canonical rational integer spelling")
    return value


def rat(value):
    need(type(value) is list and len(value) == 2, "rational pair")
    n, d = integer(value[0]), integer(value[1])
    need(d > 0, "positive rational denominator")
    answer = F(n, d)
    need(pair(answer) == value, "reduced rational pair")
    return answer


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def interval_pair(interval):
    return [pair(interval[0]), pair(interval[1])]


def read_interval(value):
    need(type(value) is list and len(value) == 2, "two rational endpoints")
    lo, hi = rat(value[0]), rat(value[1])
    need(lo <= hi, "ordered exact endpoints")
    return lo, hi


def pub(key):
    digest = hashlib.sha256()
    for item in key:
        data = bytes([item]) if type(item) is int else item
        need(type(data) is bytes, "literal public-history component")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def rne(value):
    q, remainder = divmod(value.numerator, value.denominator)
    twice = 2 * remainder
    return q + int(twice > value.denominator or (twice == value.denominator and q & 1))


def apportion(probabilities, units, eligible):
    quotas = [units * value for value in probabilities]
    assigned = [value.numerator // value.denominator for value in quotas]
    remainder = units - sum(assigned)
    need(0 <= remainder < len(eligible), "fixed largest-remainder residual")
    order = sorted(eligible, key=lambda j: (assigned[j] - quotas[j], j))
    for j in order[:remainder]:
        assigned[j] += 1
    need(sum(assigned) == units, "complete integer apportionment")
    return assigned


def policy_laws(nodes):
    need(len(nodes) == 9, "all original actor nodes")
    laws = {name: [] for name in LAWS}
    audit, all_five = [], True
    for index, node in enumerate(nodes):
        WORK["policy_nodes"] += 1
        raw = bytes.fromhex(node["policy_f32_hex"])
        need(len(raw) == 20 and raw.hex() == node["policy_f32_hex"], "five canonical actual F32 words")
        values = struct.unpack("<5f", raw)
        need(all(math.isfinite(v) and v > 0 for v in values), "positive finite actual policy probabilities")
        eligible = node["legal_actions"]
        need(type(eligible) is list and eligible == sorted(set(eligible)) and eligible
             and all(type(j) is int and 0 <= j < 5 for j in eligible), "original legal action menu")
        exact = [F.from_float(v) for v in values]
        total = sum(exact[j] for j in eligible)
        p = [exact[j] / total if j in eligible else F(0) for j in range(5)]
        need([pair(v) for v in p] == node["normalized_represented_probabilities"], "independent F32 normalization")
        counts = apportion(p, 16 - len(eligible), eligible)
        counts = [n + int(j in eligible) for j, n in enumerate(counts)]
        need(counts == node["integer_counts"] and sum(counts) == 16, "independent original Hamilton16")
        laws["legacy_hamilton16"].append([F(n, 16) for n in counts])
        record = {"node": index, "policy_f32_hex": raw.hex(), "legal_actions": eligible,
                  "normalized_probability": [pair(v) for v in p], "Hamilton16_counts": counts, "fine64": None}
        if eligible == list(range(5)):
            continuous = [F(1, 16) + F(11, 16) * v for v in p]
            latent = apportion(p, FINE_N, list(range(5)))
            fine = [F(FINE_N + 11 * n, 1 << 64) for n in latent]
            tv = sum(abs(a - b) for a, b in zip(continuous, fine)) / 2
            need(sum(continuous) == sum(fine) == 1 and min(continuous + fine) >= F(1, 16)
                 and tv <= F(33, 40 * FINE_N), "original floor mixture and exact fine64 TV bound")
            laws["continuous_q"].append(continuous)
            laws["fine64_q"].append(fine)
            record["fine64"] = {"latent_weights": [str(n) for n in latent],
                                "action_numerators": [str(FINE_N + 11 * n) for n in latent],
                                "denominator": str(1 << 64), "TV_from_continuous": pair(tv)}
        else:
            all_five = False
        audit.append(record)
    if not all_five:
        laws["continuous_q"] = laws["fine64_q"] = None
    leaf_laws = {}
    for law, rows in laws.items():
        if rows is None:
            leaf_laws[law] = None
            continue
        weights = [rows[0][4]]
        for branch in range(8):
            reach = rows[0][branch // 2] / 2
            weights.append(reach * rows[branch + 1][4])
            for mode in range(4):
                weights.extend([reach * rows[branch + 1][mode] / 2] * 2)
        need(len(weights) == 73 and min(weights) >= 0 and sum(weights) == 1, "complete canonical physical leaf law")
        leaf_laws[law] = weights
    return leaf_laws, audit


def tree_snapshot(raw, packet, checkpoint_sha):
    expected_id = packet["video_id"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.infolist()) == 78 and len(set(archive.namelist())) == 78, "complete original actual ZIP")
        need(all(i.compress_type == zipfile.ZIP_STORED and i.file_size == i.compress_size <= 8 << 20
                 for i in archive.infolist()), "bounded stored actual members")
        record = parse(archive.read("TREE.json"))
        calls = parse(archive.read("CALLS.json"))
        payloads, nodes, source_leaves, branches = [record[k] for k in
                                                  ("payloads", "policy_nodes", "leaves", "first_branches")]
        need((len(payloads), len(nodes), len(source_leaves), len(branches)) == (76, 9, 73, 8), "complete original tree")
        names = ["TREE.json", "CALLS.json"] + [f"media/{i:03d}.{EXTENSIONS[MODES.index(p['mode'])]}"
                                                for i, p in enumerate(payloads)]
        need(archive.namelist() == names, "exact original member ordering")
        media = [archive.read(name) for name in names[2:]]
    need(record["video_id"] == expected_id and record["checkpoint_sha256"] == checkpoint_sha
         and record["decoder_route"] == "text-initial-memory-v1"
         and record["requested_modalities"] == [True] * 4
         and record["inputs_sha256"] == [x["sha256"] for x in packet["inputs"]]
         and record["targets_sha256"] == [x["sha256"] for x in packet["targets"]],
         "actual fixed context, bank target/input pins and full checkpoint")
    need(record["payloads_fully_saved"] is True and record["all_raw_head_tensors_saved"] is False,
         "complete media, head values remain unavailable")
    for i, (saved, data) in enumerate(zip(payloads, media)):
        need(saved["bytes"] == len(data) and saved["sha256"] == sha(data)
             and record["payload_storage"][i] == {"name": names[i + 2], "bytes": len(data), "sha256": sha(data)},
             "actual media bytes used in literal public grouping")
    first = calls["calls"][0]
    need(first["kind"] == "initial" and first["embedding_f32_sha256"] == packet["embedding"]["sha256"]
         and first["mask_f32_hex"] == struct.pack("<4f", *packet["mask"]).hex(), "original initial input observation")
    root = (bytes.fromhex(first["state_f32_hex"]), bytes.fromhex(first["mask_f32_hex"]))
    need(len(root[0]) == 64 and len(root[1]) == 16
         and nodes[0]["state_f32_hex"] == root[0].hex()
         and record["initial_public_sha256"] == nodes[0]["public_history_sha256"] == pub(root),
         "literal original root components and public commitment")
    laws, audit = policy_laws(nodes)
    leaves, domain, incomplete = [], [], []
    for i, saved in enumerate(source_leaves):
        ids = saved["payload_ids"]
        need(len(ids) == 4 and all(type(j) is int and 0 <= j < 76 for j in ids), "four saved leaf media indices")
        need([payloads[j]["mode"] for j in ids] == list(MODES), "each leaf has one payload per modality")
        physical_ids, physical_path = [0, 1, 2, 3], ["STOP"]
        if i:
            branch, local_index = divmod(i - 1, 9)
            action, innovation = branch // 2, (-1 if branch % 2 == 0 else 1)
            first_id = 4 + 9 * branch
            physical_ids[action] = first_id
            physical_path = [action, innovation, "STOP"]
            if local_index:
                second = (local_index - 1) // 2
                final_innovation = -1 if local_index % 2 else 1
                physical_ids[second] = first_id + local_index
                physical_path = [action, innovation, second, final_innovation]
        need(ids == physical_ids and saved["path"] == physical_path, "unchanged canonical physical leaf indices")
        quality = [rat(payloads[j]["quality"]) for j in ids]
        need(all(0 <= q <= 1 for q in quality), "recorded exact payload score domain")
        depth = 0 if i == 0 else 1 if (i - 1) % 9 == 0 else 2
        fee = (F(10, 64), F(15, 64), F(19, 64))[depth]
        joint = sum(quality) / 8 + min(quality) / 2
        complete = all(payloads[j]["structural_complete"] for j in ids)
        need(type(saved["structural_complete"]) is bool and saved["structural_complete"] is complete,
             "all requested saved payload completion")
        reward = joint - fee if complete else F(-1)
        q32 = rne(Q32 * reward)
        phi = F(q32, Q32)
        need(saved["depth"] == depth and rat(saved["quality"]) == joint and rat(saved["fee"]) == fee
             and rat(saved["reward"]) == reward and saved["reward_q32_raw"] == q32, "exact joint/payoff/fee/Q32 RNE")
        need(abs(phi - reward) <= F(1, 1 << 33), "original Q32 absolute error")
        need(type(saved["count"]) is int and laws["legacy_hamilton16"][i] == F(saved["count"], 1024),
             "saved integer physical leaf counts from actual policy words")
        expected_status = "complete" if complete else "horizon_failure" if depth == 2 else "illegal_stop"
        need(saved["terminal_status"] == expected_status, "canonical leaf terminal status")
        if not (0 <= reward <= 1 and 0 <= phi <= 1):
            domain.append({"leaf": i, "reward": pair(reward), "reward_q32_raw": q32,
                           "terminal_status": expected_status})
        if not complete:
            incomplete.append({"leaf": i, "terminal_status": expected_status})
        leaves.append({"phi": phi, "quality": quality, "reward": reward,
                       "count": saved["count"], "complete": complete})
    reduced_branches = []
    for n, branch in enumerate(branches):
        action, stop = n // 2, 1 + 9 * n
        need(branch["first_action"] == action and branch["stop_leaf"] == stop
             and branch["refine_leaves"] == [[stop + 1 + 2 * m, stop + 2 + 2 * m] for m in range(4)],
             "canonical observable branch indices")
        first_payload = source_leaves[stop]["payload_ids"][action]
        need(first_payload == 4 + 9 * n, "first actual emission position")
        key = root + (action, media[first_payload])
        need(branch["public_key"] == nodes[n + 1]["public_history_sha256"] == pub(key),
             "literal action and actual bytes define public child grouping")
        reduced_branches.append({"key": key, "indices": tuple(range(stop, stop + 9)), "node": nodes[n + 1]})
    WORK["hot_trees"] += 1
    return {"video_id": expected_id, "root": root, "root_node": nodes[0], "branches": reduced_branches,
            "laws": laws, "audit": audit, "leaves": leaves, "domain": domain, "incomplete": incomplete,
            "original_record": record}


def original_floors(bundle_raw, ids, declared):
    with zipfile.ZipFile(io.BytesIO(bundle_raw)) as archive:
        need(len(archive.infolist()) == 16 and len(set(archive.namelist())) == 16
             and sum(x.file_size for x in archive.infolist()) <= 4 << 20, "complete original bundle")
        raw = archive.read("mapping.json")
        need(sha(raw) == "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
             "original mapping pin, no new similar threshold definition")
        mapping = parse(raw)
        originals = [parse(archive.read(f"tree_{c:02d}.json")) for c in range(8)]
    need([r["video_id"] for r in originals] == ids and mapping["Q"] == Q32, "original threshold contexts and Q32")
    rows = [r for r in mapping["greater_equal_inequalities"] if r["kind"] == "quality"]
    need(len(rows) == 32 and {(r["context"], r["modality"]) for r in rows}
         == {(c, m) for c in range(8) for m in range(4)}, "complete exact original 32 coordinates")
    floors = [[None] * 4 for _ in range(8)]
    for row in rows:
        value = rat(row["rhs"])
        need(0 <= value <= 1, "original RHS domain")
        floors[row["context"]][row["modality"]] = value
    need(declared == {"context_ids": ids, "floors": [[pair(q) for q in row] for row in floors],
                      "mapping_sha256": sha(raw), "threshold_changes": False}, "original floors fully preserved")
    return floors, originals


def local_certificate(values, weights, profile, saved):
    WORK["local_certificates"] += 1
    need(WORK["local_certificates"] <= 4032, "original fixed local certificate menu")
    need(len(values) == len(weights) and values and all(0 <= v <= 1 for v in values)
         and all(w >= 0 for w in weights), "common [0,1] local invariant domain")
    total = sum(weights)
    need(total > 0, "positive conditional mass")
    mean = sum(w * v for w, v in zip(weights, values)) / total
    # Independently use the second raw moment, rather than the producer's central-sum expression.
    variance = sum(w * v * v for w, v in zip(weights, values)) / total - mean * mean
    need(profile in PROFILES, "original fixed profile")
    alpha = F(0) if profile == "mean" else F(1, 4)
    rhs = mean - alpha * variance
    need(0 <= variance <= F(1, 4) and 0 <= rhs <= 1 and 2 * alpha <= 1, "monotone local CE domain")
    lo, hi = read_interval(saved["value_interval"])
    if profile == "implicit_cubic_q8over9":
        WORK["implicit_certificates"] += 1
        need(WORK["implicit_certificates"] <= 1440 and 0 <= lo <= hi <= 1, "bounded original implicit certificates")
        need((lo * GRID).denominator == (hi * GRID).denominator == 1, "original Q80 endpoints")
        lower_poly, upper_poly = F(9, 8) * lo + lo ** 3 / 64, F(9, 8) * hi + hi ** 3 / 64
        WORK["endpoint_polynomial_evaluations"] += 2
        need(lower_poly <= rhs <= upper_poly, "saved endpoints enclose the unique increasing cubic inverse")
        need(hi == lo if lower_poly == rhs else hi == lo + F(1, GRID), "exact point or adjacent Q80 interval")
        inverse_record = {"grid_bits": 80, "comparisons": 80,
                          "lower_polynomial": pair(lower_poly), "upper_polynomial": pair(upper_poly)}
    else:
        need(lo == hi == rhs, "mean/MV exact value without root solver")
        inverse_record = None
    expected = {"weights": [pair(w) for w in weights], "values": [pair(v) for v in values],
                "normalizer": pair(total), "mean": pair(mean), "variance": pair(variance), "rhs": pair(rhs),
                "value_interval": interval_pair((lo, hi)), "inverse": inverse_record}
    need(saved == expected, "complete local certificate matches independently reconstructed inputs and arithmetic")
    return lo, hi


def recursive_certificate(cohort, law, profile, saved):
    failures = [{"context": c, **r} for c, tree in enumerate(cohort) for r in tree["domain"]]
    unsupported = [c for c, tree in enumerate(cohort) if tree["laws"][law] is None]
    if failures or unsupported:
        expected = {"available": False, "domain_failures": failures,
                    "unsupported_legal_menu_contexts": unsupported, "no_clipping_or_partial_average": True}
        need(saved == expected, "unavailable whole-law result retained without clipping")
        return expected
    classes = {}
    for c, tree in enumerate(cohort):
        classes.setdefault(tree["root"], []).append(c)
    need(saved["available"] is True and len(saved["root_public_classes"]) == len(classes),
         "complete actual observable root partition")
    root_records, global_lo, global_hi = [], F(0), F(0)
    for (root, members), record in zip(classes.items(), saved["root_public_classes"]):
        reference = cohort[members[0]]["root_node"]
        need(all(cohort[c]["root_node"] == reference for c in members), "same literal root actor")
        groups = {}
        for c in members:
            for branch in cohort[c]["branches"]:
                group = groups.setdefault(branch["key"], {"node": branch["node"], "pairs": []})
                need(group["node"] == branch["node"], "same literal child has same saved policy")
                group["pairs"].extend((c, i) for i in branch["indices"])
        need(len(record["groups"]) == len(groups), "all actual public child groups")
        lows = [cohort[c]["leaves"][0]["phi"] for c in members]
        highs = list(lows)
        weights = [cohort[c]["laws"][law][0] / len(members) for c in members]
        group_records = []
        for (key, group), saved_group in zip(groups.items(), record["groups"]):
            entries = group["pairs"]
            child_weights = [cohort[c]["laws"][law][i] / len(members) for c, i in entries]
            mass = sum(child_weights)
            expected_group = {"public_sha256": pub(key), "members": [list(x) for x in entries],
                              "mass": pair(mass), "zero_reach": mass == 0}
            if mass > 0:
                values = [cohort[c]["leaves"][i]["phi"] for c, i in entries]
                lo, hi = local_certificate(values, child_weights, profile, saved_group["local"])
                lows.append(lo)
                highs.append(hi)
                weights.append(mass)
                expected_group["local"] = saved_group["local"]
            need(saved_group == expected_group, "exact conditional group mass, members and certificate")
            group_records.append(expected_group)
        need(sum(weights) == 1, "root law includes all STOP and all child mass")
        lower = local_certificate(lows, weights, profile, record["root_lower_evaluation"])
        if highs == lows:
            need(record["root_upper_evaluation"] == record["root_lower_evaluation"],
                 "identical outer inputs reuse the identical certificate")
            upper = lower
        else:
            upper = local_certificate(highs, weights, profile, record["root_upper_evaluation"])
        # alpha <= 1/4 on [0,1] and F' >= 1 imply monotone interval propagation.
        interval = lower[0], upper[1]
        need(0 <= interval[0] <= interval[1] <= 1, "monotone root enclosure")
        prior = F(len(members), 8)
        expected_root = {"root_public_sha256": pub(root), "contexts": members, "prior": pair(prior),
                         "groups": group_records, "root_lower_evaluation": record["root_lower_evaluation"],
                         "root_upper_evaluation": record["root_upper_evaluation"],
                         "value_interval": interval_pair(interval)}
        need(record == expected_root, "complete root certificate and original context prior")
        global_lo += prior * interval[0]
        global_hi += prior * interval[1]
        root_records.append(expected_root)
    expected = {"available": True, "interval": interval_pair((global_lo, global_hi)),
                "root_public_classes": root_records, "terminal_source": "actual codec net payoff rounded to original Q32",
                "unquantized_abs_error_bound": pair(F(1, 1 << 33)),
                "class": "this full checkpoint and fresh actual public partition",
                "old_fixed_catalog_global_upper_applies": False}
    need(0 <= global_lo <= global_hi <= 1 and saved == expected, "global exact recursive enclosure")
    return expected


def legacy_binding(cohort, saved):
    atoms = []
    for tree in cohort:
        for leaf in tree["leaves"]:
            if leaf["count"] > 0:
                atoms.append({"count": leaf["count"], "reward_q32_raw": int(leaf["phi"] * Q32),
                              "continuation_f64_bits": "0000000000000000"})
    need(1 <= len(atoms) <= 584 and sum(x["count"] for x in atoms) == 8192, "legacy same complete physical law")
    original_input = {"eta_f64_bits": "3ff0000000000000", "atoms": atoms}
    raw = canonical(original_input, newline=False)
    certificate = saved["certificate"]
    need(saved["input"] == original_input and saved["same_objective_as_recursive_NDU"] is False,
         "legacy CE remains a distinct original objective")
    need(certificate["schema"] == "empirical-count-entropic-exact-input-interval-v1"
         and certificate["input_sha256"] == sha(raw) and certificate["atom_count"] == len(atoms)
         and certificate["total_count"] == 8192 and certificate["grid_bits"] == 192, "legacy certificate input binding")
    def field(value):
        need(set(value) == {"numerator", "denominator"}, "legacy exact rational field")
        return rat([value["numerator"], value["denominator"]])
    payoffs = [F(atom["reward_q32_raw"], Q32) for atom in atoms]
    lower, upper = [field(certificate["ce_interval"][k]) for k in ("lower", "upper")]
    need(field(certificate["center"]) == min(payoffs) and field(certificate["maximum"]) == max(payoffs)
         and field(certificate["eta_exact"]) == 1
         and min(payoffs) <= lower <= upper <= max(payoffs)
         and field(certificate["ce_width"]) == upper - lower <= F(1, 1 << 100),
         "legacy saved interval algebra, not exp/log proof")
    partition = [field(certificate["partition_interval"][k]) for k in ("lower", "upper")]
    need(F(1, 8192) <= partition[0] <= partition[1] <= 1
         and certificate["candidate_accepted"] is False and certificate["production_adopted"] is False
         and certificate["input_provenance_verified"] is False, "original legacy claim boundaries")
    WORK["legacy_inputs_bound"] += 1
    return {"input": original_input, "certificate": certificate, "same_objective_as_recursive_NDU": False}


def assessment(cohort, floors, saved):
    need(len(cohort) == 8 and len({tree["video_id"] for tree in cohort}) == 8, "complete fixed cohort")
    domains = [{"context": c, **r} for c, tree in enumerate(cohort) for r in tree["domain"]]
    incomplete = [{"context": c, **r} for c, tree in enumerate(cohort) for r in tree["incomplete"]]
    uniform = [sum(leaf["quality"][mode] for tree in cohort for leaf in tree["leaves"]) / 584 for mode in range(4)]
    reconstructed = {"video_ids": [tree["video_id"] for tree in cohort], "laws": {},
                     "node_law_audit": [tree["audit"] for tree in cohort], "domain_failures": domains,
                     "incomplete_paths": incomplete, "uniform_canonical_quality": [pair(v) for v in uniform]}
    for law in LAWS:
        available = all(tree["laws"][law] is not None for tree in cohort)
        probabilities, rows = [], []
        if available:
            for context, tree in enumerate(cohort):
                weights = tree["laws"][law]
                probabilities.append([pair(w) for w in weights])
                for mode in range(4):
                    mean = sum(w * leaf["quality"][mode] for w, leaf in zip(weights, tree["leaves"]))
                    row = {"context": context, "modality": mode, "expected": pair(mean)}
                    if floors is not None:
                        floor = floors[context][mode]
                        row.update(floor=pair(floor), margin=pair(mean - floor), passed=mean >= floor)
                    rows.append(row)
                    WORK["quality_rows"] += 1
        profiles = {}
        for profile in PROFILES:
            profiles[profile] = recursive_certificate(cohort, law, profile, saved["laws"][law]["profiles"][profile])
        reconstructed["laws"][law] = {
            "available": available, "leaf_probabilities": probabilities, "quality": rows,
            "all_original32_quality_floors_pass": None if floors is None or not available
                                                   else all(row["passed"] for row in rows),
            "profiles": profiles}
    reconstructed["legacy_entropic"] = legacy_binding(cohort, saved["legacy_entropic"])
    need(reconstructed == saved, "entire saved assessment independently reconstructed within declared legacy boundary")
    return reconstructed


def interval_of(result, law, profile):
    obj = result["laws"][law]["profiles"][profile]
    return read_interval(obj["interval"]) if obj["available"] else None


def compare(before, after):
    need(before["video_ids"] == after["video_ids"], "same complete fixed comparison cohort")
    result = {"laws": {}, "uniform_canonical_quality": [], "complete_candidate": not after["incomplete_paths"],
              "domain_valid_candidate": not after["domain_failures"]}
    for law in LAWS:
        a, b = before["laws"][law], after["laws"][law]
        qualities, profiles = [], {}
        if a["available"] and b["available"]:
            need(len(a["quality"]) == len(b["quality"]) == 32, "all per-context modality comparisons")
            for old, new in zip(a["quality"], b["quality"]):
                need((old["context"], old["modality"]) == (new["context"], new["modality"]), "same quality coordinate")
                difference = rat(new["expected"]) - rat(old["expected"])
                qualities.append({"context": old["context"], "modality": old["modality"],
                                  "difference": pair(difference), "nonregression": difference >= 0})
        for profile in PROFILES:
            old, new = interval_of(before, law, profile), interval_of(after, law, profile)
            if old is None or new is None:
                profiles[profile] = {"available": False}
            else:
                lo, hi = new[0] - old[1], new[1] - old[0]
                profiles[profile] = {"available": True, "after_minus_before": interval_pair((lo, hi)),
                                     "strict_quantized_improvement": lo > 0,
                                     "strict_unquantized_improvement": lo > F(1, Q32),
                                     "unquantized_difference_interval": interval_pair((lo - F(1, Q32), hi + F(1, Q32)))}
        result["laws"][law] = {"quality": qualities, "all32_nonregression": len(qualities) == 32
                              and all(row["nonregression"] for row in qualities), "profiles": profiles}
    for mode in range(4):
        delta = rat(after["uniform_canonical_quality"][mode]) - rat(before["uniform_canonical_quality"][mode])
        result["uniform_canonical_quality"].append({"modality": mode, "difference": pair(delta),
                                                   "strict_improvement": delta > 0})
    upper = before["legacy_entropic"]["certificate"]["ce_interval"]["upper"]
    lower = after["legacy_entropic"]["certificate"]["ce_interval"]["lower"]
    legacy_lower = rat([lower["numerator"], lower["denominator"]]) - rat([upper["numerator"], upper["denominator"]])
    result["legacy_entropic"] = {"gain_lower": pair(legacy_lower),
                                 "original_strict_unquantized_margin": pair(F(1, Q32)),
                                 "original_CE_gate_passed": legacy_lower > F(1, Q32)}
    result["historical_uniform_content_B_passed"] = result["complete_candidate"] and all(
        row["strict_improvement"] for row in result["uniform_canonical_quality"])
    return result


def training_choice(assessments, pair_pin):
    baseline = assessments[("baseline", "train")]
    comparisons, eligible = {}, {}
    for label, arm in ARMS:
        candidate = assessments[(label, "train")]
        comparison = compare(baseline, candidate)
        comparisons[arm] = comparison
        eligible[arm] = (not candidate["domain_failures"] and not candidate["incomplete_paths"]
                         and all(candidate["laws"][law]["all_original32_quality_floors_pass"] is True for law in LAWS)
                         and comparison["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"].get(
                             "strict_unquantized_improvement", False))
    choices = [arm for _, arm in ARMS if eligible[arm]]
    selected, reason = None, "no fixed proposal meets every training gate"
    if len(choices) == 1:
        selected, reason = choices[0], "unique feasible primary-NDU improvement"
    elif len(choices) == 2:
        mean = interval_of(assessments[("mean", "train")], "continuous_q", "implicit_cubic_q8over9")
        ndu = interval_of(assessments[("ndu", "train")], "continuous_q", "implicit_cubic_q8over9")
        if mean[0] > ndu[1]:
            selected, reason = "mean", "mean-trained proposal has strictly larger certified training NDU"
        elif ndu[0] > mean[1]:
            selected, reason = "implicit_cubic_q8over9", "NDU-trained proposal has strictly larger certified training NDU"
        else:
            reason = "both feasible, but exact intervals do not strictly order them; no tie-breaking search"
    return {"schema": "fixed-pair-training-only-decision.v1", "eligible": eligible, "selected": selected,
            "reason": reason, "comparisons_to_live_baseline": comparisons,
            "NDU_minus_mean": compare(assessments[("mean", "train")], assessments[("ndu", "train")]),
            "primary_target": "continuous_q / implicit_cubic_q8over9",
            "training_quality_gate": "all original 32 thresholds under every one of the three complete laws",
            "strict_unquantized_margin": pair(F(1, Q32)), "selection_used_eval": False,
            "legacy_CE_and_historical_uniform_content_B_reported_separately": True,
            "automatic_adoption": False, "pair_frozen": pair_pin}


def heldout_check(assessments, decision, decision_pin):
    comparisons, gates = {}, {}
    for label, arm in ARMS:
        comparison = compare(assessments[("baseline", "eval")], assessments[(label, "eval")])
        comparisons[arm] = comparison
        primary = comparison["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        gates[arm] = {
            "complete": comparison["complete_candidate"], "domain_valid": comparison["domain_valid_candidate"],
            "all_three_laws_per_context_modality_nonregression": all(
                comparison["laws"][law]["all32_nonregression"] for law in LAWS),
            "primary_strict_unquantized_improvement": primary.get("strict_unquantized_improvement", False),
            "old_legacy_CE_gate": comparison["legacy_entropic"]["original_CE_gate_passed"],
            "historical_uniform_content_B_gate": comparison["historical_uniform_content_B_passed"]}
    selected = decision["selected"]
    success = selected is not None and all(gates[selected][key] for key in
              ("complete", "domain_valid", "all_three_laws_per_context_modality_nonregression",
               "primary_strict_unquantized_improvement"))
    return {"schema": "frozen-pair-heldout-check-only.v1", "training_decision_frozen": decision_pin,
            "selected_before_heldout": selected, "selected_after_heldout": selected, "candidate_gates": gates,
            "comparisons_to_same_live_baseline": comparisons,
            "NDU_minus_mean": compare(assessments[("mean", "eval")], assessments[("ndu", "eval")]),
            "selected_heldout_gate_passed": success, "heldout_used_for_step_or_selection": False,
            "old_CE_and_uniform_content_B_retained_as_distinct_gates": True,
            "deployment_accepted": False, "fixed_catalog_global_bound_transferred": False}


def expected_names():
    names = ["ADMISSION.json", "checkpoints/baseline.f32le", "checkpoints/baseline.layout.json",
             "ORIGINAL_TRAIN_FLOORS.json", "BANK_TRAIN.json"]
    names += [f"trees/baseline/train/{c:02d}.zip" for c in range(8)]
    names += ["HISTORICAL_BASELINE.json", "assessments/baseline-train.json"]
    for label, _arm in ARMS:
        names += [f"checkpoints/{label}.f32le", f"checkpoints/{label}.layout.json",
                  f"gradients/{label}.f64le", f"gradients/{label}.layout.json"]
    names += ["PROPOSAL_TRACE.json", "PAIR_FROZEN.json"]
    for label, _arm in ARMS:
        names += [f"trees/{label}/train/{c:02d}.zip" for c in range(8)]
        names += [f"assessments/{label}-train.json"]
    names += ["TRAIN_DECISION_FROZEN.json", "BANK_EVAL.json"]
    for label in ("baseline", "mean", "ndu"):
        names += [f"trees/{label}/eval/{c:02d}.zip" for c in range(8)]
        names += [f"assessments/{label}-eval.json"]
    for label in ("cold_mean", "cold_ndu"):
        for split in SPLITS:
            names += [f"trees/{label}/{split}/{c:02d}.zip" for c in range(8)]
    names += ["INPUT_POSTIMAGES.json", "COLD_RELOAD.json", "HELDOUT_REPORT.json",
              "PROGRESS_FINAL.json", "RUNTIME.json", "RESULT.json"]
    need(len(names) == len(set(names)) == 110, "normal original artifact menu")
    return names



def artifact_manifest(contract):
    raw = read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"])
    saved = parse(raw)
    need(saved["schema"] == "complete-normal-or-failure-prefix.v1"
         and saved["scientific_status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR"
         and saved["publication_complete"] is True and saved["fixed_menu_completed"] is True,
         "original complete publication identity")
    need([row["name"] for row in saved["files"]] == expected_names(), "exact complete original name and order menu")
    files = {row["name"]: row for row in saved["files"]}
    observed = []
    for directory, directories, names in os.walk(ACTUAL, followlinks=False):
        need(all(not (Path(directory) / name).is_symlink() for name in directories), "ordinary original directories")
        observed.extend((Path(directory) / name).relative_to(ACTUAL).as_posix() for name in names)
    need(len(observed) == 111 and set(observed) == set(files) | {"ARTIFACT_MANIFEST.json"}, "full original file set")
    total = 0
    for name, pin in files.items():
        read(ACTUAL / name, pin)
        total += pin["bytes"]
    need(total == saved["payload_bytes"] and total + len(raw) == contract["actual_total_bytes"], "whole original byte total")
    return files


def historical_comparison(actual, originals, saved):
    comparisons = []
    for tree, old in zip(actual, originals):
        record = tree["original_record"]
        need(record["video_id"] == old["video_id"] and record["targets_sha256"] == old["targets_sha256"],
             "same original historical baseline context/targets")
        differences = []
        for key in ("decoder_route", "initial_public_sha256", "encoder_memory", "policy_nodes", "leaves",
                    "first_branches", "root_legal_actions", "requested_modalities"):
            if record[key] != old[key]:
                differences.append({"field": key, "original_sha256": sha(canonical(old[key])),
                                    "live_sha256": sha(canonical(record[key]))})
        need(len(record["payloads"]) == len(old["payloads"]) == 76, "complete historical payload records")
        for i, (new_payload, old_payload) in enumerate(zip(record["payloads"], old["payloads"])):
            ordered_keys = ("mode", "bytes", "sha256", "head_f32_sha256", "decoded_valid", "decode_status",
                            "structural_complete", "feedback_f64_hex", "quality",
                            "emission_public_state_f32_hex", "model_head_argument_state_f32_hex",
                            "text_uses_encoder_memory")
            need(set(new_payload) == set(ordered_keys), "original historical payload key menu")
            for key in ordered_keys:
                need(key in old_payload, "original baseline payload field exists")
                if new_payload[key] != old_payload[key]:
                    differences.append({"payload": i, "field": key, "original": old_payload[key], "live": new_payload[key]})
        comparisons.append({"video_id": record["video_id"], "exact": not differences, "differences": differences,
                            "same_complete_checkpoint": True, "live_baseline_used_for_both_arms": True,
                            "old_output_identity_claimed_only_if_exact": True})
    expected = {"comparisons": comparisons, "all_historical_fields_reproduced": all(r["exact"] for r in comparisons),
                "historical_fixed_catalog_bound_not_transferred": True,
                "new_pair_uses_same_live_baseline_even_if_historical_rounding_drifts": True}
    need(saved == expected, "complete historical comparison, preserving any negative difference")
    return expected


def summarize(label, split, obj):
    laws = {}
    for law in LAWS:
        row = obj["laws"][law]
        laws[law] = {"available": row["available"], "quality_rows": row["quality"],
                     "all_original32_quality_floors_pass": row["all_original32_quality_floors_pass"],
                     "profiles": {}}
        for profile in PROFILES:
            value = row["profiles"][profile]
            laws[law]["profiles"][profile] = (
                {"available": True, "interval": value["interval"],
                 "root_classes": len(value["root_public_classes"]),
                 "child_classes": sum(len(c["groups"]) for c in value["root_public_classes"])}
                if value["available"] else value)
    return {"label": label, "split": split, "video_ids": obj["video_ids"], "laws": laws,
            "domain_failures": obj["domain_failures"], "incomplete_paths": obj["incomplete_paths"],
            "uniform_canonical_quality": obj["uniform_canonical_quality"],
            "legacy_certificate_input_sha256": obj["legacy_entropic"]["certificate"]["input_sha256"],
            "legacy_ce_exp_log_recomputed": False}


def limit_signal(signum, _frame):
    raise RuntimeError("fixed reception resource signal " + str(signum))


def main(input_path):
    signal.signal(signal.SIGALRM, limit_signal)
    signal.signal(signal.SIGXCPU, limit_signal)
    resource.setrlimit(resource.RLIMIT_CPU, (95, 96))
    signal.alarm(155)
    contract_raw = read(input_path, cap=65536)
    contract = parse(contract_raw)
    need(contract["schema"] == "full-theta-rational-reception-input.v1" and contract["actual_root"] == str(ACTUAL)
         and contract["prepared_statically"] is True and contract["execute_now"] is False,
         "fixed prepared independent rational receiver")
    read(Path(__file__), contract["receiver_source"], cap=65536)
    output = Path(contract["output_root"])
    need(output == BASE / "full_theta_rational_receiver_v1/actual_one", "one new output identity")
    output.mkdir(parents=True, exist_ok=False)
    try:
        files = artifact_manifest(contract)
        cache = {}
        def raw(name):
            return read(ACTUAL / name, files[name])
        def get(name):
            if name not in cache:
                cache[name] = parse(raw(name))
            return cache[name]
        producer = parse(read(contract["producer_input"]["path"], contract["producer_input"]))
        bank = parse(read(contract["bank_manifest"]["path"], contract["bank_manifest"]))
        need(len(bank["packets"]) == 16 and len({p["participant_id"] for p in bank["packets"]}) == 16,
             "original participant-disjoint empirical bank")
        packets = {}
        for split in SPLITS:
            packets[split] = [p for p in bank["packets"] if p["split"] == split]
            need([p["video_id"] for p in packets[split]] == producer[split + "_ids"], "fixed original split order")
        bundle = read(contract["original_bundle"]["path"], contract["original_bundle"])
        floors, historical_originals = original_floors(bundle, producer["train_ids"], get("ORIGINAL_TRAIN_FLOORS.json"))
        need(producer["selection"]["target"] == "continuous_q / implicit_cubic_q8over9"
             and producer["menu"]["law_names"] == list(LAWS) and producer["menu"]["profile_names"] == list(PROFILES),
             "original three-law, three-profile and selection contract")
        assessments, summaries, historical, decision = {}, [], None, None
        for split in SPLITS:
            for label in ("baseline", "mean", "ndu"):
                checkpoint_sha = files[f"checkpoints/{label}.f32le"]["sha256"]
                cohort = [tree_snapshot(raw(f"trees/{label}/{split}/{c:02d}.zip"), packet, checkpoint_sha)
                          for c, packet in enumerate(packets[split])]
                saved = get(f"assessments/{label}-{split}.json")
                checked = assessment(cohort, floors if split == "train" else None, saved)
                assessments[(label, split)] = checked
                summaries.append(summarize(label, split, checked))
                if label == "baseline" and split == "train":
                    historical = historical_comparison(cohort, historical_originals, get("HISTORICAL_BASELINE.json"))
                del cohort
            if split == "train":
                # This function receives only train assessments, before any eval assessment is interpreted.
                need(set(assessments) == {(label, "train") for label in ("baseline", "mean", "ndu")},
                     "independent training decision has no heldout arguments")
                decision = training_choice(assessments, files["PAIR_FROZEN.json"])
                need(decision == get("TRAIN_DECISION_FROZEN.json"), "all original train gates and unchanged frozen choice")
        heldout = heldout_check(assessments, decision, files["TRAIN_DECISION_FROZEN.json"])
        need(heldout == get("HELDOUT_REPORT.json"), "all original heldout checks, no reselection")
        result = get("RESULT.json")
        need(result["training_selected"] == decision["selected"]
             and result["selected_heldout_gate_passed"] == heldout["selected_heldout_gate_passed"]
             and result["deployment_accepted"] is False and result["global_neural_optimality_claimed"] is False
             and result["population_generalization_claimed"] is False, "preserve actual negative gates and limited claims")
        original_counts = result["counters"]
        need(WORK["hot_trees"] == 48 and WORK["policy_nodes"] == 432 and WORK["quality_rows"] == 576
             and WORK["legacy_inputs_bound"] == 6, "complete independent fixed mathematical input menu")
        need(WORK["local_certificates"] == original_counts["local_evaluations"]
             and WORK["implicit_certificates"] == original_counts["inverse_calls"]
             and original_counts["inverse_comparisons"] == 80 * WORK["implicit_certificates"]
             and WORK["endpoint_polynomial_evaluations"] == 2 * WORK["implicit_certificates"],
             "every original certificate checked by endpoints, without rerunning 80-step search")
        need(result["input_sha256"] == contract["producer_input"]["sha256"]
             and result["status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR"
             and result["publication_complete"] is True and result["fixed_menu_completed"] is True,
             "original complete result binding")
        # Every original byte pin is checked again after all derived arithmetic.
        for name, pin in files.items():
            read(ACTUAL / name, pin)
        read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"])
        budget()
        receipt = {
            "schema": "independent-full-theta-rational-reception.v1", "normal": True,
            "input_contract_sha256": sha(contract_raw), "receiver_source": contract["receiver_source"],
            "actual_manifest": contract["actual_manifest"], "original_files": 111, "original_bytes": 119505796,
            "cohorts": summaries, "historical_baseline": historical, "training_decision": decision, "heldout": heldout,
            "verification_domain": "exact laws and recursive NDU for saved F32 policy words and saved exact payload qualities",
            "bounded_receiver_work": WORK, "producer_counters_retained_separately": original_counts,
            "boundaries": {"producer_or_model_imports": 0, "Torch_imports": 0, "forward_calls": 0, "VJP_calls": 0,
                           "training_or_optimizer_steps": 0, "new_root_solves": 0, "root_search_iterations": 0,
                           "strict_CE_exp_log_recomputations": 0, "media_target_quality_recomputations": 0,
                           "legacy_gates_condition_on_saved_legacy_certificate": True,
                           "cold_full_byte_equality_requires_separate_stage1_receipt": True,
                           "external_process_terminal_observation_here": False},
            "independent_checks": CHECKS, "bytes_read": BYTES_READ,
            "cpu_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL}
        encoded = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(encoded) > 2 << 20:
            raise ValueError("fixed independent receipt output cap")
        with (output / "RESULT.json").open("xb") as handle:
            handle.write(encoded)
        print(json.dumps({"normal": True, "independent_checks": CHECKS, "bytes": len(encoded),
                          "sha256": sha(encoded), "output": str(output / "RESULT.json")}, sort_keys=True))
    except BaseException as error:
        failure = {"normal": False, "error_type": type(error).__name__, "error": str(error),
                   "independent_checks": CHECKS, "bytes_read": BYTES_READ, "work_completed": WORK,
                   "science_reexecuted": False}
        with (output / "FAILURE.json").open("xb") as handle:
            handle.write((json.dumps(failure, sort_keys=True, indent=2) + "\n").encode())
        raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: receive_rational.py INPUT.json")
    main(sys.argv[1])
