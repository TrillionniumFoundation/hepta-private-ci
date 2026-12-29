"""Read saved complete returns and words only; never replay a processor or model."""
from hashlib import sha256
from pathlib import Path
from fresh_io import parse, stable, relative
from range_encode_common import need, identity
from n4_return_reader import read_captures

def fields(value):
    need(type(value) is dict and set(value) == {"object_id", "dict_items"}, "Saved plain dictionary graph")
    result = {}
    for key, item in value["dict_items"]:
        need(type(key) is str and key not in result, "Unique saved named field")
        result[key] = item
    return result

def small(value):
    if value is None or type(value) in (bool, str, int):
        return value
    if type(value) is dict and set(value) == {"object_id", "dict_items"}:
        return {k: small(v) for k, v in fields(value).items()}
    raise ValueError("Only the exact small scalar counter map is decoded")

def read_success(root, encoding_result, observed_raw, check):
    root = Path(root)
    obs = parse(observed_raw)
    need(encoding_result.get("schema") == "natural400.fresh-encoder-result.v2"
         and encoding_result.get("completed_rows") == 16
         and encoding_result.get("actual_foundation_forwards") == 64
         and encoding_result.get("whole_processor_and_model_returns_retained") is True
         and encoding_result.get("target_reads") == 0, "Complete actual encoder return")
    descriptor = encoding_result["embedding_manifest"]
    need(descriptor["name"] == "EMBEDDING_MANIFEST.json", "Fixed actual embedding filename")
    manifest_raw = stable(root/"EMBEDDING_MANIFEST.json", 1024*1024)
    need(identity(manifest_raw) == {k: descriptor[k] for k in ("bytes", "sha256")},
         "Actual embedding manifest bytes")
    manifest = parse(manifest_raw)
    need(manifest.get("schema") == "natural400.fresh-embeddings.v2"
         and manifest["observed_manifest_sha256"] == sha256(observed_raw).hexdigest()
         and manifest["selected_manifest_sha256"] == obs["selected_manifest_sha256"]
         and len(manifest["rows"]) == 16
         and all(len(row["modalities"]) == 4 for row in manifest["rows"])
         and manifest.get("target_reads") == 0
         and manifest["actual_foundation_forwards"] == 64, "All original encoder output rows")
    finish = manifest["full_forward_result"]
    expected_counts = {r: {"attempted": 64, "returned": 64, "retained": 64}
                       for r in ("processor", "model_forward", "pooling")}
    need(finish.get("complete") is True and finish.get("calls") == expected_counts
         and finish.get("towers") == {"vision": 32, "audio": 16, "language": 64}
         and finish.get("actual_foundation_forwards") == 64 and finish.get("target_accesses") == 0
         and finish.get("model_parameters_trained") is False,
         "Unchanged actual processor/model/pooling and tower counts")
    names = []
    for n in range(1,193):
        names.append("encoder_return_%06d_%s" % (n, ("processor","model_forward","pooling")[(n-1)%3]))
    names += ["encoder_f32_return_%03d" % n for n in range(64)]
    names += ["encoder_final_assets_and_counts"]
    retained = []
    for name, got in read_captures(root/"returns", names):
        check()
        receipt = got["manifest"]
        need(receipt["name"] == name and receipt["status"] == "complete", "Complete original return identity")
        data = fields(got["value"])
        if name.startswith("encoder_return_"):
            n = int(name.split("_")[2])
            need(data.get("id") == n and data.get("role") == ("processor","model_forward","pooling")[(n-1)%3],
                 "Actual named return agrees with fixed call sequence")
        elif name.startswith("encoder_f32_return_"):
            n = int(name.rsplit("_",1)[1]); row, mode = divmod(n,4)
            item = manifest["rows"][row]["modalities"][mode]
            need(manifest["rows"][row]["ordinal"] == row
                 and manifest["rows"][row]["episode_id"] == obs["rows"][row]["episode_id"]
                 and manifest["rows"][row]["group_id"] == obs["rows"][row]["group_id"]
                 and item["index"] == n and item["mode"] == mode
                 and data["mode"] == mode and item["input_sha256"] == data["input_sha256"]
                 == obs["rows"][row]["inputs"][mode]["sha256"], "Original input/row/modality word binding")
            ref = data["raw_and_unit_f32le"]
            need(type(ref) is dict and set(ref) == {"python_bytes","length"} and ref["length"] == 6144,
                 "Complete original F32 pair")
            words = got["byte_values"][ref["python_bytes"]]
            need(len(words) == 6144 and item["file"]["name"] == "embeddings/%02d_%d.f32"%(row,mode)
                 and identity(words) == {k:item["file"][k] for k in ("bytes","sha256")}
                 and sha256(words[:3072]).hexdigest() == item["raw_f32_sha256"]
                 and sha256(words[3072:]).hexdigest() == item["unit_f32_sha256"],
                 "Recorded raw/unit words agree with exported file identity")
            need(stable(relative(root,item["file"]["name"]),6144) == words, "Exported embedding is the original return")
        else:
            need(small(data["calls"]) == expected_counts
                 and small(data["towers"]) == finish["towers"]
                 and small(data["returned_tensor_bytes"]) == finish["returned_tensor_bytes"],
                 "Saved final actual counters agree")
        retained.append({"name": name, "capture_sequence": receipt["capture_sequence"],
                         "manifest_sha256": receipt["frame"]["manifest_sha256"],
                         "retained_immutable_bytes": sum(map(len,got["byte_values"].values())),
                         "retained_numpy_arrays": len(got["array_bytes"])})
    need(len(retained) == 257, "192 original stage returns + 64 original F32 pairs + final original counters")
    return {"schema":"natural400.ranged-encoder-saved-readback.v2","passed":True,
        "embedding_manifest":identity(manifest_raw),"complete_rows":16,"raw_and_unit_pairs":64,
        "named_actual_returns":192,"saved_returns_verified":retained,
        "model_replays":0,"target_reads":0,
        "scope":"Whole frame snapshot integrity plus full expansion of 257 named completed returns and all exported F32 words."}
