"""Cross actual policy parameters with the rest of two frozen Hepta checkpoints."""
import base64
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile
import zlib

CONFIG = "__FROZEN_DATA__"
SOURCE = "6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3"
ARMS = ("00", "01", "10", "11")
ACTOR = {"base.policy_w", "base.policy_b"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(cond, message):
    if not cond:
        raise ValueError(message)


def frozen(root, cfg):
    result = {}
    for name, wanted in cfg["inputs"].items():
        raw = (root / name).read_bytes()
        require(sha(raw) == wanted, "input identity")
        result[name] = raw
    return result


def run():
    start = time.monotonic()
    os.umask(0o077)
    sys.dont_write_bytecode = True
    os.environ.update(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    cfg = json.loads(zlib.decompress(base64.b64decode(CONFIG, validate=True)))
    if len(sys.argv) == 3 and sys.argv[1] == "--offline":
        root = Path(sys.argv[2]).resolve()
        execution = "offline"
    else:
        root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        proof = json.loads(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes())
        require(proof["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
                and proof["router_binding"]["task_id"] == cfg["task"]
                and proof["manifest_sha256"] == cfg["manifest"]
                and proof["all_file_bytes_verified_before_child"] is True
                and proof["input_root"] == str(root), "private CPU600 binding")
        execution = "colab-private-cpu600"
    originals = frozen(root, cfg)
    stage = Path("checked_source").resolve()
    stage.mkdir()
    for name, content in cfg["files"].items():
        p = stage / name
        require(stage in p.resolve().parents, "source namespace")
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            f.write(content.encode())
    sys.path[:0] = [str(stage / r) for r in cfg["roots"]]
    import joint_io as store
    sys.modules["stateful_joint_io"] = store
    import torch
    import numpy as np
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    import input_model
    import carry_reference
    import source_loader
    import stateful_actual as act
    import stateful_actual_records as rec
    import stateful_recursive as profile
    import joint_recording as modelio
    import backtrack_inputs as reader
    from neural_media_model import SHAPES
    from stateful_phase_media import BODY_SHAPES

    out = Path("private_results")
    out.mkdir()
    reference = source_loader.load_reference(stage / "core/reference")
    engine = carry_reference.CarryReference(reference)
    expected = tuple(("base." + n, tuple(s), torch.float32) for n, s in SHAPES)
    expected += tuple(("phase." + n, tuple(s), torch.float64) for n, s in BODY_SHAPES.items())
    expected += (("projection.weight", (44,), torch.float64), ("projection.bias", (), torch.float64))
    panel = zipfile.ZipFile(io.BytesIO(originals["panel.zip"]))
    manifest = panel.read("BANK_MANIFEST.json")
    require(sha(manifest) == cfg["bank"], "E64 identity")
    packets = json.loads(manifest)["packets"]
    require([p["split"] for p in packets] == ["eval"] * 8 + ["train"] * 8, "fixed split")
    models = [dict(reader.arrays(originals[k + ".words"],
                                json.loads(panel.read(k + ".layout.json")), expected))
              for k in ("before", "after")]
    require(len(expected) == 22 and ACTOR <= set(models[0]), "full word layout")
    require(len({p["participant_id"] for p in packets[:8]}
                & {p["participant_id"] for p in packets[8:]}) == 0, "participant split")

    def item(d):
        raw = panel.read(d["name"])
        require(len(raw) == d["bytes"] and sha(raw) == d["sha256"], "E64 item identity")
        return raw

    embeds = [torch.from_numpy(np.frombuffer(item(p["embedding"]), "<f4").copy().reshape(4, 768))
              for p in packets]
    require(all(p["mask"] == [1] * 4 for p in packets), "availability")
    masks = [torch.tensor(p["mask"], dtype=torch.float32) for p in packets]
    info = dict(task=cfg["task"], processor=execution, source=sha(Path(__file__).read_bytes()),
                inputs=cfg["inputs"], versions={k: importlib.import_module(k).__version__
                for k in ("torch", "numpy", "scipy", "mpmath")}, python=sys.version.split()[0],
                arms={}, participant_counts=[len(set(p["participant_id"] for p in cohort))
                                             for cohort in (packets[:8], packets[8:])])
    trees = {}
    for name in ARMS:
        params = tuple((k, models[int(name[int(k in ACTOR)])][k]) for k, _, _ in expected)
        packed = b"".join(reader.words(w) for _, w in params)
        model, body, projection = input_model.after_model(params, engine)
        restored = modelio.full_parameters(model, body, projection)
        require(b"".join(reader.words(w) for _, w in restored) == packed, "word restoration")
        public = {}
        took = []
        for i, (embedding, mask) in enumerate(zip(embeds, masks)):
            t0 = time.monotonic()
            tree = act.generate_actual_two_step(model, embedding, mask, body, projection,
                                                source_profile_sha256=SOURCE, shared_public=public)
            took.append(time.monotonic() - t0)
            trees[name, i] = tree
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as writer:
                rec.write_generation(tree, lambda key, raw: writer.writestr(zipfile.ZipInfo(key), raw))
            store.create(out / f"{name}_{i:02d}.zip", buf.getvalue())
        require(b"".join(reader.words(w) for _, w in restored) == packed, "parameter drift")
        info["arms"][name] = dict(seconds=took, checkpoint=sha(packed), public_states=len(public))
    require(len(trees) == 64, "all actual forwards precede target decoding")
    info["forward_complete_s"] = time.monotonic() - start
    for i in range(16):
        for g in "01":
            a, b = (trees[g + p, i] for p in "01")
            require(a.payloads == b.payloads and a.continuations == b.continuations,
                    "policy head changed conditional generator")
    p = cfg["prices"]
    prices = profile.FixedPathPrices(p["initial"], p["transition"], tuple(p["emission"]),
                                     p["stop"], p["units"], p["description"])
    for i, packet in enumerate(packets):
        targets = tuple(item(d) for d in packet["targets"])
        for arm in ARMS:
            tree = trees[arm, i]
            score = rec.score_actual_tree(tree, targets, prices)
            store.record(out / f"{arm}_{i:02d}.json", rec.evaluation_record(tree, score))
    require(frozen(root, cfg) == originals, "immutable inputs")
    engine._guard()
    info.update(trees=64, payloads=64*76, leaves=64*73, policy_calls=64*9,
                shared_output_checks=32, time_to_scores_s=time.monotonic() - start)
    store.record(out / "run.json", info)
    parts = tuple(Path(f"panel.part{i:02d}") for i in range(20))
    index = store.archive(out, parts, raw_cap=160 << 20, file_cap=155,
                          archive_cap=80 << 20, deadline=lambda: None)
    store.record(Path("index.json"), index)
    print(json.dumps(dict(task=cfg["task"], execution=execution, trees=len(trees),
                          archive=index["archive"], elapsed=time.monotonic()-start)))


if __name__ == "__main__":
    run()
