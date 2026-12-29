"""Extract exact selected trained checkpoints and fixed TRAIN inputs only.

Standard library only; no model execution, download, training or data reselection.
All original private archives remain unchanged. New payload files stay private.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import zipfile

ARCHIVES = {
    "text": ("natural_text_pilot_v2/collected_private/natural_text_private_results.zip", 385702,
             "ffbcbf61fe56f2028d29a05d27dda6eae9304c80abacb7296bcba237dc2f28b5"),
    "image": ("image_state_actual_rog_v1/image_state_private_results.zip", 4935850,
              "4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b"),
    "speech": ("speech_state_actual_rog_v2/speech_private_weights_refs.zip", 2347653,
               "edbfe92cc44c00500381a52ac7a875f7c6a03f74c1ef60066ec2f3e896b0665c"),
}
CHECKPOINTS = {
    "text": ("private_training/hcsn_mean_2911.pt", 106905,
             "c0f2b1bf1a2df3a34e92b395d9aabd6517904c7351b61899fff92e1f7e88fd3b"),
    "image": ("results/hcsn_state.pt", 282357,
              "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185"),
    "speech": ("results/hcsn_state.pt", 1148085,
               "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018"),
}
AGGREGATES = {
    "text": ("natural_text_pilot_v2/public_review/AGGREGATE.json",
             "19201b03d099fa048559de8ea75c15db2dfc73346a8bf465fd33fa40df521d23"),
    "image": ("image_state_actual_rog_v1/public_review/results/AGGREGATE.json",
              "56749877f6eabee65b3172a97145a60f93828201df6dc87bc4acdc6e9121fcb3"),
    "speech": ("speech_state_actual_rog_v2/public_review/results/AGGREGATE.json",
               "66ef9be1b49dac5374993dbef752f164670ad50ab58e8c7cad8aada1bf03949b"),
}
CONFIGS = {
    "image": ("image_state_actual_rog_v1/public_review/results/hcsn_state.config.json", 1267,
              "15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"),
    "speech": ("speech_state_actual_rog_v2/public_review/results/hcsn_state.config.json", 1388,
               "d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"),
}
BOOK = (174311, "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e")
IMAGE_SUBSET = (1148663, "db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84")
SPEECH_SUBSET = (1944999, "a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(raw, size, digest):
    if len(raw) != size or sha(raw) != digest:
        raise ValueError("frozen private source identity mismatch")
    return raw


def archive(raw):
    value = zipfile.ZipFile(io.BytesIO(raw))
    if len(value.namelist()) != len(set(value.namelist())) or value.testzip() is not None:
        raise ValueError("duplicate archive members or CRC failure")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuation-root", required=True)
    parser.add_argument("--speech-subset", required=True)
    parser.add_argument("--private-output", required=True)
    args = parser.parse_args()
    base = Path(args.continuation_root).resolve()
    output = Path(args.private_output).resolve()
    if output.exists() or base == output or base in output.parents:
        raise ValueError("new isolated private directory outside continuation source required")
    output.mkdir(mode=0o700, parents=True)
    rows, models, selections = {}, {}, {}

    def save(name, raw):
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("private input per-file cap")
        with os.fdopen(os.open(output/name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
            f.write(raw)
        if (output/name).read_bytes() != raw:
            raise ValueError("private input readback")
        rows[name] = dict(bytes=len(raw), sha256=sha(raw))

    for kind, (rel, size, digest) in ARCHIVES.items():
        parent_raw = checked((base/"execution"/rel).read_bytes(), size, digest)
        agg_rel, agg_digest = AGGREGATES[kind]
        agg_raw = (base/"execution"/agg_rel).read_bytes()
        if sha(agg_raw) != agg_digest:
            raise ValueError("original training aggregate identity")
        aggregate = json.loads(agg_raw)
        run = aggregate["runs"][0]
        if run["selected_step"] != 100:
            raise ValueError("selected checkpoint is not the frozen trained one")
        if kind == "text":
            if run["arm"] != "hcsn_mean" or not run["selected_checkpoint_has_trained_all_three_groups"]:
                raise ValueError("original text training update evidence")
        elif run["kind"] != "hcsn_state" or not run["selected_parameter_changes"]["all_active_groups_updated"]:
            raise ValueError("original reconstruction training update evidence")
        member, nbytes, checkpoint_sha = CHECKPOINTS[kind]
        recorded = run["checkpoint_sha256"] if kind == "text" else run["checkpoint"]["sha256"]
        if recorded != checkpoint_sha:
            raise ValueError("selected checkpoint and training aggregate disagree")
        with archive(parent_raw) as z:
            save(kind + ".pt", checked(z.read(member), nbytes, checkpoint_sha))
            if kind == "text":
                book = checked(z.read("private_input/pg11.txt"), *BOOK)
                headings = list(re.finditer(rb"(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$", book))
                if len(headings) != 12 or headings[0].start() != 1532 or headings[0].group(1) != b"I":
                    raise ValueError("frozen real first training chapter identity")
                prefix = book[1532:1596]
                prefix.decode("utf-8", errors="strict")
                save("text.tokens.u8", prefix)
                selections[kind] = dict(split="train", chapter=1, byte_offset=1532, bytes=64,
                                        source_sha256=BOOK[1], normalization="identity byte IDs")
            elif kind == "image":
                subset = checked(z.read("data/fashion_subset.zip"), *IMAGE_SUBSET)
                with archive(subset) as pixels:
                    images = pixels.read("train.images.u8")
                    indices = pixels.read("train.indices.u32le")
                    if len(images) != 2048*784 or len(indices) != 2048*4:
                        raise ValueError("frozen image training payload dimensions")
                    save("image.pixels.u8", images[:784])
                    selections[kind] = dict(split="train", subset_position=0,
                        official_index=struct.unpack("<I", indices[:4])[0], source_sha256=IMAGE_SUBSET[1],
                        normalization="float32(uint8) / 255", shape=[1,28,28])
        models[kind] = dict(checkpoint_file=kind+".pt", checkpoint_sha256=checkpoint_sha,
            checkpoint_bytes=nbytes, selected_step=100, selected_trained=True,
            parent_private_archive_sha256=digest, original_aggregate_sha256=agg_digest)
        if kind in CONFIGS:
            rel, size, digest = CONFIGS[kind]
            save(kind+".config.json", checked((base/"execution"/rel).read_bytes(), size, digest))
            models[kind]["configuration_file"] = kind+".config.json"
        else:
            models[kind]["configuration"] = dict(width=32, layers=2, vocab_size=256, scan_mode="parallel")
    with archive(checked(Path(args.speech_subset).read_bytes(), *SPEECH_SUBSET)) as speech:
        pcm, lengths = speech.read("train.pcm.s16le"), speech.read("train.valid.u32le")
        source = json.loads(speech.read("manifest.json"))
        if len(pcm) != 256*4096*2 or len(lengths) != 256*4:
            raise ValueError("frozen natural speech training dimensions")
        valid = struct.unpack("<I", lengths[:4])[0]
        record = source["splits"]["train"]["records"][0]
        if not 0 < valid <= 4096 or valid != record["valid_samples"] or sha(pcm[:8192]) != record["pcm_prefix_sha256"]:
            raise ValueError("original first training speech prefix")
        save("speech.pcm.s16le", pcm[:8192])
        save("speech.valid.u32le", lengths[:4])
        selections["speech"] = dict(split="train", subset_position=0, filename=record["filename"],
            source_wav_sha256=record["source_sha256"], source_sha256=SPEECH_SUBSET[1], valid_samples=valid,
            normalization="float32(int16) / 32768; mask only in encoder", sample_rate=8000)
    if len(rows) > 15 or sum(x["bytes"] for x in rows.values()) > 8*1024*1024:
        raise ValueError("private CPU600 input aggregate cap")
    result = dict(schema="hepta.real-forward-private-inputs.v1", files=rows, models=models,
                  selection=selections, raw_inputs_are_independent_requests=True,
                  same_context_multimodal_claim=False, training_or_test_selection_performed=False)
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    save("INPUT_MANIFEST.json", raw)
    print(json.dumps(dict(manifest_bytes=len(raw), manifest_sha256=sha(raw), private_files=len(rows),
                         total_private_bytes=sum(x["bytes"] for x in rows.values()), selections=selections,
                         models=models, all_saved_files_readback_exact=True), sort_keys=True))


if __name__ == "__main__":
    main()
