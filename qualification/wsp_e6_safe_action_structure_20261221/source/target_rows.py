"""Lossless full-input targets and exact dyadic score arithmetic."""
import gzip
import hashlib
import json
import struct
import zipfile
from fractions import Fraction as F


def load_group_records(path, expected):
    raw = path.read_bytes()
    assert len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"]
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("MANIFEST.json"))
        assert set(archive.namelist()) == set(manifest) | {"MANIFEST.json"}
        data = {n: archive.read(n) for n in manifest}
        for name, pin in manifest.items():
            assert len(data[name]) == pin["bytes"] and hashlib.sha256(data[name]).hexdigest() == pin["sha256"]
    keys_raw, ids_raw = data["GROUP_KEYS.raw406"], data["ROW_TO_GROUP.u32le"]
    assert len(keys_raw) == 48139*406 and len(ids_raw) == 76984*4
    keys = [keys_raw[i:i+406] for i in range(0, len(keys_raw), 406)]
    assert all(a < b for a,b in zip(keys, keys[1:]))
    ids = struct.unpack("<76984I", ids_raw)
    assert set(ids) == set(range(48139))
    rows = json.loads(gzip.decompress(data["TARGET_ROWS.private.json.gz"]))
    assert len(rows) == 76984
    groups = [None]*48139
    for index, (row, gid) in enumerate(zip(rows, ids)):
        assert keys[gid][384:390] == bytes(row["legal_mask"])
        assert type(row["target"]) is int and 0 <= row["target"] < 6 and keys[gid][384+row["target"]]
        assert row["target"] == (row["old_action"] if row["unsafe"] else row["e6_action"])
        assert row["target"] in row["required_allowed"]
        identity = (row["target"], row["old_action"], row["e6_action"])
        if groups[gid] is None:
            groups[gid] = dict(key=keys[gid], target=identity[0], old=identity[1], e6=identity[2], rows=[])
        assert identity == (groups[gid]["target"], groups[gid]["old"], groups[gid]["e6"])
        groups[gid]["rows"].append(index)
    assert sum(r["unsafe"] for r in rows) == 227
    assert sum(r["target"] != r["e6_action"] for r in rows) == 227
    assert sum(r["target"] == r["e6_action"] != r["old_action"] for r in rows) == 752
    assert all(not r["original49"] or r["target"] == r["e6_action"] for r in rows)
    comparisons = sum(sum(r["legal_mask"])-1 for r in rows)
    strict = sum(sum(r["legal_mask"][:r["target"]]) for r in rows)
    assert (comparisons, strict) == (212182, 139227)
    return dict(keys=keys, ids=ids, groups=groups, rows=rows, data=data,
                raw_comparisons=comparisons, raw_strict=strict)


def hidden_fractions(key):
    values = struct.unpack("<48d", key[:384])+(1.0,)
    assert all(-1 <= x <= 1 for x in values)
    return [F.from_float(x) for x in values]


def fixed_scores(key):
    x,y = struct.unpack("<2d", key[390:])
    return {0:F(0), 4:F.from_float(x), 5:F.from_float(y)}


def dyadic_dot(a, b):
    """Exact product sum using a single power-of-two denominator."""
    assert len(a) == len(b) == 49
    assert all(x.denominator & (x.denominator-1) == 0 for x in a+b)
    terms = [(x.numerator*y.numerator, x.denominator.bit_length()+y.denominator.bit_length()-2)
             for x,y in zip(a,b) if x and y]
    if not terms:
        return F(0)
    power = max(p for _,p in terms)
    return F(sum(n << (power-p) for n,p in terms), 1 << power)


def check_exact_targets(records, q, save, budget):
    assert len(q) == 147
    minimum, witness, failed, checked, strict, forms = None, None, [], 0, 0, 0
    digest = hashlib.sha256()
    for gid, group in enumerate(records["groups"]):
        if gid % 256 == 0: budget("complete_stored_exact_target_groups", gid)
        h = hidden_fractions(group["key"])
        score = fixed_scores(group["key"])
        for action in (1,2,3):
            score[action] = dyadic_dot(h, q[49*(action-1):49*action]); forms += 1
        target = group["target"]
        for competitor, legal in enumerate(group["key"][384:390]):
            if not legal or competitor == target: continue
            margin = score[target]-score[competitor]
            is_strict = competitor < target
            good = margin > 0 if is_strict else margin >= 0
            item = dict(group=gid, target=target, competitor=competitor,
                        strict=is_strict, margin_exact=str(margin), passed=good)
            digest.update((json.dumps(item, sort_keys=True, separators=(",",":"))+"\n").encode())
            if not good: failed.append(item)
            if minimum is None or margin < minimum: minimum, witness = margin, item
            checked += 1; strict += is_strict
    save("EXACT_TARGET_FAILED_ROWS.private.json.gz", failed)
    return dict(passed=not failed, complete_raw_rows=76984, complete_groups=48139,
                unique_pairwise_checks=checked, unique_strict_checks=strict,
                raw_comparisons=records["raw_comparisons"], raw_strict=records["raw_strict"],
                exact_Q_forms=forms, exact_Q_product_terms=forms*49, failed_comparisons=len(failed),
                minimum_margin_exact=str(minimum), minimum_witness=witness,
                full_ordered_margin_stream_sha256=digest.hexdigest(), actual_head_semantics_checked=False)
