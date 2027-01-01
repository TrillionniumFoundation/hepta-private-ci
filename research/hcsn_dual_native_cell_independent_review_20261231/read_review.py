"""Read-only audit of retained Cell15 bytes. Imports no candidate or runtime."""
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import sys
import traceback
import zipfile
from fractions import Fraction

ARCHIVE_SHA = "c24922fc27811760c8506843bb05fc7fd7d8378917b7688517673d03bf0db6fc"
ROOT = Path(sys.argv[2])
ROOT.mkdir(parents=True, exist_ok=False)
CHECKS = 0


def check(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise AssertionError(label)


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(x):
    return hashlib.sha256(x).hexdigest()


def identity(x):
    return {"bytes": len(x), "sha256": sha(x)}


def save(name, obj):
    with (ROOT / name).open("xb") as stream:
        stream.write(canon(obj))
        stream.flush()
        __import__("os").fsync(stream.fileno())


def database(z, name, label):
    raw = z.read(name)
    p = ROOT / (label + ".sqlite3")
    p.write_bytes(raw)
    db = sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    check(db.execute("pragma integrity_check").fetchone()[0] == "ok", label + " integrity")
    return db


def table(db, name):
    return [dict(row) for row in db.execute('select * from "' + name + '"')]


def main():
    raw = Path(sys.argv[1]).read_bytes()
    check(sha(raw) == ARCHIVE_SHA, "complete archive identity")
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = z.namelist()
    check(len(names) == len(set(names)) == 1551, "exact unique archive members")
    j = lambda name: json.loads(z.read(name))
    manifest = j("ARCHIVE_MANIFEST.json")
    check(set(manifest["members"]) == set(names) - {"ARCHIVE_MANIFEST.json"}, "manifest coverage")
    for name, expected in manifest["members"].items():
        check(identity(z.read(name)) == expected, "member " + name)
    freeze = j("frozen/FROZEN.json")
    for name, expected in freeze["files"].items():
        check(identity(z.read("frozen/" + name)) == expected, "frozen " + name)
    protocol = j("frozen/PROTOCOL.json")
    runtime = protocol["runtime"]
    check(sha(canon(protocol["runtime_manifest"])) == runtime, "complete runtime identity")
    for name, expected in protocol["runtime_manifest"]["sources"].items():
        check(identity(z.read("frozen/source/" + name)) == expected, "runtime source " + name)
    genome, expressions = j("frozen/GENOME.json"), j("frozen/EXPRESSIONS.json")
    gene_raw = z.read("frozen/inputs/MEMORY_GENE.json")
    gene = json.loads(gene_raw)
    gene_id = sha(gene_raw)
    clock = hashlib.sha256(canon({"clock": gene["clock"], "step": gene["step"]})).digest()
    check(genome["memory_gene_hex"] == gene_raw.hex(), "complete stored memory genome")
    heads = {}
    for name in ("HEAD-1-64.json", "HEAD-1-37.json"):
        b = z.read("frozen/inputs/" + name)
        check(b.hex() in genome["stopping_head_hex"], "complete stored stopping genome")
        heads[sha(b)] = json.loads(b)
    for key, expression in expressions.items():
        check(key == sha(canon(expression)), "expression identity")
        check(expression["genome"] == sha(canon(genome)), "expression genome")
        check(expression["objective"] == sha(canon(heads[expression["stopping_head"]]["objective"])), "objective identity")
    check((gene["slots"], gene["channels"]) == (2, 1), "fixed memory shape")
    check(gene["input_weights"]["entries"] == [[0, 0, 1]] and gene["state_weights"]["entries"] == [[1, 0, 1]], "actual direct memory weights")
    config = bytearray(160)
    config[:4] = b"MCV1"
    struct.pack_into("<7I", config, 4, 1, 2, 1, 2, 36, 160, 168)
    config[32:64], config[64:96] = bytes.fromhex(gene_id), clock
    struct.pack_into("<4I", config, 96, *gene["step"], 164, 2)
    for i, item in enumerate([(0, 0, 1, 1), (1, 0, 0, 1)]):
        struct.pack_into("<4I", config, 128 + 16 * i, *item)

    def decode_memory(data):
        check(len(data) == 168 and data[:4] == b"MSV1", "memory extent")
        version, slots, channels, count = struct.unpack_from("<4I", data, 4)
        check((version, slots, channels) == (1, 2, 1) and 0 <= count <= 2, "memory header")
        tick = struct.unpack_from("<Q", data, 24)[0]
        check(not any(data[20:24]) and data[32:64] == bytes.fromhex(gene_id)
              and data[64:96] == clock and not any(data[96 + 36 * count:]), "memory identity/tail")
        check(count or tick == 0, "empty clock")
        return tick, [(struct.unpack_from("<i", data, 96 + 36 * i)[0],
                       data[100 + 36 * i:132 + 36 * i].hex()) for i in range(count)]

    def stopping_payload(head, old, op):
        n, d = head["objective"]["observation_cost"]
        out = bytearray(624)
        struct.pack_into("<4s7IQII", out, 0, b"LSC1", 1, 9, n, d, old, op, 0, 140 * d, 64, 0)
        for i in range(9):
            bn, bd = head["initial_domain"]["beliefs"][i]
            child = head["children"][i] or [2**32 - 1, 2**32 - 1]
            en = head["expected_steps"]["numerators"][i]
            pn, pd = head["positive_observation"][i]
            sn = head["success_probability"]["numerators"][i]
            value = Fraction(head["value"]["numerators"][i], head["value"]["denominator"]) * (140 * d)
            check(value.denominator == 1, "stored value exact common denominator")
            struct.pack_into("<10IQ4I", out, 48 + 64 * i, bn, bd, head["actions"][i],
                             *child, en, pn, pd, sn, 0, value.numerator, 0, 0, 0, 0)
        return bytes(out)

    before_dbs, after_dbs, calls = {}, {}, {}
    for role in ("memory", "stopping"):
        before_dbs[role] = database(z, "frozen/services/" + role + "/state.sqlite3", "before-" + role)
        after_dbs[role] = database(z, "actual/services/" + role + "/state.sqlite3", "after-" + role)
        before = {(r["owner"], r["request_id"]): r for r in table(before_dbs[role], "hia_owned_lease_calls_v1")}
        after = {(r["owner"], r["request_id"]): r for r in table(after_dbs[role], "hia_owned_lease_calls_v1")}
        check(len(before) == (153 if role == "memory" else 102), "historical count")
        check(all(after.get(k) == v for k, v in before.items()), "historical calls unchanged")
        check(len(after) - len(before) == (7 if role == "memory" else 8), "new owned delta")
        for name in ("costs", "requests"):
            check(table(before_dbs[role], name) == table(after_dbs[role], name), "no new build/VM " + name)
        calls[role] = {k: v for k, v in after.items() if k not in before}

    records, returned_refs, lease_ids = {}, 0, set()
    for phase in ("main", "cold"):
        result = j("actual/" + phase + "/RESULT.json")
        check(result["status"] == "passed" and result["runtime"] == runtime, "actual phase result")
        check(result["new_phase_owned_calls"] == (9 if phase == "main" else 6), "phase count")
        opened = j("actual/" + phase + "/native/OPEN_DONE.json")
        check(opened["installation"] == protocol["runtime_manifest"]["installation"], "installation")
        for role in ("memory", "stopping"):
            owner = "dual-cell-v1/" + runtime[:16] + "/" + phase + "/" + role
            lease = j("actual/" + phase + "/native/" + role + ".ACQUIRED.json")
            check(lease == opened["leases"][role], "actual acquired lease")
            fixed = protocol["runtime_manifest"]["slots"][role]
            check(lease["artifact"] == fixed["artifact"] and lease["generation"] == fixed["generation"]
                  and lease["slot"] == fixed["name"] and lease["artifact"]["sha256"]
                  == protocol["runtime_manifest"]["kernels"][role]["image"], "full frozen kernel admission")
            lease_ids.add(lease["id"])
            closed = j("actual/" + phase + "/native/" + role + ".CLOSED.json")
            check(closed == dict(owner=owner, released=["kernel"], closed=True, state="closed", active=[], blocked=[]), "closed owned lease")
            db = after_dbs[role]
            lr = db.execute("select * from hia_owned_leases_v1 where owner=?", (owner,)).fetchall()
            check(len(lr) == 1 and lr[0]["state"] == "released" and json.loads(lr[0]["lease"]) == lease, "retained lease binding/release")
            check(db.execute("select active from leases where id=?", (lease["id"],)).fetchone()[0] == 0, "inactive released lease")
            check(db.execute("select state from hia_owned_lease_owners_v1 where owner=?", (owner,)).fetchone()[0] == "closed", "owner final closure")
        for ordinal, entry in enumerate(protocol["plan"]["schedules"][phase], 1):
            prefix = "actual/" + phase + f"/native/calls/{ordinal:04d}/"
            record, intent, receipt = j(prefix + "COMPLETE.json"), j(prefix + "INTENT.json"), j(prefix + "RECEIPT.json")
            key, role = entry["key"], entry["role"]
            check(record["key"] == intent["key"] == key and record["role"] == intent["role"] == role, "frozen call order")
            check(record["runtime"] == intent["runtime"] == runtime and intent["phase"] == phase
                  and type(intent["sequence"]) is int and intent["sequence"] == ordinal, "call scope")
            check(record["lease"] == intent["lease"] == opened["leases"][role], "complete acquisition binding")
            check(record["receipt"] == receipt and receipt["artifact"] == record["lease"]["artifact"]
                  and receipt["generation"] == record["lease"]["generation"] == "1", "receipt image/generation")
            check(receipt["status"] == "returned" and receipt["termination_confirmed"] is True
                  and type(receipt["values"][0]) is int and receipt["values"] == [0], "native successful termination")
            owner = "dual-cell-v1/" + runtime[:16] + "/" + phase + "/" + role
            actual = calls[role].pop((owner, key))
            check(actual["state"] == "complete" and actual["acquire_request_id"] == "kernel"
                  and json.loads(actual["result"]) == receipt, "actual owned journal receipt")
            check(json.loads(actual["request"]) == dict(acquire_request_id="kernel", lease=record["lease"],
                  function="clock_memory_ingest" if role == "memory" else "lattice_stopping_step",
                  arguments=[dict(bytes_hex=x) for x in record["inputs_hex"]]), "actual complete native request")
            check(int(actual["completed_ns"]) >= int(actual["started_ns"]), "completed call clock")
            check(len(record["inputs_hex"]) == len(record["returned_hex"]) == len(receipt["buffers"]) == (3 if role == "memory" else 2), "full argument extent")
            for i, (before, after, ref) in enumerate(zip(record["inputs_hex"], record["returned_hex"], receipt["buffers"])):
                b, a = bytes.fromhex(before), bytes.fromhex(after)
                check(z.read(prefix + f"input_{i}.bin") == b and z.read(prefix + f"returned_{i}.bin") == a, "complete raw buffer")
                check(intent["inputs"][i] == identity(b), "preinvoke full input identity")
                check(type(ref["argument"]) is int and ref["argument"] == i and type(ref["byte_length"]) is int
                      and ref["byte_length"] == len(a) and ref["sha256"] == sha(a)
                      and ref["artifact"]["sha256"] == sha(a), "return reference bytes")
                check(ref["kind"] == ("mutbuf" if i == len(receipt["buffers"]) - 1 else "readbuf"), "buffer mutability role")
                check(z.read("actual/services/" + role + "/artifacts/" + sha(a)) == a, "service artifact content")
                ar = after_dbs[role].execute("select * from artifacts where id=?", (ref["artifact"]["id"],)).fetchone()
                check(ar and ar["sha256"] == sha(a) and ar["uri"] == ref["artifact"]["uri"], "artifact full identifier")
                if ref["kind"] == "readbuf":
                    check(b == a, "read-only argument preserved")
                returned_refs += 1
            records[key] = record
    check(len(records) == 15 and returned_refs == 37 and len(lease_ids) == 4 and not any(calls.values()), "all and only new calls")

    for role in ("memory", "stopping"):
        image = protocol["runtime_manifest"]["kernels"][role]["image"]
        for side in ("frozen", "actual"):
            image_bytes = z.read(side + "/services/" + role + "/artifacts/" + image)
            check(sha(image_bytes) == image, "actual frozen image bytes")
        check(table(before_dbs[role], "slots") == table(after_dbs[role], "slots"), "unchanged acquired slot")
        check(table(before_dbs[role], "versions") == table(after_dbs[role], "versions"), "unchanged installed generations")
    db = database(z, "actual/cells.sqlite3", "final-cells")
    metadata = json.loads(bytes(db.execute("select payload from metadata").fetchone()[0]))
    check(metadata == dict(schema="hepta.dual-native-cell-journal.v1", runtime=runtime, genome=genome), "whole genome journal metadata")
    cells = {r["id"]: r for r in table(db, "cells")}
    check(set(cells) == {"P", "A", "B"}, "exact three cells")
    events = {r["request"]: r for r in table(db, "events")}
    attempts = {r["request"]: r for r in table(db, "attempts")}
    check(len(events) == 9 and len(attempts) == 8, "actual committed journal counts")
    roots, current = {}, {}
    base_expression = next(key for key, ex in expressions.items()
                           if heads[ex["stopping_head"]]["objective"]["observation_cost"] == [1, 64])
    changed_expression = next(key for key in expressions if key != base_expression)
    for cell, row in cells.items():
        root_raw = bytes(row["root"])
        root = json.loads(root_raw)
        check(canon(root) == root_raw and sha(root_raw) == row["root_sha"], "canonical root")
        check(root["runtime"] == runtime and root["genome"] == sha(canon(genome))
              and root["cell"] == cell, "root identity")
        roots[cell] = root
        current[cell] = dict(cell=cell, root=sha(root_raw), sequence=0,
                             state=bytes.fromhex(root["state_hex"]), expression=root["expression"],
                             frontier=sha(root_raw), last=None, own_model_fees={})
    genesis = json.loads(current["P"]["state"])
    check(roots["P"]["origin"] is None and current["P"]["expression"] == base_expression,
          "parent genesis")
    check(genesis == dict(schema="hepta.dual-native-cell-state.v1", shared_state_core=genome["shared_state_core"],
                         cursor=0, memory_hex=genesis["memory_hex"], stopping_state=3), "canonical typed genesis")
    check(decode_memory(bytes.fromhex(genesis["memory_hex"])) == (0, []), "empty actual memory genesis")

    def anchor(cell):
        row = current[cell]
        return canon(dict(schema="hepta.dual-native-cell-external-anchor.v1", cell=cell, runtime=runtime,
                          genome=sha(canon(genome)), root=row["root"], sequence=row["sequence"],
                          frontier=row["frontier"], state_sha=sha(row["state"]), expression=row["expression"]))

    def serial(cell):
        return {k: (v.hex() if k == "state" else v) for k, v in current[cell].items()}

    def audit_stop(record, expression, before, sign=None):
        head = heads[expressions[expression]["stopping_head"]]
        old = before["stopping_state"]
        op = 0 if sign is None else 1 if sign == -1 else 2
        new = old if sign is None else old + sign
        payload = stopping_payload(head, old, op)
        check(record["inputs_hex"] == [payload.hex(), (b"\xa5" * 96).hex()], "full stored head consumed")
        output = bytes.fromhex(record["returned_hex"][1])
        row = struct.unpack_from("<10IQ4I", payload, 48 + 64 * new)
        expected = struct.pack("<4s5IQQ14I", b"LSR1", 1, old, new, op, row[2], row[10],
                               struct.unpack_from("<Q", payload, 32)[0], row[5], 35, row[8], 28,
                               row[6], row[7], row[3], row[4], 1, 0, 0, 0, 0, 0)
        check(output == expected, "all output words from actual stored stopping head")
        return new

    event_inputs = {x["id"]: x for x in protocol["plan"]["events"]}
    phase, used = "main", set()
    for op in protocol["plan"]["operations"]:
        if op["kind"] == "cold_boundary":
            check(j("actual/main/FINAL_CELLS.json") == {c: serial(c) for c in current}, "complete main frontier views")
            for c in current:
                check(z.read("actual/main/" + c + ".final.anchor.json") == anchor(c)
                      == z.read("actual/cold/" + c + ".before.anchor.json"), "exact external cold anchor")
                check(j("actual/cold/" + c + ".RESTORED.json") == serial(c), "cold actual restore result")
            phase = "cold"
            continue
        request = op["id"]
        row = events[request]
        body_raw = bytes(row["body"])
        body = json.loads(body_raw)
        cell = body["cell"]
        state = current[cell]
        before = json.loads(state["state"])
        check(canon(body) == body_raw and sha(body_raw) == row["commit_sha"], "event bytes/hash")
        check(j("actual/" + phase + "/" + request + ".EVENT.json") == body, "retained event raw match")
        check(body["cell"] == row["cell"] and body["sequence"] == row["sequence"] == state["sequence"] + 1
              and body["previous"] == state["frontier"] and body["before_sha"] == sha(state["state"])
              and body["expression_before"] == state["expression"] and body["request"] == request, "event complete frontier")
        old_expression = state["expression"]
        if op["kind"] != "division":
            check(z.read("actual/" + phase + "/" + request + ".before.anchor.json") == anchor(cell), "exact pre-event external anchor")
        after, expression, fee = state["state"], old_expression, [0, 1]
        if op["kind"] == "observe":
            e = event_inputs[request]
            event = dict(clock=gene["clock"], source="declared-fixture/" + request, tick=e["tick"], value=e["value"])
            eid = sha(canon(dict(cell=cell, request=request, previous=state["frontier"], expression=expression, event=event)))
            check(e["cell"] == cell and event["tick"] == before["cursor"] and body["input"] == dict(event=event, event_id=eid), "complete declared event")
            mr, sr = records[request + "/memory"], records[request + "/stopping"]
            check(body["evidence"] == [mr, sr], "both actual kernel results retained")
            old_memory = bytes.fromhex(before["memory_hex"])
            tick, old_rows = decode_memory(old_memory)
            inp = bytearray(164)
            inp[:4] = b"MIV1"
            struct.pack_into("<2I", inp, 4, 1, 1)
            struct.pack_into("<Q", inp, 16, event["tick"])
            struct.pack_into("<I", inp, 24, len(old_rows))
            struct.pack_into("<Q", inp, 32, tick)
            inp[48:80], inp[80:112] = bytes.fromhex(gene_id), clock
            struct.pack_into("<i", inp, 128, event["value"])
            inp[132:164] = bytes.fromhex(eid)
            check(mr["inputs_hex"] == [bytes(config).hex(), bytes(inp).hex(), old_memory.hex()], "memory complete prior/config/event input")
            new_memory = bytes.fromhex(mr["returned_hex"][2])
            check(decode_memory(new_memory) == (event["tick"], [(event["value"], eid)] + old_rows[:1]), "actual memory FIFO/available clock")
            new = audit_stop(sr, expression, before, event["value"])
            after = canon(dict(before, cursor=before["cursor"] + 1, memory_hex=new_memory.hex(), stopping_state=new))
            fee = heads[expressions[expression]["stopping_head"]]["objective"]["observation_cost"]
            used.update((request + "/memory", request + "/stopping"))
        elif op["kind"] == "differentiate":
            expression = changed_expression
            check(cell == "B" and old_expression == base_expression, "one explicit differentiated child")
            check(body["input"] == dict(to_expression=expression, objective_parent=expressions[old_expression]["objective"]), "explicit changed objective lineage")
            record = records[request + "/stopping"]
            check(body["evidence"] == [record], "actual differentiated head query")
            check(audit_stop(record, expression, before) == before["stopping_state"], "query preserves state")
            used.add(request + "/stopping")
        else:
            check(op["kind"] == "division" and body["input"] == {"children": ["A", "B"]}
                  and body["evidence"] == [], "one atomic two-child division")
        check(body["after_hex"] == after.hex() and body["expression_after"] == expression
              and canon(body["fee"]) == canon(fee), "state/expression/stipulated model fee")
        if op["kind"] != "division":
            attempt = attempts[request]
            expected = canon(dict(cell=cell, kind=body["kind"], previous=body["previous"],
                                  input=body["input"], expression_before=body["expression_before"]))
            check(attempt["status"] == "committed" and attempt["cell"] == cell and bytes(attempt["payload"]) == expected
                  and attempt["event_commit"] == row["commit_sha"], "committed attempt binding/no pending")
        if fee != [0, 1]:
            state["own_model_fees"].setdefault(expressions[expression]["objective"], []).append(fee)
        state.update(sequence=body["sequence"], state=after, expression=expression, frontier=row["commit_sha"], last=body)
        if op["kind"] == "division":
            for child in ("A", "B"):
                check(current[child]["state"] == after and current[child]["expression"] == expression
                      and current[child]["sequence"] == 0 and current[child]["own_model_fees"] == {}, "child exact copy and own zero fees")
                check(roots[child]["origin"] == dict(cell="P", sequence=body["sequence"], frontier=row["commit_sha"], request=request), "child exact committed parent origin")
                check(z.read("actual/main/" + request + "." + child + ".anchor.json") == anchor(child), "division child external anchor")
            check(z.read("actual/main/" + request + ".P.anchor.json") == anchor("P"), "division parent external anchor")
        else:
            check(z.read("actual/" + phase + "/" + request + ".after.anchor.json") == anchor(cell), "operation external anchor")
    check(used == set(records), "all actual calls exactly once in committed events")
    check(j("actual/cold/FINAL_CELLS.json") == {c: serial(c) for c in current}, "complete final cold views")
    for cell, row in cells.items():
        expected = current[cell]
        check(row["sequence"] == expected["sequence"] and bytes(row["state"]) == expected["state"]
              and row["frontier"] == expected["frontier"] and row["expression"] == expected["expression"], "materialized final state")
        check(z.read("actual/cold/" + cell + ".final.anchor.json") == anchor(cell), "final external anchor")
        check(json.loads(expected["state"])["stopping_state"] == protocol["plan"]["final_indices"][cell], "final declared index")
    check(j("actual/main/START.json")["pid"] != j("actual/cold/START.json")["pid"], "different real processes")
    rejects = j("actual/cold/PREINVOKE_CHECKS.json")
    check(len(rejects) == 5 and all(r["rejected"] is True for r in rejects), "five retained preinvoke refusals")
    check(z.read("actual/cold/ROLLBACK_CHECK_COPY.sqlite3") == z.read("actual/main/BRIDGE_CHECKPOINT.sqlite3"), "old full prefix rejection fixture unchanged")
    check(sha(Path(sys.argv[1]).read_bytes()) == ARCHIVE_SHA, "original archive unchanged")
    save("REVIEW_RESULT.json", dict(status="passed", checks=CHECKS, archive=identity(raw), archive_members=1551,
         owned_calls=15, returned_buffer_references=37, recurrence_memory=7, stopping_calls=8,
         old_owned_calls_retained=255, final_owned_call_count=270, new_build_native=0, new_core_vm=0,
         actual_cell_events=9, committed_attempts=8, preinvoke_refusals=5, phase_calls={"main":9,"cold":6},
         independent_review_new_native=0, independent_review_candidate_imports=0, independent_review_reference_calls=0,
         runtime=runtime, own_model_fees={c:v["own_model_fees"] for c,v in current.items()},
         caveats=["Model fees only; declared deterministic events, not real environment costs.",
                  "The two costs are different objectives; no same-objective improvement claim.",
                  "External latest anchors depend on caller custody; content consistency is not external authentication.",
                  "Prior :memory: SQLite deserialize inspection failed on WAL-mode bytes; immutable file reader used."] ))
    print(json.dumps({"status":"passed","checks":CHECKS,"owned_calls":15,"new_native":0}))


try:
    main()
except BaseException as error:
    save("REVIEW_FAILURE.json", dict(status="failed", type=type(error).__name__, error=str(error),
                                     checks=CHECKS, traceback=traceback.format_exc(), new_native=0))
    raise
