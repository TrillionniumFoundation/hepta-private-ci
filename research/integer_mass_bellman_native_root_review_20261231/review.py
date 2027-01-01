"""Independently check every returned native Bellman node; execute no model."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile

ARCHIVE_SHA = "2184f3e22130dcf9f5e2f766ebb18d0eac699e991a5c71cd364a678d366548b1"
PROTOCOL_SHA = "6f9cbda08551089936c88dc579a9102af936d7647f341fe6a3fc23a1793934a8"
RESULT_SHA = "de4d60c200fcec451c07c548fc12f4a3614098bcdbac83094243e0313ea2fbfd"
IMAGE = {"bytes": 145824, "sha256": "9738afa1be18a752b607bf0dada64535f29b7e2518d65ac01f7e4642ee6c61d6"}
SOURCE_SHA = "50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390"
RUNTIME = "47b2727aa2cdd2a10e99457caa4f9cb0bc0611c02cb55a30b93c1ef923888bfc"
D = 65536
ROWS = (2, 6, 38, 1446)

def require(condition, detail):
    if not condition:
        raise ValueError(detail)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def identity(data):
    return {"bytes": len(data), "sha256": digest(data)}

def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result

def load_json(data):
    def invalid(value):
        raise ValueError("non-finite JSON constant: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)

def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]

def uint(data, offset, size):
    require(offset >= 0 and offset + size <= len(data), "integer extent")
    return int.from_bytes(data[offset:offset + size], "little")

def signed(data, offset, size=704):
    sign, magnitude = u32(data, offset), uint(data, offset + 4, size)
    require(sign in (0, 1) and not (sign and magnitude == 0), "noncanonical signed magnitude")
    return -magnitude if sign else magnitude

def domain(config, query, before):
    if (len(config), len(query), len(before)) != (1136, 1040, 106136):
        return 10
    header = {4: 2, 8: 2, 12: 3, 16: D, 20: 4096, 24: 176, 28: 132,
              40: 1136, 44: 1, 48: 0, 52: 0, 56: 0, 60: 0}
    if ((config[:4], query[:4], before[:4]) != (b"BMC1", b"BMI1", b"BMO1")
            or any(u32(config, p) != v for p, v in header.items())
            or u32(query, 4) > 1 or u32(query, 8) > 3 or u32(query, 12) > 1
            or tuple(u32(before, p) for p in (4, 8, 12)) != (1, 176, 132)):
        return 10
    qw, g, qg = uint(config, 64, 128), uint(config, 192, 16), uint(config, 208, 16)
    if (u32(config, 32) > D or u32(config, 36) > D // 2 or not qw or not qg or g > qg
            or any(uint(config, p, 128) > qw for p in (224, 352, 480))):
        return 11
    for p in (608, 740, 872, 1004):
        sign, magnitude = u32(config, p), uint(config, p + 4, 128)
        if sign > 1 or magnitude > qw or (sign and not magnitude):
            return 11
    return 0

def config_values(config):
    costs = [uint(config, p, 128) for p in (352, 480)]
    ws = [signed(config, p, 128) - costs[i // 2] for i, p in enumerate((608, 740, 872, 1004))]
    return dict(qw=uint(config, 64, 128), g=uint(config, 192, 16), qg=uint(config, 208, 16),
                c=uint(config, 224, 128), w=ws, p=u32(config, 32), hazard=u32(config, 36))

def scale(x, first, depth):
    return (x["qg"] * D * D) ** depth // (D if first and depth else 1)

def transfer(x, masses, first, observation):
    a, b = masses
    if not first:
        a, b = (D - x["hazard"]) * a + x["hazard"] * b, x["hazard"] * a + (D - x["hazard"]) * b
    e = (D - x["p"], x["p"]) if observation == 0 else (x["p"], D - x["p"])
    return [a * e[0], b * e[1]]

def observation_upper(x, total, first, depth):
    require(depth > 0, "upper bound needs positive depth")
    maximum = max(x["w"])
    bound = maximum
    for h in range(1, depth):
        s = scale(x, False, h)
        bound = max(s * maximum, -x["c"] * s + x["g"] * D * D * bound)
    return total * (-x["c"] * scale(x, first, depth) + x["g"] * (D if first else D * D) * bound)

def check_output(config, query, output):
    require(len(output) == 106136 and output[:4] == b"BMO1", "output extent/header")
    require(tuple(u32(output, p) for p in (4, 8, 12, 1480, 1484)) == (1, 176, 132, 1, 0), "output commit")
    x = config_values(config)
    first, depth, prune = (u32(query, p) for p in (4, 8, 12))
    require(tuple(u32(output, p) for p in (1464, 1468, 1472, 1488, 1492))
            == (first, depth, prune, x["p"], x["hazard"]), "query binding")
    frames = {}
    for index in range(15):
        data = output[1536 + index * 5184:1536 + (index + 1) * 5184]
        visited = u32(data, 0)
        if visited == 0:
            require(not any(data), "nonzero unvisited frame")
            continue
        require(visited == 1, "visited marker")
        f = dict(first=u32(data, 4), depth=u32(data, 8), reason=u32(data, 12),
                 action=u32(data, 16), rank=u32(data, 20), children=[u32(data, p) for p in (24, 28)],
                 best_action=u32(data, 32), masses=[uint(data, p, 528) for p in (64, 592)],
                 total=uint(data, 1120, 528), score=signed(data, 1648), best=signed(data, 2356),
                 observed=signed(data, 3064), upper=signed(data, 3772), scale=uint(data, 4480, 704))
        require(f["depth"] == depth - ((index + 1).bit_length() - 1) >= 0, "frame depth")
        require(f["first"] == (first if index == 0 else 0), "frame phase")
        require(f["reason"] in range(1, 8), "frame reason")
        frames[index] = f
    require(0 in frames, "missing root")
    reasons, maximum_bits = Counter(), Counter()
    checked_edges = 0
    for index in sorted(frames, reverse=True):
        f = frames[index]
        h, genesis, total = f["depth"], f["first"], f["total"]
        require(total == sum(f["masses"]), "mass total")
        require(f["scale"] == scale(x, genesis, h), "integer scale")
        if index == 0:
            expected_mass = [uint(query, p, 512) for p in (16, 528)]
        else:
            parent = (index - 1) // 2
            require(parent in frames, "orphan node")
            p = frames[parent]
            require(p["reason"] in (6, 7), "child of nonexpanded node")
            expected_mass = transfer(x, p["masses"], p["first"], (index + 1) % 2)
            checked_edges += 1
        require(f["masses"] == expected_mass, "exact observation/transition mass")
        terminal = [f["scale"] * sum(f["masses"][i] * x["w"][2 * a + i] for i in range(2)) for a in range(2)]
        best_action = int(terminal[1] > terminal[0])
        best = terminal[best_action]
        require(f["best"] == best and f["best_action"] == best_action, "terminal dot / earliest action")
        child_indices = (2 * index + 1, 2 * index + 2)
        expanded = f["reason"] in (6, 7)
        require(all((child in frames) == expanded for child in child_indices), "tree frontier")
        action, rank, children, score = best_action, best_action, [0xffffffff, 0xffffffff], best
        observed, upper = 0, 0
        if not total:
            expected_reason = 1
        elif not h:
            expected_reason = 2
        else:
            upper = observation_upper(x, total, genesis, h)
            if prune and best >= upper:
                expected_reason = 3
            else:
                observed = -x["c"] * total * f["scale"]
                if x["g"]:
                    require(expanded, "positive-discount branch not expanded")
                    observed += x["g"] * sum(frames[child]["score"] for child in child_indices)
                if observed > best:
                    action, score = 2, observed
                    children = [frames[child]["rank"] for child in child_indices] if x["g"] else [0, 0]
                    rank = 2 + children[0] * ROWS[h - 1] + children[1]
                    expected_reason = 6 if x["g"] else 4
                else:
                    expected_reason = 7 if x["g"] else 5
        require(f["upper"] == upper, "scalar bound arithmetic")
        require(f["observed"] == observed, "observation arithmetic")
        require((f["reason"], f["action"], f["rank"], f["children"], f["score"])
                == (expected_reason, action, rank, children, score), "Bellman selection / canonical rank")
        require(0 <= f["rank"] < ROWS[h], "rank extent")
        reasons[expected_reason] += 1
        for name in ("score", "best", "observed", "upper", "scale"):
            maximum_bits[name] = max(maximum_bits[name], abs(f[name]).bit_length())
        maximum_bits["mass"] = max(maximum_bits["mass"], *(v.bit_length() for v in f["masses"]), total.bit_length())
    counters = dict(nodes=len(frames), massKernelCalls=checked_edges, upperBoundStops=reasons[3],
                    zeroMassReturns=reasons[1], zeroDiscountShortcuts=reasons[4] + reasons[5])
    actual = dict(zip(counters, (u32(output, p) for p in (1444, 1448, 1452, 1456, 1460))))
    require(counters == actual, "counters vs returned tree")
    root = frames[0]
    require(signed(output, 16) == root["score"], "committed score")
    require(uint(output, 724, 704) == x["qw"] * root["scale"], "committed denominator")
    require(tuple(u32(output, p) for p in (1428, 1432, 1436, 1440))
            == (root["action"], root["rank"], *root["children"]), "committed policy")
    answer = dict(scaled_value=root["score"], value_denominator=x["qw"] * root["scale"],
                  action=root["action"], rank=root["rank"], children=None if root["action"] < 2 else root["children"])
    return dict(answer=answer, counters=counters, reason_counts=dict(reasons),
                max_bits=dict(maximum_bits), frames_checked=len(frames))

def rational(text):
    require(type(text) is str, "retained rational string")
    pieces = text.split("/")
    require(len(pieces) in (1, 2), "rational encoding")
    n, d = int(pieces[0]), int(pieces[1]) if len(pieces) == 2 else 1
    require(d > 0, "positive denominator")
    return n, d

def compare_expected(answer, counters, expected, retained):
    if retained:
        n, d = rational(expected["value"])
        require(answer["scaled_value"] * d == n * answer["value_denominator"], "retained value")
    else:
        require(answer["scaled_value"] == int(expected["scaled_value"])
                and answer["value_denominator"] == int(expected["value_denominator"]), "wide closed form")
    children = None if expected["children"] is None else [int(v) for v in expected["children"]]
    require((answer["action"], answer["rank"], answer["children"])
            == (expected["action"], int(expected["rank"]), children), "retained policy")
    require(counters == expected["counters"], "retained counters")

def check_receipt(receipt, payloads, config, query, before):
    require(type(receipt) is dict and receipt.get("artifact", {}).get("sha256") == IMAGE["sha256"], "receipt image")
    require(receipt.get("status") == "returned" and receipt.get("termination_confirmed") is True, "receipt termination")
    values = receipt.get("values")
    require(type(values) is list and len(values) == 1 and type(values[0]) is int, "integer status")
    code = values[0]
    require(code in (0, 10, 11), "unexpected or overflow status")
    buffers = receipt.get("buffers")
    require(type(buffers) is list and len(buffers) == 3, "three returned buffers")
    for i, (meta, data, kind) in enumerate(zip(buffers, payloads, ("readbuf", "readbuf", "mutbuf"))):
        require(type(meta) is dict and type(meta.get("argument")) is int and meta["argument"] == i
                and meta.get("kind") == kind and type(meta.get("byte_length")) is int
                and meta["byte_length"] == len(data) and meta.get("sha256") == digest(data)
                and meta.get("artifact", {}).get("sha256") == digest(data), "returned artifact binding")
    require(payloads[0] == config and payloads[1] == query and len(payloads[2]) == len(before), "immutable inputs / extent")
    if code:
        require(payloads[2] == before, "rejection mutated output")
    return code

def archive_paths(archive):
    names = archive.namelist()
    require(len(names) == len(set(names)) == 6607, "member count / duplicates")
    for name in names:
        p = PurePosixPath(name)
        require(not p.is_absolute() and ".." not in p.parts and not name.endswith("/"), "unsafe/nonfile archive member")
    def anchored(suffix, sha):
        candidates = [name for name in names if name.endswith(suffix) and digest(archive.read(name)) == sha]
        require(len(candidates) == 1, "unique anchored member: " + suffix)
        return candidates[0]
    prepared = anchored("/PROTOCOL.json", PROTOCOL_SHA).removesuffix("PROTOCOL.json")
    run = anchored("/RESULT.json", RESULT_SHA).removesuffix("RESULT.json")
    return names, prepared, run

def review(archive_path):
    raw = archive_path.read_bytes()
    require(len(raw) == 4740185 and digest(raw) == ARCHIVE_SHA, "externally fixed archive identity")
    with zipfile.ZipFile(archive_path) as z:
        names, prepared, run = archive_paths(z)
        j = lambda name: load_json(z.read(name))
        archive_manifest = j("ARCHIVE_MANIFEST.json")
        require(len(archive_manifest) == 6606 and set(archive_manifest) == set(names) - {"ARCHIVE_MANIFEST.json"}, "archive manifest coverage")
        require(sum(meta["bytes"] for meta in archive_manifest.values()) == 297736788, "original member bytes")
        for name, expected in archive_manifest.items():
            actual_sha = hashlib.sha256()
            actual_size = 0
            with z.open(name) as stream:
                while chunk := stream.read(1048576):
                    actual_sha.update(chunk)
                    actual_size += len(chunk)
            require({"bytes": actual_size, "sha256": actual_sha.hexdigest()} == expected, "archive member: " + name)
        protocol = j(prepared + "PROTOCOL.json")
        require(protocol["runtime_identity"] == RUNTIME, "runtime identity")
        require(digest(json.dumps(protocol["runtime_binding"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()) == RUNTIME, "runtime binding bytes")
        frozen = j(prepared + "FROZEN.json")
        require(digest(z.read(prepared + "FROZEN.json")) == "6792b281f46f32353ed49ec76d0586185ffddc51f4bf2dcceb1e21e1feca0108", "frozen identity")
        for name, expected in frozen.items():
            require(identity(z.read(prepared + name)) == expected, "frozen member: " + name)
        require(len(frozen) == 644, "frozen count")
        plan = prepared + "plan/"
        require(digest(z.read(plan + "PROTOCOL.json")) == "ba0358212935051a4c4f129ce0390ff5411aaf47b39cde334755ec44b5cb174f", "input plan")
        require(digest(z.read(plan + "source/integer_mass_bellman.hepta")) == SOURCE_SHA, "HIA source")
        image = z.read(run + "native/integer_mass_bellman.so")
        require(identity(image) == IMAGE and image[:5] == b"\x7fELF\x02" and struct.unpack_from("<H", image, 18)[0] == 62, "x86-64 actual image")
        entries = [("retained", r) for r in j(plan + "SCHEDULE.json")]
        entries += [("width", r) for r in j(plan + "WIDTH_FIXTURES.json")]
        entries += [("rejection", r) for r in j(plan + "REJECTIONS.json")]
        require(len(entries) == 520, "fixed owned budget")
        dirs = {name[len(run + "native/calls/"):].split("/")[0] for name in names if name.startswith(run + "native/calls/")}
        require(dirs == {f"{n:04d}" for n in range(1, 521)}, "exact call frontier")
        totals, nodes, reasons, bits = Counter(), Counter(), Counter(), Counter()
        rows = []
        for sequence, (kind, entry) in enumerate(entries, 1):
            prefix = run + f"native/calls/{sequence:04d}/"
            config, query, before = [z.read(prefix + n + ".bin") for n in ("config", "query", "before")]
            if kind == "rejection":
                expected_bytes = [z.read(plan + entry["buffers"][n]["path"]) for n in ("config", "query", "output")]
            else:
                expected_bytes = [z.read(plan + entry["config"]), z.read(plan + entry["query"]), z.read(plan + "OUTPUT_TEMPLATE.bmo")]
            require([config, query, before] == expected_bytes, "input order / frozen bytes")
            intent, receipt, done, comparison = [j(prefix + n + ".json") for n in ("INTENT", "RECEIPT", "DONE", "COMPARISON")]
            for doc in (intent, done):
                require(type(doc.get("sequence")) is int and doc["sequence"] == sequence
                        and doc.get("request_key") == "integer-bellman-native01/" + str(sequence)
                        and doc.get("protocol_sha256") == PROTOCOL_SHA, "intent/completion key")
            require(intent["image"] == IMAGE, "intent image")
            for n, data in zip(("config", "query", "before"), (config, query, before)):
                require(intent[n] == identity(data), "input intent binding")
            require(done["intent"] == identity(z.read(prefix + "INTENT.json"))
                    and done["receipt"] == identity(z.read(prefix + "RECEIPT.json")), "completion bindings")
            payloads = [z.read(prefix + f"returned_{i}.bin") for i in range(3)]
            code = check_receipt(receipt, payloads, config, query, before)
            require(type(done.get("status")) is int and done["status"] == code
                    and done["after"] == identity(payloads[2]), "completion output")
            require(code == domain(config, query, before), "independent rejection domain")
            require(comparison["kind"] == kind and comparison["sequence"] == sequence
                    and comparison["status"] == "passed" and comparison["actual_status"] == code
                    and comparison["protocol_sha256"] == PROTOCOL_SHA and comparison["after"] == identity(payloads[2]), "original comparison identity")
            result = None
            if not code:
                result = check_output(config, query, payloads[2])
                compare_expected(result["answer"], result["counters"],
                                 entry["expected_retained"] if kind == "retained" else entry["expected"], kind == "retained")
                parsed = comparison["parsed"]
                require(parsed["answer"] == result["answer"] and parsed["counters"] == result["counters"], "saved parser summary")
                if kind == "retained":
                    ref = entry["independent_full_alpha_retained"]
                    n, d = rational(ref["value"])
                    require(result["answer"]["scaled_value"] * d == n * result["answer"]["value_denominator"]
                            and result["answer"]["rank"] == int(ref["rank"]), "retained independent alpha reference")
                nodes.update(result["counters"])
                reasons.update(result["reason_counts"])
                for name, count in result["max_bits"].items():
                    bits[name] = max(bits[name], count)
            else:
                require(code == entry["expected_status"] and comparison["parsed"] is None, "frozen rejection")
            totals[kind] += 1
            rows.append(dict(sequence=sequence, kind=kind, code=code, output=identity(payloads[2]),
                             frames_checked=0 if result is None else result["frames_checked"]))
        closed = j(run + "native/OWNER_CLOSED.json")
        require(closed["closed"] is True and closed["state"] == "closed" and closed["active"] == []
                and closed["blocked"] == [] and closed["released"] == ["kernel"], "owner not closed")
        original = j(run + "RESULT.json")
        require(dict(totals) == original["categories"] == {"retained": 480, "width": 8, "rejection": 32}, "category total")
        require(dict(nodes) == original["returned_node_counters"], "all-node total")
        require(nodes["nodes"] == 1968 and nodes["massKernelCalls"] == 1480, "expected returned frontier")
        measurements = j(run + "native/measurements.json")
        require(original["admission"]["measurements"] == identity(z.read(run + "native/measurements.json")), "admission evidence")
        admission_count = 0
        for role in ("baseline", "candidate"):
            admission = measurements["native_runs"][role]["normal"]
            report = admission["report"]
            require(admission["started"] is True and admission["termination_confirmed"] is True
                    and type(admission["returncode"]) is int and admission["returncode"] == 0 and report["complete"] is True, "admission complete")
            for name, expected in dict(completed_cases=3, planned_cases=3, warmup=0, repetitions=1, measured_calls=3).items():
                require(type(report[name]) is int and report[name] == expected, "admission budget")
            admission_count += report["measured_calls"]
        return dict(schema="hepta.integer-bellman-native-root-review.v1", passed=True, archive=identity(raw),
                    frozen_files=len(frozen), archive_members=len(names), archived_members_hashed=len(archive_manifest), owned_calls_checked=len(rows),
                    build_admission_calls=admission_count, retained_actual_native_calls=len(rows) + admission_count,
                    categories=dict(totals), returned_node_counters=dict(nodes), reason_counts=dict(reasons),
                    maximum_returned_bits=dict(bits), rows=rows, new_native_calls=0,
                    new_reference_evaluator_calls=0, candidate_module_imports=0, new_natural_samples=0,
                    new_gpu_calls=0, production_model_adoption=False,
                    interpretation="Exact proof check of every retained node using mass, terminal, child and bound arithmetic; no candidate or reference executed.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = review(args.archive)
    except BaseException as error:
        with args.output.with_suffix(".failure.json").open("x") as stream:
            json.dump(dict(passed=False, error_type=type(error).__name__, error=str(error),
                           reviewer=identity(Path(__file__).read_bytes()), new_native_calls=0), stream, indent=2)
            stream.write("\n")
        raise
    result["reviewer"] = identity(Path(__file__).read_bytes())
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: result[k] for k in ("passed", "frozen_files", "owned_calls_checked",
                     "returned_node_counters", "maximum_returned_bits", "new_native_calls")}))

if __name__ == "__main__":
    main()

