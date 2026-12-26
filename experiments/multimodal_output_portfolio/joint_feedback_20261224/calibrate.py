"""Train a direct count policy and execute a new 22-block model privately."""
import argparse
import ast
import base64
import importlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile
import zlib

os.environ.update(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
import numpy as np
import torch
from prepare import AFTER, ARCHIVE, BANK_JSON, bound, dump, sha, write
from saved import check, position, fraction
from worker import SOURCE
from count16 import TRAIN, solve, weights

PIN = "8c3f673d744ae1c24cbb9f41597d8284ebe76f30195f0a12c8790c6e96230cb0"


def train(archive):
    """Only the previously verified 8 training records, indexed by the action tape."""
    data, records = {}, {}
    with zipfile.ZipFile(io.BytesIO(bound(archive.read_bytes(), ARCHIVE))) as z:
        for case in TRAIN:
            root = f"science/candidates/step_1_128/context_{case:02d}/"
            scores = json.loads(z.read(root+"SCORES.json"))
            records[case] = g = json.loads(bound(z.read(root+"GENERATION.json"),
                                               scores["generation_sha256"]))
            rows = [None]*73
            for leaf, score in zip(g["leaves"], scores["leaves"], strict=True):
                i = position(leaf["private_path"])
                check(rows[i] is None, "duplicate")
                rows[i] = {"gross": {case: fraction(score["joint_quality"])}}
            check(None not in rows, "training tree")
            data[case] = rows
    return solve(data), records


def stage_source(case, dst, original):
    raw = (case/"entry.py").read_bytes()
    if original is None:
        bound(raw, PIN)
    else:
        from prepare import bundle
        rebuilt = bundle(original, json.loads((case/"manifest.json").read_bytes()),
                         Path(__file__).with_name("worker.py"))
        check(rebuilt == raw, "entry source")
    encoded = next(n.value.value for n in ast.parse(raw).body if isinstance(n, ast.Assign)
                   and getattr(n.targets[0], "id", "") == "CONFIG")
    cfg = json.loads(zlib.decompress(base64.b64decode(encoded, validate=True)))
    for name, source in cfg["files"].items():
        dest = dst/name
        check(dst.resolve() in dest.resolve().parents, "source paths")
        dest.parent.mkdir(parents=True, exist_ok=True)
        write(dest, source.encode())
    sys.path[:0] = [str(dst.resolve()/p) for p in cfg["roots"]]
    sys.modules["stateful_joint_io"] = importlib.import_module("joint_io")
    return cfg


def calibrate(case, archive, out, original=None):
    os.umask(0o077)
    start = time.monotonic()
    sys.dont_write_bytecode = True
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(mode=0o700)
    sol, gold = train(archive)
    pair = sol["two"]["pair"]
    weight, bias = weights(*pair)
    write(out/"decision.json", dump(sol))
    source = out/"source"
    cfg = stage_source(case, source, original)
    import input_model
    import carry_reference
    import source_loader
    import stateful_actual as act
    import stateful_actual_records as rec
    import stateful_recursive as profile
    import joint_recording as modelio
    import backtrack_inputs as reader
    from neural_media_model import SHAPES
    from neural_media_tree import integer_policy
    from stateful_phase_media import BODY_SHAPES

    engine = carry_reference.CarryReference(source_loader.load_reference(source/"core/reference"))
    expected = tuple(("base."+n, tuple(s), torch.float32) for n, s in SHAPES)
    expected += tuple(("phase."+n, tuple(s), torch.float64) for n, s in BODY_SHAPES.items())
    expected += (("projection.weight", (44,), torch.float64), ("projection.bias", (), torch.float64))
    panel = zipfile.ZipFile(io.BytesIO(bound((case/"inputs/panel.zip").read_bytes(),
                                            cfg["inputs"]["panel.zip"])))
    packets = json.loads(bound(panel.read("BANK_MANIFEST.json"), BANK_JSON))["packets"]
    check([p["split"] for p in packets] == ["eval"]*8+["train"]*8, "split")
    check(len(set(p["participant_id"] for p in packets)) == 16, "participants")
    check(all(p["mask"] == [1]*4 for p in packets), "mask")
    raw = bound((case/"inputs/after.words").read_bytes(), AFTER)
    params = dict(reader.arrays(raw, json.loads(panel.read("after.layout.json")), expected))
    old_w, old_b = (params["base.policy_"+n] for n in ("w", "b"))
    params.update({"base.policy_w":torch.from_numpy(weight), "base.policy_b":torch.from_numpy(bias)})
    check(len(params) == 22 and weight.size+bias.size == 115, "edit size")
    edited = b"".join(reader.words(v) for v in params.values())
    write(out/"edited.words", edited)
    model, body, projection = input_model.after_model(tuple(params.items()), engine)
    restored = modelio.full_parameters(model, body, projection)
    check(b"".join(reader.words(w) for _, w in restored) == edited, "model bytes")
    trees, before, public = {}, {}, {}
    matched_bytes = matched_laws = matched_readouts = 0
    def item(d):
        return bound(panel.read(d["name"]), d["sha256"])
    fit_s = time.monotonic()-start
    for i, p in enumerate(packets):
        embed = torch.from_numpy(np.frombuffer(item(p["embedding"]), "<f4").copy().reshape(4,768))
        mask = torch.tensor(p["mask"], dtype=torch.float32)
        tree = act.generate_actual_two_step(model, embed, mask, body, projection,
                                            source_profile_sha256=SOURCE, shared_public=public)
        trees[i] = tree
        before[i] = []
        for j, node in enumerate(tree.nodes):
            s = node.state
            rem = s.remaining
            check(rem == 2-int(j>0) and tuple(node.counts) == tuple(pair[2-rem]), "edited policy")
            readout = torch.from_numpy(np.frombuffer(s.readout_f32, "<f4").copy())
            x = torch.cat((readout, torch.tensor([rem/2,(2-rem)/2]),mask))
            old = torch.softmax(1.5*torch.tanh(torch.nn.functional.linear(x,old_w,old_b)),dim=0)
            counts = integer_policy(old)[0]
            before[i].append(counts)
            if i in gold:
                original_node = gold[i]["policy_nodes"][j]
                matched_laws += int(counts == original_node["integer_counts"])
                matched_readouts += int(s.readout_f32.hex() == original_node["state"]["readout_f32_le_hex"])
        if i in gold:
            for payload, saved in zip(tree.payloads, gold[i]["payloads"], strict=True):
                matched_bytes += int(sha(payload.raw) == saved["sha256"])
        with zipfile.ZipFile(out/f"edited_{i:02d}.zip","x") as z:
            rec.write_generation(tree, lambda k, data: z.writestr(zipfile.ZipInfo(k), data))
    check(len(trees)==16 and b"".join(reader.words(w) for _, w in restored) == edited, "complete freeze")
    engine._guard()
    write(out/"counterfactual.json", dump(before))
    forward_s = time.monotonic()-start-fit_s
    # No target payload has been decoded by this routine before this barrier.
    p = cfg["prices"]
    prices = profile.FixedPathPrices(p["initial"], p["transition"], tuple(p["emission"]),
                                     p["stop"], p["units"], p["description"])
    for i, packet in enumerate(packets):
        score = rec.score_actual_tree(trees[i],tuple(item(d) for d in packet["targets"]),prices)
        write(out/f"edited_{i:02d}.json",dump(rec.evaluation_record(trees[i], score)))
    stats = dict(optimizer=sol, base=AFTER, edited=sha(edited), parameters=sum(x.numel() for x in params.values()),
                 editable=115, trees=16, payloads=1216, terminals=1168, decisions=144,
                 training_byte_matches=matched_bytes, training_byte_checks=608,
                 training_counterfactual_matches=matched_laws, training_readout_matches=matched_readouts,
                 training_actor_checks=72, setup_and_fit_s=fit_s, forward_and_storage_s=forward_s,
                 total_s=time.monotonic()-start, cpu=True, threads=1, python=sys.version.split()[0],
                 versions={k:importlib.import_module(k).__version__ for k in ("torch","numpy","scipy","mpmath")})
    write(out/"stats.json",dump(stats))
    write(out/"private_manifest.json",dump({p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())
                                          if p.is_file()}))
    print(json.dumps(stats))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("case","archive","out"):
        ap.add_argument(k,type=Path)
    ap.add_argument("--original",type=Path,help="Pinned backtracking ENTRY.py for a rebuilt case")
    a = ap.parse_args()
    calibrate(a.case,a.archive,a.out,a.original)
