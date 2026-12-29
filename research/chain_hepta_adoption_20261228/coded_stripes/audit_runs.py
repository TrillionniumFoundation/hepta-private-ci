"""Offline reconciliation of two fixed receipt sets. Python 3.10+, stdlib only."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PINS = {
    "audit371.py": "58fba9ac3384db74a2761fefb5567fd027f18257a8139666cb86a21969d2f40a",
    "parity371.py": "0aff8e0e55f988cc2967d0bef739763b4129cd2030a65de3df94b7fcb46ee582",
    "schedule.json": "4804ccbe97dcb52b9ef802cc48d77598949c05fc58878028602142b7ccfea6d7",
}
PROJECTION = "42afd65c5e0bc8eeb8ea50e5ae4b33b9c637a1c9bf7070ced11cad42f4ce537e"
REF_FILE = "0527e6e67332b6d30947a1956e2165a13e8aacad22cfbd7530fc78a52ebaa4e4"
REF_FIELDS = "fa99a9b0efeffd73875b170603f3b7f54e2d98955f30f1f1c0b98202e76815ea"
PACK_FILE = "2f416141f0d16d129beba97e5da0855317e867c41da7d0403448d4c63bbe01c5"
RUNS = {"371": ("AB", "AC", "BC"), "373": ("",)}
SCORES = (1, 3, 4, 5)
ROLES = "ABC"
HALVES = (72, 1102, 1102, 1102, 1102, 1102)
N = 2 * sum(HALVES)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(blob):
    return sha256(blob).hexdigest()


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def map_values(x, change):
    if isinstance(x, dict):
        return {k: map_values(v, change) for k, v in x.items()}
    if isinstance(x, list):
        return [map_values(v, change) for v in x]
    if isinstance(x, str):
        return change(x)
    return x


def encode(document):
    counts = Counter()
    def visit(value):
        require(not value.startswith("@"), "reserved notation")
        if re.fullmatch(r"[a-f0-9]{64}|[a-f0-9]{78}", value):
            counts[value] += 1
    map_values(document, visit)
    table = sorted(value for value, n in counts.items() if n > 1)
    aliases = {s: "@" + str(i) for i, s in enumerate(table)}
    data = map_values(document, lambda s: aliases.get(s, s))
    return (compact(dict(strings=table, data=data)) + "\n").encode()


def decode(blob):
    doc = json.loads(blob)
    def restore(s):
        return doc["strings"][int(s[1:])] if s.startswith("@") else s
    restored = map_values(doc["data"], restore)
    require(encode(restored) == blob, "canonical receipt projection")
    return restored


def keys(run):
    names = set(ROLES) | {"transfer", "totals"}
    for g in RUNS[run]:
        names.update("g" + g + str(i) for i in range(6))
        names.update("s" + g + str(i) for i in SCORES)
        if g:
            names.add("r" + g)
    return names


def projection(root):
    # Optional reproduction by the data holder. The default audit uses no
    # source directories. Only role labels and relative times are retained.
    ref = (root / "exp365/evidence.json").read_bytes()
    require(sha(ref) == REF_FILE, "reference file")
    history = json.loads(ref)
    data = {
        "schema": "three-role-runs-v1", "expected": history["expected"],
        "tile_keys": history["pack"]["ids"], "first": {},
    }
    for v, field in [("F", "s1"), ("M", "s3")]:
        record = history[field]
        require(record["packed"] == data["expected"][v]["packed"], "first version")
        data["first"][v] = [record["first_hit"], record["trial"]["first_score"]]
    origin = None
    role = {}
    for run in RUNS:
        folder = root / ("recap" + run)
        source = (folder / "pack.json").read_bytes()
        require(sha(source) == PACK_FILE, "shared packing record")
        pack = json.loads(source)
        zero = pack["start"]
        pack["start"] = 0
        pack["stop"] -= zero
        data["pack"] = pack
        require({p.stem for p in folder.glob("*.json")} == keys(run) | {"pack"}, "record scope")
        rows = {k: json.loads((folder / (k + ".json")).read_bytes()) for k in keys(run)}
        for k, record in rows.items():
            if k in ("transfer", "totals"):
                continue
            clock = record["trial"] if k.startswith("s") else record
            shift = clock["start"] if k in ("B", "C") else zero
            clock["start"] -= shift
            clock["stop"] -= shift
        for item in rows["transfer"]:
            require(set(item) == {"n", "len", "sha", "utc", "host", "to"}, "relay fields")
            if item["n"].endswith(".pkg"):
                role[item["host"]] = "A"
                role[item["to"]] = item["n"][0]
        require(len(role) == 3 and set(role.values()) == set(ROLES), "role mapping")
        for item in rows["transfer"]:
            t = datetime.fromisoformat(item.pop("utc").replace("Z", "+00:00"))
            if origin is None:
                origin = t
            item["relative_ms"] = (t - origin) // datetime.resolution // 1000
            item["source"] = role[item.pop("host")]
            item["destination"] = role[item.pop("to")]
        data[run] = rows
    return data


def schedule_rows(schedule):
    # Enumerate every pair per slot from scratch. Timing is a scenario
    # parameter, never a measurement of this relay or of its hosts.
    require(schedule["format"] == "P373" and schedule["order"] == ROLES
            and schedule["mask"] == 63 and schedule["live"] == 7
            and schedule["length"] == list(HALVES) and schedule["units_per_ms"] == 800,
            "schedule dimensions")
    answers = []
    for case, (rate, start) in enumerate(schedule["cases"]):
        options = []
        for pairs in product((3, 5, 6), repeat=6):
            masks = [sum(1 << i for i, pair in enumerate(pairs) if pair & bit)
                     for bit in (1, 2, 4)]
            loads = [sum(b for i, b in enumerate(HALVES) if m & (1 << i)) for m in masks]
            finish = [800 * t + 800 * b // s if b else 0
                      for b, t, s in zip(loads, start, rate)]
            require(sum(loads) == N and all(800 % s == 0 for s in rate), "exact integer cost")
            options.append(dict(pairs=list(pairs), masks=masks, bytes=loads,
                                finish_ticks=finish, ticks=max(finish), active=sum(map(bool, loads))))
        options.sort(key=lambda r: (r["ticks"], r["active"], r["pairs"]))
        best = options[0]
        ties = [r for r in options if r["ticks"] == best["ticks"]]
        answers.append(dict(best, case=case, options=len(options), time_winners=len(ties),
                            tie_winners=sum(r["active"] == best["active"] for r in ties),
                            fixed=next(r for r in options if len(set(r["pairs"])) == 1)))
    require(len(answers) == 4 and answers == schedule["full"], "all 4 frozen plans")
    return answers


def validate_index(data, parity):
    p = data["pack"]
    require(sha(compact(data["expected"]).encode()) == REF_FIELDS, "reference fields")
    require(p["start"] == 0 < p["stop"], "packing duration")
    tables = p["ids"]
    for v in "FM":
        require(tables[v]["T"] == data["tile_keys"][v], "same old tile identity")
        ref = data["expected"][v]
        require(p["model"][v] == [ref["packed"], ref["expanded"]], "reference pairs")
    index = b"I371" + b"".join(bytes.fromhex(p["model"][v][0]) for v in "FM")
    index += b"".join(bytes.fromhex(x) for letter in "TABC" for v in "FM" for x in tables[v][letter])
    require(p["index"] == [len(index), sha(index)] and len(index) == 1604, "binary index")
    _, _, _, decoded = parity["catalogue"](index, p["pin"])
    for v in "FM":
        for key in "TABC":
            require([k.hex() for k in decoded[v][key]] == tables[v][key], "slot IDs")
    require(len(set(key for v in "FM" for role in ROLES for key in tables[v][role])) == 36,
            "distinct share IDs")
    # All 65,536 byte pairs are synthetic, only proving the codec identity.
    a = bytes(range(256)) * 256
    b = bytes(i for i in range(256) for _ in range(256))
    chips = parity["shards"](a + b)
    require(chips["A"] == a and chips["B"] == b, "direct halves")
    require(parity["xor"](a, chips["C"]) == b and parity["xor"](b, chips["C"]) == a,
            "two parity choices")


def verify_transfers(run, records, pack, last_ms):
    expected = {}
    for role in "BC":
        if run == "371":
            expected[role + ".pkg"] = ("A", role, pack["packages"][role])
        for v in "FM":
            expected[role + "." + v.lower()] = (role, "A", records[role]["replies"][v]["file"])
    packages = replies = 0
    items = records["transfer"]
    require(len(items) == len(expected), "relay count")
    for r in sorted(items, key=lambda x: x["relative_ms"]):
        src, dst, info = expected.pop(r["n"])
        require((src, dst) == (r["source"], r["destination"])
                and info == [r["len"], r["sha"]], "relay object")
        require(last_ms <= r["relative_ms"], "relay order")
        last_ms = r["relative_ms"]
        if r["n"].endswith(".pkg"):
            packages += r["len"]
        else:
            replies += r["len"]
    require(not expected, "relay coverage")
    return last_ms, dict(files=len(items), package_B=packages, response_file_B=replies,
                         complete_file_B=packages + replies)


def trial_check(obs, active, data):
    t = obs["trial"]
    version = active["version"]
    actual = {key: obs[key] for key in ("packed", "expanded", "raw", "hits")}
    actual.update({key: t[key] for key in ("norm", "pred", "scores")})
    require(actual == data["expected"][version], "score and identity")
    require(obs["packed"] == active["packed"] and obs["expanded"] == active["expanded"],
            "current version")
    require([obs["first_hit"], t["first_score"]] == data["first"][version], "first values")
    require(t["n"] == 2280 and 0 <= obs["first_hit"] < t["n"]
            and 0 < t["kernel"] <= t["stop"] - t["start"], "score denominator and interval")
    return t


def interval(record, end):
    require(end <= record["start"] < record["stop"], "receiver order")
    return record["stop"]


def stats(samples):
    return dict(count=len(samples), minimum=min(samples), maximum=max(samples), sum=sum(samples))


def inspect_run(run, data, plans, audit, parity, end, last_ms):
    pack = data["pack"]
    rows = data[run]
    require(set(rows) == keys(run), "exact record inventory")
    servers = [rows[r] for r in ROLES]
    frames = {}
    version_loads = {}
    for index, v in enumerate("FM"):
        sizes = []
        for j, role in enumerate(ROLES):
            serve = rows[role]
            require(serve["explicit"] is True and serve["role"] == role
                    and set(serve["replies"]) == {"F", "M"}, "explicit plans")
            require(0 <= serve["start"] < serve["stop"], "serve window")
            frame = serve["replies"][v]
            mask = 63 if run == "371" else plans[index]["masks"][j]
            slots = [i for i in range(6) if mask & (1 << i)]
            request = parity["token"](b"Q371", pack["pin"], v, role, slots)
            require(frame["request"] == request.hex() and frame["slots"] == slots,
                    "scheduled role and exact slots")
            size = sum(HALVES[i] for i in slots)
            sizes.append(size)
            require(frame["file"][0] == 39 + size, "response length")
            frames[(v, role)] = frame
        require(sizes == ([N // 2] * 3 if run == "371" else plans[index]["bytes"]),
                "load vector")
        version_loads[v] = sizes
    last_ms, relay = verify_transfers(run, rows, pack, last_ms)
    require(relay["response_file_B"] == sum(x["file"][0] for (v, role), x in frames.items()
                                           if role != "A"), "all remote replies")
    end = interval(rows["A"], end)
    groups, clocks, uses, repairs = [], {}, Counter(), {}
    samples = Counter()
    for g in RUNS[run]:
        imports = [rows["g" + g + str(i)] for i in range(6)]
        routes = [g[0], g[1], g[1], g[0], "", ""] if g else ["AB", "C", "A", "BC", "", ""]
        elapsed, scores, kernels, delays, coverage = [], [], [], [], {}
        previous = None
        for i, (event, route, v) in enumerate(zip(imports, routes, "FFMMFM")):
            end = interval(event, end)
            elapsed.append(event["stop"] - event["start"])
            require(v == event["version"] and sorted(event["received"]) == list(route),
                    "fixed stage arrivals")
            require(event["previous"] == previous and event["ready"] is (i in SCORES),
                    "active before/after completion")
            have = coverage.setdefault(v, [set() for _ in HALVES])
            require(list(map(len, have)) == event["before"]["coverage"], "prior coverage")
            for role in route:
                f = event["received"][role]
                require(f == frames[v, role], "sender and receiver agree")
                uses[v, role] += 1
                for slot in f["slots"]:
                    require(role not in have[slot] and len(have[slot]) < 2, "single acceptance")
                    have[slot].add(role)
            remaining = sum((2 - len(peers)) * b for peers, b in zip(have, HALVES))
            require(event["after"]["coverage"] == list(map(len, have))
                    and event["after"]["body_B"] == remaining, "partial delivery")
            require(remaining == event["before"]["body_B"] - event["body_B"],
                    "each arriving share reduces need by its length")
            active = event["active"]
            if i not in SCORES:
                require(remaining > 0 and active == previous, "old generation held")
            else:
                require(not remaining and active["version"] == v
                        and active["generation"] == SCORES.index(i) + 1, "complete activation")
                t = trial_check(rows["s" + g + str(i)], active, data)
                delays.append(t["start"] - end)
                end = interval(t, end)
                scores.append(t["stop"] - t["start"])
                kernels.append(t["kernel"])
                samples[v] += 1
            previous = active
        if g:
            repair = rows["r" + g]
            require(repair["sources"] == g and repair["role"] == next(r for r in ROLES if r not in g),
                    "third provider")
            require(all(peers == set(g) for version in coverage.values() for peers in version),
                    "repair inputs all resident")
            end = interval(repair, end)
            repairs[g] = dict(role=repair["role"], local_ns=end - repair["start"],
                              source_B=repair["source_B"], restored_B=repair["restored_B"],
                              reopened_package_B=repair["package"][0])
            imports.append(repair)
        groups.append(imports)
        clocks[g or "ABC"] = dict(get_ns=elapsed, use_ns=scores, kernel_ns=kernels,
                                  recorded_get_stop_to_score_start_ns=delays)
    require(uses == Counter({key: 2 if run == "371" else 1 for key in frames}),
            "all generated replies accounted for")
    observed = audit["review"](pack, servers, groups)
    require(observed == rows["totals"], "original summary reconstructed")
    stores = observed["stores"]
    require(all(store["body_B"] == 2 * N and store["control_B"] == 78 * store["frame_ids"]
                for store in stores), "per receiver completeness")
    counted = sum(frame["file"][0] * uses[key] for key, frame in frames.items())
    control = sum(store["control_B"] for store in stores)
    wire = sum(store["logical_wire_B"] for store in stores)
    require(counted + control // 2 == wire, "logical receipt accounting")
    emitted = sum(observed["generated_response_B"].values())
    require(emitted == sum(x["file"][0] for x in frames.values())
            == observed["unique_response_B"], "distinct generated replies in run")
    return dict(
        sent_payload_B=version_loads, generated_response_file_B=emitted,
        generated_requests_binary_equivalent_B=len(frames)*39,
        generated_request_hex_ascii_B=len(frames)*78,
        logical_get_uses=sum(uses.values()), stores=len(stores),
        logical_body_B=sum(s["body_B"] for s in stores), logical_control_B=control,
        logical_response_file_B=counted, logical_wire_B=wire, relay=relay, repairs=repairs,
        residual_B=[{"name": g or "ABC", "bytes": [t[3] for t in s["steps"]]}
                    for g, s in zip(RUNS[run], stores)],
        validated_score_reads=dict(samples), receiver_clocks=clocks,
        response_file_use_by_store_B={
            g or "ABC": sum(x["file"][0] for obs in group
                            for h, x in obs.get("received", {}).items() if h != "A")
            for g, group in zip(RUNS[run], groups)
        },
        serve_local_ns={h: rows[h]["stop"] - rows[h]["start"] for h in ROLES},
    ), end, last_ms, list(frames.values())


def calculate(data):
    require(data["schema"] == "three-role-runs-v1", "receipt format")
    for name, pin in PINS.items():
        require(sha((HERE / name).read_bytes()) == pin, "version of " + name)
    audit = runpy.run_path(str(HERE / "audit371.py"))
    parity = runpy.run_path(str(HERE / "parity371.py"))
    schedule = json.loads((HERE / "schedule.json").read_bytes())
    plans = schedule_rows(schedule)
    validate_index(data, parity)
    pack = data["pack"]
    runs, all_frames = {}, []
    last_ms = 0
    end = pack["stop"]
    for run in RUNS:
        runs[run], end, last_ms, frames = inspect_run(run, data, plans, audit, parity, end, last_ms)
        all_frames.extend(frames)
    distinct = {}
    for f in all_frames:
        require(distinct.setdefault(f["request"], f) == f, "same query yields identical file")
    clocks = [s for run in runs.values() for s in run["receiver_clocks"].values()]
    return dict(
        scope="two observed runs, four receiver stores, controlled relay, no binary model replay",
        source_record_counts={key: len(keys(key)) + 1 for key in RUNS},
        pack=dict(pin=pack["pin"], index_B=pack["index"][0], package_B=sum(a[0] for a in pack["packages"].values()),
                  one_pack_ns=pack["stop"], whole_tiles=12, shares=36),
        reference=dict(model_count=2, rows_per_score=2280,
                       hits={v: data["expected"][v]["hits"] for v in "FM"},
                       first_correct_zero_based={v: data["first"][v][0] for v in "FM"}),
        offline_checks=dict(synthetic_byte_pairs=65536, full_schedule_paths=4 * 729,
                            actual_schedule_cases={"F": 0, "M": 1}),
        runs=runs,
        aggregate=dict(
            accepted_body_B=sum(r["logical_body_B"] for r in runs.values()),
            accepted_logical_control_B=sum(r["logical_control_B"] for r in runs.values()),
            accepted_logical_wire_B=sum(r["logical_wire_B"] for r in runs.values()),
            response_files_generated=len(all_frames), distinct_query_files=len(distinct),
            generated_response_file_B=sum(f["file"][0] for f in all_frames),
            distinct_response_file_B=sum(f["file"][0] for f in distinct.values()),
            relay_files=sum(r["relay"]["files"] for r in runs.values()),
            relay_complete_file_B=sum(r["relay"]["complete_file_B"] for r in runs.values()),
            relay_response_file_B=sum(r["relay"]["response_file_B"] for r in runs.values()),
            scores_checked=sum(sum(r["validated_score_reads"].values()) for r in runs.values()),
            local_repair_read_B=sum(r["source_B"] for r in runs["371"]["repairs"].values()),
            local_repair_package_B=sum(r["reopened_package_B"] for r in runs["371"]["repairs"].values()),
            receiver_interval_stats={key: stats([x for item in clocks for x in item[key]])
                                     for key in ("get_ns", "use_ns", "kernel_ns")},
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, metavar="INPUT_ROOT",
                        help="emit the role-only projection from original JSON directories")
    args = parser.parse_args()
    if args.project is not None:
        projected = projection(args.project)
        calculate(projected)
        payload = encode(projected)
        require(sha(payload) == PROJECTION, "fixed projection")
        print(payload.decode().rstrip())
        return
    blob = (HERE / "receipts.json").read_bytes()
    require(sha(blob) == PROJECTION, "receipt projection")
    result = calculate(decode(blob))
    result["receipts_sha256"] = sha(blob)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
