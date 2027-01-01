"""Freeze a new model family, then make one prospective 64-world tape event.

`freeze` does no sampling, law graph, Actor prediction, or fitting. `generate`
requires the exact frozen protocol digest. It writes every public and both raw
laws before returning an admission boundary for any subsequent Actor forward.
The recovered historical source closure is never modified.
"""
from pathlib import Path
import argparse
import datetime
import gzip
import hashlib
import importlib.util
import json
import os
import signal
import sys
import time
import traceback

WORKSPACE = Path(__file__).resolve().parents[2]
ORIGINAL = WORKSPACE / "generator_recovery/original_confirmation64"
FIRST64 = WORKSPACE / "neuron_audit/e6_comparison_v1/fresh_generation/generation/ALL64_PUBLICS_BEFORE_GRAPHS.json"
FIRST64_PIN = {"bytes": 93304, "sha256": "d54b69342ab2592d037c1af06af0cdca8c5ccb9793a7b26df630447eb1a927cd"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read(path, expected=None):
    path = Path(path)
    need(path.is_absolute() and path.is_file() and not path.is_symlink(), "regular absolute input")
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "input changed during read")
    if expected is not None:
        need(pin(raw) == expected, "input identity: " + str(path))
    return raw


def create(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def history():
    closure = ORIGINAL / "source_closure"
    raw = read(closure / "known_history/NEXT_KNOWN4304.private.jsonl",
        {"bytes": 1737365, "sha256": "f68617422c3876661b3b43ccd339a5744c7a0d5355f304a68cd974a869760a4b"})
    old = [json.loads(line) for line in raw.decode().splitlines()]
    rows = json.loads(read(ORIGINAL / "generation/ALL64_PUBLICS_BEFORE_GRAPHS.json",
        {"bytes": 92716, "sha256": "491f6ccc75dc40e1b6222e02e5cba5e078ad8f9e55fca74843fb8cd5f20b39d5"}))
    need(len(old) == len(set(old)) == 4304 and len(rows) == 64, "fixed exposed history")
    additions = [row["signature"] for row in rows]
    need(len(set(additions)) == 64 and not set(old) & set(additions), "old confirmation intersection")
    exposed = json.loads(read(FIRST64, FIRST64_PIN))
    more = [row["signature"] for row in exposed]
    need(len(more) == len(set(more)) == 64 and not set(old + additions) & set(more), "first prospective64 distinct and disjoint")
    return old + additions + more


def freeze(args):
    family_path = args.family.resolve()
    family_raw = read(family_path)
    need(pin(family_raw)["sha256"] == args.family_sha256, "explicit family digest")
    family = json.loads(family_raw)
    need(family.get("schema") == "hepta-new-confirmation-family-v1", "family schema")
    candidates = family["candidates"]
    need(1 <= len(candidates) <= 32 and len({x["name"] for x in candidates}) == len(candidates), "unique bounded family")
    need(all(type(x["name"]) is str and x["name"] for x in candidates), "candidate names")
    inputs = {str(family_path): pin(family_raw)}
    baseline = None
    for candidate in candidates:
        path = Path(candidate["path"])
        expected = {k: candidate[k] for k in ("bytes", "sha256")}
        read(path, expected)
        inputs[str(path)] = expected
        if candidate["name"] == "e6":
            baseline = str(path)
    need(baseline is not None, "e6 baseline must be frozen in family")
    closure = ORIGINAL / "source_closure"
    identity_raw = read(closure / "SOURCE_IDENTITY.json")
    identity = json.loads(identity_raw)
    inputs[str(closure / "SOURCE_IDENTITY.json")] = pin(identity_raw)
    for name, expected in identity["files"].items():
        read(closure / name, expected)
        inputs[str(closure / name)] = expected
    wrapper = ORIGINAL / "fresh_interfaces_4304.py"
    inputs[str(wrapper)] = pin(read(wrapper))
    script = Path(__file__).resolve()
    inputs[str(script)] = pin(read(script))
    known = history()
    inputs[str(FIRST64)] = FIRST64_PIN
    need(type(args.namespace) is str and 0 < len(args.namespace) < 200, "new bounded namespace")
    need(args.namespace != "hepta_wsp_six_arm_confirm64_20261221_0b80", "new namespace required")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    known_path = output / "KNOWN4432.private.jsonl"
    inputs[str(known_path)] = create(known_path, b"".join(jb(x) for x in known))
    protocol = {
        "schema": "hepta-prospective-confirmation64-v2", "frozen_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "family": {"path": str(family_path), **pin(family_raw)}, "candidates": candidates,
        "source_root": str(closure), "interfaces": str(wrapper), "baseline_model": baseline,
        "known_history": str(known_path), "namespace": args.namespace, "inputs": inputs,
        "sample": {"history_count": 4432, "worlds": 64, "iid": 32, "ood": 32, "entropy_calls": 1,
                   "entropy_bytes": 131072, "slots_per_domain": 4096, "peer_duplicates": "retained; no redraw",
                   "all_publics_before_graphs": True, "all_graphs_before_Actor_predict": True},
        "caps": {"cpu_seconds": 900, "wall_seconds": 1200, "states_per_world": 5461, "total_states": 349504},
        "arithmetic": "original recovered law graph and unchanged two-MatMult Actor AST class; no Actor predictions in generation",
        "known_history_scope": "recovered4304 plus exposed original confirmation64 plus first prospective64 from this session; all4432 unique",
        "counts_at_freeze": {"entropy_calls": 0, "new_worlds": 0, "Actor_predict_calls": 0, "graph_calls": 0},
    }
    digest = create(output / "PROTOCOL.json", jb(protocol))
    print(json.dumps({"protocol": str(output / "PROTOCOL.json"), **digest, "counts": protocol["counts_at_freeze"]}))


def generate(args):
    started, cpu = time.monotonic(), time.process_time()
    protocol_path = args.protocol.resolve()
    protocol_raw = read(protocol_path)
    need(pin(protocol_raw)["sha256"] == args.protocol_sha256, "explicit frozen protocol digest")
    p = json.loads(protocol_raw)
    need(p["schema"] == "hepta-prospective-confirmation64-v2", "protocol schema")
    for name, expected in p["inputs"].items():
        read(Path(name), expected)
    need(str(Path(__file__).resolve()) in p["inputs"], "generator source bound before entropy")
    root = protocol_path.parent / "generation"
    root.mkdir(exist_ok=False)
    records = []
    counts = {"entropy_calls": 0, "default_rng_calls": 0, "rng_choice_calls": 0, "proposals": 0,
              "new_worlds": 0, "Actor_predict_calls": 0, "graph_calls": 0, "graph_states": 0}
    def save(name, value, raw=False):
        data = value if raw else jb(value)
        if name.endswith(".gz"):
            data = gzip.compress(data, mtime=0)
        record = {"name": name, **create(root / name, data)}
        records.append(record)
        return record
    def budget():
        need(time.monotonic() - started < p["caps"]["wall_seconds"], "wall cap")
        need(time.process_time() - cpu < p["caps"]["cpu_seconds"], "CPU cap")
    def deadline(_signal, _frame):
        raise TimeoutError("fixed wall cap")
    old_alarm = signal.signal(signal.SIGALRM, deadline)
    signal.alarm(p["caps"]["wall_seconds"])
    result = {"completed": False, "protocol": pin(protocol_raw), "family": p["family"]}
    try:
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            os.environ[key] = "1"
        import numpy as np
        spec = importlib.util.spec_from_file_location("wsp_original_confirm_interfaces", p["interfaces"])
        wrapper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrapper)
        I = wrapper.load_interfaces(np, root=Path(p["source_root"]))
        known = frozenset(json.loads(line) for line in read(Path(p["known_history"])).decode().splitlines())
        need(len(known) == 4432, "complete fixed4432 blacklist")
        save("ALL_INPUTS_FROZEN_BEFORE_ENTROPY.json", {"protocol": pin(protocol_raw), "family": p["family"], "counts": counts.copy()})
        tape = os.urandom(131072)
        counts["entropy_calls"] += 1
        save("ENTROPY_TAPE.bin", tape, raw=True)
        rows = []
        d = {"namespace": p["namespace"], "prior_distances": I.ctx.protocol["prior_distances"]}
        domain_counts = {}
        log_path = root / "PROPOSALS.jsonl"
        with log_path.open("xb") as log:
            for domain_index, split in enumerate(("iid", "ood")):
                domain = I.ctx.protocol["train_domain" if split == "iid" else "ood_domain"]
                accepted = rejected = proposed = 0
                for slot in range(4096):
                    budget()
                    offset = (domain_index * 4096 + slot) * 16
                    rng = np.random.default_rng(int.from_bytes(tape[offset:offset + 16], "big", signed=False))
                    need(type(rng.bit_generator) is np.random.PCG64, "original PCG64")
                    counts["default_rng_calls"] += 1
                    before = counts["rng_choice_calls"]
                    public = I.draw(d, I.ctx, domain, wrapper._CountedRng(rng, counts), split, slot)
                    need(counts["rng_choice_calls"] - before == 6, "six original choice calls")
                    signature = I.signature(public)
                    old = signature in known
                    log.write(jb({"split": split, "slot": slot, "accepted": not old, "historical_match": old,
                                  "signature": signature, "public": public}))
                    log.flush()
                    os.fsync(log.fileno())
                    proposed += 1
                    counts["proposals"] += 1
                    if old:
                        rejected += 1
                        continue
                    rows.append({"split": split, "index": accepted, "global_index": len(rows), "slot": slot,
                                 "signature": signature, "public": public})
                    accepted += 1
                    if accepted == 32:
                        break
                need(accepted == 32, "fixed tape exhausted; no redraw")
                domain_counts[split] = {"accepted": accepted, "proposed": proposed, "historical_rejections": rejected}
        records.append({"name": "PROPOSALS.jsonl", **pin(read(log_path))})
        need(len(rows) == 64, "all64 publics")
        counts["new_worlds"] = len(rows)
        save("ALL64_PUBLICS_BEFORE_GRAPHS.json", rows)
        save("SAMPLING_RECEIPT.json", {"domains": domain_counts, "counts": counts.copy(),
             "retained_peer_duplicates": 64 - len({x["signature"] for x in rows}),
             "known_count": 4432, "history_never_extended_during_sampling": True, "tape_sha256": pin(tape)["sha256"]})
        model_raw = read(Path(p["baseline_model"]), p["inputs"][p["baseline_model"]])
        model = json.loads(gzip.decompress(model_raw) if model_raw.startswith(b"\x1f\x8b") else model_raw)
        actor = I.Actor(model)
        ownlaw = I.planning["OwnTableLaw"](actor, I.ctx)
        cases = []
        for ordinal, row in enumerate(rows):
            budget()
            public = row["public"]
            name = f"confirmation_{ordinal:03d}"
            state_map = I.planning["enumerate_states"](I.ctx, public, True, p["caps"]["states_per_world"])
            states = sorted(state_map.values(), key=lambda s: s["tick"])
            indices = {jb(s).decode().strip(): i for i, s in enumerate(states)}
            initial = indices[jb(I.ctx.initial(public)).decode().strip()]
            need(initial == 0, "initial root0")
            masks = [I.ctx.legal(public, state) for state in states]
            laws = {}
            for lawname, law in (("learned", ownlaw), ("independent", I.ctx.law)):
                oracle = I.ctx.Oracle(public, law, model["confusion"])
                graph = I.law_graph(I.ctx, public, states, indices, oracle)
                laws[lawname] = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in graph.items()}
                counts["graph_calls"] += 1
            counts["graph_states"] += len(states)
            need(counts["graph_states"] <= p["caps"]["total_states"], "total state cap")
            world = {"public": public, "states": states, "masks": masks, "root": initial, "raw_laws": laws}
            raw_record = save("raw/" + name + "/WORLD.json.gz", world)
            allowed = save("allowed/" + name + "/WORLD.json.gz", {k: world[k] for k in ("public", "states", "masks", "root")})
            cases.append({"case_id": name, "output_name": name, "ordinal": ordinal, "group": "prospective_transport_confirmation64_a467",
                          "split": row["split"], "states": len(states), "world": raw_record["name"], "world_pin": {k: raw_record[k] for k in ("bytes", "sha256")},
                          "allowed_world": allowed["name"], "allowed_pin": {k: allowed[k] for k in ("bytes", "sha256")},
                          "signature": row["signature"], "proposal_slot": row["slot"]})
        need(len(cases) == 64 and counts["Actor_predict_calls"] == 0 and counts["graph_calls"] == 128, "full graph admission boundary")
        save("ALL_GRAPHS_BEFORE_ACTOR.json", {"cases": cases, "counts": counts.copy(), "family": p["family"], "source_identity": I.source_identity})
        result.update(completed=True, worlds=64, python=sys.version, numpy=np.__version__, source_load_counts=I.context_counts)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_alarm)
    result.update(counts=counts, wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)
    save("RESULT.json", result)
    create(root / "OUTPUT_MANIFEST.json", jb(records))
    print(json.dumps(result, indent=2))
    return 0 if result["completed"] else 1


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    freeze_parser = sub.add_parser("freeze")
    freeze_parser.add_argument("--family", type=Path, required=True)
    freeze_parser.add_argument("--family-sha256", required=True)
    freeze_parser.add_argument("--namespace", required=True)
    freeze_parser.add_argument("--out", type=Path, required=True)
    generate_parser = sub.add_parser("generate")
    generate_parser.add_argument("--protocol", type=Path, required=True)
    generate_parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    return freeze(args) if args.mode == "freeze" else generate(args)


if __name__ == "__main__":
    raise SystemExit(main())
