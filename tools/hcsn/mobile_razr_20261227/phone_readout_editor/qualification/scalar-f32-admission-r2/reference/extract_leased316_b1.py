#!/usr/bin/env python3
"""Extract one pinned historical 027 NPU episode. No fit, phone, or deployment.

The four supervised coordinates require the same candidate, actual dispatch,
independent raw AX effect, and original owner commit. All other coordinates are
unknown. The output deliberately lacks held-out data, protection policy and an
edit budget; it is not a complete checked_edit request.
"""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import tarfile

ARCHIVE_SHA = "96a4d648de734f4a08277ca9b825a0390a4d28a921950a0700847085b671c82a"
INDEX_SHA = "a0b2663fe564f03534fac6a41bead660813455aaf9c79cb0ab30a9d593ca265c"
HEAD_SHA = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
STEM_SHA = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
PARAMETERS_SHA = "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"
PUBLISHED_SHA = "dd05dfc312355b92fa065de6da81b670cc97cdd2c3eb6915301c5f2c1c9b3fd5"
START_SHA = "ddbd40ca2ddb54c924002dd0177bf91088bae18e1ea3418b0a39f8d310c61ba3"
TASK = "62c324d39d904cf7a1ef61246efe32e8"
WORKFLOW = "c9df28150523408fa02c16b9566d79bd"
MODEL_RUN = "a504db8efb894ee595f77fba12d0bc44"
RUNTIME = "260d2d30bd484a71885259e050d7da53"
WORKER = "14c5ea8445f74a06afaa5d81b98951b6"
OWNER = "d1c2500f457104ab857758c730af46a7a3f2e66d17a483c85925e17248ae74e4"
GENERATION = "625eafac-d01c-43a1-9250-4363b0253cac"
TARGET = "7d595f38916308a615f2148e8c4941f46ca9fd066a8557d312944cb18cbb1302"
AUTHORIZATION = "b4a24fd1f4a0ef2cea19928659efa9c33c90da935e7876b863db3967f947eb92"
SCOPE = "b087b5eec1b9cace0b8990754ae3feacd19d4d27532d1664608283d68170bb71"
APK = "7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50"
JNI = "5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca"
BINDING_SHA = "937f9a842253f1cce6b616786a9656f7a64a9cfc19acaae77806e9711868261c"
PREFIX = "session/entry-1798802067394922274-capture/"
WORKFLOW_MEMBER = PREFIX + "after-capture-general-06.json"
KIND = "actual_leased_stem_numeric_candidate"
PHONE_ABI = "hepta.phone-effect-support-28x71.v1"
FEATURE_ABI = "hepta.phone-neutral32-owned-notally.v1"
STATE_ABI = "hepta.leased-stem-state-owner.316f64.v1"


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + "\n").encode()


def file_ref(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "bytes": len(raw), "sha256": sha(raw)}


def pinned(path, size, digest):
    raw = Path(path).read_bytes()
    need(len(raw) == size and sha(raw) == digest, "pinned input differs: " + str(path))
    return raw


def finite_vector(values, size, name):
    need(type(values) is list and len(values) == size and
         all(type(x) in (int, float) and math.isfinite(x) for x in values), name)


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def float_bits(values):
    return struct.pack("<" + str(len(values)) + "f", *values)


def replay_phone(weights, features):
    """Original row order, F32 inputs, separate F32 multiply/add, zero bias."""
    x = list(map(f32, features))
    out = []
    for row in range(28):
        value = 0.0
        for col in range(71):
            value = f32(value + f32(weights[row * 71 + col] * x[col]))
        out.append(value)
    return out


class Originals:
    def __init__(self, path):
        pinned(path, 577612, ARCHIVE_SHA)
        with tarfile.open(path, "r:xz") as archive:
            members = [m for m in archive.getmembers() if m.isfile()]
            need(len(members) == 2037 and len({m.name for m in members}) == 2037,
                 "original archive member set")
            self.raw = {m.name: archive.extractfile(m).read() for m in members}
        need(sha(self.raw["INDEX.private.json"]) == INDEX_SHA, "original index identity")
        index = json.loads(self.raw["INDEX.private.json"])
        self.index = {row["member"]: row for row in index["files"]}
        need(len(self.index) == index["file_count"] == 2036, "original index file count")
        for name, row in self.index.items():
            raw = self.raw[name]
            need(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                 "original archive file: " + name)
        self.json = {}
        # Primary files only: stdout copies must not create extra samples.
        for name, raw in self.raw.items():
            if name.startswith(PREFIX) and "/" not in name[len(PREFIX):] and name.endswith(".json"):
                self.json[name] = json.loads(raw)

    def ref(self, name, pointer=None):
        row = self.index[name]
        result = {"archive_member": name, "original_host_path": row["source"],
                  "bytes": row["bytes"], "sha256": row["sha256"]}
        if pointer is not None:
            result["json_pointer"] = pointer
        return result

    def by_sha(self, digest, schema):
        matches = [(name, value) for name, value in self.json.items()
                   if self.index[name]["sha256"] == digest and value.get("schema") == schema]
        need(len(matches) == 1, "unique original SHA and schema")
        return matches[0]

    def observation(self, observation_id):
        matches = [(name, value) for name, value in self.json.items()
                   if value.get("schema") == "hepta.general-app-observation.v1"
                   and value.get("observation_id") == observation_id]
        need(len(matches) == 1, "one original full AX observation")
        return matches[0]


def business_scope(value):
    for key, expected in (("task_id", TASK), ("generation", GENERATION),
                          ("owner_sha256", OWNER), ("target_sha256", TARGET),
                          ("authorization_sha256", AUTHORIZATION), ("display_id", 1044)):
        need(value.get(key) == expected, "same historical scope: " + key)


def post_observation(value, summary):
    business_scope(value)
    need(value["complete"] is True and value["physical_input_count"] == 0 and
         value["package"] == "com.philkes.notallyx" and value["task_id_android"] == 3869,
         "complete owned raw AX")
    for key in ("observation_id", "graph_sha256", "window_set_sha256", "window_id",
                "task_id_android", "started_elapsed_ms"):
        need(value[key] == summary[key], "raw AX summary binding: " + key)
    need(value["finished_elapsed_ms"] == summary["completed_elapsed_ms"], "raw AX completion")
    need(value["notes_semantics"]["home"] is summary["home"] and
         value["notes_semantics"]["editor"] is summary["editor"], "raw AX page role")


def editor_text(value, resource):
    nodes = [n for n in value["nodes"] if n["resource"] == "com.philkes.notallyx:id/" + resource
             and n["visible"] is True and n["window"] == value["window_id"]]
    need(len(nodes) == 1, "one actual editor field: " + resource)
    node = nodes[0]
    need(node["editable"] is True and node["password"] is False, "ordinary editor field")
    return "" if node["showing_hint_text"] is True else node["text"]


def semantic_effect(role, post, plan):
    if role == "leave_created_editor":
        need(post["notes_semantics"]["home"] is True, "Back effect is saved list")
        titles = [n for n in post["nodes"] if n["visible"] is True and
                  n["resource"] == "com.philkes.notallyx:id/Title" and
                  sha(n["text"].encode()) == plan["title_sha256"]]
        need(len(titles) == 1, "one exact saved title")
        bodies = [n for n in post["nodes"] if n["visible"] is True and
                  n["resource"] == "com.philkes.notallyx:id/Note" and
                  n["parent"] == titles[0]["parent"] and
                  sha(n["text"].encode()) == plan["content_sha256"]]
        need(len(bodies) == 1, "same saved card exact body")
        return
    need(post["notes_semantics"]["editor"] is True, "actual editor effect")
    title, body = editor_text(post, "EnterTitle"), editor_text(post, "EnterBody")
    if role == "create_note":
        need(title == body == "", "Create observed blank editor")
    elif role == "title_value":
        need(sha(title.encode()) == plan["title_sha256"] and body == "", "Title readback")
    elif role in ("body_value", "reopen_exact_title"):
        need(sha(title.encode()) == plan["title_sha256"] and
             sha(body.encode()) == plan["content_sha256"], "Body/reopen exact readback")
    else:
        raise ValueError("unsupported actual child role")


def native_audit(originals):
    receipts = sorted([(name, value) for name, value in originals.json.items()
                       if value.get("schema") == "hepta.htp-dense-jni.receipt.v1"],
                      key=lambda item: item[1]["call_sequence"])
    need([v["call_sequence"] for _, v in receipts] == list(range(1, 196)),
         "195 unique ordered original JNI receipts")
    counts = collections.Counter(v["operation"] for _, v in receipts)
    need(counts == {"open": 1, "begin_event": 16, "dense": 176, "retire": 1, "close": 1},
         "original call kinds")
    begins, dense = {}, collections.defaultdict(list)
    for name, value in receipts:
        for key, expected in (("task_id", TASK), ("worker_generation", WORKER),
                              ("app_uid", 10481), ("owner_pid", 12734), ("owner_tid", 8016),
                              ("caller_pid", 12734), ("runtime_binding_sha256", BINDING_SHA),
                              ("model_sha256", STEM_SHA), ("phone_head_sha256", HEAD_SHA),
                              ("task_deadline_elapsed_ms", 897514384),
                              ("backend", "QNN237-HTP-custom-scalar-FP32")):
            need(value[key] == expected, "same original JNI identity: " + key)
        need(value["success"] is True and value["code"] == 0 and
             value["app_uid_verified"] is True and value["cpu_dense_fallback"] is False and
             value["hardware_precision_observed"] is False and
             value["hardware_fp32_math_claimed"] is False, "original JNI receipt result")
        if value["operation"] != "retire":
            need(value["caller_tid"] == 8016 and value["owner_thread"] is True,
                 "original compute/close worker")
        if value["operation"] == "begin_event":
            need(value["event_sequence"] not in begins and value["raw_receipt_fresh"] is False,
                 "fresh event start")
            begins[value["event_sequence"]] = value
        if value["operation"] == "dense":
            dense[value["event_sequence"]].append(value)
        if value["operation"] in ("open", "dense"):
            raw = value["raw_receipt"]
            elements = 32 if value["operation"] == "open" else (64 if value["slot"] < 9 else 28)
            need(value["raw_receipt_fresh"] is True and raw["execute_rc"] == raw["profile_rc"] == 0
                 and raw["output_elements"] == raw["finite_output_elements"] == elements
                 and raw["output_payload_finite"] is True and raw["output_accepted"] is True
                 and raw["output_discarded"] is False and raw["hardware_execute_observed"] is True
                 and raw["hardware_precision_observed"] is False and raw["profile_complete"] is True
                 and raw["positive_3004_count"] == len(raw["positive_3004_us"]) == 1
                 and raw["positive_3004_us"][0] > 0, "actual fresh QNN execution receipt")
    need(set(begins) == set(dense) == set(range(1, 17)), "16 actual numeric events")
    deadline_keys = ("event_deadline_monotonic_ns", "event_deadline_elapsed_ms",
                     "event_deadline_boottime_ns")
    for sequence, calls in dense.items():
        need([v["slot"] for v in calls] == list(range(11)) and
             [v["weight_index"] for v in calls] == list(range(0, 22, 2)), "11 ordered dense slots")
        for value in calls:
            need(all(value[k] == begins[sequence][k] for k in deadline_keys),
                 "original event deadlines unchanged")
            need(value["raw_receipt"]["slot"] == value["slot"] and
                 value["raw_receipt"]["admission_ns"] < value["event_deadline_boottime_ns"] and
                 value["output_accepted"] is True, "same admitted dense execution")
    close_name, closed = receipts[-1]
    need(closed["operation"] == "close" and closed["cleanup_known"] is True and
         closed["phase"] == "closed" and closed["retired"] is True,
         "positive original native cleanup")
    need(all(closed["cleanup"][k] is True for k in
             ("bank_closed", "control_destroyed", "runtime_closed", "environment_released")) and
         closed["cleanup"]["pending"] is False, "all original native resources released")
    index = [{**originals.ref(name), **{k: v[k] for k in
              ("operation", "call_sequence", "event_sequence", "slot", "weight_index")}}
             for name, v in receipts]
    return {"unique_jni_receipts": 195, "numeric_events": 16, "accepted_dense_calls": 176,
            "logical_slots_per_event": 11, "separate_initial_affine_execution": 1,
            "fresh_positive_3004_dense_receipts": 176, "cleanup_known": True,
            "close_ref": originals.ref(close_name), "cpu_dense_fallback": False,
            "hmx_execution_proved": False, "hardware_precision_observed": False,
            "new_device_test": False, "performance_improvement_claimed": False}, index


def extract(originals, weights):
    workflow = originals.json[WORKFLOW_MEMBER]
    need(workflow["workflow_id"] == WORKFLOW and workflow["schema"] == "hepta.notally-write-workflow.v1",
         "original Notally workflow")
    binding = workflow["binding"]
    business_scope(binding)
    need(binding["runtime_generation"] == RUNTIME and binding["parent_model_run_id"] == MODEL_RUN and
         binding["target_uid"] == 1010490 and binding["target_user"] == 10, "runtime and target scope")
    policy = workflow["hcsn_policy"]
    need(policy["phone_head_sha256"] == HEAD_SHA and policy["state_values"] == 316 and
         policy["state_scalar"] == "f64" and policy["actual_htp_model_forwards"] == 16,
         "leased316 policy identity")
    events = policy["events"]
    need(len(events) == 18 and len(workflow["children"]) == 5, "original policy/child event counts")
    trace = policy["owned_state_trace"]
    need(trace["task_id"] == TASK and trace["model_run_id"] == MODEL_RUN and
         trace["owner_sha256"] == OWNER and trace["state_abi"] == STATE_ABI and
         trace["effect_commits"] == 4 and trace["state_revision"] == 4 and trace["state_cursor"] == 8,
         "original state owner trace")
    owner_events = trace["events"]
    need(len(owner_events) == 33 and [v["sequence"] for v in owner_events] == list(range(1, 34)),
         "ordered original owner trace")
    candidates = [(i, e) for i, e in enumerate(events) if e["kind"] == KIND]
    effects = [(i, e) for i, e in enumerate(events) if e["kind"] == "independent_effect_readback"]
    commits = [(i, e) for i, e in enumerate(owner_events) if e["kind"] == "verified_effect_commit"]
    need(len(candidates) == 12 and len(effects) == 5 and len(commits) == 4,
         "12 candidate keys / 5 effects / 4 owner commits")
    keys = [(e["owner_round_id"], e["owner_candidate_id"]) for _, e in candidates]
    need(len(set(keys)) == 12 and len({k[0] for k in keys}) == 6, "six rounds, twelve distinct candidates")

    effect_rows, accepted_by_candidate = [], {}
    role_map = {"create_note": ("CREATE", "click", 21), "title_value": ("TITLE", "type", 22),
                "body_value": ("BODY", "type", 22), "reopen_exact_title": ("REOPEN", "click", 21)}
    for child_pos, child_record in enumerate(workflow["children"]):
        child = child_record["child"]
        need(child["workflow_id"] == WORKFLOW and child["parent_model_run_id"] == MODEL_RUN and
             child["child_index"] == child_pos + 1, "same child identity")
        receipt_name, receipt = originals.by_sha(child_record["returned_receipt_sha256"],
                                                 "hepta.general-app-action-attempt.v1")
        need(receipt == child_record["returned_receipt"] and receipt["tool_workflow"] == child,
             "original nested and raw action equal")
        business_scope(receipt)
        need(receipt["model_run_id"] == MODEL_RUN and receipt["accepted"] is True and
             receipt["dispatch_attempted"] is True and receipt["physical_input"] is False and
             receipt["replay_allowed"] is False and receipt["task_id_android"] == 3869,
             "accepted actual background action")
        matched = [(i, e) for i, e in effects if e["child_id"] == child["child_id"]]
        need(len(matched) == 1, "one effect for actual child")
        effect_pos, effect = matched[0]
        need(effect["accepted_dispatch_sha256"] == child_record["returned_receipt_sha256"] and
             effect["child_index"] == child["child_index"] and effect["verified"] is True,
             "effect binds original accepted dispatch")
        post_name, post = originals.observation(effect["actual_observation"]["observation_id"])
        post_observation(post, effect["actual_observation"])
        need(post["started_elapsed_ms"] >= receipt["finished_elapsed_ms"], "independent post-action read")
        semantic_effect(child["semantic_role"], post, workflow["plan"])
        result = {"child_index": child["child_index"], "child_id": child["child_id"],
                  "action": child["action"], "semantic_role": child["semantic_role"],
                  "effect_pointer": originals.ref(WORKFLOW_MEMBER, "/hcsn_policy/events/" + str(effect_pos)),
                  "child_pointer": originals.ref(WORKFLOW_MEMBER, "/children/" + str(child_pos)),
                  "dispatch": originals.ref(receipt_name), "post_observation": originals.ref(post_name),
                  "numeric_state_committed": effect["numeric_state_committed"],
                  "supervised_candidate_key": None, "supervised_head": None}
        if child["semantic_role"] == "leave_created_editor":
            need(child["action"] == "back" and child["node_id"] is None and
                 effect["numeric_state_committed"] is False and
                 not any(e["attempt_id"] == receipt["attempt_id"] for _, e in commits),
                 "tool Back has no model-coordinate commit")
            result["supervision_status"] = "unknown_original_tool_Back_no_numeric_candidate"
        else:
            role, action, head = role_map[child["semantic_role"]]
            same = [(i, e) for i, e in candidates if e["candidate_role"] == role and
                    e["observation_id"] == child["source_observation_id"] and
                    e["graph_sha256"] == child_record["source"]["graph_sha256"] and
                    e["node_id"] == child["node_id"]]
            need(len(same) == 1, "one same observation/node model candidate")
            candidate_pos, candidate = same[0]
            need(candidate.get("selected") is True and candidate["selected_head_index"] == head and
                 child["action"] == receipt["action"] == action and
                 receipt["observation_id"] == candidate["observation_id"] and
                 receipt["node_id"] == candidate["node_id"], "selected actual candidate coordinate")
            key = (candidate["owner_round_id"], candidate["owner_candidate_id"])
            matching_commits = [(i, e) for i, e in commits if
                                (e["round_id"], e["candidate_id"]) == key and
                                e["attempt_id"] == receipt["attempt_id"]]
            dispatched = [(i, e) for i, e in enumerate(owner_events) if
                          e["kind"] == "actual_dispatch_uncommitted" and
                          (e["round_id"], e["candidate_id"]) == key and
                          e["attempt_id"] == receipt["attempt_id"]]
            need(len(matching_commits) == len(dispatched) == 1, "original owner dispatch/commit join")
            commit_pos, commit = matching_commits[0]
            need(effect["numeric_state_committed"] is True and commit["fact"] == 1 and
                 commit["state_sha256"] == effect["state_sha256"] and
                 commit["parent_state_sha256"] == candidate["committed_parent_state_sha256"] and
                 commit["elapsed_ms"] >= post["finished_elapsed_ms"] and
                 dispatched[0][0] < commit_pos, "same positive original state commit")
            need(key not in accepted_by_candidate, "one supervision coordinate per candidate")
            result.update(supervision_status="verified_positive_action_coordinate",
                          supervised_candidate_key=list(key), supervised_head=head,
                          candidate_event_index=candidate_pos,
                          owner_dispatch_pointer=originals.ref(WORKFLOW_MEMBER,
                              "/hcsn_policy/owned_state_trace/events/" + str(dispatched[0][0])),
                          owner_commit_pointer=originals.ref(WORKFLOW_MEMBER,
                              "/hcsn_policy/owned_state_trace/events/" + str(commit_pos)),
                          state_commit=commit)
            accepted_by_candidate[key] = result
        effect_rows.append(result)
    need(len(accepted_by_candidate) == 4, "exactly four proved positive coordinates")

    rows = []
    for index, candidate in candidates:
        need(candidate["task_id"] == TASK and candidate["stem_sha256"] == STEM_SHA and
             candidate["phone_head_sha256"] == HEAD_SHA and candidate["state_values"] == 316 and
             candidate["state_scalar"] == "f64" and candidate["numeric_state_committed"] is False and
             candidate["grants_input_authority"] is False, "original candidate identity")
        finite_vector(candidate["neutral_input32"], 32, "neutral features32")
        finite_vector(candidate["features71"], 71, "readout features71")
        finite_vector(candidate["phone_heads28"], 28, "phone output28")
        need(candidate["features71"][70] == 1 and
             candidate["features71"][68] in (-1, 0, 1) and
             candidate["features71"][69] in (0, 1), "fact and constant feature columns")
        need(float_bits(replay_phone(weights, candidate["features71"])) ==
             float_bits(candidate["phone_heads28"]), "actual recorded phone output ABI replay")
        key = (candidate["owner_round_id"], candidate["owner_candidate_id"])
        uncommitted = [(i, e) for i, e in enumerate(owner_events) if e["kind"] == "candidate_uncommitted"
                       and (e["round_id"], e["candidate_id"]) == key]
        need(len(uncommitted) == 1 and uncommitted[0][1]["state_sha256"] == candidate["candidate_state_sha256"]
             and uncommitted[0][1]["parent_state_sha256"] == candidate["committed_parent_state_sha256"],
             "candidate bound to original state owner")
        targets, mask = [None] * 28, [False] * 28
        proof = accepted_by_candidate.get(key)
        if proof is not None:
            targets[proof["supervised_head"]] = 1.0
            mask[proof["supervised_head"]] = True
            status = "verified_positive_action_coordinate"
        elif candidate["candidate_role"] == "OBSERVE":
            status = "unknown_unexecuted_candidate"
        elif candidate["candidate_role"] == "FINISH":
            status = "unknown_terminal_proposal_without_dispatch_commit"
        else:
            discard = [e for e in owner_events if e["kind"] == "uninvoked_discard_no_state_commit"
                       and (e["round_id"], e["candidate_id"]) == key]
            need(len(discard) == 1 and candidate["candidate_role"] == "CREATE",
                 "high-level CREATE explicitly discarded")
            status = "unknown_uninvoked_high_level_CREATE"
        rows.append({"episode_id": TASK, "candidate_key": list(key), "event_index": index,
                     "source": originals.ref(WORKFLOW_MEMBER, "/hcsn_policy/events/" + str(index)),
                     "original_candidate": candidate, "supervision_status": status,
                     "targets28": targets, "target_mask28": mask,
                     "positive_effect_child_index": proof["child_index"] if proof else None,
                     "protection_policy_supplied": False})
    need(sum(sum(r["target_mask28"]) for r in rows) == 4 and
         collections.Counter(i for r in rows for i, m in enumerate(r["target_mask28"]) if m) == {21: 2, 22: 2},
         "only two click and two type supervision coordinates")
    return rows, effect_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "head", "parameters", "published-result", "start-record", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    originals = Originals(args.archive)
    head = pinned(args.head, 7952, HEAD_SHA)
    parameters = pinned(args.parameters, 910429, PARAMETERS_SHA).decode()
    published = json.loads(pinned(args.published_result, 2559, PUBLISHED_SHA))
    start = json.loads(pinned(args.start_record, 71992, START_SHA))
    need(published["original_records_archive"]["sha256"] == ARCHIVE_SHA and
         published["scope"] == "ONE_ORIGINAL_INSTALLED_027_PHONE_TASK" and
         published["installed_apk"]["sha256"] == APK and
         published["independent_complete_consumer"]["goal_verified"] is True,
         "same already-published historical 027 NPU success episode")
    job = json.loads(start["resume029_start_notes_b1_start"]["content"][0]["text"])["job"]
    need(job["id"] == "1a2d0f4c095-5600-567", "original Start/capture durable job")
    actual_start = start["resume029_start_b1_actual"][0]
    need(actual_start["passed"] is True and actual_start["business"]["task_id"] == TASK and
         actual_start["business"]["scope_sha256"] == SCOPE, "same actual start scope")
    arrays = {}
    for name, length, body in re.findall(r"const float (lsq_[wb]\d+)\[(\d+)\] = \{(.*?)\};", parameters, re.S):
        values = [float.fromhex(t.strip()[:-1]) for t in body.split(",") if t.strip()]
        need(len(values) == int(length), "original C array size")
        arrays[name] = values
    need(float_bits(arrays["lsq_w10"]) == head, "phone head equals compiled slot10 bytes")
    weights = struct.unpack("<1988f", head)
    need(all(w == 0 for row in range(28) for col in range(71)
             if (row not in (21, 22, 23) or col in (68, 69))
             for w in (weights[row * 71 + col],)), "fixed zero protected head coefficients")
    flat, dense_shapes = [], []
    for slot in range(11):
        rows, cols = (64, 32) if slot == 0 else ((64, 64) if slot < 9 else (28, 71))
        w, b = arrays["lsq_w" + str(slot)], arrays["lsq_b" + str(slot)]
        need(len(w) == rows * cols and len(b) == rows, "actual native bank shapes")
        flat.extend(w)
        if slot < 9:
            flat.extend(b)
        else:
            need(float_bits(b) == bytes(4 * rows), "two fixed +0 F32 head biases")
        dense_shapes.append({"slot": slot, "java_weight_index": slot * 2, "rows": rows, "cols": cols})
    need(len(flat) == 39368, "actual JNI flat weight count")
    runtime_name = PREFIX + "after-capture-general-35.json"
    runtime = originals.json[runtime_name]
    need(originals.ref(runtime_name)["sha256"] == BINDING_SHA and runtime["apk_sha256"] == APK and
         runtime["jni_sha256"] == JNI and runtime["task_id"] == TASK and
         runtime["runtime_generation"] == RUNTIME, "actual installed runtime binding")
    native, native_index = native_audit(originals)
    rows, effects = extract(originals, weights)
    partial = {"schema": "hepta.phone-readout.partial-effect-fit-inputs.v1",
               "phone_head_abi": PHONE_ABI, "original_head_sha256": HEAD_SHA,
               "features": [r["original_candidate"]["features71"] for r in rows],
               "targets": [r["targets28"] for r in rows], "mask": [r["target_mask28"] for r in rows],
               "training_episode_ids": [TASK] * len(rows), "protection": None, "validation": None,
               "max_stored_update_norm": None, "complete_checked_edit_request": False,
               "heldout_episode_count": 0, "fitting_executed": False, "weights_written": False}
    dataset = {"schema": "hepta.leased316.actual027-B1.effect-labelled-episode.v1",
               "episode_id": TASK, "workflow_id": WORKFLOW, "model_run_id": MODEL_RUN,
               "phone_head_abi": PHONE_ABI, "input_feature_abi": FEATURE_ABI, "state_abi": STATE_ABI,
               "candidates": rows, "independent_effects": effects,
               "heldout_episode_count": 0, "new_phone_operations": 0}
    result = {"schema": "hepta.leased316.actual027-B1.readonly-adapter-result.v1", "passed": True,
              "scope": "HOST-only original evidence extraction and ABI replay, no new phone qualification",
              "same_published_027_NPU_episode": True, "original_job_id": job["id"],
              "original_job_idempotency_key": job["idempotency_key"], "original_scope_sha256": SCOPE,
              "episode_id": TASK, "workflow_id": WORKFLOW, "runtime_generation": RUNTIME,
              "apk_sha256": APK, "jni_sha256": JNI, "original_runtime_binding": originals.ref(runtime_name),
              "original_archive": file_ref(args.archive), "original_index_sha256": INDEX_SHA,
              "source_inputs": [file_ref(p) for p in (args.head, args.parameters, args.published_result, args.start_record)],
              "source": file_ref(__file__), "workflow": originals.ref(WORKFLOW_MEMBER),
              "candidate_keys": 12, "independent_effects": 5, "original_owner_commits": 4,
              "supervised_coordinates": 4, "supervised_head_counts": {"21": 2, "22": 2, "23": 0},
              "unknown_coordinates": 332, "numeric_candidate_rows_without_supervision": 8,
              "tool_Back_supervision": False, "high_level_CREATE_supervision": False,
              "terminal_FINISH_supervision": False, "unexecuted_OBSERVE_supervision": False,
              "candidate_rows_are_independent_episodes": False, "independent_episodes": 1,
              "heldout_episode_count": 0, "fitting_executed": False, "weights_written": False,
              "phone_operations": 0, "git_ref_writes": 0,
              "native_original_audit": native,
              "abi": {"state_f64_values": 316, "state_is_not_weight_count": True,
                      "phone_head_shape": [28, 71], "phone_head_bytes": 7952,
                      "phone_head_storage": "row-major little-endian F32, no header",
                      "phone_head_sha256": HEAD_SHA, "compiled_slot10_equal_to_original_head": True,
                      "jni_flat_f32_weights": 39368, "jni_flat_f32_sha256": sha(float_bits(flat)),
                      "dense_shapes": dense_shapes, "readout_output_f32_bit_matches": 336,
                      "readout_replay_scope": "HOST F32 scalar row-order replay of stored features71 only",
                      "full_recurrent_state_replayed": False},
              "historical_capture_failure": {**originals.ref(PREFIX + "RESULT.json"),
                    "passed": False, "error": "KeyError: 'raw_journal'", "rewritten": False},
              "missing_before_checked_edit": ["independent held-out episode with verified labels",
                    "explicit protection mask", "explicit stored-F32 update budget"],
              "deployment_or_capability_improvement_claimed": False}
    need(originals.json[PREFIX + "RESULT.json"]["passed"] is False and
         originals.json[PREFIX + "RESULT.json"]["error"] == "KeyError: 'raw_journal'",
         "original collector failure retained")
    args.out.mkdir(parents=True, exist_ok=False)
    outputs = []
    for name, obj in (("EPISODE.json", dataset), ("EDITOR-INPUTS.partial.json", partial),
                      ("NATIVE-ORIGINAL-INDEX.json", native_index)):
        dest = args.out / name
        dest.write_bytes(encoded(obj))
        outputs.append(file_ref(dest))
    result["outputs"] = outputs
    (args.out / "RESULT.json").write_bytes(encoded(result))
    print(json.dumps({"passed": True, "result": file_ref(args.out / "RESULT.json"),
                      "candidate_keys": 12, "effects": 5, "commits": 4,
                      "host_readout_f32_matches": 336, "phone_operations": 0}))


if __name__ == "__main__":
    main()
