"""Independent public-material replay; adapted from the preserved v1 reviewer."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import time
from restore import load_lock, read_manifest, verify_restored

S, D, REJECT = 2**24, 2**23, 2**64-1
MODEL = "501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4"
SNAP, GATE, MEM, WORD = (struct.Struct(x) for x in ("<QIIIIQqQ", "<qqq", "<QQQq", "<Q"))


def need(ok, label):
    if not ok:
        raise ValueError(label)


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def doc(path):
    return json.loads(path.read_bytes())


def quantize(bits):
    value = struct.unpack("<f", struct.pack("<I", bits))[0]
    need(-1 <= value <= 1, "finite unit-interval F32")
    return round(F(value)*S)


def memory_reference(state, op, address, payload):
    a, b, flags = struct.unpack("<hhI", state.to_bytes(8, "little"))
    if flags > 3 or abs(a) > 4096 or abs(b) > 4096:
        return REJECT
    if (not flags & 1 and a != 0) or (not flags & 2 and b != 0):
        return REJECT
    if op in (0, 2):
        return REJECT if address or payload else (state if op == 0 else 0)
    if op != 1 or address not in (0, 1) or abs(payload) > 4096:
        return REJECT
    slots = [a, b]
    slots[address] = payload
    return int.from_bytes(struct.pack("<hhI", *slots, flags | (1 << address)), "little")


def journal(folder, identities, layout):
    for name, identity in identities.items():
        need(pin(folder/name) == identity, "journal pin: "+name)
    requests, returns = (folder/"REQUESTS.bin").read_bytes(), (folder/"RETURNS.bin").read_bytes()
    need(len(requests) % layout.size == 0 and len(returns) % 8 == 0, "journal alignment")
    need(len(requests)//layout.size == len(returns)//8, "journal pair count")
    return list(layout.iter_unpack(requests)), [v[0] for v in WORD.iter_unpack(returns)]


def check_freeze(repo, frozen):
    count = 0
    for group in ("source_pins", "input_pins", "dependency_pins"):
        for name, identity in frozen[group].items():
            need(pin(repo/name) == identity, "frozen pin: "+name)
            count += 1
    return count


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repository", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--source-lock", type=Path, default=Path(__file__).with_name("SOURCE_LOCK.json"))
    ap.add_argument("--restore-receipt", type=Path, required=True)
    args = ap.parse_args()
    repo = args.repository.resolve()
    base = repo/"research/cell_rsi_audit_20261228/native_memory_gate"
    pre, execution = base/"qualification_1/preexecution", base/"qualification_1/execution"
    started = time.perf_counter()
    lock = load_lock(args.source_lock)
    restored = verify_restored(repo, lock)
    receipt = doc(args.restore_receipt)
    need(receipt["source_lock"] == pin(args.source_lock) and receipt["verified"] == restored, "restore receipt binding")
    frozen, report, manifest = (doc(p) for p in
        (pre/"PREEXECUTION_FREEZE.json", execution/"RESULT.json", pre/"INPUT_MANIFEST.json"))
    frozen_count = check_freeze(repo, frozen)
    need(pin(pre/"PREEXECUTION_FREEZE.json") == report["preexecution_freeze"], "freeze binding")
    need(pin(pre/"INPUT_MANIFEST.json") == report["input_manifest"], "input binding")
    model_path = repo/"research/cell_rsi_audit_20261228/memory_hold/TRAINED_MODEL.json"
    need(pin(model_path)["sha256"] == MODEL == report["original_model_sha256"], "frozen model")
    model = doc(model_path)["gate"]
    integers = []
    for value in model["weight"] + [model["bias"]]:
        need(value == struct.unpack("<f", struct.pack("<f", value))[0], "parameter exactly F32")
        scaled = F(value)*D
        need(scaled.denominator == 1, "exact coefficient denominator")
        integers.append(scaled.numerator)
    weights, bias = tuple(integers[:3]), integers[3]
    need(weights == (26702118, -26718810, 23670186) and bias == -13607653, "learned coefficients")
    bound = S*(sum(map(abs, weights))+abs(bias))
    need(bound == 1521672804892672 and bound < 2**63, "complete arithmetic bound")
    error = sum(F(abs(w), D) for w in weights)/(2*S)
    need(error == F(38545557, 140737488355328), "quantization bound")
    proof, radius = doc(pre/"PROOF.json"), F(1, 40)+F(1, 2**23)
    for name, values in {"write": (.7,-.7,.2), "hold": (-.7,.7,.2), "query": (0.,0.,-.8)}.items():
        center = [F(struct.unpack("<f", struct.pack("<f", x))[0]) for x in values]
        middle = F(bias,D)+sum(F(w,D)*x for w,x in zip(weights,center))
        spread = radius*sum(F(abs(w),D) for w in weights)
        exact, native = [middle-spread, middle+spread], [middle-spread-error, middle+spread+error]
        need(exact == list(map(F, proof["boxes"][name]["real_affine_interval"])), "real interval")
        need(native == list(map(F, proof["boxes"][name]["native_quantized_interval"])), "native interval")
        need(native[0] > 0 if name == "write" else native[1] < 0, "box sign")
    build = base/"build_attempts/stage1/build"
    need(pin(build/"GATE.so") == report["gate_elf"], "ELF binding")
    public_manifest = read_manifest(repo, lock)
    build_row = next(r for r in public_manifest["files"]
                     if r["logical_path"] == "build_attempts/stage1/build/BUILD_RECEIPT.json")
    need(pin(build/"BUILD_RECEIPT.json") == build_row["public"], "actual public build bytes")
    need(report["build_receipt"] == build_row["original"], "original build reference bound to manifest")
    need(build_row["redactions"] == [{"category": "repository_checkout", "occurrences": 3}],
         "exact build projection scope")
    build_doc = doc(build/"BUILD_RECEIPT.json")
    for name, identity in build_doc["artifacts"].items():
        need(pin(build/name) == identity, "public build artifact: "+name)
    source = repo/"tools/cells/native_memory_gate_20261228"
    for key, filename in {"build_source": "build.py", "generator": "core.py",
                          "contract": "CONTRACT.json", "parameters": "PARAMETERS.json"}.items():
        need(pin(source/filename) == build_doc[key], "build source binding: "+key)
    protocol = doc(source/"PROTOCOL.json")
    need(build_doc["compiler_commit"] == protocol["compiler_commit"]
         and build_doc["implementation_sha256"] == protocol["compiler_implementation_sha256"]
         and build_doc["compiler_sources_unchanged"] is True, "compiler identity declarations")
    emitted = build_doc["build_result"]
    for key, filename in {"artifact_sha256": "GATE.so", "object_sha256": "GATE.o",
                          "machine_text_sha256": "GATE.text.bin",
                          "core_sha256": "CANONICAL.core.json"}.items():
        need(emitted[key] == pin(build/filename)["sha256"], "emitted artifact binding: "+key)
    build_binding = {"public_actual": pin(build/"BUILD_RECEIPT.json"),
        "original_declared": report["build_receipt"], "redactions": build_row["redactions"],
        "private_original_bytes_verified": False,
        "semantics": "Pinned manifest links this actual public receipt to the original receipt identity declared by the unchanged native execution report; no private receipt preimage is reconstructed."}
    old_path = repo/"research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1/public/qualification_1/replay/RESULT.json"
    need(pin(old_path) == manifest["original_native_result"], "prior MEM result")
    old = {p["profile"]: p for p in doc(old_path)["profiles"]}
    current = {p["profile"]: p for p in report["profiles"]}
    layout_path = repo/"research/cell_rsi_audit_20261228/memory_hold/replay/EPISODE_LAYOUT.json"
    need(pin(layout_path) == manifest["original_episode_layout"], "original episode layout")
    layouts = {p["profile"]: p for p in doc(layout_path)["profiles"]}

    def gate_reference(words):
        if any(q < -S or q > S for q in words):
            return REJECT
        return int(sum(w*q for w,q in zip(weights,words))+bias*S >= 0)

    probes, returns = journal(execution/"engineering_probes", report["engineering_probes"]["journals"], GATE)
    for words, returned in zip(probes,returns):
        need(gate_reference(words) == returned, "engineering return")
    need(len(probes) == 173 and sum(x == REJECT for x in returns) == 12, "engineering counts")
    profiles, total_gate, total_memory = [], 0, 0
    for p in manifest["profiles"]:
        name, observed = p["profile"], current[p["profile"]]
        grows, grets = journal(execution/name/"gate", observed["gate_journals"], GATE)
        mrows, mrets = journal(execution/name/"memory", observed["memory_journals"], MEM)
        need(observed["memory_journals"] == old[name]["journals"], "old MEM journals identical")
        carry, index, gi, counts, queries = 0, 0, 0, [0,0,0], []
        for chunk in p["chunks"]:
            path = repo/chunk["path"]
            need(pin(path) == {"bytes": chunk["bytes"], "sha256": chunk["sha256"]}, "snapshot pin")
            for prior,b0,b1,b2,old_op,address,payload,expected_after in SNAP.iter_unpack(path.read_bytes()):
                need(carry == prior, "actual prior return")
                offset = index % (p["events_per_episode"]+1)
                if offset == 0:
                    need((b0,b1,b2,old_op,address,payload) == (0,0,0,2,0,0), "explicit reset")
                    op, addr, value = 2, 0, 0
                else:
                    words = tuple(quantize(b) for b in (b0,b1,b2))
                    need(words == grows[gi], "independent nearest-even inputs")
                    op = grets[gi]
                    need(op == gate_reference(words) == old_op, "actual gate return")
                    gi += 1
                    addr, value = (address,payload) if op else (0,0)
                request = carry,op,addr,value
                need(request == mrows[index], "gate return controls MEM")
                after = mrets[index]
                need(after == memory_reference(*request) == expected_after, "independent signed-slot MEM")
                counts[op] += 1
                carry = after
                if offset == p["events_per_episode"]:
                    expected = layouts[name]["episodes"][len(queries)]
                    slots = struct.unpack("<hhI", carry.to_bytes(8,"little"))[:2]
                    need(carry == expected["final_packed_state"] and address == expected["query_address"], "query binding")
                    need(slots[address] == expected["final_selected_payload_q12"], "query payload")
                    queries.append(slots[address] == expected["legitimate_target_q12"])
                index += 1
        need(index == len(mrows) == p["records"] and gi == len(grows) == index-4, "complete records")
        need(counts == [p["counts"][k] for k in ("hold","write","reset")] and len(queries) == 4, "counts")
        profiles.append({"profile": name, "gate_calls_replayed": gi, "memory_calls_replayed": index,
            "operation_counts": counts, "query_payload_correct": queries, "old_memory_journals_exact": True})
        total_gate += gi
        total_memory += index
    need(total_gate == 50072 and total_memory == 50084, "complete totals")
    need(check_freeze(repo,frozen) == frozen_count, "post-review source identity")
    need(verify_restored(repo, lock) == restored, "post-review public identity")
    result = {"schema": "hepta.native-memory-gate.independent-public-saved-byte-review.v2",
        "source_lock": pin(args.source_lock), "restore_receipt": pin(args.restore_receipt),
        "public_inputs": restored, "build_receipt_binding": build_binding,
        "legacy_review_source": pin(repo/lock["legacy_reviewer_path"]),
        "legacy_review_result": pin(repo/lock["legacy_result_path"]),
        "passed": True, "source": pin(Path(__file__)), "input_result": pin(execution/"RESULT.json"),
        "preexecution_freeze": pin(pre/"PREEXECUTION_FREEZE.json"), "frozen_identity_count": frozen_count,
        "model_sha256": MODEL, "learned_integer_weights": list(weights), "learned_integer_bias": bias,
        "i64_absolute_bound": bound, "exact_quantization_bound": str(error),
        "box_intervals_independently_recomputed": 3, "engineering_calls_replayed": len(probes),
        "gate_event_calls_replayed": total_gate, "memory_calls_replayed": total_memory,
        "total_saved_native_calls_replayed": len(probes)+total_gate+total_memory, "profiles": profiles,
        "new_native_calls": 0, "new_training_steps": 0, "new_evaluation_population": False,
        "general_machine_refinement_proved": False,
        "scope": "Independent standard-library arithmetic and byte replay; no implementation import or ELF execution.",
        "wall_seconds": time.perf_counter()-started}
    with args.output.open("x") as stream:
        json.dump(result,stream,indent=2,sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": True, "saved_calls_replayed": result["total_saved_native_calls_replayed"],
                      "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
