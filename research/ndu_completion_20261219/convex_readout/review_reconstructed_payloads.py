"""Review byte-exact reconstructed media; full original archives stay separate."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time
from independent_review import load_audit, read_json, fraction

HERE = Path(__file__).resolve().parent
MODES = ("text", "image", "audio", "video")
EXTS = ("txt", "png", "wav", "avi")
FIXED_DUAL_ARMS = {"centered_direct_ndu", "centered_residual_ndu"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main(replica, dual, originals, bank, original_constant_video, output):
    start = time.perf_counter()
    retained = HERE.parent/"continuation_runtime/convex_readout_run_v1"
    raw_manifest = (retained/"ARTIFACT_MANIFEST.json").read_bytes()
    assert sha(raw_manifest) == "28b3825b2df4c9aaf21a0104031ba9abf58508e33f4165ad7121092ce40cdfb1"
    manifest = {row["path"]:row for row in read_json(raw_manifest)["files"]}
    old = load_audit(); checks = old.Audit()
    output.mkdir(parents=True, exist_ok=False)
    lineage = []
    for name, row in manifest.items():
        if not name.startswith("payloads/"):
            continue
        arm = name.split("/")[1]
        origin = dual if arm in FIXED_DUAL_ARMS else replica
        source_path = origin/name
        lineage_kind = "retained_dual_state" if arm in FIXED_DUAL_ARMS else "independent_optimizer_replication"
        if arm == "constant_direct_mse" and name.endswith(".video.avi"):
            source_path = original_constant_video
            lineage_kind = "captured_original_video"
        raw = source_path.read_bytes()
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
        path = output/name; path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, path)
        lineage.append(dict(row, reconstructed_from=lineage_kind))
    assert len(lineage) == 960
    bank_raw = (bank/"BANK_MANIFEST.json").read_bytes()
    assert sha(bank_raw) == "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
    packets = sorted(read_json(bank_raw)["packets"], key=lambda p:p["embedding"]["name"])
    target_raw = []
    for packet in packets:
        row = []
        for entry in packet["targets"]:
            raw = (bank/entry["name"]).read_bytes()
            assert len(raw) == entry["bytes"] and sha(raw) == entry["sha256"]
            row.append(raw)
        target_raw.append(row)
    targets = [[old.decode(m, row[j]) for j,m in enumerate(MODES)] for row in target_raw]
    arms = sorted({row["path"].split("/")[1] for row in lineage})
    summaries, comparisons = {}, {}
    for arm in arms:
        name = f"arms/{arm}.json"; raw = (originals/name).read_bytes()
        assert len(raw) == manifest[name]["bytes"] and sha(raw) == manifest[name]["sha256"]
        score = read_json(raw)["scores"]
        originals_raw = [[(output/f"payloads/{arm}/{i:02}/output.{m}.{e}").read_bytes() for m,e in zip(MODES,EXTS)] for i in range(16)]
        decoded = [[old.decode(m,row[j]) for j,m in enumerate(MODES)] for row in originals_raw]
        summaries[arm] = {}
        for split, ids in (("train", list(range(8,16))), ("eval", list(range(8)))):
            saved = score[split]
            matrices = [[[old.quality(mode,decoded[i][m],targets[j][m]) for j in ids] for i in ids] for m,mode in enumerate(MODES)]
            for m in range(4):
                for i in range(8):
                    for j in range(8):
                        checks.equal("independent_cross_target_score", f"{arm}/{split}/{m}/{i}/{j}", matrices[m][i][j], fraction(saved["cross_target_matrices"][m][i][j]))
            quality = [[matrices[m][i][i] for m in range(4)] for i in range(8)]
            values = [sum(row)/8+min(row)/2 for row in quality]
            summary = {"mean_quality":[old.qrecord(sum(row[m] for row in quality)/8) for m in range(4)],
                       "joint_mean":old.qrecord(sum(values)/8),
                       "joint_ce":old.interval_record(old.ce_enclosure(tuple((1,v) for v in values))),
                       "exact_text_matches":sum(originals_raw[i][0] == target_raw[i][0] for i in ids)}
            for key,value in summary.items():checks.equal("independent_summary", f"{arm}/{split}/{key}",value,saved[key])
            summaries[arm][split] = summary
        differences = {m:{"payloads_changed":0,"coordinates_changed":0,"maximum_absolute_coordinate_change":0} for m in MODES}
        for i in range(16):
            for m,(mode,ext) in enumerate(zip(MODES,EXTS)):
                repeated = (replica/f"payloads/{arm}/{i:02}/output.{mode}.{ext}").read_bytes()
                if repeated == originals_raw[i][m]:continue
                actual = old.decode(mode,repeated); reference = decoded[i][m]
                differences[mode]["payloads_changed"] += 1
                if mode == "text":
                    differences[mode]["coordinates_changed"] = None
                    differences[mode]["maximum_absolute_coordinate_change"] = None
                else:
                    deltas = [abs(a-b) for a,b in zip(actual,reference)]
                    differences[mode]["coordinates_changed"] += sum(d != 0 for d in deltas)
                    differences[mode]["maximum_absolute_coordinate_change"] = max(differences[mode]["maximum_absolute_coordinate_change"],max(deltas))
        comparisons[arm] = differences
    result = {"schema":"hepta.ndu.reconstructed-original-media-independent-review.v2",
              "passed":not checks.failures,"checks":dict(checks.counts),"failures":checks.failures,
              "total_checks":sum(checks.counts.values()),"reconstructed_original_media":960,
              "each_payload_matches_original_sha_and_length":True,
              "original_full_archive_or_checkpoints_recovered":False,
              "reconstruction_lineage":lineage,"summaries":summaries,
              "independent_optimizer_replication_differences":comparisons,
              "new_model_forward_calls_in_this_review":0,
              "source_sha256":sha(Path(__file__).read_bytes()),"wall_seconds":time.perf_counter()-start}
    (output/"REVIEW.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("reconstruction_lineage","summaries")},sort_keys=True))
    if checks.failures:raise SystemExit(1)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for name in ("replica","dual","originals","bank","original-constant-video","output"):parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    main(args.replica,args.dual,args.originals,args.bank,args.original_constant_video,args.output)
