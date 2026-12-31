"""Independent stdlib reconciliation; reconstructed unexecuted draft after reset."""
from pathlib import Path
from fractions import Fraction as F
import ast
import copy
import hashlib
import io
import json
import math
import os
import sqlite3
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual-v1/verify"
Q = ROOT / "actual-v1/qualify"
CHECKS = 0
TABLES = ("models", "cells", "lineage", "sessions", "events", "native_events_v1")
ORDER = dict(models="id", cells="id", lineage="cell,epoch", sessions="id", events="session,seq", native_events_v1="session,seq")
CASES = ("equivalence_sequence", "dedupe_after_active_epoch_advance", "different_input",
         "different_elapsed", "out_of_order", "typed_field_refusal", "typed_numeric_array_refusal",
         "receipt_output_type_refusal", "closed_retry", "revoked_retry", "missing_native_provenance",
         "sql_abort_after_model_return", "receipt_coordinate_rejected", "native_record_sha_refusal",
         "native_feature_order_refusal", "native_producer_version_refusal", "record_session_refusal", "ingress_controls")
PROFILE = dict(original_Owner_step=6, native_step_event=19, Stem_step_entries=10, Stem_step_completed=9, Stem_step_raised=1)
TINY = F(1, 2**1074)


def need(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path):
    return json.loads(Path(path).read_bytes())


def arrays(raw, count):
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist()) == len(set(z.namelist())) == count, "unique NPZ members")
        for item in z.infolist():
            need(not item.is_dir() and "/" not in item.filename and item.filename.endswith(".npy")
                 and item.file_size <= 1024**2 and not item.flag_bits & 1, "bounded flat member")
            data = z.read(item)
            need(data[:8] == b"\x93NUMPY\x01\x00", "NPY v1")
            n = struct.unpack("<H", data[8:10])[0]
            need(n <= 4096, "bounded header")
            h = ast.literal_eval(data[10:10+n].decode())
            need(set(h) == {"descr", "shape", "fortran_order"} and h["fortran_order"] is False
                 and h["descr"] in ("|u1", "<f4", "<f8") and type(h["shape"]) is tuple
                 and all(type(k) is int and k >= 0 for k in h["shape"]), "array header contract")
            body = data[10+n:]
            need(len(body) == math.prod(h["shape"])*{"|u1": 1, "<f4": 4, "<f8": 8}[h["descr"]], "array body")
            result[item.filename[:-4]] = (h["descr"], h["shape"], body)
    return json.loads(result.pop("metadata")[2]), result


def array_digest(meta, values):
    h = hashlib.sha256(json.dumps(meta, sort_keys=True, allow_nan=False).encode())
    for name in sorted(values):
        dtype, shape, body = values[name]
        h.update(name.encode()+str((shape, dtype)).encode()+body)
    return h.hexdigest()


def numbers(raw, n, kind="d"):
    need(len(raw) == n*struct.calcsize("<"+kind), "complete vector")
    values = struct.unpack("<"+str(n)+kind, raw)
    need(all(math.isfinite(v) for v in values), "finite vector")
    return values


def state(raw, core):
    m, a = arrays(raw, 4)
    need(set(m) == {"core_id", "cursor", "physical_time", "receipt", "receipt_cursor"}
         and m["core_id"] == core and type(m["cursor"]) is int and 0 <= m["cursor"] < 2**63
         and math.isfinite(m["physical_time"]) and m["physical_time"] >= 0, "state metadata")
    need(set(a) == {"boundary", "ready", "memory"}, "state arrays")
    for name, shape in (("boundary", (2, 64)), ("ready", (2, 64)), ("memory", (4, 15))):
        need(a[name][:2] == ("<f8", shape), "state layout")
        need(all(-1e-12 <= x <= 1+1e-12 for x in numbers(a[name][2], math.prod(shape))), "state bounds")
    r, c = m["receipt"], m["receipt_cursor"]
    need(type(r) is int and r in (-1, 0, 1) and type(c) is int
         and ((r == 0 and c == -1) or (r != 0 and 0 <= c < m["cursor"])), "receipt frontier")
    return m, a


def database(path):
    need(not path.with_name(path.name+"-wal").exists() and not path.with_name(path.name+"-shm").exists(), "closed database")
    db = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)
    try:
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        need(names in (set(TABLES[:5]), set(TABLES)), "closed table membership")
        rows = {t: db.execute("SELECT * FROM "+t+" ORDER BY "+ORDER[t]).fetchall() for t in TABLES if t in names}
        schema = [list(r) for r in db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name")]
        if "native_events_v1" in names:
            need(db.execute("PRAGMA table_info(native_events_v1)").fetchall() == [
                (0, "session", "TEXT", 1, None, 1), (1, "seq", "INTEGER", 1, None, 2),
                (2, "payload", "BLOB", 1, None, 0), (3, "payload_sha", "TEXT", 1, None, 0)], "native columns")
            need(db.execute("PRAGMA foreign_key_list(native_events_v1)").fetchall() == [
                (0, 0, "events", "session", "session", "NO ACTION", "NO ACTION", "NONE"),
                (0, 1, "events", "seq", "seq", "NO ACTION", "NO ACTION", "NONE")], "native FK")
        return dict(rows=rows, schema=schema)
    finally:
        db.close()


def snapshot(data):
    out = {}
    for table, rows in data["rows"].items():
        r = [[dict(blob_bytes=len(v), blob_sha256=sha(v)) if type(v) is bytes else v for v in row] for row in rows]
        out[table] = dict(count=len(r), rows=r, sha256=sha(canon(r)))
    out["sqlite_master"] = data["schema"]
    return out


def dot(weights, values, observed):
    n = len(values)
    need(len(weights) == n, "dot dimensions")
    terms = [F.from_float(a)*F.from_float(b) for a, b in zip(weights, values)]
    bound = F(2*n+1, 2**53-2*n-1)*sum(map(abs, terms), F())+(4*n+4)*TINY
    need(abs(F.from_float(observed)-sum(terms, F())) <= bound, "F64 dot envelope")


def main():
    plan_raw = (ROOT/"RUN_PLAN_V1.json").read_bytes()
    plan = json.loads(plan_raw)
    expected_inputs = {x["path"]: x["pin"] for x in plan["inputs"]}
    expected_inputs["RUN_PLAN_V1.json"] = pin(plan_raw)
    terminal_pins = {}
    for phase in ("fixture", "qualify"):
        d = ROOT/"actual-v1"/phase
        raw = (d/"TERMINAL.json").read_bytes(); t = json.loads(raw)
        need(t["phase"] == phase and t["execution_complete"] and t["exit_code"] == 0
             and t["direct_child_reaped"] and t["group_empty"] and not t["signals"]
             and not t["errors"] and not t["timed_out"], "full original terminal")
        need((d/"PLAN.original.json").read_bytes() == plan_raw, "same plan")
        need(len(t["input_checks"]) == len(expected_inputs)
             and {x["path"] for x in t["input_checks"]} == set(expected_inputs)
             and all(x["unchanged"] and x["before"] == x["after"] == expected_inputs[x["path"]]
                     for x in t["input_checks"]), "complete original guards")
        need(len(t["outputs_before_terminal"]) == len({x["path"] for x in t["outputs_before_terminal"]})
             and {x["path"] for x in t["outputs_before_terminal"]}
             == {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and p.name != "TERMINAL.json"}, "closed outputs")
        for x in t["outputs_before_terminal"]:
            need(pin((d/x["path"]).read_bytes()) == x["pin"], "original output pin")
        terminal_pins[phase] = pin(raw)
    old_raw = (ROOT/"source-baseline/hepta_hcsn_leased_stem_v1.npz").read_bytes()
    need(pin(old_raw) == dict(bytes=156746, sha256="a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e"), "original checkpoint")
    new_raw = (ROOT/"actual-v1/fixture/CURRENT_NUMPY_FIXTURE.npz").read_bytes()
    om, oa = arrays(old_raw, 22); nm, na = arrays(new_raw, 22)
    need(oa == na and len(na) == 21, "all original numerical bytes")
    need(set(om) == set(nm) and [k for k in sorted(om) if om[k] != nm[k]]
         == ["backend", "core_id", "identity", "runtime"], "only declared metadata change")
    need(om["backend"] == "hia-f64" and nm["backend"] == "numpy", "explicit software backend")
    paths = ["tools/hcsn/leased_stem_20261230/model.py", "tools/hcsn/theta_memory_20261229/memory.py",
             "tools/hcsn/direct_stem_20261227/upstream/config.py", "tools/hcsn/leased_stem_20261230/hia_kernel.py",
             "tools/hcsn/leased_stem_20261230/affine_step.hepta"]
    buffers = [(ROOT/"runtime-source"/p).read_bytes() for p in paths]
    runtime = array_digest(dict(numpy=plan["runtime"]["numpy"], arithmetic="float64", machine=plan["runtime"]["machine"], byteorder=plan["runtime"]["byteorder"]),
                           {str(i): ("|u1", (len(b),), b) for i, b in enumerate(buffers)})
    core = array_digest(dict(schema=nm["schema"], config=nm["config"], runtime=runtime,
                            encoder=nm["encoder"], backend=nm["backend"], exact_receipt=nm["exact_receipt"]),
                        {k: v for k, v in na.items() if k != "readout"})
    identity = array_digest(dict(core=core, contract=nm["contract"]), {"readout": na["readout"]})
    need(nm["runtime"] == runtime != om["runtime"] and nm["core_id"] == core and nm["identity"] == identity, "independent identity")
    fixture = read(ROOT/"actual-v1/fixture/RESULTS.json")
    need(fixture["success"] and fixture["original_metadata"] == om and fixture["derived_metadata"] == nm
         and fixture["fixture_payload"] == pin(new_raw) and fixture["original_load_refusal"] == "model schema/runtime changed"
         and fixture["explicit_backend_change"] == "hia-f64-to-numpy" and fixture["original_HIA_execution_qualified"] is False,
         "fixture provenance")
    need(fixture["Stem_step_calls"] == fixture["training_calls"] == fixture["solver_calls"] == fixture["fresh_weight_generation"] == 0,
         "fixture zero inference/learning")
    base_path = ROOT/"actual-v1/fixture/BASE_OWNER.sqlite"
    need(fixture["database"] == pin(base_path.read_bytes()), "base database pin")
    base = database(base_path)
    need({t: len(r) for t, r in base["rows"].items()} == dict(models=1, cells=1, lineage=1, sessions=1, events=0), "base row counts")
    need(base["rows"]["models"][0][:4] == (identity, core, new_raw, sha(new_raw)), "base exact model")
    decl = read(ROOT/"SOFTWARE_EVENTS_V1.json"); events = decl["events"]
    session, cell = decl["session"], decl["cell"]
    need(len(events) == 4 and [x["sequence"] for x in events] == [0, 1, 2, 3]
         and decl["generalization_evidence"] is False and decl["terminal_phase_inferred"] is False and decl["new_random_seeds"] == 0,
         "four explicit software events")
    traces = read(Q/"MODEL_TRACE.json")
    lines = [json.loads(x) for x in (Q/"MODEL_TRACE.jsonl").read_bytes().splitlines()]
    labels = [v for i in range(4) for v in ("reference_"+str(i), "native_"+str(i))]
    labels += ["sql_abort_after_model_return", "receipt_coordinate_rejected"]
    need(lines == traces and len(traces) == 10 and [x["label"] for x in traces] == labels
         and [x["index"] for x in traces] == list(range(10)), "complete exact return stream")
    need(na["readout"][:2] == ("<f4", (28, 71)) and na["memory_weights"][:2] == ("<f8", (15,)), "native model dimensions")
    weights, memory_weights = numbers(na["readout"][2], 28*71, "f"), numbers(na["memory_weights"][2], 15)
    for i, tr in enumerate(traces):
        seq = i//2 if i < 8 else 0
        e = events[seq]; x = list(e["values"])
        if i == 9:
            x[0] = .5
        need(tr["model"] == identity and tr["core"] == core and tr["elapsed"] == e["elapsed"]
             and bytes.fromhex(tr["input_f64le_hex"]) == struct.pack("<32d", *x), "actual call args")
        br = bytes.fromhex(tr["before_state_npz_hex"]); bm, _ = state(br, core)
        need(bm["cursor"] == seq, "source cursor")
        if i in (0, 1, 8, 9):
            need(br == base["rows"]["sessions"][0][5], "exact initial source state")
        else:
            need(br == bytes.fromhex(traces[i-2]["after_state_npz_hex"]), "continuous original state")
        if i == 9:
            need(tr["completed"] is False and tr["raised"] is True and "features_f64le_hex" not in tr and "after_state_npz_hex" not in tr, "failed domain has no return")
            continue
        need(tr["completed"] is True and tr["raised"] is False and tr["features_shape"] == [71], "actual numerical return")
        am, aa = state(bytes.fromhex(tr["after_state_npz_hex"]), core)
        need(am["cursor"] == seq+1 and am["physical_time"] == bm["physical_time"]+e["elapsed"], "time/cursor transition")
        need((am["receipt"], am["receipt_cursor"]) == (int(x[0]) if x[0] else bm["receipt"], seq if x[0] else bm["receipt_cursor"]), "exact receipt transition")
        features = numbers(bytes.fromhex(tr["features_f64le_hex"]), 71)
        values = numbers(bytes.fromhex(tr["values_f64le_hex"]), 28)
        need(features[-3:] == (float(am["receipt"]), float(am["receipt"] == 0), 1.), "receipt/unknown/bias")
        memory = numbers(aa["memory"][2], 60)
        for c in range(4):
            terms = [F.from_float(a)*F.from_float(b) for a, b in zip(memory[c*15:(c+1)*15], memory_weights)]
            exact = 2*(sum(terms, F())-F(1, 2))
            bound = 2*F(33, 2**53-33)*(sum(map(abs, terms), F())+F(1, 2))+72*TINY
            need(abs(F.from_float(features[64+c])-exact) <= bound, "theta F64 envelope")
        for c, value in enumerate(values):
            dot(weights[c*71:(c+1)*71], features, value)
        if i < 8 and i % 2:
            need(all(tr[k] == traces[i-1][k] for k in ("input_f64le_hex", "elapsed", "before_state_npz_hex", "after_state_npz_hex", "features_f64le_hex", "values_f64le_hex")), "complete original/native byte match")
    need(traces[8]["features_f64le_hex"] == traces[0]["features_f64le_hex"] and traces[8]["after_state_npz_hex"] == traces[0]["after_state_npz_hex"], "normal computed step in rollback control")
    npath = ROOT/"runtime-source/tools/hcsn/chain_history_budget_20261229_a053/native_owner_event_v1/native_event.py"
    binding = dict(schema="hepta.owner.native-event-receipt.v1", feature_schema="hepta.stem.hidden-theta-receipt-bias.v1",
                   source_ref="ce74c9f0c8a7d09748f91271f39b8fe4f5457853",
                   owner_sha256=sha((ROOT/"runtime-source/tools/hcsn/leased_stem_20261230/owner.py").read_bytes()),
                   stem_sha256=sha(buffers[0]), producer_sha256=sha(npath.read_bytes()), stem_runtime=runtime,
                   source_binding_kind="trusted-process-file-binding", execution_attestation=False, historical_field_adoption=False)
    producer = sha(canon(binding))
    names = ["hidden_"+str(i) for i in range(64)]+["theta_"+str(i) for i in range(4)]+["receipt", "unknown_receipt", "bias"]
    receipts, original_events = [], []
    for i, e in enumerate(events):
        raw = (Q/("NATIVE_RECEIPT_"+str(i)+".json")).read_bytes(); item = json.loads(raw)
        need(canon(item) == raw and set(item) == {"schema", "producer_identity", "producer", "input", "event", "lease", "features", "result", "before", "after"}
             and item["schema"] == binding["schema"] and item["producer"] == binding and item["producer_identity"] == producer, "receipt source binding")
        x = struct.pack("<32d", *e["values"]); request = sha(x+str(((32,), float(e["elapsed"]))).encode())
        result = dict(session=session, sequence=i, epoch=0, model=identity, core=core,
                      values=list(numbers(bytes.fromhex(traces[2*i]["values_f64le_hex"]), 28)))
        need(item["result"] == result and item["event"] == dict(session=session, sequence=i, request_sha256=request,
             elapsed_f64le_hex=struct.pack("<d", e["elapsed"]).hex()), "receipt original request/result")
        need(item["input"] == dict(schema="hepta.owner.immutable-numeric32-event.v1", dtype="<f8", shape=[32], f64le_hex=x.hex()), "typed input")
        need(item["lease"] == dict(cell=cell, epoch=0, model=identity, core=core, runtime=runtime,
             encoder=nm["encoder"], backend="numpy", contract=nm["contract"], exact_receipt=True, model_payload_sha256=sha(new_raw)), "exact leased source")
        need(item["features"] == dict(schema=binding["feature_schema"], dtype="<f8", shape=[71], order=names,
             f64le_hex=traces[2*i]["features_f64le_hex"]), "exact native features")
        for side, key in (("before", "before_state_npz_hex"), ("after", "after_state_npz_hex")):
            need(item[side] == dict(state_npz_hex=traces[2*i][key], state_sha256=sha(bytes.fromhex(traces[2*i][key]))), "complete real states")
        receipts.append(raw)
        original_events.append((session, i, request, json.dumps(result, sort_keys=True, allow_nan=False), x, float(e["elapsed"])))
    expected_ref = copy.deepcopy(base["rows"])
    expected_ref["events"] = original_events
    final_state = bytes.fromhex(traces[6]["after_state_npz_hex"])
    row = list(expected_ref["sessions"][0]); row[4:7] = [4, final_state, sha(final_state)]; expected_ref["sessions"][0] = tuple(row)
    row = list(expected_ref["cells"][0]); row[2] = 1; expected_ref["cells"][0] = tuple(row)
    expected_ref["lineage"].append((cell, 1, identity, "rollback"))
    expected_native = copy.deepcopy(expected_ref)
    expected_native["native_events_v1"] = [(session, i, raw, sha(raw)) for i, raw in enumerate(receipts)]
    db_ref, db_native = database(Q/"REFERENCE_CHAIN.sqlite"), database(Q/"NATIVE_CHAIN.sqlite")
    need(db_ref["rows"] == expected_ref and db_native["rows"] == expected_native, "all exact final chain rows")
    need(db_ref["schema"] == base["schema"], "original schema unchanged")
    extra = [r for r in db_native["schema"] if r not in base["schema"]]
    need(all(r in db_native["schema"] for r in base["schema"]) and len(extra) == 2
         and {(r[0], r[1]) for r in extra} == {("table", "native_events_v1"), ("index", "sqlite_autoindex_native_events_v1_1")}, "only native table/index")
    expected = {
        "REFERENCE_CHAIN.sqlite": expected_ref, "NATIVE_CHAIN.sqlite": expected_native,
        "CLOSED.sqlite": copy.deepcopy(expected_native), "REVOKED.sqlite": copy.deepcopy(expected_native),
        "MISSING_NATIVE.sqlite": dict(copy.deepcopy(expected_ref), native_events_v1=[]),
        "SQL_ABORT.sqlite": dict(copy.deepcopy(base["rows"]), native_events_v1=[]),
        "RECEIPT_DOMAIN.sqlite": dict(copy.deepcopy(base["rows"]), native_events_v1=[]),
    }
    row = list(expected["CLOSED.sqlite"]["sessions"][0]); row[7] = 1; expected["CLOSED.sqlite"]["sessions"][0] = tuple(row)
    row = list(expected["REVOKED.sqlite"]["models"][0]); row[4] = 1; expected["REVOKED.sqlite"]["models"][0] = tuple(row)
    for name in CASES[13:17]:
        rows = copy.deepcopy(expected_native); r = list(rows["native_events_v1"][3])
        if name == "native_record_sha_refusal":
            r[2] += b" "
        else:
            item = json.loads(r[2])
            if name == "native_feature_order_refusal":
                order = item["features"]["order"]; order[0], order[1] = order[1], order[0]
            elif name == "native_producer_version_refusal":
                item["producer_identity"] = "0"*64
            else:
                item["event"]["session"] = item["result"]["session"] = "other-session"
                e = list(rows["events"][3]); e[3] = json.dumps(item["result"], sort_keys=True, allow_nan=False); rows["events"][3] = tuple(e)
            r[2] = canon(item); r[3] = sha(r[2])
        rows["native_events_v1"][3] = tuple(r); expected[name.upper()+".sqlite"] = rows
    need(len(expected) == 11 and {p.name for p in Q.glob("*.sqlite")} == set(expected), "exact DB membership")
    actual = {}
    for name, rows in expected.items():
        d = database(Q/name); need(d["rows"] == rows, "exact final control DB rows")
        if name not in ("REFERENCE_CHAIN.sqlite", "SQL_ABORT.sqlite"):
            need(d["schema"] == db_native["schema"], "only native schema")
        if name == "SQL_ABORT.sqlite":
            extra = [r for r in d["schema"] if r not in db_native["schema"]]
            need(all(r in d["schema"] for r in db_native["schema"]) and len(extra) == 1
                 and extra[0][:3] == ["trigger", "controlled_receipt_insert_abort", "native_events_v1"]
                 and "controlled_receipt_insert_refusal" in extra[0][3], "single local abort trigger")
        actual[name] = d
    cases = {n: read(Q/("CASE_"+n+".json")) for n in CASES}
    need({p.name for p in Q.glob("CASE_*.json")} == {"CASE_"+n+".json" for n in CASES}
         and all(v["name"] == n and v["passed"] is True for n, v in cases.items()), "18 complete cases")
    mapping = dict(different_input="NATIVE_CHAIN.sqlite", different_elapsed="NATIVE_CHAIN.sqlite",
                   out_of_order="NATIVE_CHAIN.sqlite", typed_field_refusal="NATIVE_CHAIN.sqlite",
                   typed_numeric_array_refusal="NATIVE_CHAIN.sqlite", receipt_output_type_refusal="REFERENCE_CHAIN.sqlite",
                   closed_retry="CLOSED.sqlite", revoked_retry="REVOKED.sqlite", missing_native_provenance="MISSING_NATIVE.sqlite",
                   sql_abort_after_model_return="SQL_ABORT.sqlite", receipt_coordinate_rejected="RECEIPT_DOMAIN.sqlite")
    mapping.update({n: n.upper()+".sqlite" for n in CASES[13:17]})
    for name, file in mapping.items():
        d = cases[name]["details"]
        need(d["before"] == d["after"] == snapshot(actual[file]), "every refusal leaves DB unchanged")
        delta = {k: d["profile_after"][k]-d["profile_before"][k] for k in PROFILE}
        need(delta["Stem_step_entries"] == (1 if name in ("sql_abort_after_model_return", "receipt_coordinate_rejected") else 0)
             and delta["Stem_step_completed"] == (1 if name == "sql_abort_after_model_return" else 0)
             and delta["Stem_step_raised"] == (1 if name == "receipt_coordinate_rejected" else 0), "refusal inference budget")
    d = cases["dedupe_after_active_epoch_advance"]["details"]
    need(d["reference_before"] == d["reference_after"] == snapshot(db_ref)
         and d["native_before"] == d["native_after"] == snapshot(db_native)
         and d["returned_native_sha256"] == sha(receipts[3]) and d["active_epoch"] == 1 and d["lease_epoch"] == 0
         and d["profile_before"]["Stem_step_entries"] == d["profile_after"]["Stem_step_entries"], "real old-lease dedupe")
    before_ref, before_native = copy.deepcopy(db_ref), copy.deepcopy(db_native)
    for d in (before_ref, before_native):
        row = list(d["rows"]["cells"][0]); row[2] = 0; d["rows"]["cells"][0] = tuple(row)
        d["rows"]["lineage"].pop()
    d = cases["equivalence_sequence"]["details"]
    need(d["reference_final"] == snapshot(before_ref) and d["native_final"] == snapshot(before_native)
         and d["ordinary_original_results"] == [json.loads(r[3]) for r in original_events]
         and d["receipt_sha256"] == [sha(x) for x in receipts] and d["cold_reopen_after_sequence"] == 1
         and d["original_Owner_forward_calls"] == d["native_forward_calls"] == 4
         and (d["width"], d["features"], d["outputs"]) == (64, 71, 28), "actual cold-reopen sequence")
    d = cases["ingress_controls"]["details"]
    need([x["name"] for x in d["controls"]] == ["shape28", "shape2x28", "nonfinite", "complex", "out_of_box", "elapsed_nan", "elapsed_negative", "elapsed_too_large"]
         and all(x["rejected"] for x in d["controls"]) and d["profile_before"] == d["profile_after"], "eight ingress controls")
    calls = read(Q/"CALLS.json")
    labels = [v for i in range(4) for v in ("reference_"+str(i), "native_"+str(i))]
    labels += ["reference_retry", "native_retry"]+list(CASES[2:17])
    need(len(calls) == 25 and len({x["label"] for x in calls}) == 25 and [x["label"] for x in calls] == labels, "exact 25 API calls")
    running = {k: 0 for k in PROFILE}
    for i, c in enumerate(calls):
        need(c["before"] == running and all(c["after"][k] >= running[k] for k in PROFILE)
             and c["success"] == (i < 10), "continuous exact API outcomes")
        running = c["after"]
    need(running == PROFILE, "exact original/native/Stem counts")
    checks, result = read(Q/"CHECKS.json"), read(Q/"RESULTS.json")
    need(result["success"] and result["case_count"] == 18 and result["predicate_count"] == len(checks)
         and all(x["passed"] for x in checks) and result["profile_totals"] == PROFILE and result["database_count"] == 11
         and result["producer_identity"] == producer and result["fixture_model"] == identity and result["fixture_core"] == core
         and result["runtime"] == runtime and result["backend"] == "numpy", "qualification summary agrees with raw evidence")
    for key in ("sampled_task_trajectories", "fresh_weight_generation", "training_calls", "solver_calls", "historical_observer_calls", "historical_readout_calls", "adoption_calls", "device_actions"):
        need(result[key] == 0, "zero scope: "+key)
    for key in ("online_task_generalization", "HIA_native_execution_qualified", "process_crash_durability_qualified", "original_Owner_source_modified", "original_Stem_source_modified"):
        need(result[key] is False, "false scope: "+key)
    need(result["explicit_extension_only"] is True and result["four_authored_software_events"] is True, "software-only extension")
    dp = read(Q/"DATABASES.json")
    need(len(dp) == 11 and {x["path"] for x in dp} == set(expected)
         and all({k: x[k] for k in ("bytes", "sha256")} == pin((Q/x["path"]).read_bytes()) for x in dp), "full final DB pins")
    result = dict(schema="a053.owner-native-event.independent-reconciliation.v1", success=True, predicates=CHECKS,
                  original_terminal_pins=terminal_pins, producer_identity=producer, model_identity=identity, core_id=core,
                  software_cases=18, authored_events=4, profile_totals=PROFILE, finalized_native_receipts=4, databases=11,
                  original_parameter_arrays_identical=21, verifier_candidate_imports=0, verifier_numpy_imports=0,
                  verifier_model_forward_calls=0, verifier_training_calls=0, independent_finite_dot_and_theta_bounds=True,
                  historical_28_feature_production_qualified=False, online_task_generalization=False, automatic_adoption=False,
                  HIA_native_execution_qualified=False, process_crash_durability_qualified=False)
    with (OUT/"RESULTS.json").open("xb") as f:
        f.write((json.dumps(result, indent=2, allow_nan=False)+"\n").encode()); f.flush(); os.fsync(f.fileno())
    print(json.dumps(dict(success=True, predicates=CHECKS, software_cases=18)))


if __name__ == "__main__":
    main()
