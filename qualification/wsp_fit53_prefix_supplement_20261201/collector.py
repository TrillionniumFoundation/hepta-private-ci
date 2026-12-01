"""Recover/authenticate existing prefix packages; no model, DP, new sampler or statistic."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import zipfile

ARMS = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH")
CONTRASTS = ("EDIT", "EDIT_MINUS_DAMPED")
METHOD = {"bytes": 14039, "sha256": "c2be3206629abd5e8ac239e475a242b38813f1511ac75ef39f56d9b33f579b99"}
DRAW_OUTER = {"bytes": 4508533, "sha256": "b010afe0bf9bab2e198f5e906e79f2ccf65a99cd42fccfa7ec3f0b77bc4df264"}
COHORT_SEAL = {"bytes": 13992, "sha256": "571395d255d1814452ffac661ced8dbbb856177afb500a8bf16c97d4212bad35"}
OUTER_CAP = 48 << 20
INNER_CAP = 544 << 20
ONE_CAP = 128 << 20
SMALL_CAP = 4 << 20


def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def exact(raw, expected):
    if pin(raw) != expected:
        raise ValueError("complete saved byte identity")
    return raw


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise IOError("new receipt complete write")
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return pin(raw)


def record(path, value):
    return put(path, canonical(value))


def archive(raw, manifest_name, cap, selected, *, all_small=False):
    if len(raw) > cap:
        raise ValueError("whole archive cap")
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist(); names = [e.filename for e in entries]
        if (len(names) > 1024 or len(names) != len(set(names))
                or any(n.startswith("/") or ".." in Path(n).parts for n in names)
                or sum(e.file_size for e in entries) > cap
                or any(e.file_size > ONE_CAP or e.flag_bits & 1 or
                       (e.external_attr >> 16) & 0o170000 == 0o120000 for e in entries)):
            raise ValueError("bounded complete regular archive")
        manifest_raw = z.read(manifest_name)
        if len(manifest_raw) > SMALL_CAP:
            raise ValueError("bounded manifest")
        m = json.loads(manifest_raw)
        if set(names) != set(m) | {manifest_name}:
            raise ValueError("whole archive manifest coverage")
        for e in entries:
            if e.filename == manifest_name:
                continue
            h = hashlib.sha256(); count = 0; keep = e.filename in selected or (all_small and e.file_size <= SMALL_CAP)
            pieces = []
            with z.open(e) as f:
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk: break
                    count += len(chunk); h.update(chunk)
                    if keep: pieces.append(chunk)
            if {"bytes": count, "sha256": h.hexdigest()} != m[e.filename]:
                raise ValueError("whole member CRC/SHA")
            if keep: result[e.filename] = b"".join(pieces)
        if not set(selected) <= set(result):
            raise ValueError("all selected original members")
        result[manifest_name] = manifest_raw
    return result, m


def json_bytes(files, name, maximum=SMALL_CAP):
    raw = files[name]
    if len(raw) > maximum:
        raise ValueError("bounded original JSON")
    return json.loads(raw)


def admitted(files, method):
    request = json_bytes(files, "REQUEST.json")
    p = json_bytes(files, "source/PROTOCOL.json")
    final = json_bytes(files, "owner/OWNED_FINAL.json")
    ext = json_bytes(files, "OUTER_EXIT.json")
    readback = json_bytes(files, "READBACK.json")
    rex = json_bytes(files, "READBACK_EXIT.json")
    request_pin = pin(files["REQUEST.json"])
    protocol_pin = pin(files["source/PROTOCOL.json"])
    proc = final["process"]
    if (request["schema"] != "hepta-single-python-owned-request-v1"
            or request["protocol_sha256"] != protocol_pin["sha256"]
            or final["request_sha256"] != request_pin["sha256"]
            or final["protocol_sha256"] != protocol_pin["sha256"]
            or ext["request_sha256"] != request_pin["sha256"]
            or p["method_protocol_sha256"] != METHOD["sha256"]
            or p["source_files"] != method["source_files"]
            or p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY"
            or pin(files["INPUTS.json"]) != p["config_pin"]
            or final["terminal"] != "SUCCEEDED" or not final["scientific_complete"]
            or not proc["child_reaped"] or not proc["cleanup_certain"]
            or not proc["scientific_cost_complete"] or not proc["all_children_absent_echild"]
            or proc["child_exit_code"] != 0 or proc["unexpected_descendants"] or proc["timed_out"]
            or ext["exit_code"] != 0 or ext["signal"] is not None or not ext["reaped"]
            or not 0 <= ext["waited_cpu_seconds"] <= 120
            or not 0 <= ext["wall_seconds"] <= 150
            or readback["status"] != "COMPLETE"
            or rex["request_sha256"] != request_pin["sha256"]
            or rex["exit_code"] != 0 or rex["signal"] is not None or not rex["reaped"]
            or not 0 <= rex["waited_cpu_seconds"] <= 120
            or not 0 <= rex["wall_seconds"] <= 150):
        raise ValueError("original complete source/owner/cleanup/readback identity")
    exact(files["owner/RESULTS.zip"], {k: final["archive"][k] for k in ("bytes", "sha256")})
    m = json_bytes(files, "COMPLETE_MEMBERS.json")
    for n, expected in method["source_files"].items():
        if m["source/" + n] != expected:
            raise ValueError("original whole executed source closure")
    admission = {
        "request": request_pin, "final": pin(files["owner/OWNED_FINAL.json"]),
        "external": pin(files["OUTER_EXIT.json"]), "protocol_sha256": protocol_pin["sha256"],
        "archive": pin(files["owner/RESULTS.zip"]), "readback": pin(files["READBACK.json"]),
        "readback_exit": pin(files["READBACK_EXIT.json"]),
    }
    if (readback["record"]["owner"] != admission["final"]
            or readback["record"]["external"] != admission["external"]
            or readback["record"]["archive"] != admission["archive"]):
        raise ValueError("original readback receipt binding")
    return p, admission, readback, ext, rex


OUTER_SELECTED = ("METHOD_PROTOCOL.json", "REQUEST.json", "INPUTS.json",
                  "source/PROTOCOL.json", "owner/OWNED_FINAL.json",
                  "OUTER_EXIT.json", "READBACK_EXIT.json", "READBACK.json",
                  "owner/RESULTS.zip")


def draw(path, output):
    started = time.monotonic(); cpu = time.process_time()
    raw = exact(Path(path).read_bytes(), DRAW_OUTER)
    files, _ = archive(raw, "COMPLETE_MEMBERS.json", OUTER_CAP,
                       (*OUTER_SELECTED, "shared_inputs/cohort_archive"))
    method_raw = exact(files["METHOD_PROTOCOL.json"], METHOD)
    method = json.loads(method_raw)
    p, admission, rb, _, _ = admitted(files, method)
    if p["mode"] != "DRAW" or rb["record"]["mode"] != "DRAW":
        raise ValueError("same original draw")
    inner, _ = archive(files["owner/RESULTS.zip"], "ARTIFACT_MEMBERS.json",
                       INNER_CAP, ("DRAW_SEAL.json", "WORLDS_FROZEN.json", "RESULT.json",
                                   "ENTROPY.bin", "HISTORY_6324.json"), all_small=True)
    result = json_bytes(inner, "RESULT.json")
    seal = json_bytes(inner, "DRAW_SEAL.json")
    # Original authenticated table extent, observed from the retained ZIP directory.
    table = json_bytes(inner, "WORLDS_FROZEN.json", maximum=10776355)
    entropy = inner["ENTROPY.bin"]; history = json_bytes(inner, "HISTORY_6324.json")
    if (result["status"] != "COMPLETE" or result["protocol_sha256"] != admission["protocol_sha256"]
            or result["work"]["entropy_calls_completed"] != 1
            or seal["source_files"] != method["source_files"]
            or seal["method_protocol_sha256"] != METHOD["sha256"]
            or seal["worlds"] != 8192 or seal["batches"] != 128 or seal["history_count"] != 6324
            or seal["entropy_calls"] != 1 or len(entropy) != 262144
            or pin(entropy) != seal["entropy"] or pin(inner["WORLDS_FROZEN.json"]) != seal["worlds_file"]
            or pin(inner["HISTORY_6324.json"]) != seal["history"]
            or len(history) != 6324 or len(set(history)) != 6324
            or len(table["cases"]) != 8192 or len(seal["partitions"]) != 128
            or rb["record"]["draw_seal"] != pin(inner["DRAW_SEAL.json"])):
        raise ValueError("original single entropy draw and complete schedules")
    seen = set(history); seeds_seen = set(); partitions = []
    for index, entry in enumerate(seal["partitions"]):
        part_raw = exact(inner[f"PARTITION_{index:03}.json"], entry["partition"])
        seed = exact(inner[f"SEEDS_{index:03}.bin"], entry["seeds"])
        part = json.loads(part_raw); rows = table["cases"][index*64:(index+1)*64]
        if (entry["batch_index"] != index or part["batch_index"] != index
                or part["domain"] != ("IID" if index < 64 else "OOD")
                or seed != entropy[index*2048:(index+1)*2048]
                or pin(canonical(rows)) != {"bytes": part["schedule_rows_bytes"],
                                          "sha256": part["schedule_rows_sha256"]}):
            raise ValueError("complete original partition order/bytes")
        for i, row in enumerate(rows):
            fp = hashlib.sha256(canonical({k: row["public"][k] for k in p["schedule_fields"]})[:-1]).hexdigest()
            word = seed[i*32:(i+1)*32]
            if (fp != row["fingerprint"] or fp in seen or word in seeds_seen
                    or row["ordinal"] != index*64+i or row["index"] != i
                    or row["domain"] != part["domain"]
                    or row["seed_sha256"] != hashlib.sha256(word).hexdigest()):
                raise ValueError("unchanged global unique schedules")
            seen.add(fp); seeds_seen.add(word)
        partitions.append(part)
    if len(seen) != 14516 or len(seeds_seen) != 8192:
        raise ValueError("whole historical union")
    cohort_raw = exact(files["shared_inputs/cohort_archive"], method["draw_input_pins"]["cohort_archive"])
    cohort, _ = archive(cohort_raw, "COMPLETE_MEMBERS.json", OUTER_CAP,
                        ("cohort/COHORT_SEAL.json", "cohort/HEADS.f64",
                         *(f"cohort/{a}.HEAD.f64" for a in ARMS)))
    cs = json.loads(exact(cohort["cohort/COHORT_SEAL.json"], COHORT_SEAL))
    if (cs["fit"] != 53 or cs["arms"] != list(ARMS)
            or cs["status"] != "FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY"):
        raise ValueError("original fixed four heads")
    all_heads = b"".join(exact(cohort[f"cohort/{a}.HEAD.f64"], cs["arm_records"][a]["head196"]) for a in ARMS)
    if exact(cohort["cohort/HEADS.f64"], cs["heads"]) != all_heads:
        raise ValueError("same complete four heads")
    context = {
        "schema": "hepta-prefix-draw-context-v1", "status": "COMPLETE",
        "draw_outer": DRAW_OUTER, "method": method,
        "method_document": method_raw.decode("utf-8"),
        "collector_source": pin(Path(__file__).read_bytes()),
        "draw_admission": admission, "draw_seal": pin(inner["DRAW_SEAL.json"]),
        "partitions": partitions,
        "head_sha256": {a: cs["arm_records"][a]["head196"]["sha256"] for a in ARMS},
        "cohort_seal": COHORT_SEAL, "source_capsules_inherited_not_reexecuted": True,
        "new_entropy_or_generation": 0, "quality_outputs": 0,
        "cpu_seconds_before_write": time.process_time()-cpu,
        "wall_seconds_before_write": time.monotonic()-started,
    }
    record(output, context)
    return {"status": "COMPLETE", "draw_auth": pin(Path(output).read_bytes()),
            "original_world_schedule_count": 8192, "new_quality_or_statistics": 0}


def finite_word(text):
    if type(text) is not str or len(text) != 16:
        raise ValueError("one exact F64 word")
    raw = bytes.fromhex(text)
    if len(raw) != 8 or not math.isfinite(struct.unpack("<d", raw)[0]):
        raise ValueError("finite original F64")
    return raw


def checked_context(path, expected_sha):
    raw = Path(path).read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("fixed complete draw context identity")
    context = json.loads(raw)
    method = json.loads(exact(context["method_document"].encode("utf-8"), METHOD))
    if (context["schema"] != "hepta-prefix-draw-context-v1" or context["status"] != "COMPLETE"
            or context["draw_outer"] != DRAW_OUTER or context["method"] != method
            or context["cohort_seal"] != COHORT_SEAL
            or context["collector_source"] != pin(Path(__file__).read_bytes())):
        raise ValueError("same authenticated draw context and collector")
    return context, pin(raw)


def batch(path, index, metadata, context_path, context_sha, output):
    started = time.monotonic(); cpu = time.process_time()
    if type(index) is not int or not 0 <= index <= 102:
        raise ValueError("entire frozen retained prefix only")
    context, context_pin = checked_context(context_path, context_sha)
    raw = Path(path).read_bytes()
    if len(raw) != metadata["size_bytes"] or not metadata["library_file_id"].startswith("libfile_"):
        raise ValueError("resolved original Library version size")
    files, _ = archive(raw, "COMPLETE_MEMBERS.json", OUTER_CAP, OUTER_SELECTED)
    exact(files["METHOD_PROTOCOL.json"], METHOD)
    method = context["method"]
    p, admission, rb, ext, rex = admitted(files, method)
    if (p["mode"] != "BATCH" or p["batch_index"] != index
            or p["draw_seal"] != context["draw_seal"]
            or p["draw_owner_admission"] != context["draw_admission"]
            or p["draw_protocol_sha256"] != context["draw_admission"]["protocol_sha256"]
            or p["input_pins"]["draw_archive"] != context["draw_admission"]["archive"]
            or p["cohort_seal"] != COHORT_SEAL):
        raise ValueError("original common source/cohort/draw")
    inner, _ = archive(files["owner/RESULTS.zip"], "ARTIFACT_MEMBERS.json", INNER_CAP,
                       ("RESULT.json", "BATCH_RESULT.json", "SETUP.json", "retained/MANIFEST.json"))
    result = json_bytes(inner, "RESULT.json")
    batch_result = json_bytes(inner, "BATCH_RESULT.json")
    setup = json_bytes(inner, "SETUP.json")
    group = json_bytes(inner, "retained/MANIFEST.json")
    obs = rb["record"]; domain = "IID" if index < 64 else "OOD"
    if (result["status"] != "COMPLETE" or result["protocol_sha256"] != admission["protocol_sha256"]
            or result["details"]["batch"] != pin(inner["BATCH_RESULT.json"])
            or batch_result["schema"] != "hepta-fit53-four-arm-batch-v1"
            or batch_result["complete_worlds"] != 64 or obs["mode"] != "BATCH"
            or obs["batch_index"] != index or obs["domain"] != domain
            or len(obs["worlds"]) != 64 or setup["batch_index"] != index
            or setup["partition"] != context["partitions"][index]
            or batch_result["partition"] != context["partitions"][index]
            or setup["head_sha256"] != context["head_sha256"]
            or batch_result["head_sha256"] != context["head_sha256"]
            or not group["complete"] or len(group["worlds"]) != 64
            or len(rb["prefix"]["verified_worlds"]) != 64
            or rb["record"]["cost_inclusive_whole_owner"] != ext):
        raise ValueError("complete original64 and same four frozen heads")
    for i, row in enumerate(obs["worlds"]):
        if (row["index"] != i or type(row["states"]) is not int or not 1 <= row["states"] <= 20000
                or rb["prefix"]["verified_worlds"][i] != {"index": i, "sha256": row["world_sha256"]}
                or set(row["utility_f64_le_hex"]) != set(ARMS)
                or set(row["differences_f64_le_hex"]) != set((*ARMS[1:], "EDIT_MINUS_DAMPED"))):
            raise ValueError("complete original world sequence")
        for word in (*row["utility_f64_le_hex"].values(), *row["differences_f64_le_hex"].values()):
            finite_word(word)
        for a in (*ARMS[1:], "EDIT_MINUS_DAMPED"):
            if row["differences_f64_le_hex"][a] != batch_result["differences_f64_le_hex"][a][i]:
                raise ValueError("original paired observations cross-binding")
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    selected = {n: b for n, b in files.items() if n != "owner/RESULTS.zip"}
    selected.update({"inner/" + n: b for n, b in inner.items()})
    minimal = output / "RETAINED_RECEIPTS.private.zip"
    with zipfile.ZipFile(minimal, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n, b in selected.items(): z.writestr(n, b)
    with minimal.open("rb") as durable:
        os.fsync(durable.fileno())
    with zipfile.ZipFile(minimal) as z:
        if z.testzip() is not None or any(z.read(n) != b for n,b in selected.items()):
            raise IOError("complete recovered selected receipts")
    observation_pin = record(output / "OBSERVATIONS.private.json", obs["worlds"])
    receipt = {
        "schema": "hepta-prefix-original-batch-collection-v1", "status": "COMPLETE",
        "index": index, "domain": domain, "worlds": 64, "archive": pin(raw),
        "draw_context": context_pin, "collector_source": context["collector_source"],
        "original_library_version": metadata, "admission": admission,
        "retained_receipts": pin(minimal.read_bytes()), "observations": observation_pin,
        "source_method": METHOD, "draw_seal": context["draw_seal"],
        "head_sha256": context["head_sha256"],
        "old_science_owner_inclusive": ext, "old_readback_inclusive": rex,
        "old_raw_state_word_checks_inherited_from_authenticated_readback": True,
        "new_raw_state_model_DP_or_argmax_checks": 0, "new_statistics": 0,
        "collection_cpu_before_final": time.process_time()-cpu,
        "collection_wall_before_final": time.monotonic()-started,
    }
    record(output / "COLLECTED.json", receipt)
    return {"index": index, "status": "COMPLETE", "worlds": 64,
            "archive": receipt["archive"], "receipt": pin((output/"COLLECTED.json").read_bytes()),
            "new_model_or_DP_or_statistics": 0}


def seal(root, statistical_protocol, context_path, context_sha, destination):
    root = Path(root); destination = Path(destination)
    context, context_pin = checked_context(context_path, context_sha)
    family = {(d,a):bytearray() for d in ("IID","OOD") for a in CONTRASTS}
    utilities = {(d,a):bytearray() for d in ("IID","OOD") for a in ARMS}
    lineage = []
    for index in range(103):
        folder = root/f"{index:03}"; raw = (folder/"COLLECTED.json").read_bytes(); r = json.loads(raw)
        if (r["status"] != "COMPLETE" or r["index"] != index or r["worlds"] != 64
                or r["draw_context"] != context_pin or r["source_method"] != METHOD
                or r["draw_seal"] != context["draw_seal"]
                or r["head_sha256"] != context["head_sha256"]
                or r["collector_source"] != context["collector_source"]):
            raise ValueError("every frozen batch must share the authenticated original source/cohort/draw")
        data = exact((folder/"OBSERVATIONS.private.json").read_bytes(),r["observations"])
        exact((folder/"RETAINED_RECEIPTS.private.zip").read_bytes(),r["retained_receipts"])
        rows = json.loads(data); domain = "IID" if index<64 else "OOD"
        if r["domain"] != domain or len(rows) != 64:
            raise ValueError("unchanged complete domain prefix")
        for i,row in enumerate(rows):
            if row["index"] != i: raise ValueError("unchanged order")
            for a in CONTRASTS: family[domain,a].extend(finite_word(row["differences_f64_le_hex"][a]))
            for a in ARMS: utilities[domain,a].extend(finite_word(row["utility_f64_le_hex"][a]))
        lineage.append({"index":index,"collection":pin(raw),"original_archive":r["archive"],
                        "retained_receipts":r["retained_receipts"],"observations":r["observations"]})
    contrast_raw = b"".join(family[k] for k in family)
    utility_raw = b"".join(utilities[k] for k in utilities)
    if len(contrast_raw) != 105472 or len(utility_raw) != 210944:
        raise ValueError("complete fixed word extents")
    destination.mkdir(parents=True,exist_ok=False)
    contrast = put(destination/"contrast.words",contrast_raw)
    utility = put(destination/"utility.words",utility_raw)
    result = {
        "schema":"hepta-fit53-prefix-collector-seal-v1", "status":"COMPLETE",
        "statistical_protocol_sha256":pin(Path(statistical_protocol).read_bytes())["sha256"],
        "prefix":{"first_batch":0,"last_batch":102,"IID":4096,"OOD":2496},
        "contrast_words":contrast,"utility_words":utility,"original_batches_authenticated":103,
        "lineage":lineage, "draw_context":context_pin,
        "collector_source":context["collector_source"], "source_method":METHOD,
        "draw_seal":context["draw_seal"], "head_sha256":context["head_sha256"],
        "new_statistics_model_DP_or_training":0,
        "original8192_family_status":"INCOMPLETE_UNKNOWN_SUFFIX",
        "raw_state_word_validation_inherited_not_reexecuted":True,
    }
    record(destination/"COLLECTOR_SEAL.json",result)
    return {"status":"COMPLETE","contrast_words":contrast,"utility_words":utility,
            "collector_seal":pin((destination/"COLLECTOR_SEAL.json").read_bytes())}


if __name__ == "__main__":
    mode,*args=sys.argv[1:]
    if mode=="draw": answer=draw(*args)
    elif mode=="batch":
        path,index,metadata,context,context_sha,output=args
        answer=batch(path,int(index),json.loads(Path(metadata).read_bytes()),context,context_sha,output)
    elif mode=="seal": answer=seal(*args)
    else: raise ValueError("one declared reader mode")
    print(json.dumps(answer,sort_keys=True))
