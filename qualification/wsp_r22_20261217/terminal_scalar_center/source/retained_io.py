"""Pinned retained-IR reader. No neural or numeric-library execution."""
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import types

MODULE_ORDER = ("projection", "limits", "common", "audit_common", "audit_view",
                "terminal_substitution", "cb_audit", "capture_io", "input_binding",
                "runtime_binding", "route_t6", "objective")
FORBIDDEN_IMPORTS = ("numpy", "torch", "tensorflow", "jax", "scipy")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

def read_bound(path, pin, maximum):
    path = Path(path)
    need(path.is_absolute(), "absolute pinned source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"] <= maximum,
             "bounded exact regular source")
        chunks, size = [], 0
        while True:
            block = os.read(fd, min(1024 * 1024, maximum + 1 - size))
            if not block:
                break
            chunks.append(block); size += len(block)
            need(size <= maximum, "source read extent")
        after = os.fstat(fd)
        stable = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size,
                            s.st_mtime_ns, s.st_ctime_ns)
        need(stable(before) == stable(after) == stable(path.lstat()),
             "source identity stable through read")
        raw = b"".join(chunks)
        need(identity(raw) == pin, "whole source SHA/extent")
        return raw
    finally:
        os.close(fd)

def source_bundle(source, protocol):
    source = Path(source)
    pin = protocol["original_source"]["source_lock"]
    raw = read_bound(source / "SOURCE_LOCK.json", pin,
                     protocol["caps"]["source_file_bytes"])
    lock = parse(raw)
    need(lock["protocol_sha256"] == protocol["original_source"]["protocol_sha256"],
         "original science protocol identity")
    need(type(lock["files"]) is dict and len(lock["files"]) == 31,
         "original complete source roster")
    files, total = {"SOURCE_LOCK.json": raw}, len(raw)
    for name, item in lock["files"].items():
        rel = Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts
             and set(item) == {"bytes", "sha256"}, "bounded source member")
        content = read_bound(source / rel, item, protocol["caps"]["source_file_bytes"])
        files[name] = content; total += len(content)
        need(total <= protocol["caps"]["source_total_bytes"], "source bundle cap")
    need(identity(files["vendor/INPUT_PINS.json"])["sha256"] ==
         protocol["original_source"]["original_pin_sha256"] and
         identity(files["vendor/PROJECTED_OUTPUT_PINS.json"])["sha256"] ==
         protocol["original_source"]["projected_pin_sha256"],
         "original data manifests bound by old source lock")
    return files

def bind_modules(files, snapshot_root):
    """Compile already-verified bytes; imports never reread mutable code paths."""
    need(not any(name in sys.modules for name in FORBIDDEN_IMPORTS),
         "no numeric/model library admitted")
    need(not any(name in sys.modules for name in MODULE_ORDER),
         "fresh pinned module namespace, no old import cache")
    modules = {}
    for name in MODULE_ORDER:
        module = types.ModuleType(name)
        module.__file__ = str(Path(snapshot_root) / "vendor" / (name + ".py"))
        module.__package__ = ""
        sys.modules[name] = module
        try:
            exec(compile(files["vendor/" + name + ".py"], module.__file__, "exec"),
                 module.__dict__)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        modules[name] = module
    need(not any(name in sys.modules for name in FORBIDDEN_IMPORTS),
         "verified modules executed no model/numeric import")
    return modules

class CachedClasses:
    def __init__(self, modules):
        self.m = modules
        self.records = {}
        self.membership = hashlib.sha256()
        self.output = hashlib.sha256()
        self.rows = 0
        modules["cb_audit"].add_record(
            self.membership, {"tag": "belief-information-membership-v1"})

    def add(self, world, row, key, projected, hidden, pz):
        need(type(key) is bytes and type(projected) is bytes and len(projected) == 680,
             "whole admitted CB key/projected words")
        need(type(hidden) is bytes and len(hidden) == 384 and
             all(math.isfinite(v) for v in struct.unpack("<48d", hidden)),
             "complete finite cached hidden48")
        need(type(pz) is bytes and len(pz) == 16, "cached probability/logit words")
        p, z = struct.unpack("<2d", pz)
        need(math.isfinite(p) and math.isfinite(z) and 0 <= p <= 1,
             "finite cached probability/logit")
        record = self.records.setdefault(key, {
            "class_id": len(self.records), "key_sha256": hashlib.sha256(key).hexdigest(),
            "projected": projected, "hidden": hidden, "pz": pz, "members": [],
        })
        need(record["projected"] == projected and record["hidden"] == hidden
             and record["pz"] == pz, "same CB input/hidden/logit/probability bit equality")
        record["members"].append([world, row])
        cb = self.m["cb_audit"]
        cb.add_record(self.membership, [hashlib.sha256(key).hexdigest(), [world, row]])
        cb.add_record(self.output, [
            [world, row], hashlib.sha256(projected).hexdigest(),
            hidden.hex(), pz[8:16].hex(), pz[:8].hex(),
        ])
        self.rows += 1
        return record["class_id"]

    def finish(self, protocol, old_output):
        data = protocol["dataset"]
        need(self.rows == data["world_state_rows"]
             and len(self.records) == data["all_CB_classes"]
             and self.membership.hexdigest() == data["membership_sha256"],
             "complete original CB membership")
        reference = old_output["modes"]["PROJECTED_BELIEF"]
        need(reference["rows"] == self.rows and reference["classes"] == len(self.records)
             and reference["same_CB_word_invariance"] is True
             and reference["all_output_ledger_SHA256"] == self.output.hexdigest(),
             "complete original projected output word ledger")
        return {"rows": self.rows, "all_CB_classes": len(self.records),
                "membership_sha256": self.membership.hexdigest(),
                "projected_output_ledger_sha256": self.output.hexdigest(),
                "new_hidden_forward_calls": 0, "new_sigmoid_calls": 0}

    def export_active(self, active):
        selected = set(active)
        by_id = {record["class_id"]: record for record in self.records.values()}
        need(selected <= set(by_id), "every active class was word-admitted")
        return [{
            "class_id": cid, "CB_key_sha256": by_id[cid]["key_sha256"],
            "members": by_id[cid]["members"],
            "projected_input_sha256": hashlib.sha256(by_id[cid]["projected"]).hexdigest(),
            "hidden48": {
                **identity(by_id[cid]["hidden"]), "format": "48 little-endian IEEE F64 words",
                "words_le_hex": [by_id[cid]["hidden"][j:j+8].hex()
                                 for j in range(0, 384, 8)],
            },
            "original_projected_p_z_words_le_hex": by_id[cid]["pz"].hex(),
        } for cid in sorted(selected)]

def load_worlds(files, snapshot_root, modules, protocol, cost, check, emit):
    """Only function which touches the original302 roles and cached model arrays."""
    v = Path(snapshot_root) / "vendor"
    common = modules["common"]
    pins = parse(files["vendor/INPUT_PINS.json"])
    paths = parse(files["vendor/ROLE_PATHS.json"])
    binding = parse(files["vendor/RUNTIME_BINDING.json"])
    opins = parse(files["vendor/PROJECTED_OUTPUT_PINS.json"])["files"]
    need(pins["summary"] == {"roles": protocol["original_source"]["original_roles"],
                             "bytes": protocol["original_source"]["original_bytes"]},
         "all original302 roles and aggregate byte count")
    emit("RUNTIME_METADATA_ADMISSION.json",
         modules["runtime_binding"].verify(v, binding, cost))
    reader = common.OriginalInputs(paths, pins, cost, check)
    hrows, xrows, admission = modules["input_binding"].admit_capture(reader, pins, v, binding)
    emit("ORIGINAL_CAPTURE_ADMISSION.json", admission)
    original_root = Path(protocol["original_source"]["original_capture_directory"])
    def original(name):
        rel = Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts and name in opins,
             "one fixed original projected output member")
        check()
        raw = common.read(str(original_root / rel), opins[name],
                          protocol["caps"]["input_role_bytes"])
        cost["cached_projected_files_read"] += 1
        cost["cached_projected_bytes_read"] += len(raw)
        return raw
    old_cb = common.parse(original("CB_INPUT_AND_IDENTITY_GATE.json"))
    old_output = common.parse(original("CB_OUTPUT_AUDIT.json"))
    old_baseline = common.parse(original("BASELINE_ROOT_GATE.json"))
    need(old_cb["status"] == "ALL_INPUT_CB_AND_FORK_IDENTITY_GATES_PASS"
         and old_cb["rows"] == protocol["dataset"]["world_state_rows"]
         and old_cb["membership_SHA256"] == protocol["dataset"]["membership_sha256"]
         and old_baseline["baseline_root_reconstructions"] == 64,
         "complete old CB identity and root gates")
    parent = modules["capture_io"].parent(reader.take("parent_gzip", False),
                                          modules["projection"].PARENT, cost)
    del parent
    classes, worlds, baseline_identities = CachedClasses(modules), [], []
    for world in modules["cb_audit"].WORLDS:
        check()
        x, old, summary = modules["capture_io"].load_world(reader, world, cost, check)
        n = len(x["states"])
        h49 = reader.take(world + "/H49", False)
        x85 = reader.take(world + "/X85", False)
        need(len(h49) == n*392 and len(x85) == n*680
             and hrows[world]["state_order_sha256"] == summary["state_order_sha256"]
             == xrows[world]["state_order_sha256"], "whole captured row alignment")
        prefix = "private/" + world + "/PROJECTED_BELIEF"
        hh, bz = original(prefix + ".hidden48.f64"), original(prefix + ".branch_p_z.f64")
        rq, aa = original(prefix + ".routed_q6_p_z.f64"), original(prefix + ".actions.i64")
        need((len(hh), len(bz), len(rq), len(aa)) == (n*384, n*16, n*64, n*8),
             "whole projected hidden/output arrays")
        ids = []
        for i, state in enumerate(x["states"]):
            if i % 32 == 0:
                check()
            old_hidden = h49[i*392:(i+1)*392]
            need(old_hidden[-8:] == struct.pack("<d", 1.0)
                 and all(math.isfinite(v) for v in struct.unpack("<49d", old_hidden)),
                 "whole finite original H49 and bias one")
            projected = modules["projection"].project_words(x85[i*680:(i+1)*680])
            key = modules["cb_audit"].belief_key(
                x["public"], state, modules["projection"].PARENT["sha256"])
            pz = bz[i*16:(i+1)*16]
            cid = classes.add(world, i, key, projected, hh[i*384:(i+1)*384], pz)
            ids.append(cid)
            p, z = struct.unpack("<2d", pz)
            old_row = {"q": old["scores"]["A"][i],
                       "belief": old["returned_belief"]["A"][i],
                       "logit": old["returned_logit"]["A"][i]}
            # Unchanged cached-word routing check, not a neural/candidate decode.
            routed = modules["route_t6"].route_t6(
                old_row, {"mode": "PROJECTED_BELIEF", "belief": p, "logit": z},
                state["tick"], x["masks"][i])
            need(struct.pack("<8d", *routed["scores"], routed["routed_belief"],
                             routed["routed_logit"]) == rq[i*64:(i+1)*64]
                 and struct.pack("<q", routed["action"]) == aa[i*8:(i+1)*8],
                 "all original cached route and action words")
            cost["cached_original_route_word_rows"] += 1
        laws = {}
        for law in modules["input_binding"].LAWS:
            data, result = modules["input_binding"].prepare_law(
                reader, world, law, x, old, summary, cost, check)
            laws[law] = data
            baseline_identities.append({"world": world, "law": law,
                                        "old_exact_root_replay": identity(common.canonical(result))})
        worlds.append({"world": world, "states": x["states"], "masks": x["masks"],
                       "class_ids": ids, "old": {"actions": {"A": old["actions"]["A"]}},
                       "laws": laws})
    reader.finish(pins)
    need(cost["baseline_root_reconstructions_completed"] == 64 and
         cost["cached_original_route_word_rows"] == protocol["dataset"]["world_state_rows"],
         "complete old root and cached-word checks")
    receipt = classes.finish(protocol, old_output)
    receipt.update(original_input_roles=cost["input_reads_completed"],
                   original_input_bytes=cost["input_bytes_hashed"],
                   independent_old_root_replays=64,
                   baseline_identities=baseline_identities)
    emit("COMPLETE_IR_ADMISSION.json", receipt)
    need(not any(name in sys.modules for name in FORBIDDEN_IMPORTS),
         "pure retained-IR read performed no numeric/model import")
    return worlds, classes

def validate_witness(worlds, ir, witness, modules, check):
    ops = modules["terminal_substitution"]
    records = []
    active = set(ir["active_classes"])
    need(set(witness) == active, "complete active-class witness")
    common_actions = {cid: 0 for cid in ir["terminal_classes"]}
    common_actions.update(witness)
    for w in worlds:
        old = w["old"]["actions"]["A"]
        new = [common_actions[w["class_ids"][i]] if s["tick"] == 6 else old[i]
               for i, s in enumerate(w["states"])]
        for law in modules["input_binding"].LAWS:
            check()
            data = w["laws"][law]
            result = ops.evaluate_T6_root(
                w["states"], w["masks"], data["occupancy"], data["posteriors"],
                data["rewards"], old, new, data["baseline_root"], data["baseline_fee"],
                data["baseline_eta"], data["baseline_distribution"])
            records.append({"mode": "PROJECTED_BELIEF", "world": w["world"], "law": law,
                            "result": result})
    need(len(records) == 64, "independent original whole64 witness replay")
    gate = modules["objective"].summarize_primary(records)
    policy_rows = [[cid, action] for cid, action in sorted(common_actions.items())]
    return {"kind": "ABSTRACT_COMMON_CB_POLICY_NOT_A_CHECKPOINT",
            "inactive_classes_action": 0, "new_model_calls": 0,
            "all_terminal_class_actions": policy_rows,
            "joint_policy_identity": identity(modules["common"].canonical(policy_rows)),
            "records": records, "gate": gate}

