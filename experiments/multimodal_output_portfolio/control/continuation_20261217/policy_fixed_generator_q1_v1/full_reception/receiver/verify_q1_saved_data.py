#!/usr/bin/env python3
"""Pinned Q1 saved bytes/JSON only. No candidate, torch, codec, actor or core import."""
import argparse
import collections
from fractions import Fraction as F
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import sys
import time
import zipfile

TOTAL, SINGLE, ZIP_CAP = 96 << 20, 4 << 20, 96 << 20
ARM = "generator_joint_gated"
BATCHES = ("train_initial", "round_01/actual", "eval_initial", "eval_final")
MODES, EXTENSIONS = ("text", "image", "audio", "video"), (".txt", ".png", ".wav", ".avi")
IDS = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21", "P04_26", "P07_18",
       "P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-policy-fixed-generator-20261218-v1"
PARENT_SHA = "466f50942733ae6018553321d7c87e5c2c30b4f8b281efede9cd48f12861b103"
PLAN_SHA = "2459e69983d5fe761047cc300cb69ea48ae5e1372b4bfa8a2ce17d6c990b0c80"
MANIFEST_SHA = "1907eca5b838d780bd7ea3cc48952e41b68c4a26a7c764673200ba942a748e5b"
BANK_PIN = (61803, "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c")
SELECTION_PIN = (22933, "9a11814583fd32104bdec5cdb1fbbae3f4491455eb62542fbe3eb06ae028eece")
INITIAL_SHA = "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
REPORT = {"schema": "hepta.q1.saved-data-reception.v1", "complete": False, "checks": 0,
          "source_or_actor_or_model_executed": False, "codec_or_interval_core_called": False,
          "media_quality_recomputed_from_bytes": False, "normal_terminal_status_parsed_here": False,
          "remote_extra_files_absence_proved": False, "atomic_snapshot_or_lease_claimed": False,
          "scientific_gain_or_deployment_from_execution_success": False, "stage": "input"}
DEADLINE = 0.0


def need(ok, label):
    REPORT["checks"] += 1
    if not ok:
        raise ValueError(label)
    if DEADLINE and time.monotonic() >= DEADLINE:
        raise TimeoutError("120-second local receiver checkpoint")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ident(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def integer(x, lower=0, upper=TOTAL):
    return type(x) is int and lower <= x <= upper


def hx(x, n):
    return type(x) is str and len(x) == n and re.fullmatch("[0-9a-f]*", x) is not None


def pin(value, label, cap=SINGLE):
    need(type(value) is dict and set(value) == {"bytes", "sha256"} and
         integer(value["bytes"], 0, cap) and hx(value["sha256"], 64), label)
    return value


def pairs(rows):
    result = {}
    for key, value in rows:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def fraction(value):
    need(type(value) is list and len(value) == 2 and all(
        type(s) is str and re.fullmatch("-?(0|[1-9][0-9]*)", s) and len(s) <= 620
        for s in value), "bounded exact rational pair")
    n, d = map(int, value)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 2048, "rational domain")
    result = F(n, d)
    need(value == [str(result.numerator), str(result.denominator)], "canonical rational")
    return result


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def endpoint(value):
    need(type(value) is dict and set(value) == {"numerator", "denominator"},
         "stored interval endpoint")
    return fraction([value["numerator"], value["denominator"]])


def relname(name):
    need(type(name) is str and name and len(name) <= 240 and "\\" not in name and
         "\x00" not in name and name.isascii(), "bounded ASCII relative path")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and all(
        part not in ("", ".", "..") and not part.startswith(".") for part in name.split("/")),
        "canonical nonhidden path")
    return name


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def read_file(path, cap):
    p = Path(path)
    need(p.is_absolute(), "absolute local original path")
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in p.parts[1:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = nxt
        fd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                 0 <= before.st_size <= cap, "bounded single-link regular original")
            raw = stream.read(cap + 1)
            after = os.fstat(stream.fileno())
            need(stamp(before) == stamp(after) and len(raw) == before.st_size,
                 "whole original before/after stat")
        return raw
    finally:
        os.close(directory)


def child_caps():
    caps = {"initialization.json": 65536, "checkpoints/initial.f32le": 3308492,
            "checkpoints/initial.layout.json": 16384, "verification.json": 262144,
            "ARTIFACT_MANIFEST.json": 262144, ARM+"/round_01/proposal.json": 32768,
            ARM+"/round_01/decision.json": 16384,
            "checkpoints/"+ARM+"_proposal_01.f32le": 3308492,
            "checkpoints/"+ARM+"_proposal_01.layout.json": 16384,
            ARM+"/fixed_generator_oracle.json": 262144, ARM+"/representatives.json": 65536}
    for batch in BATCHES:
        prefix = ARM+"/"+batch
        for i in range(8):
            caps[f"{prefix}/tree_{i:02d}.json"] = 131072
            caps[f"{prefix}/tree_{i:02d}.payloads.bin"] = 76*32768
        caps[prefix+"/interval_input.json"], caps[prefix+"/interval.json"] = 196608, 65536
    for i in range(8):
        for mode, ext in zip(MODES, EXTENSIONS):
            caps[f"{ARM}/representatives/packet_{i:02d}/{mode}{ext}"] = 32768
    need(len(caps) == 115 and sum(caps.values()) == 93599640, "fixed independent child caps")
    return caps


def zip_layout(body, archive, rows):
    """Canonical non-ZIP64 raw archive: all local and central records accounted for."""
    need(archive.comment == b"", "no archive comment")
    cursor = 0
    for row in rows:
        need(row.header_offset == cursor and cursor+30 <= len(body), "contiguous local ZIP records")
        h = struct.unpack_from("<4s5H3I2H", body, cursor)
        name = row.filename.encode("ascii")
        need(h[0] == b"PK\x03\x04" and h[2] in (0, 2048) and h[2] == row.flag_bits and
             h[3] == row.compress_type and h[6:9] == (row.CRC, row.compress_size, row.file_size)
             and h[9] == len(name) and h[10] == 0 and row.extra == b"" and row.comment == b"",
             "fixed local ZIP header, no descriptor or extra")
        need(body[cursor+30:cursor+30+h[9]] == name, "raw local filename")
        cursor += 30+h[9]+row.compress_size
    start = cursor
    need(cursor == archive.start_dir, "no unindexed local ZIP data")
    for row in rows:
        need(cursor+46 <= len(body), "central ZIP record fits")
        h = struct.unpack_from("<4s6H3I5H2I", body, cursor)
        name = row.filename.encode("ascii")
        need(h[0] == b"PK\x01\x02" and h[3] == row.flag_bits and h[4] == row.compress_type
             and h[7:10] == (row.CRC, row.compress_size, row.file_size)
             and h[10] == len(name) and h[11:14] == (0, 0, 0)
             and h[15] == row.external_attr and h[16] == row.header_offset
             and body[cursor+46:cursor+46+h[10]] == name, "exact central ZIP record")
        cursor += 46+h[10]
    need(cursor+22 == len(body), "no trailing or hidden ZIP content")
    e = struct.unpack_from("<4s4H2IH", body, cursor)
    need(e == (b"PK\x05\x06", 0, 0, 120, 120, cursor-start, start, 0), "one complete EOCD")


def load_artifacts(source, caps):
    need(type(source) is dict and set(source) == {"kind", "path", "zip_identity", "member_prefix"},
         "artifact source interface")
    raw, index = {}, {}
    if source["kind"] == "zip":
        prefix = source["member_prefix"]
        need(type(prefix) is str and (prefix == "" or prefix.endswith("/") and
             relname(prefix[:-1]) == prefix[:-1]), "explicit archive member prefix")
        body = read_file(source["path"], ZIP_CAP)
        need(ident(body) == pin(source["zip_identity"], "pinned whole ZIP", ZIP_CAP),
             "whole ZIP identity")
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            rows = archive.infolist()
            names = [row.filename for row in rows]
            need(len(rows) == 120 and len(set(names)) == 120 and
                 set(names) == {prefix+n for n in caps}, "exact 120 ZIP members; no hidden members")
            zip_layout(body, archive, rows)
            need(sum(r.file_size for r in rows) <= TOTAL, "expanded archive 96MiB")
            for row in rows:
                name = relname(row.filename[len(prefix):])
                mode = row.external_attr >> 16
                need(not row.is_dir() and not row.flag_bits & 1 and
                     row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) and
                     (stat.S_IFMT(mode) in (0, stat.S_IFREG)) and
                     0 <= row.file_size <= caps[name] <= SINGLE, "regular bounded ZIP member")
                with archive.open(row) as stream:
                    data = stream.read(caps[name] + 1)
                    need(len(data) == row.file_size and not stream.read(1), "member EOF and CRC")
                raw[name] = data
        REPORT["zip_identity"] = ident(body)
        REPORT["zip_crc_all_members"] = True
    elif source["kind"] == "directory":
        need(source["zip_identity"] is None and source["member_prefix"] == "",
             "directory is a separately restored artifact set, not a ZIP claim")
        root = Path(source["path"])
        need(root.is_absolute() and root.resolve() == root and root.is_dir() and
             not root.is_symlink(), "canonical restored directory")
        found, directories = set(), set()
        allowed_dirs = {str(p) for n in caps for p in PurePosixPath(n).parents if str(p) != "."}
        for base, dirs, files in os.walk(root, followlinks=False):
            for name in dirs + files:
                p = Path(base)/name
                n = relname(p.relative_to(root).as_posix())
                s = p.lstat()
                need(not stat.S_ISLNK(s.st_mode), "no restored symlink")
                if stat.S_ISDIR(s.st_mode):
                    directories.add(n)
                else:
                    need(stat.S_ISREG(s.st_mode), "no special restored entry")
                    found.add(n)
        need(found == set(caps) and directories == allowed_dirs, "exact local files/directories")
        for name, cap in caps.items():
            raw[name] = read_file(root/name, cap)
        REPORT["local_directory_inventory_exact"] = True
        REPORT["zip_crc_all_members"] = None
    else:
        raise ValueError("only canonical raw ZIP or independently restored directory")
    need(set(raw) == set(caps) and sum(map(len, raw.values())) <= TOTAL, "complete bounded reception")
    for name, data in raw.items():
        index[name] = ident(data)
    REPORT["original_index"] = index
    REPORT["received_files"], REPORT["received_bytes"] = len(raw), sum(map(len, raw.values()))
    return raw

def public_hash(pieces):
    h = hashlib.sha256()
    for value in pieces:
        raw = bytes([value]) if type(value) is int else value
        h.update(len(raw).to_bytes(8, "big"))
        h.update(raw)
    return h.hexdigest()


def observed_policy(node, complete, remaining):
    need(node["completed_modalities"] == complete and all(type(x) is bool for x in complete)
         and all(type(x) is bool for x in node["completed_modalities"]) and
         type(node["remaining_refines"]) is int and node["remaining_refines"] == remaining,
         "saved public completion state")
    legal = list(range(4)) + ([4] if all(complete) else [])
    need(node["legal_actions"] == legal and hx(node["state_f32_hex"], 128)
         and hx(node["policy_f32_hex"], 40), "saved legal menu and F32 word lengths")
    h = struct.unpack("<16f", bytes.fromhex(node["state_f32_hex"]))
    p = struct.unpack("<5f", bytes.fromhex(node["policy_f32_hex"]))
    need(all(math.isfinite(x) for x in h) and all(math.isfinite(x) and x > 0 for x in p),
         "finite saved state and positive policy")
    values = [F.from_float(x) for x in p]
    total = sum(values[a] for a in legal)
    normalized = [values[a]/total if a in legal else F(0) for a in range(5)]
    quotas = [(16-len(legal))*x for x in normalized]
    floors = [x.numerator//x.denominator for x in quotas]
    left = 16-len(legal)-sum(floors)
    order = sorted(legal, key=lambda a: (-(quotas[a]-floors[a]), a))
    for a in order[:left]:
        floors[a] += 1
    counts = [floors[a]+int(a in legal) for a in range(5)]
    need(all(type(x) is int for x in node["integer_counts"]) and
         counts == node["integer_counts"] and sum(counts) == 16 and
         node["normalized_represented_probabilities"] == [pair(x) for x in normalized],
         "pure integerization of saved words, no actor replay")
    return counts


def tree_check(files, name, packet, shared):
    record = parse(files[name])
    body_name = name[:-5]+".payloads.bin"
    body = files[body_name]
    storage, payloads, leaves, nodes = (record[k] for k in
                                      ("payload_storage", "payloads", "leaves", "policy_nodes"))
    relative_bundle = body_name[len("calculation/"):]
    need(record["schema"] == "neural-media-complete-tree-payload-v1" and
         record["source_record_schema"] == "neural-media-actual-tree-completion-v1" and
         record["payloads_fully_saved"] is True and
         record["requested_modalities"] == [True]*4 and
         record["all_canonical_paths_constructed"] is True, "complete canonical tree schema")
    need(record["video_id"] == packet["video_id"] and
         record["targets_sha256"] == [r["sha256"] for r in packet["targets"]],
         "tree/context/ordered target identity mapping")
    need(storage == {"schema": "concatenated-codec-bytes.v1",
                     "bundle": {"name": relative_bundle, **ident(body)},
                     "offsets": storage["offsets"], "count": 76, "deduplicated": False} and
         len(payloads) == len(storage["offsets"]) == 76 and len(leaves) == 73 and len(nodes) == 9,
         "76 stored emissions, 73 leaves, nine nodes")
    cursor, quality = 0, []
    for offset, payload in zip(storage["offsets"], payloads):
        size = payload["bytes"]
        need(integer(offset, 0, len(body)) and integer(size, 0, 32768) and offset == cursor
             and cursor+size <= len(body) and hx(payload["sha256"], 64)
             and digest(body[cursor:cursor+size]) == payload["sha256"], "contiguous original payload SHA")
        need(payload["mode"] in MODES and type(payload["decoded_valid"]) is bool and
             type(payload["structural_complete"]) is bool and type(payload["decode_status"]) is str and
             hx(payload["head_f32_sha256"], 64) and hx(payload["feedback_f64_hex"], 256),
             "saved payload observation fields")
        need(all(math.isfinite(x) for x in struct.unpack("<16d", bytes.fromhex(payload["feedback_f64_hex"]))),
             "finite saved feedback words; no feedback recomputation")
        q = fraction(payload["quality"])
        need(0 <= q <= 1, "saved modality quality range")
        quality.append(q)
        cursor += size
    need(cursor == len(body) and all(sum(p["mode"] == m for p in payloads) == 19 for m in MODES),
         "exact full media bundle and four mode counts")
    need(record["integer_total"] == 1024 and record["actual_head_outputs"] == 76 and
         record["actual_byte_decodes"] == 76 and record["policy_calls"] == 9 and
         record["leaf_scores"] == 73 and record["rng_calls"] == 0 and
         record["failure_net_reward"] == ["-1", "1"], "canonical recorded work and failure rule")
    initial = list(range(4))
    need([p["mode"] for p in payloads[:4]] == list(MODES), "root emission order")
    k = observed_policy(nodes[0], [p["structural_complete"] for p in payloads[:4]], 2)
    root_key = (bytes.fromhex(nodes[0]["state_f32_hex"]), struct.pack("<4f", 1, 1, 1, 1))
    need(record["initial_public_sha256"] == nodes[0]["public_history_sha256"] == public_hash(root_key)
         and record["root_legal_actions"] == nodes[0]["legal_actions"], "raw root public digest")
    def bind(key, node):
        need(node["public_history_sha256"] == public_hash(key), "raw public history digest")
        value = (node["state_f32_hex"], node["policy_f32_hex"], tuple(node["integer_counts"]),
                 tuple(node["legal_actions"]), tuple(node["completed_modalities"]))
        need(shared.setdefault(key, value) == value, "same complete saved history / actor observations")
    bind(root_key, nodes[0])
    expected = [(initial, 64*k[4], 0, ["STOP"])]
    need(len(record["first_branches"]) == 8, "eight full first branches")
    for branch_index, (a, sign) in enumerate((a, s) for a in range(4) for s in (-1, 1)):
        first = 4+9*branch_index
        need(payloads[first]["mode"] == MODES[a], "first emission mode")
        current = initial.copy()
        current[a] = first
        lo, size = storage["offsets"][first], payloads[first]["bytes"]
        key = root_key+(a, body[lo:lo+size])
        node = nodes[branch_index+1]
        ell = observed_policy(node, [payloads[i]["structural_complete"] for i in current], 1)
        bind(key, node)
        stop_index = len(expected)
        expected.append((current.copy(), 2*k[a]*ell[4], 1, [a, sign, "STOP"]))
        continuation = []
        for b in range(4):
            indices = []
            for t_index, t in enumerate((-1, 1)):
                payload_id = first+1+2*b+t_index
                need(payloads[payload_id]["mode"] == MODES[b], "second emission mode")
                terminal = current.copy()
                terminal[b] = payload_id
                indices.append(len(expected))
                expected.append((terminal, k[a]*ell[b], 2, [a, sign, b, t]))
            continuation.append(indices)
        need(record["first_branches"][branch_index] ==
             {"first_action": a, "public_key": public_hash(key), "legal_actions": node["legal_actions"],
              "stop_leaf": stop_index, "refine_leaves": continuation}, "exact branch to canonical leaf map")
    incomplete = 0
    for leaf, (ids, count, depth, path) in zip(leaves, expected):
        need(leaf["payload_ids"] == ids and leaf["path"] == path and type(leaf["depth"]) is int
             and leaf["depth"] == depth and type(leaf["count"]) is int and leaf["count"] == count,
             "all canonical leaf identities/counts, including zero mass")
        complete = all(payloads[i]["structural_complete"] for i in ids)
        status = "complete" if complete else "horizon_failure" if depth == 2 else "illegal_stop"
        need(leaf["structural_complete"] is complete and leaf["terminal_status"] == status and
             (depth == 2 or count == 0 or complete), "preserved failure mass and legal STOP")
        q = sum(quality[i] for i in ids)/8+min(quality[i] for i in ids)/2
        fee = F(8+5*depth+1+(depth < 2), 64)
        reward = q-fee if complete else F(-1)
        need(fraction(leaf["quality"]) == q and fraction(leaf["fee"]) == fee and
             fraction(leaf["reward"]) == reward and type(leaf["reward_q32_raw"]) is int and
             leaf["reward_q32_raw"] == round(reward*(1 << 32)), "stored score/reward/Q32 arithmetic")
        incomplete += int(not complete)
    need(sum(x["count"] for x in leaves) == 1024 and
         record["failure_probability_count"] == sum(x["count"] for x in leaves if not x["structural_complete"]),
         "full 1024 mass including failures")
    return {"record": record, "quality": quality, "incomplete": incomplete,
            "bundle_bytes": len(body), "bundle_name": body_name}


def batch_check(files, batch, packets):
    prefix = "calculation/"+ARM+"/"+batch
    shared = {}
    trees = [tree_check(files, f"{prefix}/tree_{i:02d}.json", packet, shared)
             for i, packet in enumerate(packets)]
    leaves = [leaf for t in trees for leaf in t["record"]["leaves"]]
    atoms = [{"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"],
              "continuation_f64_bits": "0000000000000000"} for leaf in leaves if leaf["count"] > 0]
    expected = canonical({"eta_f64_bits": "3ff0000000000000", "atoms": atoms})
    need(files[prefix+"/interval_input.json"] == expected and sum(x["count"] for x in atoms) == 8192,
         "exact stored full-law interval input; no core execution")
    interval = parse(files[prefix+"/interval.json"])
    need(interval["input_sha256"] == digest(expected) and interval["atom_count"] == len(atoms)
         and interval["total_count"] == 8192 and endpoint(interval["ce_interval"]["lower"]) <=
         endpoint(interval["ce_interval"]["upper"]), "stored interval identity/ordered endpoints")
    paths = [[l["path"] for l in t["record"]["leaves"]] for t in trees]
    means = [sum(t["quality"][leaf["payload_ids"][m]] for t in trees
                 for leaf in t["record"]["leaves"])/584 for m in range(4)]
    content = {"schema": "fixed-uniform-canonical-path-content-v1", "contexts": 8,
               "paths_per_context": 73, "denominator": 584,
               "canonical_paths_sha256": digest(json.dumps(paths, separators=(",", ":")).encode("ascii")),
               "quality_means": [pair(q) for q in means],
               "incomplete_path_count": sum(t["incomplete"] for t in trees),
               "policy_counts_used_as_mu": False, "context_ids": [p["video_id"] for p in packets]}
    return {"trees": trees, "interval": interval, "input_sha256": digest(expected), "content": content}

def compare_intervals(old, new):
    low = endpoint(new["ce_interval"]["lower"])-endpoint(old["ce_interval"]["upper"])
    margin = F(1, 1 << 32)
    return {"new_minus_old_quantized_ce_lower": pair(low),
            "required_unquantized_margin": pair(margin), "strictly_accepted": low > margin,
            "unquantized_ce_gain_lower": pair(low-margin)}


def content_gate(old, new):
    for field in ("schema", "contexts", "paths_per_context", "denominator",
                  "canonical_paths_sha256", "context_ids"):
        need(old[field] == new[field], "same fixed canonical quality measure")
    before, after = ([fraction(x) for x in c["quality_means"]] for c in (old, new))
    gains = [b-a for a, b in zip(before, after)]
    complete, improved = new["incomplete_path_count"] == 0, all(x > 0 for x in gains)
    return {"schema": "actual-completion-and-content-gate-v1", "mu_denominator": 584,
            "canonical_paths_sha256": new["canonical_paths_sha256"], "context_ids": new["context_ids"],
            "quality_before": [pair(x) for x in before], "quality_after": [pair(x) for x in after],
            "quality_gain": [pair(x) for x in gains], "strict_per_modality_threshold": ["0", "1"],
            "candidate_incomplete_path_count": new["incomplete_path_count"],
            "all_candidate_paths_complete": complete, "all_modalities_strictly_improved": improved,
            "content_gate_passed": complete and improved,
            "incomplete_path_locations_preserved_in_actual_trees": True,
            "selection_uses_evaluation_targets": False}


def manifests_and_lifecycle(files, spec):
    for key, name in (("root_manifest", "ARTIFACT_MANIFEST.json"),
                      ("parent_receipt", "parent_receipt.json"),
                      ("verification", "calculation/verification.json")):
        need(ident(files[name]) == pin(spec[key], "externally received "+key), "primary pin "+key)
    outer = parse(files["ARTIFACT_MANIFEST.json"])
    expected = {n: ident(b) for n, b in files.items() if n != "ARTIFACT_MANIFEST.json"}
    need(outer["schema"] == "hepta.neural-media.policy-fixed-generator.parent-artifacts.v1" and
         outer["manifest_excludes_itself"] is True and
         outer["external_input_and_source_originals_excluded"] is True and
         type(outer["files"]) is dict and len(outer["files"]) == 119 and outer["files"] == expected,
         "119 exact outer entries plus manifest")
    child = {n[len("calculation/"):]: b for n, b in files.items() if n.startswith("calculation/")}
    manifest = parse(child["ARTIFACT_MANIFEST.json"])
    need(manifest["schema"] == "neural-media-artifact-manifest-policy-fixed-generator-v1" and
         type(manifest["files"]) is list and len(manifest["files"]) == 114, "child manifest schema")
    listed = {r["name"]: r for r in manifest["files"]}
    need(len(listed) == 114 and listed == {n: {"name": n, **ident(b)} for n, b in child.items()
                                         if n != "ARTIFACT_MANIFEST.json"} and
         manifest["total_before_manifest"] == sum(r["bytes"] for r in listed.values()) and
         manifest["verification_sha256"] == digest(child["verification.json"]) and
         manifest["output_cap"] == TOTAL, "114 exact child entries plus manifest")
    parent, phase, v = (parse(files[n]) for n in
                       ("parent_receipt.json", "child_phase.json", "calculation/verification.json"))
    need(parent["schema"] == "hepta.neural-media.policy-fixed-generator.parent.v1" and
         all(parent[k] is True for k in ("passed", "all_admitted_originals_after_verified",
                                        "child_started", "group_absent")) and
         parent["source_identity"] == {"bytes": 45750, "sha256": PARENT_SHA} and
         parent["plan_identity"] == {"bytes": 8745, "sha256": PLAN_SHA} and
         parent["automatic_retries"] == 0 and parent["deployment_accepted"] is False,
         "saved parent success and fixed source/plan")
    need(phase["complete"] is True and type(phase["exit_code"]) is int and phase["exit_code"] == 0
         and phase["group_absent"] is True and phase["timeout"] is False
         and phase["log_overflow"] == [] and "failure" not in phase
         and phase["cleanup_deadline_exceeded"] is False
         and phase["unexpected_group_after_leader"] is False and phase["automatic_retries"] == 0,
         "saved complete child lifecycle")
    need(phase["logs"] == {n: ident(files["child."+n]) for n in ("stdout", "stderr")},
         "complete saved child log bytes")
    need(parent["child_result"]["verification"] == ident(child["verification.json"]) and
         parent["child_result"]["child_files"] == 115 and
         parent["child_result"]["child_output_bytes"] == sum(map(len, child.values())),
         "parent child result exact identities")
    need(v["schema"] == "natural-neural-media-policy-fixed-generator-v1" and
         v["completed"] is True and v["input_and_source_postcheck_passed"] is True and
         v["source_manifest_sha256"] == MANIFEST_SHA and
         v["input_bank"]["manifest_sha256"] == BANK_PIN[1] and
         v["model_parameters"] == 827123 and v["trainable_parameters"] == 827008 and
         v["frozen_policy_parameters"] == 115 and v["proposal_count_completed"] == 1 and
         v["actual_tree_count"] == 32 and v["strict_batch_count"] == 4 and
         v["large_encoder_new_forward_calls_in_worker"] == 0, "fixed Q1 saved execution scope")
    need(all(v[k] is False for k in ("deployment_accepted", "foundation_encoder_trained",
             "pretrained_decoder_used", "natural_population_improvement_established",
             "full_neural_global_optimality_established")), "no promoted scientific claims")
    return parent, phase, v


def checkpoints(files, v):
    names = ("checkpoints/initial.f32le", "checkpoints/"+ARM+"_proposal_01.f32le")
    blobs = [files["calculation/"+n] for n in names]
    need(all(len(b) == 3308492 for b in blobs) and digest(blobs[0]) == INITIAL_SHA and
         digest(blobs[0][57088:57548]) == POLICY_SHA and
         blobs[0][57088:57548] == blobs[1][57088:57548], "whole latest state and frozen 115 words")
    shapes = [("adapter_w", [4, 4, 768]), ("adapter_b", [4, 4]), ("flow1_w", [32, 44]),
              ("flow1_b", [32]), ("flow2_w", [16, 32]), ("flow2_b", [16]),
              ("policy_w", [5, 22]), ("policy_b", [5])]
    shapes += [(f"head{m}_{kind}", [d, 16] if kind == "w" else [d])
               for m, d in enumerate((16448, 3072, 16000, 12288)) for kind in ("w", "b")]
    layout, offset = [], 0
    for name, shape in shapes:
        size = math.prod(shape)*4
        layout.append({"name": name, "shape": shape, "offset": offset, "bytes": size})
        offset += size
    need(offset == 3308492, "complete checkpoint block layout")
    for name, body in zip(names, blobs):
        need(all(math.isfinite(x[0]) and abs(x[0]) <= 4 for x in struct.iter_unpack("<f", body)),
             "all original F32 parameter words finite/in box, no model import")
        saved = parse(files["calculation/"+name.replace(".f32le", ".layout.json")])
        need(saved == {"layout": layout, "parameters": 827123,
                       "initial_fusion": "typed-text-image-audio-video-4x768-to-4x4-v2",
                       "static_output_feedback": False, "sha256": digest(body)}, "exact saved layout")
    init = parse(files["calculation/initialization.json"])
    need(v["continuation"] == init and init["selected_index"] == 855 and
         init["selected_checkpoint_sha256"] == INITIAL_SHA and init["selected_policy_sha256"] == POLICY_SHA
         and init["initializer_called"] is False and init["new_policy_search"] is False and
         init["derived_selected_layout_not_original"] is True and
         v["fresh_selected_baseline_verified"] is True and v["policy_parameters_unchanged"] is True and
         v["policy_probabilities_and_count_law_frozen"] is False, "continuation role and scope")
    return names, blobs


def cross_check(files, parent, v, batches, selection):
    initial, candidate = batches["train_initial"], batches["round_01/actual"]
    selected = selection["best_all_policy"]
    need(selected["candidate_index"] == 855 and selection["evaluation_used"] is False and
         initial["input_sha256"] == selected["interval"]["input_sha256"] and
         all(initial["interval"][k] == x for k, x in selected["interval"].items()) and
         initial["content"]["quality_means"] == selected["qualities_and_cost"]["fixed_mu_quality"],
         "actual selected855 fresh baseline numerical/identity fields")
    old_trees = initial["trees"]
    need([n["integer_counts"] for t in old_trees for n in t["record"]["policy_nodes"]] ==
         selected["node_counts"] and "".join(n["policy_f32_hex"] for t in old_trees
         for n in t["record"]["policy_nodes"]) == selected["node_policy_f32le_hex"] and
         [l["count"] for t in old_trees for l in t["record"]["leaves"]] ==
         selected["all_canonical_leaf_counts"], "all saved baseline nodes and leaves")
    names, bodies = checkpoints(files, v)
    decision = parse(files["calculation/"+ARM+"/round_01/decision.json"])
    gate = compare_intervals(initial["interval"], candidate["interval"])
    content = content_gate(initial["content"], candidate["content"])
    commit = gate["strictly_accepted"] and content["content_gate_passed"]
    need(decision["arm"] == ARM and decision["round"] == 1 and decision["gate"] == gate and
         decision["content_gate"] == content and type(decision["committed"]) is bool and
         decision["committed"] is commit and decision["ndu_and_content_passed"] is commit and
         decision["ungated_control"] is False and decision["selection_used_evaluation_targets"] is False
         and decision["frozen_policy_sha256"] == POLICY_SHA and
         decision["old_checkpoint_sha256"] == digest(bodies[0]) and
         decision["proposed_checkpoint_sha256"] == digest(bodies[1]) and
         decision["strict_reference_input_sha256"] == candidate["input_sha256"], "original CE and B decision")
    retained = int(commit)
    need(decision["retained_checkpoint_sha256"] == digest(bodies[retained]) and
         v["rounds"] == [decision] and v["final_checkpoints"] ==
         {ARM: {"name": names[retained], **ident(bodies[retained])}}, "whole HOLD/commit transition")
    proposal = parse(files["calculation/"+ARM+"/round_01/proposal.json"])
    need(proposal["old_checkpoint_sha256"] == digest(bodies[0]) and
         proposal["candidate_checkpoint_sha256"] == digest(bodies[1]) and
         proposal["generator_parameters"] == 827008 and proposal["frozen_policy_parameters"] == 115
         and proposal["gradient_block_count"] == 14 and proposal["policy_bytes_unchanged"] is True
         and proposal["frozen_policy_sha256"] == POLICY_SHA, "saved proposal source/parameter roles")
    before, after = batches["eval_initial"], batches["eval_final"]
    comparison = {"arm": ARM, "same_checkpoint_initial": digest(bodies[0]),
                  "final_checkpoint": digest(bodies[retained]),
                  "finite_evaluation_pairwise": compare_intervals(before["interval"], after["interval"]),
                  "held_out_participants": list(IDS[:8]), "natural_population_confidence_claimed": False,
                  "training_set_gate_guarantees_evaluation_gain": False,
                  "evaluation_content_before": before["content"], "evaluation_content_after": after["content"],
                  "evaluation_content_used_for_selection": False}
    need(v["comparisons"] == [comparison] and v["final_arm_pairwise_comparisons"] == {ARM: {}},
         "eval numerical report after selection, no population promotion")
    if not commit:
        need(files["calculation/"+ARM+"/eval_initial/interval_input.json"] ==
             files["calculation/"+ARM+"/eval_final/interval_input.json"], "HOLD eval law bytes equal")
        for i in range(8):
            a = f"calculation/{ARM}/eval_initial/tree_{i:02d}.payloads.bin"
            b = f"calculation/{ARM}/eval_final/tree_{i:02d}.payloads.bin"
            need(files[a] == files[b], "HOLD canonical output bytes retained")
    representatives = parse(files["calculation/"+ARM+"/representatives.json"])
    need(len(representatives) == 8, "eight representative selections")
    for i, tree in enumerate(after["trees"]):
        record = tree["record"]
        leaf_id = min(range(73), key=lambda j: (-record["leaves"][j]["count"], j))
        leaf, items = record["leaves"][leaf_id], []
        bundle = files[tree["bundle_name"]]
        for m, pid in enumerate(leaf["payload_ids"]):
            name = f"{ARM}/representatives/packet_{i:02d}/{MODES[m]}{EXTENSIONS[m]}"
            offset, size = record["payload_storage"]["offsets"][pid], record["payloads"][pid]["bytes"]
            need(files["calculation/"+name] == bundle[offset:offset+size], "representative exact canonical bytes")
            items.append({"name": name, **ident(files["calculation/"+name])})
        need(representatives[i] == {"packet_index": i, "leaf_index": leaf_id, "count": leaf["count"],
                                   "selection_uses_target": False, "files": items}, "max mass/source-order selection")
    payload_bytes = sum(t["bundle_bytes"] for b in batches.values() for t in b["trees"])
    need(v["canonical_tree_payload_bundle_files"] == 32 and v["canonical_tree_payloads_saved"] == 2432 and
         v["canonical_tree_payload_bytes"] == payload_bytes and
         v["all_canonical_tree_payloads_saved"] is True and v["proposal_repair_payloads_fully_saved"] is False and
         parent["child_result"]["canonical_media"] ==
         {"bundles": 32, "payloads": 2432, "bytes": payload_bytes, "all_original_slices_hashed": True,
          "media_decoding_or_rescoring_performed_by_parent": False}, "complete canonical media scope")
    REPORT.update(decision=decision, evaluation=comparison, canonical_payload_bytes=payload_bytes,
                  bundles=32, payloads=2432, retained_checkpoint={"name": names[retained], **ident(bodies[retained])},
                  stored_quality_reward_arithmetic_checked=True, interval_endpoint_algorithm_reexecuted=False,
                  saved_policy_word_integerization_checked=True, raw_public_history_digests_checked=True,
                  weighted_quality_floor_implemented=False, fixed_mu_equals_weighted_quality_claimed=False)

def main():
    global DEADLINE
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-sha256", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--input-sha256", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    started = time.monotonic()
    DEADLINE = started+120
    output = Path(args.output)
    if not output.is_absolute() or output.parent.resolve() != output.parent or output.exists():
        raise ValueError("fresh report path with canonical existing parent")
    code, spec = 1, None
    try:
        source_raw = read_file(Path(__file__).absolute(), 65536)
        need(hx(args.source_sha256, 64) and digest(source_raw) == args.source_sha256,
             "externally fixed receiver source")
        request = read_file(args.input, 131072)
        need(hx(args.input_sha256, 64) and digest(request) == args.input_sha256, "external receiver input SHA")
        spec = parse(request)
        need(type(spec) is dict and set(spec) == {"schema", "artifact_source", "root_manifest",
             "parent_receipt", "verification", "references", "normal_terminal_original"} and
             spec["schema"] == "hepta.q1.saved-data-input.v1", "exact receiver input interface")
        source = spec["artifact_source"]
        need(output != Path(args.input) and output != Path(source["path"]) and
             (source["kind"] != "directory" or not output.is_relative_to(Path(source["path"]))),
             "report outside immutable artifact source")
        need(set(spec["references"]) == {"bank_manifest", "accepted_selection", "run_bound"},
             "exact independent original reference roles")
        reference_pins = {"bank_manifest": BANK_PIN, "accepted_selection": SELECTION_PIN,
                          "run_bound": (8745, PLAN_SHA)}
        refs = {}
        for role, expected in reference_pins.items():
            row = spec["references"][role]
            need(type(row) is dict and set(row) == {"path", "identity"} and output != Path(row["path"]),
                 "external reference path")
            need(row["identity"] == {"bytes": expected[0], "sha256": expected[1]}, "fixed reference pin")
            body = read_file(row["path"], 262144)
            need(ident(body) == row["identity"], "complete reference original")
            refs[role] = parse(body)
        terminal = spec["normal_terminal_original"]
        if terminal is not None:
            need(type(terminal) is dict and set(terminal) == {"path", "identity"} and
                 output != Path(terminal["path"]), "external terminal raw role")
            body = read_file(terminal["path"], 262144)
            need(ident(body) == pin(terminal["identity"], "normal terminal pin", 262144), "normal terminal raw")
            REPORT["normal_terminal_original"] = terminal["identity"]
        else:
            REPORT["normal_terminal_original"] = None
        REPORT["normal_terminal_interpretation_required_separately"] = True
        caps = {"calculation/"+n: size for n, size in child_caps().items()}
        caps.update({"child.stdout": 32768, "child.stderr": 32768, "child_phase.json": 131072,
                     "parent_receipt.json": 131072, "ARTIFACT_MANIFEST.json": 131072})
        REPORT["stage"] = "complete-originals"
        files = load_artifacts(source, caps)
        parent, phase, verification = manifests_and_lifecycle(files, spec)
        bank = refs["bank_manifest"]
        need(bank["schema"] == "epic16-neural-media-bank-v1" and len(bank["packets"]) == 16,
             "frozen sixteen packet bank")
        for i, packet in enumerate(bank["packets"]):
            need(packet["video_id"] == IDS[i] and packet["participant_id"] == IDS[i].split("_")[0]
                 and packet["split"] == ("eval" if i < 8 else "train") and
                 packet["mask"] == [1, 1, 1, 1], "fixed participant split without relabeling")
            for role in ("inputs", "targets"):
                need(len(packet[role]) == 4, "four ordered reference modalities")
                for m, item in enumerate(packet[role]):
                    need(item["name"] == f"packets/{i:02d}/{role}.{MODES[m]}{EXTENSIONS[m]}" and
                         integer(item["bytes"], 1, 32768) and hx(item["sha256"], 64),
                         "input/target distinct role and modality identity")
        need(len({p["participant_id"] for p in bank["packets"]}) == 16, "participant isolation")
        REPORT["stage"] = "stored-tree-data"
        batches = {batch: batch_check(files, batch, bank["packets"][8:] if j < 2 else bank["packets"][:8])
                   for j, batch in enumerate(BATCHES)}
        need(verification["continuation"]["originals"] ==
             refs["run_bound"]["policy_continuation"]["originals"], "nine input roles equal frozen RUN")
        cross_check(files, parent, verification, batches, refs["accepted_selection"])
        REPORT["tree_mapping"] = [
            {"batch": batch, "context_index": i, "video_id": tree["record"]["video_id"],
             "targets_sha256": tree["record"]["targets_sha256"],
             "bundle": {"name": tree["bundle_name"], **ident(files[tree["bundle_name"]])},
             "payloads": 76, "per_mode_payloads": 19, "leaves": 73, "integer_total": 1024,
             "recorded_quality_means_not_media_rescored": result["content"]["quality_means"]}
            for batch, result in batches.items() for i, tree in enumerate(result["trees"])]
        REPORT["stage"] = "input-postcheck"
        if source["kind"] == "zip":
            need(ident(read_file(source["path"], ZIP_CAP)) == source["zip_identity"],
                 "complete ZIP unchanged at final read")
        else:
            root = Path(source["path"])
            found = set()
            for base, dirs, names in os.walk(root, followlinks=False):
                for name in dirs+names:
                    p = Path(base)/name
                    need(not p.is_symlink(), "final directory has no symlink")
                found.update((Path(base)/n).relative_to(root).as_posix() for n in names)
            need(found == set(files), "final local file namespace")
            for name, body in files.items():
                need(read_file(root/name, caps[name]) == body, "whole local original unchanged")
        for role, row in spec["references"].items():
            need(ident(read_file(row["path"], 262144)) == row["identity"], "reference unchanged "+role)
        need(read_file(args.input, 131072) == request, "receiver request unchanged")
        need(read_file(Path(__file__).absolute(), 65536) == source_raw, "receiver source unchanged")
        REPORT.update(complete=True, stage="complete", input_identity=ident(request),
                      receiver_source_identity=ident(source_raw), python_version=sys.version,
                      root_manifest=ident(files["ARTIFACT_MANIFEST.json"]),
                      parent_receipt=ident(files["parent_receipt.json"]),
                      verification=ident(files["calculation/verification.json"]),
                      raw_targets_rehashed=False, targets_bound_to_complete_frozen_bank_manifest=True,
                      original_headers_and_scores_not_recreated=True,
                      source_parent_reported_passed=parent["passed"],
                      full_reception_does_not_imply_generator_commit=True)
        code = 0
    except Exception as error:
        REPORT.update(error_type=type(error).__name__, error=str(error)[:2048], complete=False,
                      prefix_or_failed_validation_not_success=True)
    REPORT["elapsed_before_report_seconds"] = time.monotonic()-started
    body = canonical(REPORT)+b"\n"
    if len(body) > 1 << 20:
        REPORT["complete"] = False
        body = canonical({"schema": REPORT["schema"], "complete": False,
                          "error": "receiver report exceeded independent 1MiB cap"})+b"\n"
        code = 1
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(body)
    print(json.dumps({"complete": REPORT["complete"], "report": ident(body), "checks": REPORT["checks"]}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
