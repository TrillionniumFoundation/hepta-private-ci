"""Whole-byte public source/input admission; no tasks import or model loader."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat

MODEL = "Qwen/Qwen2.5-0.5B"
REVISION = "060db6499f32faf8b98477b0a26969ef7d8b9987"
ASSET_NAMES = {"config.json", "generation_config.json", "merges.txt", "tokenizer.json",
               "tokenizer_config.json", "vocab.json", "LICENSE", "model.safetensors"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def read_original(path, expected, cap=1 << 20):
    path = Path(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size != expected["bytes"] or st.st_size > cap:
        raise ValueError("complete regular original file required: " + path.name)
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if (any(getattr(st, k) != getattr(after, k) for k in fields)
            or len(raw) != expected["bytes"]
            or hashlib.sha256(raw).hexdigest() != expected["sha256"]):
        raise ValueError("whole original file identity: " + path.name)
    return raw


def public_inputs(root, protocol):
    raw = {key: read_original(root / item["path"], item)
           for key, item in protocol["inputs"].items()}
    split = json.loads(raw["split"])
    result = json.loads(raw["author_result"])
    run = json.loads(raw["author_run"])
    if (set(split) != {"task", "seed", "train", "dev", "test"}
            or split["task"] != "capital" or split["seed"] != 2
            or [len(split[k]) for k in ("train", "dev", "test")] != [16, 30, 114]
            or result["run_id"] != run["run_id"] or run["run_id"] != "capital_fable_s2"
            or result["task"] != run["task"] or run["task"] != "capital"
            or result["lm"] != run["lm"] or run["lm"] != MODEL
            or result["seed"] != 2 or result["protocol"] != "v2"
            or result["n_test"] != 114 or result["n_dev"] != 30 or result["k"] != 16):
        raise ValueError("single published capital split/run identity")
    test = [[x["x"], x["gold"]] for x in result["examples"]]
    if split["test"] != test:
        raise ValueError("all 114 test inputs/answer lists must match original example order")
    # literal_eval only the named literal. No import, eval, SST2 loader or PRNG.
    tree = ast.parse(raw["tasks"].decode("utf-8"))
    literals = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "CAPITAL" for t in n.targets)]
    if len(literals) != 1:
        raise ValueError("one original CAPITAL literal")
    full = split["train"] + split["dev"] + split["test"]
    if (any(not isinstance(x, list) or len(x) != 2 or not isinstance(x[0], str)
            or not isinstance(x[1], list) or not x[1]
            or any(not isinstance(y, str) or not y for y in x[1]) for x in full)
            or sorted(full) != sorted([[x, ys] for x, ys in literals[0]])
            or len({x.lower() for x, _ in full}) != 160):
        raise ValueError("exact 160 public CAPITAL items with unique inputs")
    manifest = json.loads(raw["hf_assets"])
    if (manifest["schema"] != "hepta-public-qwen-pinned-assets-v1"
            or manifest["model"] != MODEL or manifest["revision"] != REVISION
            or set(manifest["files"]) != ASSET_NAMES):
        raise ValueError("complete fixed-revision public asset manifest")
    return raw, split, result, run, manifest


def admit_assets(root, manifest, check):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("owned real local asset directory required")
    pins = {}
    for name, expected in manifest["files"].items():
        check()
        path = root / name
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_size != expected["bytes"]
                or not 0 < before.st_size <= 1 << 30):
            raise ValueError("asset file size/type: " + name)
        sha = hashlib.sha256()
        git = (None if name == "model.safetensors" else
               hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0"))
        size = 0
        with path.open("rb") as f:
            while True:
                block = f.read(1 << 20)
                if not block:
                    break
                size += len(block)
                if size > expected["bytes"]:
                    raise ValueError("asset grew during verification")
                sha.update(block)
                if git is not None:
                    git.update(block)
                check()
        after = path.lstat()
        if any(getattr(before, k) != getattr(after, k) for k in
               ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("asset changed during complete read")
        if size != expected["bytes"] or ("sha256" in expected and sha.hexdigest() != expected["sha256"]):
            raise ValueError("asset complete SHA256/size: " + name)
        # model.safetensors' Git object is the LFS pointer, not the weight bytes.
        if name != "model.safetensors" and git.hexdigest() != expected["git_blob_sha1"]:
            raise ValueError("ordinary asset Git-blob identity: " + name)
        pins[name] = {"bytes": size, "sha256": sha.hexdigest(),
                      "git_blob_sha1_verified": name != "model.safetensors"}
    config = json.loads((root / "config.json").read_bytes())
    if (config.get("model_type") != "qwen2" or config.get("hidden_size") != 896
            or config.get("intermediate_size") != 4864 or config.get("num_hidden_layers") != 24
            or config.get("vocab_size") != 151936 or config.get("auto_map")):
        raise ValueError("pinned ordinary Qwen2 architecture only")
    return pins
