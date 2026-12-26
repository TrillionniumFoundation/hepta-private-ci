"""Independent saved-payload reader for the old training trees and new transfer trees."""
from fractions import Fraction as F
from hashlib import sha256
import io
import json
import struct
import zipfile
import zlib

import numpy as np

from prepare import ARCHIVE, BANK, BANK_JSON, bound

OLD = "7e9ee6d7fd5e7685f734a74f4e168ce661cf56df28a85f964974d991cc6eed14"
PRICE = [4, 8, 8, 16]


def check(test, label):
    if not test:
        raise ValueError(label)


def fraction(pair):
    return F(*map(int, pair))


def decode(m, data):
    if m == 0:
        try:
            data.decode()
        except UnicodeDecodeError:
            return None
        return data if len(data) <= 63 else None
    if m == 1:
        check(data[:8] == b"\x89PNG\r\n\x1a\n" and data[37:41] == b"IDAT", "png")
        size = int.from_bytes(data[33:37], "big")
        rgb = np.frombuffer(zlib.decompress(data[41:41+size]), np.uint8).reshape(32, 97)
        check(not rgb[:, 0].any(), "scanlines")
        return rgb[:, 1:].astype(np.int64).ravel()
    if m == 2:
        check(len(data) == 32044 and data[8:12] == b"WAVE" and data[36:40] == b"data", "pcm")
        return np.frombuffer(data[44:], "<i2").astype(np.int64)
    check(len(data) == 12616 and data[8:12] == b"AVI ", "avi")
    start = data.index(b"movi") + 4
    frames = np.frombuffer(data, np.uint8, 4 * 3080, start).reshape(4, 3080)
    check(all(bytes(h) == b"00db\x00\x0c\0\0" for h in frames[:, :8]), "frame")
    return frames[:, 8:].reshape(4, 32, 32, 3)[:, ::-1, :, ::-1].astype(np.int64).ravel()


def quality(m, x, y):
    if x is None:
        return F(0)
    if m:
        diff = x-y
        return 1 - F(int(diff @ diff), len(diff) * (65535 if m == 2 else 255)**2)
    d = list(range(len(x)+1))
    for i, a in enumerate(y):
        prev, d[0] = d[0], i+1
        for j, b in enumerate(x):
            prev, d[j+1] = d[j+1], min(d[j]+1, d[j+1]+1, prev+(a != b))
    return 1 - F(d[-1], max(len(x), len(y), 1))


def position(path):
    i = 0
    for m, sign in zip(path[::2], path[1::2]):
        check(0 <= m < 4 and sign in (-1, 1), "path")
        i = 8*i + 1 + 2*m + int(sign == 1)
    return i


def charge(i):
    if not i:
        return F(33, 256)
    m = (i-1) % 8 // 2
    if i <= 8:
        return F(41+PRICE[m], 256)
    return F(40+PRICE[m]+PRICE[((i-1)//8-1)//2], 256)


def panel(path):
    z = zipfile.ZipFile(io.BytesIO(bound(path.read_bytes(), BANK)))
    items = json.loads(bound(z.read("BANK_MANIFEST.json"), BANK_JSON))["packets"]
    check([x["split"] for x in items] == ["eval"]*8 + ["train"]*8, "split")
    return items, [[decode(m, bound(z.read(t["name"]), t["sha256"]))
                    for m, t in enumerate(row["targets"])] for row in items]


def counts(row):
    probs = list(map(F, struct.unpack("<5f", bytes.fromhex(row["policy_f32_le_hex"]))))
    y = [11*p/sum(probs) for p in probs]
    nums = [int(x)+1 for x in y]
    for j in sorted(range(5), key=lambda k: int(y[k])-y[k])[:16-sum(nums)]:
        nums[j] += 1
    check(row["integer_counts"] == nums and sum(nums) == 16, "count16")
    return nums


def read_tree(get, scores, packet, targets, case):
    raw = get("GENERATION.json")
    check(sha256(raw).hexdigest() == scores["generation_sha256"], "scores binding")
    g = json.loads(raw)
    check(g["model_before"] == g["model_after"] and
          g["input"]["embedding_sha256"] == packet["embedding"]["sha256"], "input/model")
    check([len(g[k]) for k in ("policy_nodes", "leaves", "payloads", "edges")] == [9,73,76,81],
          "shape")
    decoded, hashes, all_q = [], [], []
    for j, p in enumerate(g["payloads"]):
        m = p["mode_index"]
        x = decode(m, bound(get(p["original_file"]), p["sha256"]))
        check(p["index"] == j and p["decoded_valid"] == (x is not None), "payload")
        decoded.append(x)
        hashes.append(p["sha256"])
        all_q.append([quality(m, x, t[m]) for t in targets])
    policies = [counts(node) for node in g["policy_nodes"]]
    rows = [None]*73
    for leaf, score in zip(g["leaves"], scores["leaves"], strict=True):
        path = leaf["private_path"]
        i = position(path)
        check(rows[i] is None and leaf["depth"] == (0 if i == 0 else 1 if i <= 8 else 2), "bijection")
        if i == 0:
            mass = 64*policies[0][4]
        else:
            child = position(path[:2])
            mass = policies[0][path[0]] * policies[child][path[2]] * (2 if path[2] == 4 else 1)
        check(leaf["count"] == mass and fraction(score["probability"]) == F(mass,1024), "mass")
        state = g["policy_nodes"][i]["state"] if i < 9 else leaf["state"]
        cache = state["payload_cache"]
        check(leaf["state"]["payload_cache"] == cache and
              [g["payloads"][v]["mode_index"] for v in cache] == list(range(4)), "cache")
        q = [[all_q[v][t] for v in cache] for t in range(16)]
        gross = [sum(v)/8 + min(v)/2 for v in q]
        check(q[case] == list(map(fraction, score["modal_quality"])) and
              gross[case] == fraction(score["joint_quality"]) and
              charge(i) == fraction(score["fee"]) and
              gross[case] - charge(i) == fraction(score["net_reward"]), "independent quality/fee")
        valid = all(decoded[v] is not None for v in cache)
        text = bool(decoded[cache[0]])
        check([valid, text] == [score["all_payloads_valid"], score["text_valid_nonempty"]], "flags")
        rows[i] = dict(key=state["public_key_sha256"], cache=[hashes[v] for v in cache],
                       q=q[case], gross=gross, mass=mass, valid=valid, text=text)
    check(sum(r["mass"] for r in rows) == 1024, "terminal mass")
    return rows


def old_trees(bank, past, selected):
    items, targets = panel(bank)
    for label, path, digest, prefix in [
        ("00", past, OLD, "science/actual/before"),
        ("11", selected, ARCHIVE, "science/candidates/step_1_128")]:
        with zipfile.ZipFile(io.BytesIO(bound(path.read_bytes(), digest))) as z:
            for i in range(8, 16):
                def get(name, root=f"{prefix}/context_{i:02d}/"):
                    return z.read(root + name)
                yield label, i, read_tree(get, json.loads(get("SCORES.json")), items[i], targets, i)


def new_trees(bank, archive, index):
    items, targets = panel(bank)
    with zipfile.ZipFile(io.BytesIO(bound(archive.read_bytes(), index["archive"]["sha256"]))) as z:
        files = json.loads(z.read("FILE_MANIFEST.json"))["files"]
        check(len(files) == 129 and set(z.namelist()) == set(files) | {"FILE_MANIFEST.json"},
              "archive manifest")
        def take(name):
            return bound(z.read(name), files[name]["sha256"])
        check(json.loads(take("run.json"))["trees"] == 64, "completed")
        for arm in ("00", "01", "10", "11"):
            for i in range(16):
                prefix = f"{arm}_{i:02d}"
                with zipfile.ZipFile(io.BytesIO(take(prefix+".zip"))) as pack:
                    yield arm, i, read_tree(pack.read, json.loads(take(prefix+".json")),
                                            items[i], targets, i)
