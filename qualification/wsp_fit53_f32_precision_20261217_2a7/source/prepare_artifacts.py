"""Pre-evaluation deterministic cast/export; no Actor or value evaluation."""
import argparse
from pathlib import Path
import numpy as np
from tensor_io import TENSORS, canonical, sha, read_json, write_json, physical_template, encode_f32, decode_f32, active_profile

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    root = Path(args.root)
    out = root / "artifacts"
    out.mkdir(exist_ok=False)
    template = None
    rows = []
    raw_by_name = {}
    for name in ("parent", "reference", "v2"):
        source = root / ("inputs/models/" + name + "_fp64.json.gz")
        model = read_json(source)
        physical = canonical(physical_template(model))
        if template is None:
            template = physical
            (out / "PHYSICAL_TEMPLATE.private.json").write_bytes(physical + b"\n")
        if physical != template:
            raise ValueError("three arms have different non-network physical templates")
        raw, mapping = encode_f32(model)
        network = decode_f32(raw)
        rounding = {}
        for key, shape in TENSORS:
            original = np.asarray(model["network"][key], dtype=np.float64)
            loaded = np.asarray(network[key], dtype=np.float64)
            expected = original.astype("<f4").astype(np.float64)
            if not np.array_equal(loaded.view(np.uint64), expected.view(np.uint64)):
                raise ValueError("complete tensor F32-to-FP64 roundtrip mismatch")
            rounding[key] = {"shape": list(shape), "words": int(original.size),
                "changed_from_original_f64_words": int(np.count_nonzero(original.view(np.uint64) != loaded.view(np.uint64))),
                "maximum_absolute_cast_error": float(np.max(np.abs(loaded-original)))}
        target = out / (name + "_f32.safetensors")
        target.write_bytes(raw)
        raw_by_name[name] = raw
        rows.append({"arm": name + "_f32", "path": str(target.relative_to(root)),
            "bytes": len(raw), "sha256": sha(raw), "source_model_path": str(source.relative_to(root)),
            "source_model_sha256": sha(source.read_bytes()), "rounding": rounding})
    write_json(out / "TENSOR_MAP.json", {"schema": "fit53-complete-four-f32-tensors-v1", "tensors": mapping})
    patches = {}
    for name in ("reference", "v2"):
        parent, candidate = raw_by_name["parent"], raw_by_name[name]
        members = []
        for row in mapping:
            start, end = row["absolute_byte_offsets"]
            edits = []
            for i in range(row["words"]):
                old = parent[start+4*i:start+4*i+4]
                new = candidate[start+4*i:start+4*i+4]
                if old != new:
                    edits.append({"index": i, "expected_hex": old.hex(), "replacement_hex": new.hex()})
            if edits:
                members.append({"tensor_name": row["name"], "edits": edits})
        patches[name] = {"members": members, "changed_words": sum(len(row["edits"]) for row in members),
            "expected_sha256": sha(parent), "candidate_sha256": sha(candidate)}
    write_json(out / "PATCH_WORDS.private.json", patches)
    write_json(out / "ARTIFACT_MANIFEST.json", {"arms": rows, "tensors": 4, "total_words": 4324,
        "physical_template_sha256": sha(template), "physical_template_file_sha256": sha(template+b"\n"),
        "all_non_network_fields_identical": True, "tensor_map_sha256": sha((out/"TENSOR_MAP.json").read_bytes()),
        "changed_words_parent_to": {name: row["changed_words"] for name, row in patches.items()},
        "preflight_actor_calls": 0, "preflight_value_updates": 0, "new_worlds": 0, "new_seed_draws": 0,
        "execution_precision": "F32 storage; all four tensors converted to FP64 inside original NumpyPolicy"})
    write_json(root / "NUMERIC_PROFILE_FROZEN.json", active_profile())
    print({"artifacts": [{"arm": row["arm"], "sha256": row["sha256"]} for row in rows],
           "patch_words": {name: row["changed_words"] for name, row in patches.items()}})

if __name__ == "__main__":
    main()
