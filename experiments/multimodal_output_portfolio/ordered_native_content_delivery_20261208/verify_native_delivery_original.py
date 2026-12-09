"""Read an original synthetic native order run and independently verify its delivered labels. No Torch or provider."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import tarfile


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def verify(root, retained):
    actual = root / "ORIGINAL_RUN"
    reg = root / "NATIVE_ORDER_DELIVERY_PROTOCOL_V1.json"
    native = root / "native_order_delivery_v1.py"
    index_path = actual / "ALL_FILES.json"
    result_path = actual / "RESULT.json"
    require(digest(reg) == "d7ba29133c7164c5f461ad98b552a99699d5f6346435f1c5fbedb78230a03c7c", "Protocol")
    require(digest(native) == "5282dfaa7c78e2ade225289af97d46b93887fa78264aae901cfa9589fa147cce", "Source")
    require(digest(index_path) == "57bdd405a72054b39279286a2822bfcd9dd0e068000b481d7f013285472d1f38", "Index")
    index = json.loads(index_path.read_bytes())
    require(digest(result_path) == index["result_sha256"] == "d9d36dfc6a4e4d035c954d0b07484558b09a9ba5ed83ef5923c44cdef86b3ece", "Result")
    expected = {r["path"]: (r["bytes"], r["sha256"]) for r in index["files"]}
    require(len(expected) == len(index["files"]) and index["index_excludes_only_itself"] is True, "index population")
    observed = {}
    for directory, dirs, files in os.walk(actual, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        for n in dirs:
            require(not (Path(directory) / n).is_symlink(), "linked directory")
        for n in files:
            f = Path(directory) / n
            require(f.is_file() and not f.is_symlink(), "nonregular member")
            observed[f.relative_to(actual).as_posix()] = (f.stat().st_size, digest(f))
    require({k: v for k, v in observed.items() if k != "ALL_FILES.json"} == expected, "whole raw set or bytes")
    result = json.loads(result_path.read_bytes())
    require(result["protocol_sha256"] == digest(reg) and "FAILED.json" not in observed, "result state")
    all_cells, classes, expected_media, training_rows = {}, set(), set(), {}
    for arm in ("ordered", "pooled"):
        chain, visited = result["arms"][arm]["initial_trainable_sha256"], 0
        for i in range(18):
            step = f"{arm}/UPDATES/STEP-{i:02d}"
            start = json.loads((actual / step / "STARTED.json").read_bytes())
            done = json.loads((actual / step / "COMPLETE.json").read_bytes())
            require(i == done["step"] == start["step"] and chain == done["before"] == start["parameter_before_sha256"], "broken update chain")
            require(len(start["ten_training_group_indices"]) == 10 and done["batch_size"] == 20, "batch population")
            n = len(done["example_losses_baselines_logmasses_and_innovation_ids"])
            ck = done["checkpoint"]
            require(n == 20 and ck["file"] == step + "/PARAMETER_GRADIENT_MOMENTS.pt" and
                    observed[ck["file"]] == (ck["bytes"], ck["sha256"]), "path/gradient checkpoint identity")
            visited += n
            chain = done["after"]
        require(chain == result["arms"][arm]["final_trainable_sha256"], "terminal parameters")
        training_rows[arm] = visited
        for phase in ("BEFORE", "AFTER"):
            folder = actual / arm / phase
            delivery = folder / "DELIVERY.json"
            rows = json.loads(delivery.read_bytes())["rows"]
            by = {(r["source"],r["mask"],r["orientation"]):r for r in rows}
            pairs = {(s, m) for s, m, o in by}
            if not classes:
                classes = pairs
            require(classes == pairs and {o for s,m,o in by} == {0,1} and len(rows) == len(by) == 24 and len(pairs) == 12, "balanced identical held-out population")
            stats = {k:[0,0] for k in ("unrestricted","restricted","actual_text")}
            for s, m in pairs:
                for o in (0,1):
                    r = by[(s,m,o)]
                    require(r["target"] == [0,o], "label")
                    path = folder / f"s{s:02d}-m{m:02d}-o{o}"
                    media = path / "MEDIA"
                    require(set(r["all_four_media"]) == {f.name for f in media.iterdir()} ==
                            {"image.png","audio.wav","video.apng","text.txt"}, "four delivered files")
                    for name, sha in r["all_four_media"].items():
                        entry=(media/name).relative_to(actual).as_posix()
                        require(observed[entry][1] == sha,"delivery bytes")
                        expected_media.add(entry)
                    match=re.fullmatch(rb"action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n",(media/"text.txt").read_bytes())
                    require(match is not None and [int(v) for v in match.groups()] == r["actual_text"], "registered text payload")
                    require(0 <= r["actual_text"][0] < 63 and 0 <= r["actual_text"][1] < 17, "text category domain")
                    pk = r["path"]
                    require(pk["file"] == (path/"RECORDED_PATH.pt").relative_to(actual).as_posix() and
                            observed[pk["file"]] == (pk["bytes"],pk["sha256"]), "recorded raw native path")
                    require(math.isfinite(r["target_joint_probability"]) and 0 <= r["target_joint_probability"] <= 1, "probability")
                    for k in stats:
                        stats[k][0] += (r[k] == [0,o])
                for k in stats:
                    stats[k][1] += all(by[(s,m,o)][k] == [0,o] for o in (0,1))
            model = result["arms"][arm][phase.lower()]
            prob=sum(r["target_joint_probability"] for r in rows)/len(rows)
            require(abs(prob-model["mean_target_probability"])<1e-14 and digest(delivery)==model["delivery_file_sha256"],"summary identity")
            for k,(count,paired) in stats.items():
                require(model["scores"][k] == {"out_of":24,"correct":count,"both_directions_correct_pairs":paired},"decoded metric")
            all_cells[arm+"_"+phase.lower()]={"correct_and_both_directions":stats,"mean_target_probability":prob,
                "delivery_sha256":digest(delivery)}
    require(len(expected_media) == 384 and {n for n in observed if "/MEDIA/" in n} == expected_media,"overall media population")
    archive=retained / "ORIGINAL_SCIENCE_AND_PUBLIC_SOURCE.tar.gz"
    members = {"ORIGINAL_RUN/"+n:(actual/n,size,pin) for n,(size,pin) in observed.items()}
    for f in (native,reg):
        members[f.name]=(f,f.stat().st_size,digest(f))
    with tarfile.open(archive,"x:gz",compresslevel=1) as out:
        for name,(path,size,pin) in sorted(members.items()):
            header=tarfile.TarInfo(name); header.size=size; header.mode=0o644; header.mtime=0
            with path.open("rb") as stream:
                out.addfile(header,stream)
    with tarfile.open(archive,"r:gz") as src:
        seen=set()
        for entry in src:
            require(entry.isfile() and entry.name in members and entry.name not in seen, "archive set")
            seen.add(entry.name)
            require(entry.size==members[entry.name][1] and hashlib.file_digest(src.extractfile(entry),"sha256").hexdigest()==members[entry.name][2],"archive bytes")
        require(seen==set(members),"archive completeness")
    receipt={"schema":"hepta.synthetic-order.actual-native-delivery.independent-complete-verification.v1",
        "result_sha256":digest(result_path),"raw_index_sha256":digest(index_path),"native_source_sha256":digest(native),
        "protocol_sha256":digest(reg),"verification_source_sha256": digest(Path(__file__)),
        "raw_regular_file_count_including_index":len(observed),"raw_bytes_including_index":sum(n for n,h in observed.values()),
        "complete_archive":{"members":len(seen),"bytes":archive.stat().st_size,"sha256":digest(archive),
                            "contents":"complete raw scientific tree, original pinned source, protocol"},
        "actual_text_files_decoded":96,"all_media_hashed":len(expected_media),"recorded_update_cases":training_rows,"heldout_cells":all_cells,
        "integrity":"every whole-file hash and regular-file set matched, every archive member re-read",
        "does_not_independently_replay_the_model_or_redecode_nontext_pixels":True,"new_neural_calls":0,"new_optimizer_steps":0,"new_provider_calls":0}
    write_new(retained/"PUBLIC_VERIFIED.json",receipt)
    print(json.dumps(receipt,sort_keys=True))


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
