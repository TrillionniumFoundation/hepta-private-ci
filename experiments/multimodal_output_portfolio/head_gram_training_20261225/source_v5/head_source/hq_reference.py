"""Read only an immutable old archive; copy narrow originals before array decode."""
import hashlib
import io
import json
from pathlib import Path
import zipfile
from checked_io import write_bytes as write

OLD_SHA = "82b7d14f56a9a3473bc66c3a13d10df6b6539f05c67478b14b68849b5376d29d"
OLD_BYTES = 21326230
OLD_MANIFEST = "a6f58cfcfa6cae7a6663eb0673320ed436f2b0d6927337d4ccb8229fec7859ba"


def capture(path, output):
    raw = Path(path).read_bytes()
    if len(raw) != OLD_BYTES or hashlib.sha256(raw).hexdigest() != OLD_SHA:
        raise ValueError("The published original Optional archive differs")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate original archive members")
        manifest = archive.read("source/SOURCE_MANIFEST.json")
        if hashlib.sha256(manifest).hexdigest() != OLD_MANIFEST:
            raise ValueError("The original source manifest differs")
        journal = archive.read("science/data/journal.jsonl")
        records = [json.loads(line) for line in journal.decode().splitlines()]
        write(output/"SOURCE_MANIFEST.original.json", manifest)
        entries = []
        for segment in ("parent", "child0", "child1"):
            for tail in ("initial", *(str(i) for i in range(16))):
                suffix = "_base_" + segment + ("_initial.npz" if tail == "initial" else "_tick" + tail + ".npz")
                found = [name for name in names if name.startswith("science/data/") and name.endswith(suffix)]
                if len(found) != 1:
                    raise ValueError("A frozen full400 trace member is absent or ambiguous")
                entries.append((segment + "_" + tail, found[0]))
        for label in ("stop", "child0", "child1"):
            found = [row for row in records if row.get("phase") == "returned_call"
                and row.get("scope") == "base" and row.get("kind") == "head" and row.get("label") == label]
            if len(found) != 1:
                raise ValueError("A frozen original head return is absent")
            entries.append(("head_" + label, "science/data/" + found[0]["original"]["path"]))
        found = [row for row in records if row.get("phase") == "returned_call"
            and row.get("scope") == "base" and row.get("kind") == "terminal" and row.get("label") == "stop"]
        if len(found) != 1:
            raise ValueError("The original offline support and visible-copy return are absent")
        entries.append(("stop_terminal", "science/data/" + found[0]["original"]["path"]))
        found = [name for name in names if name.startswith("science/data/")
                 and name.endswith("_static_bypass_static_stop_return.npz")]
        if len(found) != 1:
            raise ValueError("The original actual BareBaseline19 score is absent")
        entries.append(("original_baseline", found[0]))
        index = {}
        for key, name in entries:
            content = archive.read(name)
            if len(content) > 4 << 20:
                raise ValueError("One narrow original exceeds the fixed file limit")
            local = key + ".npz"
            write(output/local, content)
            index[key] = {"path": local, "original_member": name, "bytes": len(content),
                          "sha256": hashlib.sha256(content).hexdigest()}
        result = {"original_zip": {"bytes": len(raw), "sha256": OLD_SHA}, "members": index,
                  "source_manifest_sha256": OLD_MANIFEST,
                  "scope": "narrow trace/head copies; no claim to recover original model parameters"}
        write(output/"REFERENCE.json", (json.dumps(result, sort_keys=True, indent=2)+"\n").encode())
    return result


def load_array(root, record, key):
    import numpy as np
    raw = (Path(root)/record["path"]).read_bytes()
    if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != {
            k: record[k] for k in ("bytes", "sha256")}:
        raise ValueError("A retained original array changed")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        if key == "typed_head":
            tree = json.loads(archive["typed_tree_json"].tobytes())
            if set(tree) != {"array", "dtype", "shape"} or tree["dtype"] != "<f8" or tree["shape"] != [2, 42]:
                raise ValueError("The old complete head return layout differs")
            return archive[tree["array"]]
        return archive[key]


def old_fixed(root, index):
    """Recover visible input and offline target support, never old model weights."""
    import numpy as np
    from hq_dependencies import MISSING
    record = index["members"]["stop_terminal"]
    raw = (Path(root)/record["path"]).read_bytes()
    if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError("The copied terminal original differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        tree = json.loads(archive["typed_tree_json"].tobytes())
        fields = tree["fields"]
        image = archive[fields["image"]["array"]].copy()
        support = fields["support"]["fields"]
        labels = tuple(support["labels"]["tuple"])
        images = archive[support["missing_images"]["array"]].copy()
    if image.shape != (2, 64) or images.shape != (3, 32) or len(labels) != 3:
        raise ValueError("The original visible input/offline support layout differs")
    image[:, MISSING] = 0.
    value = load_array(root, index["members"]["original_baseline"], "value")
    if value.dtype != np.float64 or value.shape != (1,) or not np.isfinite(value).all():
        raise ValueError("The original hard baseline value is not a finite F64 scalar")
    return image, labels, images, value.copy()
