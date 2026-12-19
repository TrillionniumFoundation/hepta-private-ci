#!/usr/bin/env python3
"""Read-only S32/pure evidence audit; stdlib only, no model execution.

Frozen sources are never imported. Tree arithmetic uses Fraction; independent
CE bounds use a 320-bit outward-rounded grid, a positive exponential Taylor
series through degree 128, reciprocal, and 180 atanh-log series terms. Analytic
remainders are included. These are enclosures for finite declared laws, never
statistical confidence intervals or certification of unsaved original bytes.
"""
import argparse
import collections
import hashlib
import io
import json
import math
import pathlib
import struct
import sys
import wave
import zlib
from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import lru_cache

MODES = ("text", "image", "audio", "video")
EXTS = ("txt", "png", "wav", "avi")
SCALE = 1 << 320
Q32_EPSILON = F(1, 1 << 33)
MARGIN = 2 * Q32_EPSILON
P_SHA = hashlib.sha256(b"p").hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key: " + key)
        out[key] = value
    return out


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def frac(value):
    if isinstance(value, dict):
        return F(int(value["numerator"]), int(value["denominator"]))
    return F(int(value[0]), int(value[1]))


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def decimal(q, precision=36):
    with localcontext() as ctx:
        ctx.prec = precision
        return str(Decimal(q.numerator) / Decimal(q.denominator))


def qrecord(q):
    return {"exact": pair(q), "decimal": decimal(q)}


def interval_record(bounds):
    lo, hi = bounds
    return {"lower": qrecord(lo), "upper": qrecord(hi), "width": qrecord(hi - lo)}


def ceil(n, d):
    assert d > 0
    return -(-n // d)


def grid(value):
    return (value.numerator * SCALE // value.denominator,
            ceil(value.numerator * SCALE, value.denominator))


def positive_product(left, right):
    assert 0 <= left[0] <= left[1] and 0 <= right[0] <= right[1]
    return left[0] * right[0] // SCALE, ceil(left[1] * right[1], SCALE)


@lru_cache(maxsize=65536)
def exp_minus(value):
    """exp(-value), |value|<=1; positive Taylor tail < 2/129!."""
    assert -1 <= value <= 1
    if not value:
        return SCALE, SCALE
    x, term = grid(abs(value)), (SCALE, SCALE)
    lower = upper = SCALE
    for n in range(1, 129):
        multiplied = positive_product(term, x)
        term = multiplied[0] // n, ceil(multiplied[1], n)
        lower += term[0]
        upper += term[1]
    upper += ceil(2 * SCALE, math.factorial(129))
    if value > 0:
        return SCALE * SCALE // upper, ceil(SCALE * SCALE, lower)
    return lower, upper


def log_at_least_one(value):
    """log(value), 1<=value<=3; atanh t<=1/2 tail <=8/(3*361*2**361)."""
    assert 1 <= value <= 3
    if value == 1:
        return 0, 0
    t = grid((value - 1) / (value + 1))
    square, term = positive_product(t, t), t
    lower = upper = 0
    for j in range(180):
        lower += term[0] // (2 * j + 1)
        upper += ceil(term[1], 2 * j + 1)
        term = positive_product(term, square)
    tail = ceil(8 * SCALE, 3 * 361 * (1 << 361))
    return 2 * lower, 2 * upper + tail


def logarithm(value):
    assert F(1, 3) <= value <= 3
    if value >= 1:
        return log_at_least_one(value)
    lo, hi = log_at_least_one(1 / value)
    return -hi, -lo


@lru_cache(maxsize=512)
def ce_enclosure(weighted_rewards):
    """CE=-log(sum(count*exp(-reward))/sum(count)), eta exactly one."""
    total = sum(count for count, _ in weighted_rewards)
    assert total > 0 and all(count > 0 for count, _ in weighted_rewards)
    lo_sum = hi_sum = 0
    for count, reward in weighted_rewards:
        lo, hi = exp_minus(reward)
        lo_sum += count * lo
        hi_sum += count * hi
    log_lo = logarithm(F(lo_sum, total * SCALE))[0]
    log_hi = logarithm(F(hi_sum, total * SCALE))[1]
    return F(-log_hi, SCALE), F(-log_lo, SCALE)


def improvement(old, new):
    lower = frac(new["ce_interval"]["lower"]) - frac(old["ce_interval"]["upper"])
    return {"new_minus_old_quantized_ce_lower": pair(lower),
            "required_unquantized_margin": pair(MARGIN),
            "strictly_accepted": lower > MARGIN,
            "unquantized_ce_gain_lower": pair(lower - MARGIN)}


def subtract_interval(new, old):
    return new[0] - old[1], new[1] - old[0]


def intervals_consistent_with_error(unquantized, quantized, error):
    """Necessary numerical compatibility; not an interval-containment theorem.

    If exact payoffs differ pointwise by at most error, monotonicity and cash
    translation of CE imply its exact values differ by at most error. Two
    outward enclosures must then intersect after expanding either by error.
    An enclosure can straddle the exact boundary, so full containment is not
    required. The mathematical error certificate is the exact per-leaf bound.
    """
    assert error >= 0 and unquantized[0] <= unquantized[1] and quantized[0] <= quantized[1]
    return (unquantized[0] <= quantized[1] + error
            and unquantized[1] >= quantized[0] - error)


class Audit:
    def __init__(self):
        self.counts = collections.Counter()
        self.failures = []

    def check(self, category, name, ok):
        self.counts[category] += 1
        if not ok:
            self.failures.append({"category": category, "check": name})

    def equal(self, category, name, actual, expected):
        self.check(category, name, actual == expected)


def riff_chunks(raw):
    out, at = [], 0
    while at < len(raw):
        assert at + 8 <= len(raw)
        size = int.from_bytes(raw[at + 4:at + 8], "little")
        end = at + 8 + size
        assert end + size % 2 <= len(raw)
        assert not size % 2 or raw[end] == 0
        out.append((raw[at:at + 4], raw[at + 8:end]))
        at = end + size % 2
    return out


def decode(mode, raw):
    """Independently decode this finite PNG/PCM/AVI profile, no source import."""
    if mode == "text":
        assert 1 <= len(raw) <= 63
        raw.decode("utf-8", "strict")
        return tuple(raw)
    if mode == "image":
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        chunks, at = [], 8
        while at < len(raw):
            size = int.from_bytes(raw[at:at + 4], "big")
            tag, body = raw[at + 4:at + 8], raw[at + 8:at + 8 + size]
            assert len(body) == size and at + size + 12 <= len(raw)
            assert zlib.crc32(tag + body) == int.from_bytes(raw[at + 8 + size:at + 12 + size], "big")
            chunks.append((tag, body))
            at += size + 12
        assert at == len(raw) and [tag for tag, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
        assert struct.unpack(">IIBBBBB", chunks[0][1]) == (32, 32, 8, 2, 0, 0, 0)
        assert chunks[2][1] == b""
        stream = zlib.decompressobj()
        scanlines = stream.decompress(chunks[1][1], 3105)
        assert len(scanlines) == 3104 and stream.eof and not stream.unused_data and not stream.unconsumed_tail
        assert all(scanlines[row * 97] == 0 for row in range(32))
        return tuple(x for row in range(32) for x in scanlines[row * 97 + 1:(row + 1) * 97])
    if mode == "audio":
        assert len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
        assert int.from_bytes(raw[4:8], "little") + 8 == len(raw)
        chunks = riff_chunks(raw[12:])
        assert [tag for tag, _ in chunks] == [b"fmt ", b"data"]
        assert chunks[0][1] == struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
        assert len(chunks[1][1]) == 32000
        with wave.open(io.BytesIO(raw), "rb") as wav:
            assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(),
                    wav.getnframes(), wav.getcomptype()) == (1, 2, 16000, 16000, "NONE")
            pcm = wav.readframes(16001)
            assert len(pcm) == 32000
        return struct.unpack("<16000h", pcm)
    assert mode == "video" and raw[:4] == b"RIFF" and raw[8:12] == b"AVI "
    assert int.from_bytes(raw[4:8], "little") + 8 == len(raw)
    chunks = riff_chunks(raw[12:])
    assert [tag for tag, _ in chunks] == [b"LIST", b"LIST", b"idx1"]
    hdrl = riff_chunks(chunks[0][1][4:])
    assert chunks[0][1][:4] == b"hdrl" and [tag for tag, _ in hdrl] == [b"avih", b"LIST"]
    assert struct.unpack("<14I", hdrl[0][1]) == (250000, 12288, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0)
    strl = riff_chunks(hdrl[1][1][4:])
    assert hdrl[1][1][:4] == b"strl" and [tag for tag, _ in strl] == [b"strh", b"strf"]
    assert struct.unpack("<4s4sIHHIIIIIIIIhhhh", strl[0][1]) == (b"vids", b"DIB ", 0, 0, 0, 0, 1, 4, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32)
    assert struct.unpack("<IiiHHIIiiII", strl[1][1]) == (40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0)
    assert chunks[1][1][:4] == b"movi"
    frames = riff_chunks(chunks[1][1][4:])
    assert len(frames) == 4 and all(tag == b"00db" and len(body) == 3072 for tag, body in frames)
    assert chunks[2][1] == b"".join(struct.pack("<4sIII", b"00db", 16, 4 + i * 3080, 3072) for i in range(4))
    return tuple(body[(31 - row) * 96 + col * 3 + channel]
                 for _, body in frames for row in range(32) for col in range(32) for channel in (2, 1, 0))


def quality(mode, actual, target):
    if mode == "text":
        previous = list(range(len(target) + 1))
        for i, a in enumerate(actual, 1):
            row = [i]
            for j, b in enumerate(target, 1):
                row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + int(a != b)))
            previous = row
        return 1 - F(previous[-1], max(1, len(actual), len(target)))
    assert len(actual) == len(target)
    span = 65535 if mode == "audio" else 255
    return 1 - F(sum((a - b) ** 2 for a, b in zip(actual, target)), len(actual) * span * span)


def fixed_summary(trees):
    totals = [F(0)] * 4
    incomplete = 0
    for tree in trees:
        for leaf in tree["leaves"]:
            incomplete += int(not leaf["structural_complete"])
            for m, index in enumerate(leaf["payload_ids"]):
                totals[m] += frac(tree["payloads"][index]["quality"])
    paths = [[leaf["path"] for leaf in tree["leaves"]] for tree in trees]
    return {"schema": "fixed-uniform-canonical-path-content-v1", "contexts": len(trees),
            "paths_per_context": 73, "denominator": 73 * len(trees),
            "canonical_paths_sha256": sha(json.dumps(paths, separators=(",", ":")).encode("ascii")),
            "quality_means": [pair(q / (73 * len(trees))) for q in totals],
            "incomplete_path_count": incomplete, "policy_counts_used_as_mu": False,
            "context_ids": [tree["video_id"] for tree in trees]}


def content_gate(old, new):
    before, after = [frac(x) for x in old["quality_means"]], [frac(x) for x in new["quality_means"]]
    gains = [y - x for x, y in zip(before, after)]
    complete = new["incomplete_path_count"] == 0
    improved = all(q > 0 for q in gains)
    return {"schema": "actual-completion-and-content-gate-v1", "mu_denominator": 584,
            "canonical_paths_sha256": new["canonical_paths_sha256"], "context_ids": new["context_ids"],
            "quality_before": [pair(q) for q in before], "quality_after": [pair(q) for q in after],
            "quality_gain": [pair(q) for q in gains], "strict_per_modality_threshold": ["0", "1"],
            "candidate_incomplete_path_count": new["incomplete_path_count"],
            "all_candidate_paths_complete": complete, "all_modalities_strictly_improved": improved,
            "content_gate_passed": complete and improved,
            "incomplete_path_locations_preserved_in_actual_trees": True,
            "selection_uses_evaluation_targets": False}


def law_moments(trees):
    total = sum(leaf["count"] for tree in trees for leaf in tree["leaves"])
    means = {name: F(0) for name in ("quality", "fee", "reward")}
    depth = collections.Counter()
    for tree in trees:
        for leaf in tree["leaves"]:
            depth[leaf["depth"]] += leaf["count"]
            for name in means:
                means[name] += leaf["count"] * frac(leaf[name]) / total
    return {"total_count": total, "expected": {k: qrecord(v) for k, v in means.items()},
            "depth_counts": {str(k): v for k, v in sorted(depth.items())},
            "expected_refines": qrecord(sum(F(k * v, total) for k, v in depth.items()))}


def laws(trees):
    quantized, unquantized = [], []
    for tree in trees:
        for leaf in tree["leaves"]:
            if leaf["count"]:
                quantized.append((leaf["count"], F(leaf["reward_q32_raw"], 1 << 32)))
                unquantized.append((leaf["count"], frac(leaf["reward"])))
    return tuple(quantized), tuple(unquantized)


def audit_receipts(audit, root, source_task, normal_status):
    originals = root / "originals"
    collection = load(root / "collection_receipt.json")
    verification = load(originals / "calculation/verification.json")
    parent = load(originals / "parent_receipt.json")
    child = load(originals / "child_phase.json")
    identities = collection["all_originals"]
    actual_paths = {str(p.relative_to(originals)) for p in originals.rglob("*") if p.is_file()}
    included, excluded = set(collection["included_files"]), set(collection["excluded_large_checkpoint_files"])
    audit.equal("files", "downloaded namespace", actual_paths, included)
    audit.equal("files", "full namespace split", included | excluded, set(identities))
    audit.check("files", "disjoint included/excluded", not included & excluded)
    for name in sorted(included):
        audit.equal("files", name, identity(originals / name), identities[name])
    audit.equal("files", "full count", len(identities), collection["complete_original_namespace_count"])
    audit.equal("files", "full bytes", sum(r["bytes"] for r in identities.values()), collection["complete_original_bytes"])
    archive = root / "noncheckpoint_originals.tar.gz"
    if archive.exists():
        audit.equal("files", "compressed archive", identity(archive), {k: collection["archive"][k] for k in ("bytes", "sha256")})
    manifest = load(originals / "ARTIFACT_MANIFEST.json")
    audit.equal("receipts", "parent manifest complete", manifest["files"], {k: v for k, v in identities.items() if k != "ARTIFACT_MANIFEST.json"})
    cm = load(originals / "calculation/ARTIFACT_MANIFEST.json")
    child_map = {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in cm["files"]}
    audit.equal("receipts", "child manifest complete", child_map, {k[len("calculation/"):]: v for k, v in identities.items() if k.startswith("calculation/") and k != "calculation/ARTIFACT_MANIFEST.json"})
    audit.equal("receipts", "child manifest pre-bytes", cm["total_before_manifest"], sum(x["bytes"] for x in child_map.values()))
    vi = identity(originals / "calculation/verification.json")
    audit.equal("receipts", "child manifest verification", cm["verification_sha256"], vi["sha256"])
    audit.equal("receipts", "parent child verification", parent["child_result"]["verification"], vi)
    child_ids = {k: v for k, v in identities.items() if k.startswith("calculation/")}
    audit.equal("receipts", "child file count", len(child_ids), parent["child_result"]["child_files"])
    audit.equal("receipts", "child output bytes", sum(x["bytes"] for x in child_ids.values()), parent["child_result"]["child_output_bytes"])
    audit.equal("receipts", "before parent bytes", sum(v["bytes"] for k, v in identities.items() if k not in ("parent_receipt.json", "ARTIFACT_MANIFEST.json")), parent["output_bytes_before_parent_records"])
    audit.equal("receipts", "parent round count", parent["child_result"]["round_decisions"], len(verification["rounds"]))
    audit.check("receipts", "child success", child["complete"] and child["exit_code"] == 0 and not child["timeout"] and child["group_absent"])
    audit.check("receipts", "parent success", parent["passed"] and parent["group_absent"] and parent["all_admitted_originals_after_verified"])
    audit.equal("receipts", "science job identity", normal_status["job_id"], collection["scientific_job_id"])
    audit.check("receipts", "normal science terminal", normal_status["state"] == "succeeded" and normal_status["exit_code"] == 0 and normal_status["terminal_publication_confirmed"] and normal_status["output_complete"] and normal_status["output_durable"])
    for stream in ("stdout", "stderr"):
        audit.equal("receipts", "child " + stream, identity(originals / ("child." + stream)), child["logs"][stream])
    audit.check("receipts", "no automatic retries", parent["automatic_retries"] == child["automatic_retries"] == 0)
    for name, expected in verification["source_sha256"].items():
        audit.equal("sources", name, identity(source_task / "sources" / name)["sha256"], expected)
    audit.equal("sources", "source manifest", identity(source_task / "sources/SOURCE_MANIFEST.json")["sha256"], verification["source_manifest_sha256"])
    audit.equal("sources", "frozen plan", identity(source_task / "RUN_BOUND.json"), parent["plan_identity"])
    audit.equal("sources", "parent source", identity(source_task / "control/run_training_parent.py"), parent["source_identity"])
    prefix = {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in verification["artifact_prefix"]}
    audit.equal("receipts", "verification artifact prefix", prefix, {k: v for k, v in child_map.items() if k != "verification.json"})
    audit.equal("receipts", "verification pre-bytes", sum(x["bytes"] for x in prefix.values()), verification["artifact_bytes_before_final"])
    for field, value in parent["child_result"]["fixed_proposal_work_verified"].items():
        audit.equal("receipts", "work " + field, verification[field], value)
    costs = verification["actual_cost"]
    audit.check("receipts", "CPU component sum", abs(costs["cpu_seconds"] - costs["user_cpu_seconds"] - costs["system_cpu_seconds"]) < 1e-9)
    audit.check("receipts", "wall containment", costs["wall_seconds"] <= child["elapsed_seconds"] <= parent["elapsed_before_publication"] <= parent["limits"]["whole_seconds"])
    cpu = parent["usage_before_publication"]
    audit.check("receipts", "parent aggregate CPU", abs(cpu["self"]["cpu_seconds"] + cpu["reaped_children"]["cpu_seconds"] - parent["aggregate_cpu_seconds"]) < 1e-9)
    return verification, identities, {
        "source_commit": collection["source_commit"], "scientific_job_id": collection["scientific_job_id"],
        "source_verification": vi, "collection_receipt": identity(root / "collection_receipt.json"),
        "downloaded_files_rehashed": len(included), "downloaded_bytes_rehashed": sum(identities[k]["bytes"] for k in included),
        "full_namespace_files": len(identities), "full_namespace_bytes": sum(x["bytes"] for x in identities.values()),
        "checkpoint_files_not_downloaded": len(excluded), "checkpoint_bytes_not_downloaded": sum(identities[k]["bytes"] for k in excluded),
        "checkpoint_identity_scope": "Manifest/remote collection hash consistency only; no local checkpoint byte rehash or model execution.",
        "parent_receipt_pass_is_execution_not_scientific_positive_gain": not parent["child_result"]["scientific_positive_gain_required_for_execution_pass"],
        "child_wall_seconds": child["elapsed_seconds"], "worker_cost": costs,
        "parent_aggregate_cpu_seconds": parent["aggregate_cpu_seconds"],
        "normal_terminal": normal_status}


def audit_tree(audit, name, tree, policy_patterns, text_bindings):
    nodes, leaves, payloads = tree["policy_nodes"], tree["leaves"], tree["payloads"]
    audit.equal("trees", name + " dimensions", (len(nodes), len(leaves), len(payloads)), (9, 73, 76))
    audit.equal("trees", name + " requested", tree["requested_modalities"], [True] * 4)
    audit.equal("trees", name + " mass", sum(leaf["count"] for leaf in leaves), 1024)
    stage = "eval_final" if "/eval_final/" in name else "eval_initial" if "/eval_initial/" in name else "train_initial" if "/train_initial/" in name else "round"
    for i, node in enumerate(nodes):
        policy_patterns[(name.split("/")[0], stage, tuple(node["integer_counts"]))] += 1
        values = [F.from_float(v) for v in struct.unpack("<5f", bytes.fromhex(node["policy_f32_hex"]))]
        legal = node["legal_actions"]
        audit.check("policy", name + f" node {i} finite positive", all(v > 0 for v in values))
        normalized = [values[j] / sum(values[k] for k in legal) if j in legal else F(0) for j in range(5)]
        audit.equal("policy", name + f" node {i} normalization", [pair(v) for v in normalized], node["normalized_represented_probabilities"])
        quotas = [(16 - len(legal)) * v for v in normalized]
        base = [v.numerator // v.denominator for v in quotas]
        for j in sorted(legal, key=lambda j: (-(quotas[j] - base[j]), j))[:16 - len(legal) - sum(base)]:
            base[j] += 1
        expected = [base[j] + int(j in legal) for j in range(5)]
        audit.equal("policy", name + f" node {i} integer counts", expected, node["integer_counts"])
        complete = [payloads[k]["structural_complete"] for k in (leaves[0]["payload_ids"] if i == 0 else leaves[1 + 9 * (i - 1)]["payload_ids"])]
        audit.equal("policy", name + f" node {i} completion", node["completed_modalities"], complete)
        audit.equal("policy", name + f" node {i} legal", legal, [0, 1, 2, 3] + ([4] if all(complete) else []))
        audit.equal("policy", name + f" node {i} remaining", node["remaining_refines"], 2 if i == 0 else 1)
    expected = [(["STOP"], [0, 1, 2, 3], 0, 64 * nodes[0]["integer_counts"][4])]
    for branch in range(8):
        a, sign = branch // 2, (-1, 1)[branch % 2]
        first = 4 + 9 * branch
        current = [0, 1, 2, 3]
        current[a] = first
        root, nxt = nodes[0]["integer_counts"], nodes[branch + 1]["integer_counts"]
        expected.append(([a, sign, "STOP"], current, 1, 2 * root[a] * nxt[4]))
        for b in range(4):
            for offset, last_sign in enumerate((-1, 1)):
                final = list(current)
                final[b] = first + 1 + 2 * b + offset
                expected.append(([a, sign, b, last_sign], final, 2, root[a] * nxt[b]))
    for i, (leaf, (path, indices, depth, count)) in enumerate(zip(leaves, expected)):
        audit.equal("tree_edges", name + f" leaf {i}", (leaf["path"], leaf["payload_ids"], leaf["depth"], leaf["count"]), (path, indices, depth, count))
        q = [frac(payloads[index]["quality"]) for index in indices]
        audit.check("scores", name + f" leaf {i} qualities", all(0 <= value <= 1 for value in q))
        audit.equal("scores", name + f" leaf {i} modes", [payloads[index]["mode"] for index in indices], list(MODES))
        joint = sum(q, F(0)) / 8 + min(q) / 2
        fee = F((10, 15, 19)[depth], 64)
        complete = all(payloads[index]["structural_complete"] for index in indices)
        reward = joint - fee if complete else F(-1)
        audit.equal("scores", name + f" leaf {i} exact", (frac(leaf["quality"]), frac(leaf["fee"]), frac(leaf["reward"])), (joint, fee, reward))
        audit.equal("scores", name + f" leaf {i} q32", leaf["reward_q32_raw"], round(reward * (1 << 32)))
        audit.check("q32_pointwise_error", name + f" leaf {i}", abs(reward - F(leaf["reward_q32_raw"], 1 << 32)) <= Q32_EPSILON)
        audit.equal("completion", name + f" leaf {i}", leaf["structural_complete"], complete)
    for payload in payloads:
        if payload["mode"] == "text":
            text_bindings[(name.split("/")[0], stage, payload["bytes"], payload["sha256"])] += 1
    audit.equal("trees", name + " failure mass", tree["failure_probability_count"], sum(leaf["count"] for leaf in leaves if not leaf["structural_complete"]))


def audit_experiment(audit, root, source_task, normal_status, bank_root):
    verification, identities, receipt_report = audit_receipts(audit, root, source_task, normal_status)
    calculation = root / "originals/calculation"
    arms = tuple(c["arm"] for c in verification["comparisons"])
    policies, texts, batches = collections.Counter(), collections.Counter(), {}
    for path in sorted(bank_root.rglob("*")):
        if path.is_file():
            relative = str(path.relative_to(bank_root))
            expected = verification["input_identities"][relative]
            audit.equal("inputs", relative + " recovered bytes", identity(path), {k: expected[k] for k in ("bytes", "sha256")})
    for arm in arms:
        names = [arm + "/train_initial", arm + "/eval_initial", arm + "/eval_final"]
        names += [f"{arm}/round_{n:02d}/actual" for n in range(1, 5)]
        for name in names:
            batches[name] = audit_batch(audit, calculation, name, policies, texts, verification["input_identities"])
    rows, work = audit_rounds(audit, calculation, arms, verification, identities, batches)
    summaries, representatives = [], []
    for arm in arms:
        old, new = batches[arm + "/eval_initial"], batches[arm + "/eval_final"]
        comparison = next(c for c in verification["comparisons"] if c["arm"] == arm)
        audit.equal("evaluation", arm + " initial content", comparison["evaluation_content_before"], old["content"])
        audit.equal("evaluation", arm + " final content", comparison["evaluation_content_after"], new["content"])
        audit.equal("evaluation", arm + " CE comparison", comparison["finite_evaluation_pairwise"], improvement(old["source"], new["source"]))
        gains = [frac(y) - frac(x) for x, y in zip(old["content"]["quality_means"], new["content"]["quality_means"])]
        selected_rows = [r for r in rows if r["arm"] == arm]
        final_text = [payload for tree in new["trees"] for payload in tree["payloads"] if payload["mode"] == "text"]
        summaries.append({"arm": arm, "ndu_gate_passes": sum(r["ndu_gate"] for r in selected_rows),
                          "content_gate_passes": sum(r["content_gate"] for r in selected_rows),
                          "commits": sum(r["commit"] for r in selected_rows),
                          "holds": sum(not r["commit"] for r in selected_rows),
                          "final_checkpoint": verification["final_checkpoints"][arm],
                          "eval_fixed_mu_gain": {m: qrecord(g) for m, g in zip(MODES, gains)},
                          "eval_source_unquantized_gain_lower": qrecord(frac(improvement(old["source"], new["source"])["unquantized_ce_gain_lower"])),
                          "final_text_payload_records": len(final_text),
                          "final_text_payload_records_matching_single_p": sum(p["bytes"] == 1 and p["sha256"] == P_SHA for p in final_text)})
        representatives.extend(audit_representatives(audit, calculation, arm, new, bank_root))
    pairwise = []
    for new_arm in arms:
        for old_arm in arms:
            if new_arm == old_arm:
                continue
            new, old = batches[new_arm + "/eval_final"], batches[old_arm + "/eval_final"]
            strict = improvement(old["source"], new["source"])
            audit.equal("pairwise", new_arm + " minus " + old_arm, strict, verification["final_arm_pairwise_comparisons"][new_arm][old_arm])
            pairwise.append({"new": new_arm, "old": old_arm,
                             "declared_margin_gate": strict["strictly_accepted"],
                             "declared_unquantized_gain_lower": qrecord(frac(strict["unquantized_ce_gain_lower"])),
                             "independent_quantized_difference": interval_record(subtract_interval(new["quantized"], old["quantized"])),
                             "recorded_unquantized_difference": interval_record(subtract_interval(new["unquantized"], old["unquantized"]))})
    tree_count = sum(len(batch["trees"]) for batch in batches.values())
    audit.equal("counters", "tree count", verification["actual_tree_count"], tree_count)
    audit.equal("counters", "strict batches", verification["strict_batch_count"], len(batches))
    audit.equal("counters", "content summaries", verification["content_summary_count"], len(batches))
    audit.equal("counters", "policy calls", verification["actual_policy_calls"], tree_count * 9)
    audit.equal("counters", "exact leaves", verification["exact_leaf_scores"], tree_count * 73)
    audit.equal("counters", "tree emissions", verification["evaluation_tree_head_emissions"], tree_count * 76)
    audit.equal("counters", "all emissions", verification["actual_head_emissions"], tree_count * 76 + work["cache_actual_head_emissions"])
    audit.equal("counters", "representatives", verification["representative_payloads_saved"], len(representatives))
    audit.equal("counters", "checkpoint count", verification["full_checkpoint_count"], 1 + len(arms) * 4)
    report = {"receipt_audit": receipt_report, "arms": summaries, "rounds": rows,
              "batches": {name: batch["report"] for name, batch in batches.items()},
              "pairwise_final_evaluation": pairwise, "representative_byte_rescores": representatives,
              "work_recomputed_from_records": work,
              "policy_integer_patterns": [{"arm": arm, "stage": stage, "integer_counts": list(counts), "nodes": n} for (arm, stage, counts), n in sorted(policies.items())],
              "text_payload_identities": [{"arm": arm, "stage": stage, "bytes": size, "sha256": digest, "payload_records": n} for (arm, stage, size, digest), n in sorted(texts.items())],
              "tree_records_recomputed": tree_count, "leaf_scores_recomputed": tree_count * 73,
              "published_intervals_independently_enclosed": len(batches),
              "all_prefix_media_bytes_available": False,
              "all_prefix_recorded_scores_are_not_independent_byte_rescores": True}
    return report, batches


def audit_batch(audit, calculation, relative, policies, texts, bank_identities):
    folder = calculation / relative
    trees = [load(folder / f"tree_{i:02d}.json") for i in range(8)]
    atoms = []
    per_context = []
    for i, tree in enumerate(trees):
        audit_tree(audit, relative + f"/tree_{i:02d}.json", tree, policies, texts)
        packet = i if relative.endswith(("eval_initial", "eval_final")) else i + 8
        for m, (mode, ext) in enumerate(zip(MODES, EXTS)):
            target_name = f"packets/{packet:02d}/targets.{mode}.{ext}"
            audit.equal("inputs", relative + f" tree {i} target {mode}", tree["targets_sha256"][m], bank_identities[target_name]["sha256"])
        for leaf in tree["leaves"]:
            if leaf["count"] > 0:
                atoms.append({"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"], "continuation_f64_bits": "0000000000000000"})
        if relative.endswith(("eval_initial", "eval_final")):
            qlaw, rlaw = laws([tree])
            per_context.append({"packet_index": i, "context_id": tree["video_id"],
                                "quantized_ce": interval_record(ce_enclosure(qlaw)),
                                "recorded_unquantized_ce": interval_record(ce_enclosure(rlaw)),
                                "law_moments": law_moments([tree])})
    expected_input = {"eta_f64_bits": "3ff0000000000000", "atoms": atoms}
    actual_input = load(folder / "interval_input.json")
    audit.equal("interval_inputs", relative + " reconstructed law", actual_input, expected_input)
    source_interval = load(folder / "interval.json")
    audit.equal("interval_inputs", relative + " input binding", source_interval["input_sha256"], identity(folder / "interval_input.json")["sha256"])
    audit.equal("interval_inputs", relative + " atom count", source_interval["atom_count"], len(atoms))
    audit.equal("interval_inputs", relative + " total count", source_interval["total_count"], 8192)
    qlaw, rlaw = laws(trees)
    independent = ce_enclosure(qlaw)
    unquantized = ce_enclosure(rlaw)
    old_bounds = (frac(source_interval["ce_interval"]["lower"]), frac(source_interval["ce_interval"]["upper"]))
    audit.check("interval_recalculation", relative + " independent enclosure inside published", old_bounds[0] <= independent[0] <= independent[1] <= old_bounds[1])
    audit.equal("interval_recalculation", relative + " published width", old_bounds[1] - old_bounds[0], frac(source_interval["ce_width"]))
    audit.check("interval_recalculation", relative + " q32 expanded-interval compatibility", intervals_consistent_with_error(unquantized, independent, Q32_EPSILON))
    content = fixed_summary(trees)
    return {"trees": trees, "source": source_interval, "quantized": independent,
            "unquantized": unquantized, "content": content,
            "report": {"path": relative, "source_quantized_ce_interval": source_interval["ce_interval"],
                       "source_quantized_ce_width": source_interval["ce_width"],
                       "independent_quantized_ce": interval_record(independent),
                       "recorded_unquantized_ce": interval_record(unquantized),
                       "fixed_mu": {mode: qrecord(frac(q)) for mode, q in zip(MODES, content["quality_means"])},
                       "incomplete_path_count": content["incomplete_path_count"],
                       "law_moments": law_moments(trees), "per_context_ce": per_context}}


def audit_representatives(audit, calculation, arm, batch, bank_root):
    selected = load(calculation / arm / "representatives.json")
    records = []
    for i, record in enumerate(selected):
        tree = batch["trees"][i]
        best = min(range(73), key=lambda j: (-tree["leaves"][j]["count"], j))
        audit.equal("representatives", arm + f" packet {i} choice", (record["packet_index"], record["leaf_index"], record["count"], record["selection_uses_target"]), (i, best, tree["leaves"][best]["count"], False))
        for m, (mode, ext) in enumerate(zip(MODES, EXTS)):
            file_record = record["files"][m]
            path = calculation / file_record["name"]
            raw = path.read_bytes()
            target_raw = (bank_root / f"packets/{i:02d}/targets.{mode}.{ext}").read_bytes()
            audit.equal("representatives", file_record["name"] + " identity", identity(path), {k: file_record[k] for k in ("bytes", "sha256")})
            payload = tree["payloads"][tree["leaves"][best]["payload_ids"][m]]
            audit.equal("representatives", file_record["name"] + " tree binding", (len(raw), sha(raw)), (payload["bytes"], payload["sha256"]))
            actual, target = decode(mode, raw), decode(mode, target_raw)
            q = quality(mode, actual, target)
            audit.equal("representatives", file_record["name"] + " decoded score", q, frac(payload["quality"]))
            entry = {"packet_index": i, "context_id": tree["video_id"], "mode": mode,
                     "file": file_record["name"], "bytes": len(raw), "sha256": sha(raw),
                     "actual_byte_score": qrecord(q), "decoded_length": len(actual)}
            if mode == "text":
                entry.update({"hex": raw.hex(), "utf8": raw.decode("utf-8")})
            else:
                entry.update({"sample_min": min(actual), "sample_max": max(actual),
                              "sample_mean": qrecord(F(sum(actual), len(actual))),
                              "distinct_sample_values": len(set(actual))})
            records.append(entry)
    return records


def audit_rounds(audit, calculation, arms, verification, identities, batches):
    rows, work = [], collections.Counter()
    for arm in arms:
        retained = candidate_source = verification["initial_checkpoint"]["sha256"]
        previous = batches[arm + "/train_initial"]
        for n in range(1, 5):
            base = f"{arm}/round_{n:02d}"
            decision, proposal = load(calculation / base / "decision.json"), load(calculation / base / "proposal.json")
            candidate = batches[base + "/actual"]
            audit.equal("rounds", base + " summary copy", decision, next(r for r in verification["rounds"] if r["arm"] == arm and r["round"] == n))
            gate, cg = improvement(previous["source"], candidate["source"]), content_gate(previous["content"], candidate["content"])
            both = gate["strictly_accepted"] and cg["content_gate_passed"]
            commit = arm.endswith("_ungated") or both
            checkpoint = identities[f"calculation/checkpoints/{arm}_proposal_{n:02d}.f32le"]["sha256"]
            audit.equal("rounds", base + " NDU gate", decision["gate"], gate)
            audit.equal("rounds", base + " content gate", decision["content_gate"], cg)
            audit.equal("rounds", base + " selection", (decision["ndu_and_content_passed"], decision["committed"]), (both, commit))
            for key, expected in (("old_checkpoint_sha256", retained), ("selection_reference_sha256", retained), ("source_candidate_sha256", candidate_source)):
                audit.equal("chains", base + " decision " + key, decision[key], expected)
                audit.equal("chains", base + " proposal " + key, proposal[key], expected)
            audit.equal("chains", base + " candidate", decision["proposed_checkpoint_sha256"], checkpoint)
            audit.equal("chains", base + " proposal candidate", proposal["candidate_checkpoint_sha256"], checkpoint)
            audit.equal("chains", base + " strict input", decision["strict_reference_input_sha256"], candidate["source"]["input_sha256"])
            audit.equal("chains", base + " retained", decision["retained_checkpoint_sha256"], checkpoint if commit else retained)
            heads = proposal["supervised_heads"]
            audit.equal("proposal_work", base + " head steps", (heads["steps"], len(heads["trace"])), (32, 32))
            audit.equal("proposal_work", base + " step order", [r["step"] for r in heads["trace"]], list(range(1, 33)))
            audit.equal("proposal_work", base + " cache multiplicities", heads["cache"]["head_location_multiplicities"], [43, 7, 7] + [1] * 16)
            for field in ("actual_byte_decodes", "actual_head_emissions", "local_flow_advances", "local_initial_calls"):
                work["cache_" + field] += heads["cache"][field]
            work["head_updates"] += heads["steps"]
            work["head_example_predictions"] += heads["head_example_predictions"]
            audit.equal("proposal_work", base + " head example predictions", heads["head_example_predictions"], 32 * 8 * 19 * 4)
            if "full_supervised_work" in proposal:
                for field, value in proposal["full_supervised_work"].items():
                    if type(value) is int:
                        work["full_" + field] += value
                audit.check("proposal_work", base + " pure policy declaration", proposal["policy_forward_calls"] == 0 and proposal["policy_parameters_preserved"] and not proposal["policy_dummy_work"])
            rows.append({"arm": arm, "round": n, "ndu_gate": gate["strictly_accepted"],
                         "content_gate": cg["content_gate_passed"], "commit": commit,
                         "ndu_unquantized_gain_lower": qrecord(frac(gate["unquantized_ce_gain_lower"])),
                         "fixed_mu_gain": {mode: qrecord(frac(q)) for mode, q in zip(MODES, cg["quality_gain"])},
                         "source_candidate": candidate_source, "selection_reference": retained,
                         "candidate": checkpoint, "retained": checkpoint if commit else retained})
            candidate_source = checkpoint
            if commit:
                retained, previous = checkpoint, candidate
        audit.equal("chains", arm + " final checkpoint", retained, verification["final_checkpoints"][arm]["sha256"])
    audit.equal("proposal_work", "total head updates", work["head_updates"], verification["supervised_head_updates"])
    audit.equal("proposal_work", "total predictions", work["head_example_predictions"], verification["supervised_head_example_predictions"])
    audit.equal("proposal_work", "total cache emissions", work["cache_actual_head_emissions"], verification["cache_actual_head_emissions"])
    audit.equal("proposal_work", "total cache decodes", work["cache_actual_byte_decodes"], verification["cache_actual_byte_decodes"])
    audit.equal("proposal_work", "total cache flow", work["cache_local_flow_advances"], verification["supervised_local_flow_advances"])
    audit.equal("proposal_work", "total cache initial", work["cache_local_initial_calls"], verification["supervised_local_initial_calls"])
    if "full_supervised_steps_completed" in verification:
        for short_name, report_name in (("direct_loss_terms", "direct_loss_terms"), ("local_flow_advances", "local_flow_advances"), ("local_initial_calls", "local_initial_calls"), ("soft_head_forwards", "soft_head_forwards"), ("graphs", "loss_graphs")):
            audit.equal("proposal_work", "total full " + short_name, work["full_" + short_name], verification["full_supervised_" + report_name])
    return rows, dict(work)


def linear_difference(new, old):
    a, b = new["report"]["law_moments"]["expected"], old["report"]["law_moments"]["expected"]
    differences = {k: frac(a[k]["exact"]) - frac(b[k]["exact"]) for k in ("quality", "fee", "reward")}
    assert differences["reward"] == differences["quality"] - differences["fee"]
    return {"expected_differences": {k: qrecord(v) for k, v in differences.items()},
            "linear_reward_share_from_quality": qrecord(differences["quality"] / differences["reward"]) if differences["reward"] else None,
            "linear_reward_share_from_lower_fee": qrecord(-differences["fee"] / differences["reward"]) if differences["reward"] else None,
            "this_is_not_a_CE_causal_decomposition": True,
            "source_quantized_ce_comparison": improvement(old["source"], new["source"]),
            "independent_quantized_ce_difference": interval_record(subtract_interval(new["quantized"], old["quantized"])),
            "recorded_unquantized_ce_difference": interval_record(subtract_interval(new["unquantized"], old["unquantized"]))}


def paired_report(s32, pure):
    stages = ("train_initial", "round_01/actual", "round_02/actual", "round_03/actual",
              "round_04/actual", "eval_initial", "eval_final")
    report = {"comparison": "S32 joint_ungated minus pure supervised_ungated",
              "finite_law_definition": "Eight contexts, each total count 1024; aggregate total 8192; eta=1.",
              "linear_reward_identity": "E[R]=E[Q]-E[fee]; this is not a causal decomposition of nonlinear CE.",
              "stages": {}}
    for stage in stages:
        a, b = s32["joint_ungated/" + stage], pure["supervised_ungated/" + stage]
        report["stages"][stage] = {
            "s32_law_moments": a["report"]["law_moments"], "pure_law_moments": b["report"]["law_moments"],
            "s32_source_quantized_ce_interval": a["source"]["ce_interval"],
            "pure_source_quantized_ce_interval": b["source"]["ce_interval"],
            **linear_difference(a, b),
            "fixed_mu_quality_difference": {m: qrecord(frac(x) - frac(y)) for m, x, y in zip(MODES, a["content"]["quality_means"], b["content"]["quality_means"])}}
    report["within_arm_initial_to_final_eval"] = {
        "s32_joint_ungated": linear_difference(s32["joint_ungated/eval_final"], s32["joint_ungated/eval_initial"]),
        "pure_supervised_ungated": linear_difference(pure["supervised_ungated/eval_final"], pure["supervised_ungated/eval_initial"])}
    return report


def short(q, digits=12):
    return format(float(q), f".{digits}g")


def report_zh(result):
    lines = ["# S32 与预冻结纯监督对照：独立数据审计", "",
             "本审计只读取已完成任务的原件和冻结源码，使用 Python 标准库重新计算；没有导入模型、执行模型、修改源码、训练或选择新目标。", "",
             f"审计状态：**{'通过' if result['passed'] else '发现不一致'}**；{sum(result['checks_by_category'].values()):,} 项检查，{len(result['failures'])} 项不一致。", "",
             "## 执行与原件边界", "",
             "| 任务 | 科学提交 | 本地重哈希非 checkpoint 原件 | 本地字节 | 未下载 checkpoint | 树 / 叶子 |", "|---|---|---:|---:|---:|---:|"]
    for label, exp in result["experiments"].items():
        r = exp["receipt_audit"]
        lines.append(f"| {label} | `{r['source_commit']}` | {r['downloaded_files_rehashed']} | {r['downloaded_bytes_rehashed']:,} | {r['checkpoint_files_not_downloaded']} | {exp['tree_records_recomputed']} / {exp['leaf_scores_recomputed']} |")
    lines += ["", "父子回执、原科学任务正常终态、完整 manifest、文件数/字节数、候选与留存 checkpoint 链、记录计数一致。未下载的 checkpoint 只核对远端收集回执与 manifest 身份，没有在本地重新哈希其内容。parent `passed` 表示执行门成功，不要求科学指标变好。", "",
              "## 门与提交", "", "| 任务 / 臂 | NDU 门 | 四模态严格门 | commit | hold | 最终轮 |", "|---|---:|---:|---:|---:|---|"]
    for label, exp in result["experiments"].items():
        for arm in exp["arms"]:
            lines.append(f"| {label}/{arm['arm']} | {arm['ndu_gate_passes']}/4 | {arm['content_gate_passes']}/4 | {arm['commits']} | {arm['holds']} | {arm['final_checkpoint']['name']} |")
    lines += ["", "S32 三个 gated 臂首轮通过；之后三个候选仍推进，但文本固定 μ 分数不再严格上升，因此 hold。纯监督 gated 臂四轮都被内容门挡住；各轮具体模态差值见 JSON，不把 CE 门与四模态门混为一谈。", "",
              "## 最终 eval 的固定 μ 改善", "", "μ 固定为 8 个上下文 × 73 个规范路径的均匀测度，完全不使用 policy counts。以下为各臂 final − initial；这些分数不是语义理解指标。", "",
              "| 任务 / 臂 | 文字 | 图片 | 音频 | 视频 |", "|---|---:|---:|---:|---:|"]
    for label, exp in result["experiments"].items():
        for arm in exp["arms"]:
            values = [short(frac(arm["eval_fixed_mu_gain"][m]["exact"])) for m in MODES]
            lines.append("| " + label + "/" + arm["arm"] + " | " + " | ".join(values) + " |")
    lines += ["", "## 有限 eval CE", "", "CE = −log E[exp(−R)]，eta=1。每个臂的 8 个 eval 上下文均在 JSON 中给出逐上下文重算；下表是其总 counts=8192 的混合分布 CE，不是 8 个 CE 的算术平均。", "",
              "| 任务 / 臂 | initial CE | final CE | final−initial 保守下界 |", "|---|---:|---:|---:|"]
    for label, exp in result["experiments"].items():
        for arm in exp["arms"]:
            key = arm["arm"]
            initial = frac(exp["batches"][key + "/eval_initial"]["independent_quantized_ce"]["lower"]["exact"])
            final = frac(exp["batches"][key + "/eval_final"]["independent_quantized_ce"]["lower"]["exact"])
            gain = frac(arm["eval_source_unquantized_gain_lower"]["exact"])
            lines.append(f"| {label}/{key} | {short(initial, 16)} | {short(final, 16)} | {short(gain, 16)} |")
    lines += ["", "原区间与独立 320-bit 区间均只包围声明的有限分布计算值。它们不是统计置信区间，不给总体泛化概率。每个原 Q32 CE 区间都包含重新计算的更窄区间；严格门还扣除 2⁻³² 的双侧 Q32 误差预算。直接对记录中的未量化 reward 求 CE 是额外的数据算术核对，不等于对缺失 prefix 原始媒体重新评分。", "",
              "Q32 误差证明使用每条叶子的精确 nearest-even 误差 ≤ε=2⁻³³，以及 CE 单调性和现金平移性推出的 supnorm 1-Lipschitz 界。额外数值诊断只要求未量化包围区间与量化区间的 ±ε 扩张相交；不要求前者整个包含在后者中。单原子 r=2⁻³³、Rq32=0 的合法 half-ulp tie 已作为回归保留，避免向外取整在精确边界造成假报警。", "",
              "## S32 最终臂间差别", "", "| new − old | 声明严格门通过 | 扣误差后下界 | 直接记录 reward CE 差值下界 |", "|---|---|---:|---:|"]
    for row in result["experiments"]["s32"]["pairwise_final_evaluation"]:
        if (row["new"], row["old"]) in (("joint_ungated", "joint_gated"), ("factorized_gated", "joint_gated"), ("static_gated", "joint_gated"), ("factorized_gated", "static_gated")):
            lines.append(f"| {row['new']} − {row['old']} | {row['declared_margin_gate']} | {short(frac(row['declared_unquantized_gain_lower']['exact']), 16)} | {short(frac(row['recorded_unquantized_difference']['lower']['exact']), 16)} |")
    lines += ["", "不得将 joint 优于其他目标当作结果：按声明的门，factorized 优于 joint_gated；joint_ungated 优于其他三个最终臂；static 与 joint_gated 的量化细差小于原门误差预算。", "",
              "## 实际文字与媒体", ""]
    for label, exp in result["experiments"].items():
        for arm in exp["arms"]:
            reps = [r for r in exp["representative_byte_rescores"] if r["file"].startswith(arm["arm"] + "/") and r["mode"] == "text"]
            unique_texts = sorted({r["hex"] for r in reps})
            lines.append(f"- {label}/{arm['arm']}：8 个代表文本实际十六进制集合为 `{','.join(unique_texts)}`；{arm['final_text_payload_records_matching_single_p']}/{arm['final_text_payload_records']} 个最终文本 payload 记录匹配 1 字节 `p` 的 SHA256。")
    lines += ["", "代表媒体全部按保存的原始 bytes 独立解码、与 SHA 绑定的目标重新评分。其余所有 prefix 媒体未保存，因此全树审计只复算记录中的质量、counts、费用、reward、Q32 与 CE；不能声称全部 prefix 内容已从 bytes 独立重新打分。`p` 的有效 UTF-8 与 edit-distance 得分不构成语义成功；常数文本反例由根任务另外分析。", ""]
    paired = result.get("paired")
    if paired:
        lines += ["## 对应 ungated 臂：内容与费用的精确线性分解", "", "以下固定为 S32 joint_ungated − pure supervised_ungated 的末轮 eval 有限 law。", "",
                  "| 项 | S32 | pure | 差值 |", "|---|---:|---:|---:|"]
        row = paired["stages"]["eval_final"]
        for field in ("quality", "fee", "reward"):
            av = frac(row["s32_law_moments"]["expected"][field]["exact"])
            bv = frac(row["pure_law_moments"]["expected"][field]["exact"])
            lines.append(f"| E[{field}] | {short(av, 16)} | {short(bv, 16)} | {short(av - bv, 16)} |")
        share = row["linear_reward_share_from_lower_fee"]
        if share:
            lines += ["", f"在线性 E[R] 差值中，较低 E[fee] 对应的算术份额为 **{short(100 * frac(share['exact']), 12)}%**；剩余来自 E[quality] 差值。这是 E[R]=E[Q]−E[fee] 的恒等分解，**不是非线性 CE 的全局因果分解**。"]
        lines += ["", "训练 initial、4 个实际候选、eval initial/final 的同一分解及各自原严格 CE 区间均保存在 JSON。该结果应结合两臂的实际 policy 整数 counts 和固定 μ 质量差理解，不能凭 CE 增益宣称语义更强。", ""]
    lines += ["## 科学解释中的关键限制", "",
              "1. 四个 S32 臂在 held-out eval 的固定 μ 音频变化全部为负。数值虽小，训练首轮四模态门通过仍不能改写为 eval 四模态都改善。纯监督 gated 臂四轮训练音频下降，因此 0/4 提交。", "",
              "2. S32 全部最终 eval policy 节点使用 `[3,3,3,3,4]/16`，pure ungated 全部使用 `[4,3,3,3,3]/16`，最后一项为 STOP。各臂在所有已枚举公开历史内各自使用同一整数分配，没有展示随输入/反馈变化的离散动作分配。两者期望 refine 次数分别为 21/16=1.3125 与 377/256=1.47265625；结合 E[fee] 的精确差值，局部优势主要表现为更早 STOP / 更低费用。", "",
              "3. static−joint_gated 的 Q32 CE 差约 +5.41481537550×10⁻¹³，直接记录 reward CE 差约 −1.48509783413×10⁻¹³，符号反转。原门不区分两者是合理的；额外未量化区间只能证明记录奖励条件下的极微小差异，不能证明反馈方法具备语义优势。", "",
              "4. 192 个代表媒体全部从保存的原始 bytes 独立解码并重评分。全部代表图片和视频 RGB 样本只取 127 或 128，接近恒灰画面；S32 代表音频样本范围 −216…216，pure ungated 为 −223…230（16-bit PCM）。加上常数 `p` 的文字结果，当前证据不支持自然多模态生成成功。", "",
              "## 方法与限制", "", "独立脚本不调用冻结的 interval 实现：320-bit 向外取整整数，正指数 128 阶 Taylor 的尾项 <2/129!；log 使用 180 项 atanh 级数，t≤1/2，尾项 ≤8/(3·361·2³⁶¹)。JSON 保留有理数端点，表格只显示十进制近似。", "",
              "本审计验证保存证据的身份与内部算术一致性，不重跑生成、梯度、外部 encoder，不验证未下载 checkpoint 的实物字节，也不重建未保存 prefix 原件或完整梯度。没有统计总体置信声明、全局神经最优性声明或生产接入声明。", ""]
    if result["failures"]:
        lines += ["## 不一致", "", "```json", json.dumps(result["failures"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recovered", type=pathlib.Path, default=pathlib.Path("/tmp/ndu-runtime-ec2b5fce/recovered"))
    parser.add_argument("--s32-source", type=pathlib.Path, default=pathlib.Path("/tmp/hepta-ndu-ec2b5fce/research/ndu_completion_20261219/persistent_s32/task"))
    parser.add_argument("--pure-source", type=pathlib.Path)
    parser.add_argument("--output", type=pathlib.Path, default=pathlib.Path("/tmp/ndu-s32-independent-ec2b"))
    args = parser.parse_args()
    pure_source = args.pure_source or args.recovered / "pure_task"
    args.output.mkdir(parents=True, exist_ok=True)
    audit = Audit()
    # Independent mathematical sanity checks with exactly known one-atom CE.
    for value in (F(-1), F(-1, 8), F(0), F(3, 16), F(1)):
        lo, hi = ce_enclosure(((1, value),))
        audit.check("enclosure_self_checks", str(value), lo <= value <= hi)
    tie_reward = Q32_EPSILON
    tie_raw = round(tie_reward * (1 << 32))
    tie_quantized = F(tie_raw, 1 << 32)
    tie_exact_interval = ce_enclosure(((1, tie_reward),))
    tie_quantized_interval = ce_enclosure(((1, tie_quantized),))
    audit.equal("q32_boundary_self_checks", "half-ulp nearest-even raw", tie_raw, 0)
    audit.equal("q32_boundary_self_checks", "half-ulp exact error", abs(tie_reward - tie_quantized), Q32_EPSILON)
    audit.check("q32_boundary_self_checks", "half-ulp exact CE enclosed", tie_exact_interval[0] <= tie_reward <= tie_exact_interval[1] and tie_quantized_interval == (F(0), F(0)))
    audit.check("q32_boundary_self_checks", "half-ulp expanded intervals compatible", intervals_consistent_with_error(tie_exact_interval, tie_quantized_interval, Q32_EPSILON))
    s32_status = load(args.recovered / "S32_READBACK_EVIDENCE.json")["normal_terminal_status"]
    pure_status = load(args.recovered / "pure/EXECUTION_READBACK.json")["normal_status"]
    s32, s32_batches = audit_experiment(audit, args.recovered, args.s32_source, s32_status, args.recovered / "bank_targets")
    pure, pure_batches = audit_experiment(audit, args.recovered / "pure", pure_source, pure_status, args.recovered / "bank_targets")
    paired = paired_report(s32_batches, pure_batches)
    result = {"schema": "independent-s32-pure-record-and-byte-audit.v1", "passed": not audit.failures,
              "script": identity(pathlib.Path(__file__)), "model_execution": False,
              "frozen_source_imports": False, "intervals_are_statistical_confidence_intervals": False,
              "method": {"grid_bits": 320, "exp_positive_degree": 128, "log_atanh_terms": 180,
                         "eta": ["1", "1"], "rounding": "integer outward directed",
                         "q32_exact_per_leaf_error_bound": pair(Q32_EPSILON),
                         "q32_ce_bound_basis": "Monotonicity and cash translation imply 1-Lipschitz continuity in payoff supnorm.",
                         "q32_numerical_diagnostic": "Necessary overlap after epsilon expansion; full enclosure containment is not required."},
              "q32_half_ulp_tie_regression": {"reward": pair(tie_reward), "reward_q32_raw": tie_raw,
                  "exact_ce_interval": interval_record(tie_exact_interval),
                  "quantized_ce_interval": interval_record(tie_quantized_interval),
                  "expanded_intervals_compatible": intervals_consistent_with_error(tie_exact_interval, tie_quantized_interval, Q32_EPSILON)},
              "checks_by_category": dict(sorted(audit.counts.items())), "failures": audit.failures,
              "experiments": {"s32": s32, "pure": pure}, "paired": paired}
    data = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (args.output / "audit_results.json").write_text(data)
    (args.output / "AUDIT_ZH.md").write_text(report_zh(result))
    manifest = {p.name: identity(p) for p in (pathlib.Path(__file__), args.output / "audit_results.json", args.output / "AUDIT_ZH.md")}
    (args.output / "ARTIFACT_SHA256.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": sum(audit.counts.values()),
                      "failures": audit.failures[:20], "output": str(args.output), "artifacts": manifest}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
