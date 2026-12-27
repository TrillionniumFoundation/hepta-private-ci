"""Original public-input ABI, copied without numerical or selector changes."""
from gpu_io import checked, parse, need, path
EPISODES=("P17_01","P17_02","P17_03","P17_04","P37_101","P37_102","P37_103")
MODES=("text","image","audio","video")

def inputs(root, binding):
    original = checked(root / "GPU_INPUT_MANIFEST.json", binding["public_manifest"], 256 << 10)
    public = parse(original)
    need(public["schema"] == "ndu.modal4.prospective-gpu-input-seven.v2"
         and tuple(r["episode_id"] for r in public["rows"]) == EPISODES, "Fixed public seven cohort")
    source_raw = checked(root / "SOURCE_PUBLIC_MANIFEST.json", public["source_public_manifest"], 256 << 10)
    source_public = parse(source_raw)
    need(len(source_public['rows'])==7 and len(public['rows'])==7
         and all(type(r['observed']) is list and len(r['observed'])==4 for r in public['rows']),
         'Complete seven by four original public descriptors')
    need(source_public["model_freeze_identity"] == public["model_freeze_identity"]
         and public["expected_encoder_pairs"] == 28
         and public["private_descriptor_or_target_content_or_paths_present"] is False,
         "Original public-manifest and checkpoint binding")
    for current, original in zip(public["rows"], source_public["rows"]):
        need(all(current[k] == original[k] for k in ("episode_id", "participant_id", "source_asset_identity",
             "window_identity", "public_producer_identity", "observed")), "Original public source rows")
    need(len(binding["inputs"]) == 28 and binding["execution_authorized"] is True,
         "Explicit current CPU execution authorization")
    body = []
    for i, row in enumerate(public["rows"]):
        need(row["participant_id"] == ("P17" if i < 4 else "P37"), "Fixed participant order")
        observed = row["observed"]
        for mode, name in enumerate(MODES):
            source = observed[mode] if type(observed) is list else observed[name]
            record = binding["inputs"][i * 4 + mode]
            need(record["ordinal"] == i and record["mode"] == mode and record["source"] == source,
                 "Original public descriptor to flat private-input mapping")
            raw = checked(path(root, record["name"]), source, 1 << 20)
            body.append(raw)
    return public, body
