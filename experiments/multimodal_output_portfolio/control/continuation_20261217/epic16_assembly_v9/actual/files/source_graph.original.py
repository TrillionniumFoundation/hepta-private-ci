"""Fixed EPIC provenance."""
import hashlib, json, math, os, re, sys, time, types
from pathlib import Path
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
HELPER_SHA = "07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df"
HELPER_GIT = "fab5d10da45bc458e50031f3ff1cdae2b91c3bee"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PLAN_GIT = "8e79b282d38ca272c06632b23b1fc5e020213cd4"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
PREFIX_GIT = "8ead1febf31be081c6c8c70e9135db23124bb455"
PHASE_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PHASE_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
LEGACY_PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
MIB_V1 = {"bytes":37767,"sha256":"96dcdefa0db25a603e89bc5d9095bc35805fd26e29e9dfad82ab7d89cd1b47f3","git_blob":"fc27b10df397aba2643c424a0d1f2f08b0f0a535"}
MIB_V2 = {"bytes":38638,"sha256":"a8992a5bd85d717ec23ef23c5e4b99cedf3eb4d5cd681935f7f7ce85d3f9e743","git_blob":"3b635188abb806bb553a347c40689cf29eec8c6a"}
SUB_SOURCE = {"bytes":22424,"sha256":"663a81c365ff24c030e9d46a9d026f6d306873af7c632d8278324b7fb43962f8","git_blob":"b6a3d12f5ab4b08c7f5980ae82b023eee6f7a8c1"}
SUB_SUCCESSOR_SOURCE = {"bytes":28745,"sha256":"0693c2623fd5f8e521fa25a37059e0cc2c01d2eba5022822d68cbbc30f2bedd5","git_blob":"f0798063fa0a6439dbc2180097223ae6e1873f9e"}
MIB_EXTENSIONS = {"epic18_01":{"root":"recovery_epic18_mib_03","source":{"bytes":44002,"sha256":"de96db37948c0cc5b6c4242d5ab88fd412da6326e4a9d9a967af1f4040dd12c2","git_blob":"ea17c6ab333ad5bbd54d06cbef69e625c420842a"},"schema":"hepta.fixed-inputs.mib-recovery-successor.v1"},"epic20_subphase2_01":{"root":"recovery_epic20_subphase02_mib_01","source":{"bytes":30750,"sha256":"125bb08f44ae74762932bba6e0507b4b0bc2eea59c03ef7cef93f9f455b10eb1","git_blob":"fca4537ea6214f268c4fdffde77121d6cd301b2c"},"schema":"hepta.fixed-inputs.mib-canonical-recovery.v1"}}
DEFINITION_PATH = TASK.parent/"ndu-fixed-input-mib-recovery-20261218-v2.py"
SUBPHASES = {(19,1):(8,64782738,62),(19,2):(8,67108864,64),(20,1):(8,67108864,64),(20,2):(5,41100078,40)}
C, M, R, IMMUTABLE_METADATA = {}, {}, {}, {}
CHECK, SAVE, PAYLOAD_CHECK, READ_PART_RECORDS = None, None, None, False
REFERENCED_DUPLICATE_BODIES = []

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def checkpoint():
    CHECK()

def encode(obj, compact=False):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,separators=(",",":") if compact else None)+"\n").encode()

def save(name, raw):
    SAVE(name, raw)

def pin_required(pin, bound=262144):
    need(type(pin) is dict and set(pin) == {"bytes","sha256","git_blob"}
         and type(pin["bytes"]) is int and 0 < pin["bytes"] <= bound
         and type(pin["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", pin["sha256"])
         and type(pin["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", pin["git_blob"]),
         "EXTERNALLY_BOUND_COMPLETE_ORIGINAL_REQUIRED")
    return pin

def remember(path, bound, expected=None):
    checkpoint()
    raw, fp = C["read_small"](path, bound)
    observed = C["identity"](raw)
    if expected is not None:
        need(observed == pin_required(expected, bound), "ORIGINAL_METADATA_IDENTITY")
    key = str(path)
    need(key not in IMMUTABLE_METADATA or IMMUTABLE_METADATA[key] == raw, "REPEATED_METADATA_CHANGED")
    IMMUTABLE_METADATA[key] = raw
    return raw, observed, fp

def configure(read_small, identity, check, save_body, started, deadline, verify_payload=None):
    global C, M, CHECK, SAVE, PAYLOAD_CHECK, READ_PART_RECORDS, R, IMMUTABLE_METADATA, REFERENCED_DUPLICATE_BODIES
    need(callable(read_small) and callable(identity) and callable(check) and callable(save_body)
         and 0 < deadline-started <= 840 and time.monotonic() < deadline, "CONSUMER_CALLBACKS_AND_CLOCK")
    CHECK, SAVE, PAYLOAD_CHECK = check, save_body, verify_payload
    READ_PART_RECORDS = verify_payload is not None
    def checked_read(path, cap):
        CHECK()
        result = read_small(path, cap)
        CHECK()
        return result
    C = {"read_small":checked_read,"identity":identity,"started":started,"deadline":deadline}
    R, IMMUTABLE_METADATA, REFERENCED_DUPLICATE_BODIES = {}, {}, []
    raw, _, _ = remember(DEFINITION_PATH, 65536, MIB_V2)
    ns = {"__name__":"_fixed_mib_metadata_definitions","__file__":str(DEFINITION_PATH)}
    exec(compile(raw, str(DEFINITION_PATH), "exec"), ns)
    ns.update(START=started, DEADLINE=deadline, TASK=TASK, OUT=None, CREATED=False, N={}, C=C,
              sys=types.SimpleNamespace(executable=LEGACY_PYTHON), R={"recovery_attempt_supersession":None})
    M = ns
    checkpoint()
    return {"path":str(DEFINITION_PATH),"identity":MIB_V2,
            "called_functions":["expected_plan","parent_originals","verify_unknown_recovery"],
            "transport_main_or_network_functions_called":False,"clock_extended":False}

def terminal(raw, expected_job, successful=False):
    need(type(raw) is str and 0 < len(raw.encode()) <= 4096, "TERMINAL_RAW_BOUND")
    s = json.loads(raw)
    if "status" in s:
        need(set(s) == {"audit_recorded","job","launch","retried_launch","reused","status"}
             and s["audit_recorded"] is True and s["launch"] is None and s["retried_launch"] is False
             and s["reused"] is True and s["job"]["id"] == expected_job
             and re.fullmatch("[0-9a-f]{64}", s["job"]["request_digest"]), "NORMAL_RECONCILIATION_ENVELOPE")
        s = s["status"]
    need(s.get("job_id") == expected_job and s.get("state") in ("succeeded","failed","cancelled","timed_out")
         and s.get("terminal_publication_confirmed") is True and s.get("output_durable") is True
         and s.get("output_complete") is True and type(s.get("exit_code")) is int, "NORMAL_TERMINAL_REQUIRED")
    if successful:
        need(s["state"] == "succeeded" and s["exit_code"] == 0 and s.get("timed_out") is False
             and s.get("cancelled") is False, "REQUIRED_SUCCESS_TERMINAL")
    return dict(job_id=s["job_id"],state=s["state"],exit_code=s["exit_code"],
                timed_out=s.get("timed_out"),cancelled=s.get("cancelled"),
                raw_status_identity=C["identity"](raw.encode()))

def load_prefix(plan):
    pin = {"bytes": 10194, "sha256": PREFIX_SHA, "git_blob": PREFIX_GIT}
    raw, identity, fp = remember(TASK/"verify_01/receipt.json", 65536, pin)
    v = json.loads(raw)
    need(v["schema"] == "hepta.fixed-inputs.prefix-verification.v1" and v["exit_code"] == 0
         and v["prefixes_verified"] is True and v["source_unchanged"] is True
         and v["source"]["sha256"] == HELPER_SHA and v["source"]["git_blob"] == HELPER_GIT
         and v["plan"]["sha256"] == PLAN_SHA and v["plan"]["git_blob"] == PLAN_GIT,
         "PREFIX_BINDING")
    rows = {r["id"]: r for r in v["prefixes"]}
    need(len(rows) == len(v["prefixes"]) == 10, "TEN_PREFIXES")
    for prefix_index, p in enumerate(plan["prefixes"]):
        r = rows[p["id"]]
        need(r["verified"] is True and r["source_path"] == p["source_path"] and
             r["object_index"] == p["object_index"] and r["first"] == p["first"] and r["last"] == p["last"]
             and r["read_bytes"] == r["expected_bytes"] == p["bytes"]
             and r["observed_read_sha256"] == p["expected_sha256"]
             and (p["expected_md5"] is None or r["observed_read_md5"] == p["expected_md5"])
             and r["stat_before"] == r["stat_after"], "EXACT_PREFIX_OBSERVATION")
        record_path = TASK/"verify_01"/("prefix_%02d.json" % prefix_index)
        record_raw, record_id, _ = remember(record_path, 16384)
        need(json.loads(record_raw) == r, "PREFIX_RECORD_ORIGINAL")
        r["record_identity"], r["record_path"] = record_id, str(record_path)
    return raw, identity, rows

def header(row, key):
    values = row["responses"][-1]["headers"][key]
    need(type(values) is list, "HEADER_ARRAY")
    return values

def check_http(spec, obj, row, phase, tags):
    need(row["complete"] is True and row.get("attempted") is True and row.get("response_admitted") is True
         and row.get("partial_identity_verified") is True
         and row["written_bytes"] == row["response_read_bytes"] == spec["bytes"]
         and all(row[k] == spec[k] for k in spec), "EXACT_COMPLETE_EXTENT")
    need(row["retained_path"] == "extents/" + spec["id"] + ".extent"
         and row["disk_identity"]["bytes"] == spec["bytes"]
         and row["disk_identity"]["sha256"] == row["written_prefix_sha256"], "EXTENT_IDENTITY")
    need(header(row, "Content-Length") == [str(spec["bytes"])] and
         header(row, "Content-Encoding") in ([], ["identity"]) and not header(row, "Transfer-Encoding"),
         "IDENTITY_HTTP_HEADERS")
    last = row["responses"][-1]
    if spec["method"] == "range_get":
        tag = header(row, "ETag")
        need(last["status"] == 206 and header(row, "Content-Range") ==
             ["bytes %d-%d/%d" % (spec["first"], spec["last"], obj["bytes"])]
             and len(tag) == 1 and re.fullmatch(r'"[!#-~]*"', tag[0]) is not None
             and row["request_headers"]["If-Match"] == tag[0]
             and row["request_headers"]["Range"] == "bytes=%d-%d" % (spec["first"], spec["last"]),
             "EXACT_206_AND_STRONG_ETAG")
        need(obj["id"] not in tags or tags[obj["id"]] == tag[0], "CROSS_PHASE_ETAG")
        tags[obj["id"]] = tag[0]
        if spec["collection"] == "model":
            h = phase["heads"][obj["id"]]
            need(h["complete"] is True and h["etag"] == tag[0] and h["total_bytes"] == obj["bytes"]
                 and (obj["etag"] is None or tag[0] == obj["etag"]), "MODEL_HEAD_BINDING")
        else:
            need(tag[0] == obj["etag"] and header(row, "Last-Modified") == [obj["last_modified"]]
                 and row["request_headers"]["If-Unmodified-Since"] == obj["last_modified"]
                 and len(row["responses"]) == row["request_attempts"] == 1
                 and last["location"] == {"scheme": "https", "host": "data.bris.ac.uk",
                     "path": obj["url"].split("data.bris.ac.uk", 1)[1], "signed_query_present": False},
                 "EXACT_EPIC_ORIGIN_AND_VALIDATORS")
    else:
        need(spec["method"] == "full_get" and spec["collection"] == "model"
             and spec["first"] == 0 and spec["bytes"] == obj["bytes"]
             and last["status"] == 200 and not header(row, "Content-Range"), "FULL_SMALL_MODEL")
FAILURES = {"10":{"ids":["e136","e139","e140","e145","e146"],"old_bytes":[5242880,4194304,6291456,4194304,7340032],"job_id":"1a28ad9a753-774e-64e0","status_git":"206dbfe97007a10abe9f249620fa8a09cc4f190f","receipt":{"bytes":35910,"sha256":"8368a32a946cf4935eaae998f7b6c33bc8e8b06093f0efadc18d449ca60446c9","git_blob":"ba71174f5998b42da7199b86f83d64fc85a3249f"},"source":{"bytes":21336,"sha256":"b2f96300fc7a1dc96757ce5228b533b83fcd57eff01b1a4ffb6155d13fa3c54f","git_blob":"12935499b94fdf83827c6196e7e2815d94253340"}},"11":{"ids":["e150","e151","e155","e160","e164"],"old_bytes":[7340032,7340032,2097152,6291456,4194304],"job_id":"1a28afc1ee8-774e-65b7","status_git":"deb105cf73091792d23f392e0b9868203d676d6c","receipt":{"bytes":38843,"sha256":"d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593","git_blob":"6db949f3e41393301a8749d7cae2425b139c2f29"},"source":{"bytes":22228,"sha256":"640948d8c36217df9c15c4b08d654490b4037374f8c1320aeaae77b6384e479c","git_blob":"720272f64b9e47938a5d297f8f832790dd33a946"}},"12":{"ids":["e168","e171","e176","e178"],"old_bytes":[5242880,6291456,6127326,4194304],"job_id":"1a28b04f30a-774e-65e9","status_git":"3f68f3952b6eada5f2f325e9e7d9223c0dd1706f","receipt":{"bytes":36105,"sha256":"34564d418e38efd8286e54dd56e63f6b4978c1754a7e7ad2744d63d8f9b65930","git_blob":"cc18dd65d7fe9519fbedcd8ab7f65ee51b9bfca5"},"source":{"bytes":21321,"sha256":"1c06b613e2322e3005e6bd9cf1f16754981b8d96dd2ff70d09d8a0007aeb76ca","git_blob":"6a3feb6f1a89c92a3f60c629e7fadf0e011f9dcf"}}}
FRAGMENT_SOURCE = {"bytes":21004,"sha256":"e55610d8c52a9f6adb36593a9ec24150714c78a8002c7cdadd8f98330affc6e1","git_blob":"630996a99244305fe210ffe8b5208ba0437436b9"}

def evidence_index(receipt):
    e = {x["path"]: x for x in receipt["evidence"]}
    need(len(e) == len(receipt["evidence"]), "UNIQUE_EVIDENCE")
    return e

def exact_original(root, evidence, name, pin=None, cap=262144):
    body, seen, _ = remember(root/name, cap, pin)
    need(all(seen[k] == evidence[name][k] for k in ("bytes", "sha256")), "ACTUAL_ORIGINAL_EVIDENCE")
    return body, seen

def load_original_phases(plan, binding, prefix_raw):
    need([(x["phase_index"], x["subphase_index"]) for x in binding["phases"]] == [(i,0) for i in range(10,19)]+[(19,1),(19,2),(20,1),(20,2)], "EXACT_LOGICAL_PHASE_PARTITION")
    need(len({x["job_id"] for x in binding["phases"]}) == 13, "UNIQUE_PHASE_JOBS")
    specs = {x["id"]: x for x in plan["extents"]}
    objects = {x["id"]: x for x in plan["objects"]}
    chosen, tags, phases, missing = {}, {}, [], {}
    for declared in binding["phases"][:3]:
        checkpoint()
        index = declared["phase_index"]
        rule = FAILURES[str(index)]
        successor = index == 11
        need(set(declared) == {"phase_index", "subphase_index", "job_id", "receipt", "terminal_status_original", "source_kind"}
             and declared["job_id"] == rule["job_id"] and type(index) is int
             and declared["source_kind"] == ("phase11_successor_01" if successor else "original_phase"),
             "ORIGINAL_PHASE_BINDING")
        root = TASK/("phase_11_successor_01" if successor else "phase_%02d" % index)
        status = terminal(declared["terminal_status_original"], declared["job_id"])
        need(status["raw_status_identity"]["git_blob"] == rule["status_git"] and status["state"] == "failed"
             and status["exit_code"] == 2 and status["timed_out"] is False and status["cancelled"] is False,
             "EXACT_FAILED_H_TERMINAL")
        raw, ident, _ = remember(root/"receipt.json", 262144, pin_required(declared["receipt"]))
        need(ident == rule["receipt"], "EXACT_FAILED_PHASE_RECEIPT")
        phase, phase_plan = json.loads(raw), plan["phases"][index-1]
        cost_record(root.name,phase,status,ident)
        need(phase["schema"] == ("hepta.fixed-inputs.extent-phase-successor.v1" if successor else
             "hepta.fixed-inputs.extent-phase.v1") and phase["phase_index"] == index
             and phase["collection"] == "epic16" and phase["complete"] is False and phase["exit_code"] == 2
             and (phase["source"] == SUCCESSOR_SOURCE if successor else
                  phase["source"]["sha256"] == PHASE_SHA and phase["source"]["git_blob"] == PHASE_GIT)
             and phase["helper"]["sha256"] == HELPER_SHA and phase["plan"]["sha256"] == PLAN_SHA
             and phase["prefix_receipt"]["sha256"] == PREFIX_SHA
             and phase["requested_extent_ids"] == phase_plan["extent_ids"]
             and phase["requested_body_bytes"] == phase_plan["body_bytes"]
             and phase["automatic_next_stage"] is False and phase["network_retries"] == 0,
             "FROZEN_FAILED_PHASE_CHAIN")
        evidence = evidence_index(phase)
        succession = check_phase11_successor(root, phase, status, evidence) if successor else None
        original_pins = {"source.original.py": phase["source"], "helper.original.py": phase["helper"],
                         "plan.original.json": phase["plan"], "prefix_receipt.original.json": phase["prefix_receipt"]}
        if successor:
            original_pins["producer.original.py"] = phase["producer"]
        for name, pin in original_pins.items():
            body = copy_original(root, evidence, name, pin)
            if name == "prefix_receipt.original.json" and body is not None:
                need(body == prefix_raw, "PREFIX_ORIGINAL_EXACT")
        selected, _ = exact_original(root, evidence, "selected_phase.json", cap=16384)
        need(selected == encode(phase_plan) and phase_plan["conditional_head_objects"] == [], "ORIGINAL_PHASE_SELECTION")
        need([x["id"] for x in phase["transfers"]] == phase_plan["extent_ids"]
             and [x["id"] for x in phase["transfers"] if not x["complete"]] == rule["ids"], "ONLY_FROZEN_FAILURES")
        old_sizes = dict(zip(rule["ids"], rule["old_bytes"]))
        for row in phase["transfers"]:
            spec = specs[row["id"]]
            name = "records/"+spec["id"]+".json"
            body, record_id = exact_original(root, evidence, name, row["record_original_identity"], 16384)
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(body) == expected, "EXACT_STANDALONE_ORIGINAL_RECORD")
            if spec["id"] in old_sizes:
                need(spec["id"] not in missing and row["complete"] is False
                     and row["written_bytes"] == old_sizes[spec["id"]] and row["partial_identity_verified"] is False
                     and all(row[k] == spec[k] for k in spec), "ACTUAL_FAILED_EXTENT")
                missing[spec["id"]] = {"extent_id": spec["id"], "original_phase_index": index,
                    "receipt_identity": ident, "record_identity": record_id, "record_path": str(root/name),
                    "terminal": status, "unread_partial_path": str(root/row["retained_path"]),
                    "partial_bytes_not_reused": old_sizes[spec["id"]], "supersession": succession}
                continue
            check_http(spec, objects[spec["object_id"]], row, phase, tags)
            need(spec["id"] not in chosen, "DUPLICATE_CANONICAL_EXTENT")
            chosen[spec["id"]] = {"path": root/row["retained_path"], "disk": row["disk_identity"],
                "receipt_identity": ident, "record_identity": record_id, "record_path": str(root/name),
                "phase_index": index, "producer_terminal": status, "supersession": succession}
        save("phase_%02d.receipt.original.json" % index, raw)
        save("phase_%02d.status.original.json" % index, declared["terminal_status_original"].encode())
        phases.append({"phase_index": index, "path": str(root), "receipt_identity": ident,
            "producer_complete": False, "producer_exit_code": 2, "terminal": status, "supersession": succession})
    need(set(missing) == {key for rule in FAILURES.values() for key in rule["ids"]}
         and len(chosen) == 34 and len(missing) == 14, "ALL_ORIGINAL_SUCCESS_AND_FAILURE_IDS")
    return chosen, tags, phases, missing

SUCCESSOR_SOURCE = {"bytes": 13702, "sha256": "01494d10cf5fbf853172e788d409b272fb122c62696055879514956d5a8e5ae6",
                    "git_blob": "9e8f39ef751f610713b86726eb16254982cfcb47"}
SUCCESSOR_OBSERVATIONS = {"original_start":{"bytes":1635,"sha256":"78bf6a6183878d4d91a4525278890a0101e9b8f8ba0faf178e47417fc8a0d901","git_blob":"c59059a6d82a71e7c510870b7f2c913ee67bd157"},"retirement":{"bytes":1157,"sha256":"fd9e968b7ab3ab6e463ac6cb55761d356ccbe39bbea8011f59a90912a652a247","git_blob":"263d3b51b42f652b5aeb23443cea6b740faec85a"},"service_status":{"bytes":1516,"sha256":"8b4f5a551d795334638f6d01aaa26087cd82f0a884918bcb6992c016875478e0","git_blob":"fd26a7c0c6b575a761826f8a949f7eb0f3a287b0"},"old_output_observation":{"bytes":209,"sha256":"abdb163645402a754f43c3959d01938b9b1ea338308ecb9e42a4666d69437b53","git_blob":"8f5428cf92ff2800c0a7e7c6a5922d027e4fd452"},"original_request":{"bytes":235072,"sha256":"260a95029d760b586368c4d483e83c489c9fec2263ee81803fd6b4f9ae9b35e9","git_blob":"fc64926249346c8f2ef0e8aa666a4f66c2e9c79d"}}

def check_phase11_successor(root, phase, status, evidence):
    need(phase["schema"] == "hepta.fixed-inputs.extent-phase-successor.v1"
         and phase["superseding_attempt_id"] == "phase11_successor_01"
         and phase["source"] == SUCCESSOR_SOURCE
         and phase["producer"]["sha256"] == PHASE_SHA and phase["producer"]["git_blob"] == PHASE_GIT
         and phase["original_job_id"] == "1a28ae04622-774e-650c"
         and phase["original_request_digest"] == "98d4bdf041a2cd7a74e08640ed9aa59df13addc903c0ab36e2a7462877441f31"
         and phase["original_historical_execution_outcome"] == "unknown" and phase["original_cost"] is None
         and phase["unknown_original_cost_not_counted_as_zero"] is True
         and phase["current_process_quiescence_verified"] is False
         and phase["future_original_launch_fenced"] is True and phase["original_request_replayed"] is False
         and phase["old_payload_read"] is False and phase["old_payload_reused"] is False
         and phase["old_files_modified"] is False and phase["old_output_absent_before_network"] is True
         and phase["old_output_absent_after_network"] is True
         and phase["source_helper_prefix_receipt_unchanged"] is True and phase["complete"] is False
         and phase["exit_code"] == 2 and phase["additional_planned_body_bytes"] == 122711454
         and status["state"] == "failed" and status["exit_code"] == 2
         and status["raw_status_identity"]["git_blob"] == FAILURES["11"]["status_git"]
         and status["timed_out"] is False and status["cancelled"] is False, "EXPLICIT_SUCCESSOR_HISTORY")
    observations = {k: v for k, v in SUCCESSOR_OBSERVATIONS.items() if k != "original_request"}
    need(phase["original_observations"] == observations
         and phase["original_request_reference"] == SUCCESSOR_OBSERVATIONS["original_request"]
         and phase["original_request_reference_body_embedded"] is False, "FROZEN_SUCCESSOR_OBSERVATIONS")
    for key, pin in observations.items():
        name = key+".original.txt" if key == "old_output_observation" else key+".original.json"
        _, seen, _ = remember(root/name, 65536, pin)
        need(all(seen[k] == evidence[name][k] for k in ("bytes", "sha256")), "SUCCESSOR_OBSERVATION_ORIGINAL")
    body, seen, _ = remember(root/"original_request.reference.json", 4096)
    need(body == encode(SUCCESSOR_OBSERVATIONS["original_request"])
         and all(seen[k] == evidence["original_request.reference.json"][k] for k in ("bytes", "sha256")),
         "REQUEST_REFERENCE_NOT_FULL_BODY")
    body, seen, _ = remember(root/"binding.original.json", 65536, phase["binding"])
    b = json.loads(body)
    need(b["schema"] == "hepta.fixed-inputs.phase-successor-binding.v1"
         and b["original_request_reference"] == SUCCESSOR_OBSERVATIONS["original_request"]
         and set(b["observations"]) == set(observations)
         and all(C["identity"](b["observations"][k].encode()) == pin for k, pin in observations.items())
         and all(seen[k] == evidence["binding.original.json"][k] for k in ("bytes", "sha256")),
         "EXACT_SUCCESSOR_BINDING_ORIGINAL")
    return {"logical_phase_index": 11, "successor_directory": str(root),
        "successor_schema": phase["schema"], "source": phase["source"], "producer": phase["producer"],
        "original_job_id": phase["original_job_id"], "original_request_digest": phase["original_request_digest"],
        "original_request_reference": phase["original_request_reference"], "observations": observations,
        "historical_execution_outcome": "unknown", "original_cost": None,
        "current_process_quiescence_verified": False, "original_request_replayed": False}


def expected_fragment_plan(index, specs, recovery):
    parts = []
    for spec in specs:
        need(spec["collection"] == "epic16" and spec["method"] == "range_get"
             and 0 < spec["bytes"] <= 8388608 and spec["last"]+1-spec["first"] == spec["bytes"],
             "CANONICAL_FRAGMENT_SPEC")
        for i in range((spec["bytes"]+2097151)//2097152):
            first = spec["first"]+i*2097152
            size = min(2097152, spec["last"]+1-first)
            parts.append({"id": spec["id"]+"_p"+str(i), "parent_extent_id": spec["id"], "part_index": i,
                "first": first, "last": first+size-1, "bytes": size, "url": spec["url"],
                "etag": spec["etag"], "last_modified": spec["last_modified"], "object_id": spec["object_id"],
                "object_index": spec["object_index"], "total_bytes": spec["total_bytes"]})
    body = sum(s["bytes"] for s in specs)
    need(0 < len(parts) <= 64 and body <= 134217728, "BOUNDED_FRAGMENT_SET")
    out = {"schema": ("hepta.fixed-inputs.epic%d-subrange-plan.v1" % index if recovery else
                      "hepta.fixed-inputs.fragmented-phase-plan.v1"), "canonical_plan_sha256": PLAN_SHA,
        "max_subrange_bytes": 2097152, "max_concurrent_http_requests": 2, "total_get_requests": len(parts),
        "total_http_body_bytes": body, "new_payload_storage_bytes": 2*body, "outer_seconds": 900,
        "checkpoint_seconds": 840, "memory_bytes": 1073741824, "cpu_quota_percent": 100,
        "network_retries": 0, "automatic_next_task": False, "old_partials_reused": False, "parts": parts}
    out.update({"failed_phase_index": index, "failed_extent_ids": [s["id"] for s in specs]} if recovery else
               {"phase_index": index, "extent_ids": [s["id"] for s in specs]})
    return out

def check_fragment_parts(root, rec, evidence, expected_parts, objects, tags):
    need([p["id"] for p in rec["parts"]] == [p["id"] for p in expected_parts]
         and rec["successful_subrange_ids"] == [p["id"] for p in expected_parts], "EXACT_FRAGMENT_PART_ARRAY")
    result = {}
    for spec, row in zip(expected_parts, rec["parts"]):
        checkpoint()
        need(all(row[k] == v for k, v in spec.items()) and row["complete"] is True
             and row["attempted"] is True and row["response_admitted"] is True
             and row["partial_identity_verified"] is True
             and row["written_bytes"] == row["response_read_bytes"] == spec["bytes"]
             and row["request_attempts"] == len(row["responses"]) == 1
             and row["retained_path"] == "parts/"+spec["id"]+".part", "COMPLETE_NEW_SUBRANGE")
        obj = objects[spec["object_id"]]
        hs, last = row["request_headers"], row["responses"][-1]
        need(last["status"] == 206 and header(row, "Content-Length") == [str(spec["bytes"])]
             and header(row, "Content-Range") == ["bytes %d-%d/%d" % (spec["first"], spec["last"], obj["bytes"])]
             and header(row, "Content-Encoding") in ([], ["identity"]) and not header(row, "Transfer-Encoding")
             and re.fullmatch(r'"[!#-~]*"', obj["etag"]) is not None
             and header(row, "ETag") == [obj["etag"]] and header(row, "Last-Modified") == [obj["last_modified"]]
             and hs["If-Match"] == obj["etag"] and hs["If-Unmodified-Since"] == obj["last_modified"]
             and hs["Range"] == "bytes=%d-%d" % (spec["first"], spec["last"])
             and last["location"] == {"scheme": "https", "host": "data.bris.ac.uk",
                 "path": obj["url"].split("data.bris.ac.uk", 1)[1], "signed_query_present": False},
             "EXACT_FRAGMENT_206_ORIGIN")
        need(obj["id"] not in tags or tags[obj["id"]] == obj["etag"], "FRAGMENT_CROSS_PHASE_ETAG")
        tags[obj["id"]] = obj["etag"]
        record_id = pin_required(row["record_original_identity"], 16384)
        name = "part_records/"+spec["id"]+".json"
        need(all(record_id[k] == evidence[name][k] for k in ("bytes","sha256")), "SUBRANGE_EVIDENCE_PIN")
        need(row["disk_identity"]["bytes"] == spec["bytes"]
             and row["disk_identity"]["sha256"] == row["written_prefix_sha256"], "SUBRANGE_REPORTED_IDENTITY")
        if READ_PART_RECORDS:
            body, record_id = exact_original(root, evidence, name, record_id, 16384)
            expected = dict(row)
            del expected["record_original_identity"]
            need(json.loads(body) == expected, "ACTUAL_SUBRANGE_RECORD")
            disk = PAYLOAD_CHECK(root/row["retained_path"], spec["bytes"])
            need(all(disk[k] == row["disk_identity"][k] for k in ("bytes","sha256","md5","git_blob"))
                 and disk["sha256"] == row["written_prefix_sha256"]
                 and disk["stat_before"] == disk["stat_after"] == row["disk_identity"]["stat"],
                 "FULL_SUBRANGE_DISK_IDENTITY")
        else:
            REFERENCED_DUPLICATE_BODIES.append({"path":str(root/name),"identity":record_id,
                "body_read_here":False,"row_read_in_verified_complete_receipt":True})
        result[spec["id"]] = (row, record_id)
    return result

def check_fragment_extent(root, row, spec, part_rows, evidence, style):
    step, prefix, schema, method = {
        "legacy_recovery":(2097152,"_p","hepta.fixed-inputs.fragmented-extent.v1","disk_assembly_of_four_new_subranges"),
        "fragmented":(2097152,"_p","hepta.fixed-inputs.fragmented-extent.v2","disk_assembly_of_bounded_new_subranges"),
        "mib":(1048576,"_q","hepta.fixed-inputs.fragmented-extent.v3","disk_assembly_of_new_mib_subranges")}[style]
    count = (spec["bytes"]+step-1)//step
    need(row["schema"] == schema and row["canonical_spec"] == spec and row["method"] == method
         and row["network_requests_here"] == 0
         and row["complete"] is True and row["partial_identity_verified"] is True
         and row["written_bytes"] == spec["bytes"] and (style != "legacy_recovery" or spec["bytes"] == 8388608)
         and row["retained_path"] == "extents/"+spec["id"]+".extent"
         and row["no_publisher_extent_digest_claimed"] is True and row["full_video_publisher_md5_pending"] is True
         and len(row["ordered_parts"]) == count, "EXPLICIT_CANONICAL_FRAGMENT_ASSEMBLY")
    for i, part in enumerate(row["ordered_parts"]):
        sub, sub_id = part_rows[spec["id"]+prefix+str(i)]
        need(part == {"part_id": sub["id"], "first": sub["first"], "last": sub["last"],
             "source_path": str(root/sub["retained_path"]),
             "source_record_path": str(root/"part_records"/(sub["id"]+".json")),
             "source_record_identity": sub_id, "independent_input_disk_identity": sub["disk_identity"]},
             "EXACT_ORDERED_SUBRANGE_IDENTITIES")
    body, record_id = exact_original(root, evidence, "extent_records/"+spec["id"]+".json",
                                     row["record_original_identity"], 32768)
    expected = dict(row)
    del expected["record_original_identity"]
    need(json.loads(body) == expected and row["disk_identity"]["bytes"] == spec["bytes"]
         and row["disk_identity"]["sha256"] == row["written_prefix_sha256"], "CANONICAL_RECORD_ORIGINAL")
    return record_id

FRAGMENT_SUCCESSOR_SOURCE = {"bytes": 26373, "sha256": "6395f45ffe59da6d78162d20d04c41f62519e188224f5c7b8e5589790c9f0b44",
                             "git_blob": "43708f82f2a1efabc8c51e860ad08ed1dea3d0fe"}
def history_namespace(root, pin, functions=("verify_unknown_history",)):
    path = root/"source.original.py"
    raw, _, _ = remember(path,65536,pin)
    ns = {"__name__":"_fixed_successor_metadata","__file__":str(path)}
    exec(compile(raw,str(path),"exec"),ns)
    ns.update(START=C["started"],DEADLINE=C["deadline"],TASK=TASK,OUT=None,CREATED=False,N={},C=C,R={},
              sys=types.SimpleNamespace(executable=LEGACY_PYTHON))
    R.setdefault("history_definition_sources",[]).append({"path":str(path),"identity":pin,
        "called_functions":list(functions),"network_or_main_called":False,"clock_extended":False})
    checkpoint()
    return ns

def check_unknown_successor(root,rec,status,evidence,inner,index,subindex):
    need((index,subindex) in ((14,0),(20,2)), "FIXED_UNKNOWN_SUCCESSOR")
    is_sub = subindex != 0
    source = SUB_SUCCESSOR_SOURCE if is_sub else FRAGMENT_SUCCESSOR_SOURCE
    schema = "hepta.fixed-inputs.mib-subphase-successor" if is_sub else "hepta.fixed-inputs.fragmented-phase-successor"
    ns = history_namespace(root,source)
    need(rec["schema"] == schema+".v1" and rec["source"] == source and rec["superseding_attempt_id"] == root.name
         and rec["original_job_id"] == ns["OLD_JOB"] and rec["original_request_digest"] == ns["OLD_DIGEST"]
         and rec["original_historical_execution_outcome"] == "unknown" and rec["original_cost"] is None
         and rec["unknown_original_cost_not_counted_as_zero"] is True
         and rec["current_process_quiescence_verified"] is False and rec["original_request_replayed"] is False
         and rec["future_original_launch_fenced"] is True and rec["original_observations"] == ns["HISTORY_PINS"]
         and rec["original_observations_are_bounded_not_global_quiescence"] is True
         and status["job_id"] != rec["original_job_id"], "EXPLICIT_UNKNOWN_PREDECESSOR")
    prefix = "original_subphase" if is_sub else "original_fragmented"
    need(rec[prefix+"_output_absent_before_network"] is True and rec[prefix+"_output_absent_after_network"] is True,
         "ORIGINAL_OUTPUT_ABSENCE_OBSERVATIONS")
    fields = {"schema","phase_index","plan_sha256","prefix_receipt_sha256","observations"}
    if is_sub:
        fields.add("subphase_index")
        need(inner["subphase_index"] == 2 and rec["original_business_effects_reverted"] is False
             and status["state"] == "failed" and status["exit_code"] == 2, "SUBPHASE_SUCCESSOR_TERMINAL")
    else:
        need(status["state"] == "failed" and status["exit_code"] == 2
             and status["raw_status_identity"] == M["PARENTS"]["phase14"]["status"], "EXACT_FAILED_PHASE14")
    need(set(inner) == fields and inner["schema"] == schema+"-binding.v1"
         and inner["phase_index"] == index and inner["plan_sha256"] == PLAN_SHA
         and inner["prefix_receipt_sha256"] == PREFIX_SHA, "UNKNOWN_SUCCESSOR_BINDING")
    originals = ns["verify_unknown_history"](inner)
    for name,body in originals.items():
        actual,_ = exact_original(root,evidence,name,C["identity"](body),65536)
        need(actual == body, "ACTUAL_UNKNOWN_HISTORY_ORIGINAL")
    result = {"logical_phase_index":index,"successor_directory":str(root),"successor_schema":rec["schema"],
        "source":source,"producer":rec["producer"],"original_job_id":rec["original_job_id"],
        "original_request_digest":rec["original_request_digest"],"observations":ns["HISTORY_PINS"],
        "historical_execution_outcome":"unknown","original_cost":None,"current_process_quiescence_verified":False,
        "original_request_replayed":False,"future_original_launch_fenced":True}
    if is_sub:
        result.update(logical_subphase_index=subindex,business_effects_reverted=False)
    return result

def check_fragmented14_successor(root,rec,status,evidence,inner):
    return check_unknown_successor(root,rec,status,evidence,inner,14,0)

def copy_original(root, evidence, name, pin, cap=262144):
    pin_required(pin, cap)
    need(all(pin[k] == evidence[name][k] for k in ("bytes","sha256")), "DUPLICATE_ORIGINAL_EVIDENCE")
    if READ_PART_RECORDS:
        return exact_original(root, evidence, name, pin, cap)[0]
    REFERENCED_DUPLICATE_BODIES.append({"path":str(root/name),"identity":pin,"body_read_here":False,
        "reason":"duplicate nonexecuted producer source or frozen plan; verified by assembler"})
    return None

def read_inputs(root, rec, evidence, prefix_raw):
    for name, pin in {"source.original.py":rec["source"],"producer.original.py":rec["producer"],
                     "helper.original.py":rec["helper"],"plan.original.json":rec["plan"],
                     "prefix_receipt.original.json":rec["prefix_receipt"]}.items():
        raw = copy_original(root, evidence, name, pin)
        if name == "prefix_receipt.original.json" and raw is not None:
            need(raw == prefix_raw, "EXACT_PREFIX_COPY")
    bodies = {}
    for name, pin in (("binding.original.json",rec["binding"]),("subrange_plan.json",rec["subrange_plan"])):
        bodies[name] = exact_original(root,evidence,name,pin)[0]
    return json.loads(bodies["binding.original.json"]), bodies["subrange_plan.json"]

def read_receipt(declared, root, success, fields):
    need(type(declared) is dict and set(declared) == fields and type(declared["phase_index"]) is int
         and re.fullmatch("[0-9a-f-]+", declared["job_id"]), "EXACT_TYPED_BINDING")
    raw, ident, _ = remember(root/"receipt.json",262144,pin_required(declared["receipt"]))
    status = terminal(declared["terminal_status_original"],declared["job_id"],success)
    observed = json.loads(declared["terminal_status_original"])
    if "status" in observed:
        observed = observed["status"]
    need(observed["log_bytes"]["stdout"]["seen"] == observed["log_bytes"]["stdout"]["stored"] == len(raw)
         and observed["log_bytes"]["stderr"]["seen"] == observed["log_bytes"]["stderr"]["stored"] == 0,
         "COMPLETE_PRODUCER_LOG_BYTES")
    rec = json.loads(raw)
    cost_record(root.name,rec,status,ident)
    return raw, ident, rec, status

def common_receipt(rec, source, complete, body, count):
    need(rec["source"] == source and rec["complete"] is complete and rec["exit_code"] == (0 if complete else 2)
         and rec["producer"]["sha256"] == PHASE_SHA and rec["producer"]["git_blob"] == PHASE_GIT
         and rec["helper"]["sha256"] == HELPER_SHA and rec["helper"]["git_blob"] == HELPER_GIT
         and rec["plan"]["sha256"] == PLAN_SHA and rec["plan"]["git_blob"] == PLAN_GIT
         and rec["prefix_receipt"]["sha256"] == PREFIX_SHA and rec["prefix_receipt"]["git_blob"] == PREFIX_GIT
         and rec["old_files_modified"] is False and rec["original_plan_unchanged"] is True
         and rec["automatic_next_stage"] is False and rec["network_retries"] == 0 and rec["heads"] == {}
         and rec["max_network_threads"] == 2 and rec["per_socket_timeout_max_seconds"] == 20
         and rec["total_planned_get_requests"] == count and rec["new_payload_storage_bytes"] == 2*body
         and rec["source_and_original_metadata_unchanged"] is True, "FROZEN_TYPED_PRODUCER_CHAIN")
    if complete:
        need(rec["written_network_payload_bytes"] == body, "FULL_BODY_SUM")

def parent_validation(key, status_text, selected, ns=None):
    ns = M if ns is None else ns
    originals, unchanged = [], []
    before = ns["parent_originals"](key,status_text,selected,originals,unchanged)
    for path, raw in unchanged:
        name = str(path)
        need(name not in IMMUTABLE_METADATA or IMMUTABLE_METADATA[name] == raw, "PARENT_METADATA_CHANGED")
        IMMUTABLE_METADATA[name] = raw
    for name,raw in originals:
        if name == "parents/"+key+"/receipt.original.json":
            cost_record(ns["PARENTS"][key]["root"],json.loads(raw),{"job_id":before["job_id"],"state":"failed","exit_code":2},before["receipt"])
    return before, originals

def failed_fragmented(root, rec, status, evidence, selected, missing, succession, ns=None, key=None):
    ns = M if ns is None else ns
    key = "phase"+str(rec["phase_index"]) if key is None else key
    rule = ns["PARENTS"][key]
    parents, _ = parent_validation(key, rec["_status_raw"],[s for s in selected if s["id"] in rule["failed_ids"]],ns)
    need(rec["_identity"] == rule["receipt"] and status["raw_status_identity"] == rule["status"], "FIXED_FAILED_FRAGMENT_SOURCE")
    for item in parents["canonical_records"]:
        identifier = item["id"]
        need(identifier not in missing, "UNIQUE_FAILED_CANONICAL")
        parts = [p for p in parents["parent_part_records"] if p["id"].startswith(identifier+"_")]
        missing[identifier] = {"extent_id":identifier,"original_phase_index":rec["phase_index"],
            "receipt_identity":rule["receipt"],"record_identity":item["record"],
            "record_path":str(root/"extent_records"/(identifier+".json")),"terminal":status,
            "unread_partial_path":None,"partial_bytes_not_reused":0,"supersession":succession,
            "unused_parent_part_records":parts}
    R.setdefault("failed_attempts",{})[key] = parents

def retain_context(context, declared, raw, phases, original):
    label = context["source_key"]
    R.setdefault("fragmented_sources",[]).append(context)
    save(label+".receipt.reference.json",encode({"path":str(Path(context["path"])/"receipt.json"),
        "identity":context["receipt_identity"],"body_read_and_verified":True,"body_copied":False},True))
    save(label+".status.original.json",declared["terminal_status_original"].encode())
    if original:
        phases.append({"phase_index":context["phase_index"],"subphase_index":context.get("subphase_index",0),
            "path":context["path"],"receipt_identity":context["receipt_identity"],
            "producer_complete":context["producer_complete"],"producer_exit_code":context["producer_exit_code"],
            "terminal":context["terminal"],"supersession":context["supersession"]})

def retain_extents(root, rec, evidence, selected, used_ids, part_rows, ident, status, chosen,
                   missing, style, label, succession=None, parent_keys=()):
    replacements = []
    step, prefix = (1048576,"_q") if style == "mib" else (2097152,"_p")
    specs = {x["id"]:x for x in selected}
    for row in rec["extents"]:
        key = row["id"]
        if key not in used_ids:
            continue
        spec = specs[key]
        need(key not in chosen, "NO_DUPLICATE_CANONICAL_SOURCE")
        record_id = check_fragment_extent(root,row,spec,part_rows,evidence,style)
        fragment = {"source_key":label,"schema":row["schema"],"method":row["method"],
            "ordered_part_records":[{"part_id":key+prefix+str(i),"identity":part_rows[key+prefix+str(i)][1]}
                                    for i in range((spec["bytes"]+step-1)//step)]}
        replacement = None
        origin = succession
        if parent_keys:
            failed = missing[key]
            replacement = {"extent_id":key,"kind":"new_1MiB_subranges" if style == "mib" else "four_new_2MiB_subranges",
                "source_key":label,"parent_keys":list(parent_keys),"original_failed_source":failed,
                "additional_planned_body_bytes":spec["bytes"],"original_failed_phase_not_rewritten":True}
            origin = failed["supersession"]
            replacements.append(replacement)
        chosen[key] = {"path":root/row["retained_path"],"disk":row["disk_identity"],"receipt_identity":ident,
            "record_identity":record_id,"record_path":str(root/"extent_records"/(key+".json")),
            "phase_index":rec.get("phase_index",rec.get("original_phase_index")),"producer_terminal":status,
            "replacement":replacement,"supersession":origin,"fragmentation":fragment}
    return replacements

def load_fragmented(plan,declared,index,recovery,missing,chosen,tags,phases,prefix_raw):
    successor = not recovery and index == 14
    failed = not recovery and index in (14,15,17,18)
    label = "recovery_epic%d_01" % index if recovery else M["PARENTS"]["phase14"]["root"] if successor else "fragmented_phase_%02d_v1" % index
    fields = {"phase_index","job_id","receipt","terminal_status_original"}
    if not recovery:
        fields |= {"subphase_index","source_kind"}
    root = TASK/label
    raw, ident, rec, status = read_receipt(declared,root,not failed,fields)
    need(declared["phase_index"] == index and (recovery or declared["subphase_index"] == 0 and
         declared["source_kind"] == ("fragmented_successor_v1" if successor else "fragmented_failed_v1" if failed else "fragmented_phase_v1")),
         "LEGACY_FRAGMENTED_SOURCE_KIND")
    rule = FAILURES[str(index)] if recovery else None
    source = rule["source"] if recovery else FRAGMENT_SUCCESSOR_SOURCE if successor else FRAGMENT_SOURCE
    ids = rule["ids"] if recovery else plan["phases"][index-1]["extent_ids"]
    specs, objects = {e["id"]:e for e in plan["extents"]},{o["id"]:o for o in plan["objects"]}
    selected = [specs[k] for k in ids]
    subplan = expected_fragment_plan(index,selected,recovery)
    body = subplan["total_http_body_bytes"]
    common_receipt(rec,source,not failed,body,len(subplan["parts"]))
    need(rec["schema"] == ("hepta.fixed-inputs.epic-subrange-recovery.v1" if recovery else
         "hepta.fixed-inputs.fragmented-phase-successor.v1" if successor else "hepta.fixed-inputs.fragmented-phase.v1")
         and rec["old_partial_read"] is False and rec["old_partial_reused"] is False
         and [r["id"] for r in rec["extents"]] == ids
         and [r["id"] for r in rec["parts"]] == [p["id"] for p in subplan["parts"]], "EXACT_LEGACY_FRAGMENT_ARRAYS")
    used = [k for k in ids if not (failed and k in M["PARENTS"]["phase"+str(index)]["failed_ids"])]
    need(rec["successful_extent_ids"] == used and rec["successful_subrange_ids"] ==
         [p["id"] for p in rec["parts"] if p["complete"]], "HONEST_COMPLETION_SETS")
    evidence = evidence_index(rec)
    inner, subraw = read_inputs(root,rec,evidence,prefix_raw)
    need(subraw == encode(subplan), "EXACT_ORIGINAL_FRAGMENT_PLAN")
    succession = check_fragmented14_successor(root,rec,status,evidence,inner) if successor else None
    if failed:
        probe = dict(rec,_status_raw=declared["terminal_status_original"],_identity=ident)
        failed_fragmented(root,probe,status,evidence,selected,missing,succession)
    if recovery:
        need(index in (10,12) and rec["recovery_id"] == "epic%d_01" % index
             and rec["original_phase_index"] == index and rec["recovery_extent_ids"] == ids
             and rec["original_failed_receipt"] == rule["receipt"] and rec["original_failed_job_id"] == rule["job_id"]
             and rec["original_failed_status"] == missing[ids[0]]["terminal"]["raw_status_identity"]
             and rec["additional_planned_body_bytes"] == body
             and rec["original_failed_partial_bytes_not_reused"] == sum(rule["old_bytes"]), "LEGACY_RECOVERY_HISTORY")
        for name,pin in (("original_failed_receipt.json",rule["receipt"]),("original_failed_status.json",rec["original_failed_status"])):
            exact_original(root,evidence,name,pin)
        need(inner == {"schema":"hepta.fixed-inputs.epic%d-subrange-binding.v1" % index,
             "failed_status_original":declared_parent_status(phases,index),"failed_receipt":rule["receipt"],
             "subrange_plan":subplan}, "EXACT_LEGACY_RECOVERY_BINDING")
        old = {r["id"]:r for r in rec["original_failed_records"]}
        need(len(old) == len(rec["original_failed_records"]) == len(ids), "OLD_RECORD_SET")
        for key in ids:
            failed_row = missing[key]
            _, oid = exact_original(root,evidence,"original_failed_records/"+key+".json",failed_row["record_identity"],16384)
            need(old[key] == {"id":key,"record":oid,"unread_partial_path":failed_row["unread_partial_path"],
                 "partial_bytes_not_reused":failed_row["partial_bytes_not_reused"]}, "OLD_PARTIAL_REFERENCE_ONLY")
    else:
        need(13 <= index <= 18 and rec["phase_index"] == index and rec["collection"] == "epic16"
             and rec["requested_extent_ids"] == ids and rec["requested_body_bytes"] == body
             and rec["original_phase_output_absent_before_network"] is True
             and rec["original_phase_output_absent_after_network"] is True
             and rec["old_output_absence_is_not_historical_nonexecution"] is True
             and rec["only_this_bound_phase_executed"] is True, "FROZEN_ORIGINAL_PHASE")
        need(successor or inner == {"schema":"hepta.fixed-inputs.fragmented-phase-binding.v1","phase_index":index,
             "plan_sha256":PLAN_SHA,"prefix_receipt_sha256":PREFIX_SHA}, "EXACT_FRAGMENTED_BINDING")
        selected_raw,_ = exact_original(root,evidence,"selected_phase.json",cap=16384)
        need(selected_raw == encode(plan["phases"][index-1]), "ORIGINAL_PHASE_SELECTION")
    part_specs = [p for p in subplan["parts"] if p["parent_extent_id"] in used]
    rows = [p for p in rec["parts"] if p["parent_extent_id"] in used]
    parts = check_fragment_parts(root,dict(rec,parts=rows,successful_subrange_ids=[p["id"] for p in rows]),evidence,part_specs,objects,tags)
    repl = retain_extents(root,rec,evidence,selected,used,parts,ident,status,chosen,missing,
        "legacy_recovery" if recovery else "fragmented",label,succession,["phase"+str(index)] if recovery else ())
    context = {"source_key":label,"kind":"recovery" if recovery else "planned_fragmented_failed_phase" if failed else "planned_fragmented_phase",
        "phase_index":index,"subphase_index":0,"path":str(root),"receipt_identity":ident,"source":source,
        "producer":rec["producer"],"binding":rec["binding"],"subrange_plan":rec["subrange_plan"],"terminal":status,
        "canonical_ids":ids,"selected_complete_ids":used,"part_count":len(subplan["parts"]),"selected_part_count":len(parts),
        "body_bytes":body,"written_network_payload_bytes":rec["written_network_payload_bytes"],
        "producer_complete":not failed,"producer_exit_code":2 if failed else 0,"full_receipt_body_read":True,
        "receipt_body_copied_to_assembly":False,"supersession":succession}
    retain_context(context,declared,raw,phases,not recovery)
    return repl

def declared_parent_status(phases,index):
    need(index in R["bound_phase_status_text"], "BOUND_PARENT_STATUS")
    return R["bound_phase_status_text"][index]


def load_mib(plan, declared, missing, chosen, tags, phases, prefix_raw):
    fields = {"phase_index","repair_id","job_id","receipt","terminal_status_original"}
    need(type(declared) is dict and set(declared) == fields
         and declared["repair_id"] in set(M["REPAIRS"]) | set(MIB_EXTENSIONS), "FIXED_MIB_BINDING")
    repair = declared["repair_id"]
    extra = MIB_EXTENSIONS.get(repair)
    source = extra["source"] if extra else MIB_V1
    ns = history_namespace(TASK/extra["root"],source,
         ("expected_plan","parent_originals","verify_unknown_recovery") if repair == "epic18_01"
         else ("expected_plan","parent_originals")) if extra else M
    cfg = ns["REPAIRS"][repair]
    need(extra is None or cfg["output"] == extra["root"], "FIXED_EXTENSION_OUTPUT")
    schema = extra["schema"] if extra else "hepta.fixed-inputs.mib-recovery.v1"
    need(declared["phase_index"] == cfg["phase_index"], "MIB_PHASE_INDEX")
    root, label = TASK/cfg["output"], cfg["output"]
    raw, ident, rec, status = read_receipt(declared,root,True,fields)
    specs, objects = {x["id"]:x for x in plan["extents"]},{x["id"]:x for x in plan["objects"]}
    selected = [specs[k] for k in cfg["ids"]]
    subplan = ns["expected_plan"](repair,cfg,selected)
    common_receipt(rec,source,True,cfg["body_bytes"],cfg["requests"])
    need(rec["schema"] == schema and rec["repair_id"] == repair
         and rec["original_phase_index"] == cfg["phase_index"] and rec["recovery_extent_ids"] == cfg["ids"]
         and rec["max_subrange_bytes"] == 1048576 and rec["old_payload_read"] is False
         and rec["old_payload_reused"] is False and rec["additional_planned_body_bytes"] == cfg["body_bytes"]
         and rec["successful_extent_ids"] == cfg["ids"] and [x["id"] for x in rec["extents"]] == cfg["ids"],
         "FIXED_MIB_RECOVERY_SUCCESS")
    need(repair != "epic20_subphase2_01" or rec["original_subphase_index"] == 2, "EXACT_RECOVERED_SUBPHASE")
    evidence = evidence_index(rec)
    inner, subraw = read_inputs(root,rec,evidence,prefix_raw)
    need(set(inner) == {"schema","repair_id","parent_status_originals","subrange_plan","observations"}
         and inner["schema"] == schema.replace(".v1","-binding.v1") and inner["repair_id"] == repair
         and set(inner["parent_status_originals"]) == set(cfg["parents"])
         and set(inner["observations"]) == (set(ns["HISTORY_PINS"]) if repair in ("epic11_03","epic18_01") else set())
         and subraw == encode(subplan) and encode(inner["subrange_plan"]) == subraw, "EXACT_MIB_INNER_BINDING")
    parents, copied = [], []
    for key in cfg["parents"]:
        parent, originals = parent_validation(key,inner["parent_status_originals"][key],selected,ns)
        parents.append(parent)
        copied.extend(originals)
        R.setdefault("failed_attempts",{})[key] = parent
    need(rec["parents"] == parents, "ACTUAL_FAILED_PARENT_METADATA_CHAIN")
    history = None
    if repair in ("epic11_03","epic18_01"):
        history = {"attempt_id":cfg["output"],"original_job_id":ns["OLD_JOB"],
            "original_request_digest":ns["OLD_DIGEST"],"historical_execution_outcome":"unknown","original_cost":None,
            "current_process_quiescence_verified":False,"original_request_replayed":False,
            "future_original_launch_fenced":False,"history_verified":False,
            "original_output_absent_before_network":None,"original_output_absent_after_network":None}
        ns["R"] = {"recovery_attempt_supersession":history}
        originals = ns["verify_unknown_recovery"](inner)
        copied.extend(("recovery_attempt_history/"+k,v) for k,v in originals.items())
        history["original_output_absent_after_network"] = True
    need(rec["recovery_attempt_supersession"] == history, "UNKNOWN_RECOVERY_HISTORY_NOT_ERASED")
    for name, body in copied:
        pin = C["identity"](body)
        if READ_PART_RECORDS:
            found,_ = exact_original(root,evidence,name,pin)
            need(found == body, "ACTUAL_PARENT_COPY_BYTES")
        else:
            copy_original(root,evidence,name,pin)
    part_rows = check_fragment_parts(root,rec,evidence,subplan["parts"],objects,tags)
    repl = retain_extents(root,rec,evidence,selected,cfg["ids"],part_rows,ident,status,chosen,missing,
                          "mib",label,parent_keys=cfg["parents"])
    context = {"source_key":label,"kind":"mib_canonical_recovery" if repair == "epic20_subphase2_01" else "mib_recovery",
        "phase_index":cfg["phase_index"],"subphase_index":2 if repair == "epic20_subphase2_01" else 0,
        "repair_id":repair,"path":str(root),"receipt_identity":ident,"source":source,"producer":rec["producer"],
        "binding":rec["binding"],"subrange_plan":rec["subrange_plan"],"terminal":status,"canonical_ids":cfg["ids"],
        "selected_complete_ids":cfg["ids"],"part_count":cfg["requests"],"selected_part_count":len(part_rows),
        "body_bytes":cfg["body_bytes"],"written_network_payload_bytes":rec["written_network_payload_bytes"],
        "producer_complete":True,"producer_exit_code":0,"full_receipt_body_read":True,
        "receipt_body_copied_to_assembly":False,"supersession":None,
        "parents":parents,"recovery_attempt_supersession":history}
    retain_context(context,declared,raw,phases,False)
    return repl

def expected_subphase_plan(phase, specs, subphase_index, original_ids):
    parts = []
    for e in specs:
        need(e["collection"] == "epic16" and e["method"] == "range_get"
             and 0 < e["bytes"] <= 8388608 and e["last"]+1-e["first"] == e["bytes"], "CANONICAL_EXTENT")
        for i in range((e["bytes"]+1048575)//1048576):
            first = e["first"]+i*1048576
            size = min(1048576, e["last"]+1-first)
            parts.append({"id": e["id"]+"_q"+str(i), "parent_extent_id": e["id"], "part_index": i,
                "first": first, "last": first+size-1, "bytes": size, "url": e["url"], "etag": e["etag"],
                "last_modified": e["last_modified"], "object_id": e["object_id"],
                "object_index": e["object_index"], "total_bytes": e["total_bytes"]})
    frozen = SUBPHASES[(phase["phase_index"], subphase_index)]
    need((len(specs), sum(p["bytes"] for p in parts), len(parts)) == frozen
         and len(specs) <= 8 and len(parts) <= 64 and phase["body_bytes"] == frozen[1], "FIXED_SUBPHASE_WORK")
    return {"schema": "hepta.fixed-inputs.mib-subphase-plan.v1", "canonical_plan_sha256": PLAN_SHA,
        "phase_index": phase["phase_index"], "subphase_index": subphase_index,
        "original_phase_extent_ids": original_ids, "extent_ids": phase["extent_ids"], "max_subrange_bytes": 1048576,
        "max_canonical_per_subphase": 8, "max_concurrent_http_requests": 2, "total_get_requests": len(parts),
        "total_http_body_bytes": phase["body_bytes"], "new_payload_storage_bytes": 2*phase["body_bytes"],
        "outer_seconds": 900, "checkpoint_seconds": 840, "memory_bytes": 1073741824, "cpu_quota_percent": 100,
        "network_retries": 0, "automatic_next_task": False, "old_partials_reused": False, "parts": parts}

def load_subphase(plan,declared,chosen,tags,phases,missing,prefix_raw):
    index, subindex = declared["phase_index"], declared["subphase_index"]
    need(type(index) is int and type(subindex) is int and (index,subindex) in SUBPHASES
         and declared["source_kind"] == ("mib_subphase_successor_failed_v1" if (index,subindex) == (20,2) else "mib_subphase_v1"), "FIXED_SUBPHASE_TYPE")
    successor = (index,subindex) == (20,2)
    label = "fragmented_phase_%02d_subphase_%02d_mib_v1" % (index,subindex)
    if successor:
        label += "_successor_01"
    root = TASK/label
    fields = {"phase_index","subphase_index","source_kind","job_id","receipt","terminal_status_original"}
    raw, ident, rec, status = read_receipt(declared,root,not successor,fields)
    whole = plan["phases"][index-1]
    ids = whole["extent_ids"][(subindex-1)*8:subindex*8]
    specs, objects = {x["id"]:x for x in plan["extents"]},{x["id"]:x for x in plan["objects"]}
    selected = [specs[k] for k in ids]
    phase = {"phase_index":index,"subphase_index":subindex,"extent_ids":ids,"extent_count":len(ids),
             "body_bytes":sum(x["bytes"] for x in selected)}
    subplan = expected_subphase_plan(phase,selected,subindex,whole["extent_ids"])
    source = SUB_SUCCESSOR_SOURCE if successor else SUB_SOURCE
    common_receipt(rec,source,not successor,phase["body_bytes"],len(subplan["parts"]))
    used = [k for k in ids if not (successor and k == "e302")]
    need(rec["schema"] == ("hepta.fixed-inputs.mib-subphase-successor.v1" if successor else "hepta.fixed-inputs.mib-subphase.v1") and rec["phase_index"] == index
         and rec["subphase_index"] == subindex and rec["subphase_count_for_original_phase"] == 2
         and rec["original_phase_extent_ids"] == whole["extent_ids"] and rec["complete_original_phase_here"] is False
         and rec["collection"] == "epic16" and rec["requested_extent_ids"] == ids
         and rec["requested_body_bytes"] == phase["body_bytes"] and rec["successful_extent_ids"] == used
         and [r["id"] for r in rec["extents"]] == ids and rec["old_partial_read"] is False
         and rec["old_partial_reused"] is False and rec["original_phase_output_absent_before_network"] is True
         and rec["original_phase_output_absent_after_network"] is True
         and rec["previous_fragmented_output_absent_before_network"] is True
         and rec["previous_fragmented_output_absent_after_network"] is True
         and rec["old_output_absence_is_not_historical_nonexecution"] is True
         and rec["only_this_bound_subphase_executed"] is True, "ONE_BOUND_SUBPHASE_ONLY")
    evidence = evidence_index(rec)
    inner, subraw = read_inputs(root,rec,evidence,prefix_raw)
    succession = check_unknown_successor(root,rec,status,evidence,inner,index,subindex) if successor else None
    need((successor or inner == {"schema":"hepta.fixed-inputs.mib-subphase-binding.v1","phase_index":index,"subphase_index":subindex,
         "plan_sha256":PLAN_SHA,"prefix_receipt_sha256":PREFIX_SHA}) and subraw == encode(subplan), "EXACT_SUBPHASE_BINDING")
    for name,value in (("selected_phase.json",whole),("selected_subphase.json",phase)):
        body,_ = exact_original(root,evidence,name,cap=16384)
        need(body == encode(value), "EXACT_SUBPHASE_SELECTION")
    if successor:
        extra = MIB_EXTENSIONS["epic20_subphase2_01"]
        ns = history_namespace(TASK/extra["root"],extra["source"],("parent_originals",))
        failed_fragmented(root,dict(rec,_status_raw=declared["terminal_status_original"],_identity=ident),
                          status,evidence,selected,missing,succession,ns,"subphase20_2")
    part_specs = [p for p in subplan["parts"] if p["parent_extent_id"] in used]
    rows = [p for p in rec["parts"] if p["parent_extent_id"] in used]
    parts = check_fragment_parts(root,dict(rec,parts=rows,successful_subrange_ids=[p["id"] for p in rows]),
                                 evidence,part_specs,objects,tags)
    retain_extents(root,rec,evidence,selected,used,parts,ident,status,chosen,missing,"mib",label,succession)
    context = {"source_key":label,"kind":"superseding_mib_subphase_failed" if successor else "planned_mib_subphase","phase_index":index,"subphase_index":subindex,
        "path":str(root),"receipt_identity":ident,"source":source,"producer":rec["producer"],
        "binding":rec["binding"],"subrange_plan":rec["subrange_plan"],"terminal":status,
        "canonical_ids":ids,"selected_complete_ids":used,"part_count":len(subplan["parts"]),"selected_part_count":len(parts),
        "body_bytes":phase["body_bytes"],"written_network_payload_bytes":rec["written_network_payload_bytes"],
        "producer_complete":not successor,"producer_exit_code":2 if successor else 0,"full_receipt_body_read":True,
        "receipt_body_copied_to_assembly":False,"supersession":succession,"complete_original_phase_here":False}
    retain_context(context,declared,raw,phases,True)

def collect(plan,binding,prefix_raw):
    need(set(binding) == {"schema","collection","prefix_status_original","phases","recoveries","mib_recoveries",
                         "metadata_definition_source"}
         and binding["schema"] == "hepta.fixed-inputs.assembly-binding.v9" and binding["collection"] == "epic16"
         and binding["metadata_definition_source"] == MIB_V2, "EXACT_COMPLETE_SOURCE_BINDING")
    need(all(type(x["phase_index"]) is int and type(x["subphase_index"]) is int for x in binding["phases"]),
         "STRICT_PHASE_INDICES")
    sequence = binding["phases"]+binding["recoveries"]+binding["mib_recoveries"]
    need(len(sequence) == len({x["job_id"] for x in sequence}) == 21, "DISTINCT_PROVIDER_JOBS")
    R["bound_phase_status_text"] = {x["phase_index"]:x["terminal_status_original"] for x in binding["phases"][:3]}
    chosen,tags,phases,missing = load_original_phases(plan,binding,prefix_raw)
    for p in phases:
        p["subphase_index"] = 0
    need([x["phase_index"] for x in binding["recoveries"]] == [10,12], "TWO_RETAINED_LEGACY_RECOVERIES")
    need([x["repair_id"] for x in binding["mib_recoveries"]] ==
         ["epic11_03","epic14_01","epic15_02","epic17_01","epic18_01","epic20_subphase2_01"], "SIX_FIXED_MIB_RECOVERIES")
    R["extent_replacements"],R["fragmented_sources"],R["failed_attempts"] = [],[],{}
    for d in binding["recoveries"]:
        R["extent_replacements"].extend(load_fragmented(plan,d,d["phase_index"],True,missing,chosen,tags,phases,prefix_raw))
    for d in binding["phases"][3:9]:
        load_fragmented(plan,d,d["phase_index"],False,missing,chosen,tags,phases,prefix_raw)
    for d in binding["mib_recoveries"][:5]:
        R["extent_replacements"].extend(load_mib(plan,d,missing,chosen,tags,phases,prefix_raw))
    for d in binding["phases"][9:]:
        load_subphase(plan,d,chosen,tags,phases,missing,prefix_raw)
    R["extent_replacements"].extend(load_mib(plan,binding["mib_recoveries"][5],missing,chosen,tags,phases,prefix_raw))
    need(set(chosen) == {e["id"] for e in plan["extents"] if e["collection"] == "epic16"}
         and len(chosen) == 173 and len(missing) == len(R["extent_replacements"]) == 22
         and len(R["fragmented_sources"]) == 18
         and sum(x["selected_part_count"] for x in R["fragmented_sources"]) == 708,
         "COMPLETE_UNIQUE_TYPED_COVERAGE")
    R.pop("bound_phase_status_text")
    R["reported_known_written_payload_bytes_sum"] = sum(x["reported_written_payload_bytes"] for x in R["observed_transport_costs"].values())
    R["cost_scope"] = "these known producer and failed-parent receipts only; unknown attempts stay unquantified; reported writes are not wire bytes"
    R["unknown_costs_counted_as_zero"] = False
    R["phase_successions"] = [p["supersession"] for p in phases if p["subphase_index"] == 0 and p["supersession"] is not None]
    R["subphase_successions"] = [p["supersession"] for p in phases if p["subphase_index"] != 0 and p["supersession"] is not None]
    need([(x["logical_phase_index"],x["logical_subphase_index"]) for x in R["subphase_successions"]] == [(20,2)], "FIXED_UNKNOWN_SUBPHASE_HISTORY")
    need([x["logical_phase_index"] for x in R["phase_successions"]] == [11,14], "TWO_ORIGINAL_UNKNOWN_PREDECESSORS")
    R.update(producer_phases=phases,cross_phase_etags=tags,original_phase_failures_preserved=True,
             referenced_receipts_read_but_not_copied=18,selected_part_count=708)
    save("fragmented_sources.json",encode(R["fragmented_sources"],True))
    save("failed_attempts.json",encode(R["failed_attempts"],True))
    return chosen, tags, R


def cost_record(label,rec,status,identity):
    values = [rec["elapsed_seconds"],rec["cpu_seconds"],rec["maxrss_bytes"]]
    need(all(type(x) in (int,float) and math.isfinite(x) and x >= 0 for x in values), "ACTUAL_FINITE_COST_FIELDS")
    size = rec.get("written_network_payload_bytes",rec.get("written_payload_bytes"))
    need(type(size) is int and size >= 0, "REPORTED_WRITTEN_BYTES")
    row = {"source_key":label,"job_id":status["job_id"],"receipt_identity":identity,"state":status["state"],
        "exit_code":status["exit_code"],"reported_wall_seconds":values[0],"reported_cpu_seconds":values[1],
        "reported_maxrss_bytes":values[2],"reported_written_payload_bytes":size}
    ledger = R.setdefault("observed_transport_costs",{})
    need(status["job_id"] not in ledger or ledger[status["job_id"]] == row, "DUPLICATE_COST_IDENTITY")
    ledger[status["job_id"]] = row

