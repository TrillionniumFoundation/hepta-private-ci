"""Pinned natural FSDD speech: speaker-disjoint PCM prefixes, no downloads or resampling."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import struct
import wave
import zipfile

COMMIT = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
PINS_SHA256 = "37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d"
README_SHA256 = "523de3cafa0f54707a0ab2760a2d32b640ccfe834a081d7d35c894f1fb6d79f5"
SPEAKERS = {"train": ["george", "jackson", "lucas", "nicolas"], "validation": ["theo"], "test": ["yweweler"]}
COUNTS = {"train": 256, "validation": 64, "test": 64}
PREFIX_SAMPLES, SAMPLE_RATE, SEED = 4096, 8000, 2961
SCHEMA = "hepta.fsdd-pcm-prefix-subset.v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source_pins():
    raw = Path(__file__).with_name("FSDD_RECORDING_PINS.json").read_bytes()
    if sha(raw) != PINS_SHA256:
        raise ValueError("fixed FSDD recording pins changed")
    record = json.loads(raw)
    if record["publisher_commit"] != COMMIT or record["record_count"] != 3000 or record["record_bytes"] != 21128848:
        raise ValueError("FSDD source version mismatch")
    pins = {name: (size, git_sha) for name, size, git_sha in record["records"]}
    expected = {f"{digit}_{speaker}_{index}.wav" for speakers in SPEAKERS.values() for speaker in speakers
                for digit in range(10) for index in range(50)}
    if set(pins) != expected or len(record["records"]) != 3000 or sum(v[0] for v in pins.values()) != 21128848:
        raise ValueError("incomplete recording inventory")
    return pins


def selected_names(pins):
    result = {}
    for split, speakers in SPEAKERS.items():
        result[split] = []
        for speaker in speakers:
            names = [name for name in pins if name.split("_")[1] == speaker]
            ranked = sorted(names, key=lambda name: (hashlib.sha256(f"hepta-fsdd-subset-v1:{SEED}:{speaker}:{name}".encode()).digest(), name))
            result[split].extend(ranked[:64])
    if any(len(result[split]) != count for split, count in COUNTS.items()):
        raise ValueError("speaker split count mismatch")
    return result


def pcm_record(raw):
    with wave.open(io.BytesIO(raw), "rb") as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getcomptype()) != (1, 2, SAMPLE_RATE, "NONE"):
            raise ValueError("required real mono 8000 Hz PCM16 format not met")
        frames = audio.getnframes()
        if not 0 < frames <= 80000:
            raise ValueError("unexpected utterance duration")
        pcm = audio.readframes(frames)
        if len(pcm) != frames * 2:
            raise ValueError("truncated PCM source")
    return frames, pcm


def prepare(source_zip, expected_sha256, output):
    source_zip, output = Path(source_zip), Path(output).resolve()
    if source_zip.is_symlink() or source_zip.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("bounded original source archive required")
    if output.exists() or Path(__file__).resolve().parent in output.parents:
        raise ValueError("new private subset outside source directory required")
    source_raw = source_zip.read_bytes()
    if sha(source_raw) != expected_sha256:
        raise ValueError("original archive identity mismatch")
    pins = source_pins()
    selected = selected_names(pins)
    wanted = {name for names in selected.values() for name in names}
    stored, records, all_frames = {}, {}, []
    root = "free-spoken-digit-dataset-" + COMMIT + "/"
    with zipfile.ZipFile(io.BytesIO(source_raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or sum(i.file_size for i in archive.infolist()) > 40 * 1024 * 1024:
            raise ValueError("unexpected source archive members or size")
        if any(Path(n).is_absolute() or ".." in Path(n).parts for n in names):
            raise ValueError("unsafe source member path")
        actual_wavs = {n.removeprefix(root + "recordings/") for n in names if n.startswith(root + "recordings/") and n.endswith(".wav")}
        if actual_wavs != set(pins) or archive.testzip() is not None:
            raise ValueError("original recording inventory or CRC mismatch")
        readme = archive.read(root + "README.md")
        if sha(readme) != README_SHA256 or readme != Path(__file__).with_name("UPSTREAM_README.md").read_bytes():
            raise ValueError("publisher README identity mismatch")
        for name, (size, git_sha) in pins.items():
            raw = archive.read(root + "recordings/" + name)
            if len(raw) != size or hashlib.sha1(b"blob " + str(size).encode() + b"\0" + raw).hexdigest() != git_sha:
                raise ValueError("original Git recording blob mismatch: " + name)
            frames, pcm = pcm_record(raw)
            all_frames.append(frames)
            if name in wanted:
                valid = min(frames, PREFIX_SAMPLES)
                stored[name] = pcm[:valid*2] + b"\0" * ((PREFIX_SAMPLES-valid)*2)
                records[name] = dict(filename=name, source_bytes=size, source_sha256=sha(raw), git_blob_sha1=git_sha,
                    original_samples=frames, valid_samples=valid, discarded_tail_samples=max(0, frames-PREFIX_SAMPLES),
                    source_start_sample=0, speaker=name.split("_")[1], digit=int(name[0]), pcm_prefix_sha256=sha(stored[name]))
    members, splits = {}, {}
    for split, names in selected.items():
        rows = [records[name] for name in names]
        payloads = {"pcm.s16le": b"".join(stored[name] for name in names),
                    "valid.u32le": struct.pack("<" + "I"*len(names), *[r["valid_samples"] for r in rows]),
                    "digits.u8": bytes(r["digit"] for r in rows)}
        files = {}
        for suffix, raw in payloads.items():
            name = split + "." + suffix
            members[name], files[name] = raw, dict(bytes=len(raw), sha256=sha(raw))
        splits[split] = dict(count=len(names), speakers=SPEAKERS[split], digit_counts={str(k):v for k,v in sorted(Counter(r["digit"] for r in rows).items())},
            valid_samples=sum(r["valid_samples"] for r in rows), discarded_tail_samples=sum(r["discarded_tail_samples"] for r in rows),
            short_utterances=sum(r["original_samples"] < PREFIX_SAMPLES for r in rows), clipped_utterances=sum(r["original_samples"] > PREFIX_SAMPLES for r in rows),
            records=rows, files=files)
    attribution = Path(__file__).with_name("ATTRIBUTION.md").read_bytes()
    manifest = dict(schema=SCHEMA, publisher_repository="https://github.com/Jakobovski/free-spoken-digit-dataset",
        publisher_commit=COMMIT, recording_pins_sha256=PINS_SHA256, source_archive_bytes=len(source_raw), source_archive_sha256=expected_sha256,
        all_3000_source_git_blobs_and_pcm_headers_verified=True, full_source_valid_samples=sum(all_frames),
        full_source_min_samples=min(all_frames), full_source_max_samples=max(all_frames), source_license="CC-BY-SA-4.0",
        source_license_url="https://creativecommons.org/licenses/by-sa/4.0/", publisher_readme_sha256=README_SHA256,
        attribution_sha256=sha(attribution), sample_rate=SAMPLE_RATE, channels=1, samples_per_example=PREFIX_SAMPLES, storage_dtype="signed_int16_little_endian",
        normalization="float32(pcm_s16le) / 32768", original_retained_pcm_unchanged=True,
        speaker_disjoint=True, standard_publisher_split_used=False, ranking_seed=SEED, recordings_per_speaker=64,
        ranking_rule="ascending SHA256 of hepta-fsdd-subset-v1:2961:{speaker}:{filename}, then filename",
        original_test_is_not_a_paired_multimodal_context=True, labels_or_speaker_ids_fed_to_model=False, splits=splits)
    members.update({"manifest.json":canonical(manifest), "ATTRIBUTION.md":attribution, "UPSTREAM_README.md":readme})
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in sorted(members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw, compresslevel=6)
    return dict(archive_bytes=output.stat().st_size, archive_sha256=sha(output.read_bytes()), manifest=manifest)


def load_subset(path, expected_sha256):
    path = Path(path)
    if path.is_symlink() or path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("bounded private speech subset required")
    raw = path.read_bytes()
    if sha(raw) != expected_sha256:
        raise ValueError("speech subset identity mismatch")
    selected = selected_names(source_pins())
    expected = {split + "." + suffix for split in COUNTS for suffix in ("pcm.s16le", "valid.u32le", "digits.u8")}
    expected |= {"manifest.json", "ATTRIBUTION.md", "UPSTREAM_README.md"}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected) or archive.testzip() is not None:
            raise ValueError("speech subset members or CRC mismatch")
        if archive.getinfo("manifest.json").file_size > 300000:
            raise ValueError("speech manifest too large")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["schema"] != SCHEMA or manifest["publisher_commit"] != COMMIT or manifest["recording_pins_sha256"] != PINS_SHA256:
            raise ValueError("speech source provenance mismatch")
        if (manifest["sample_rate"], manifest["channels"], manifest["samples_per_example"]) != (SAMPLE_RATE, 1, PREFIX_SAMPLES):
            raise ValueError("speech representation mismatch")
        for name, digest in (("UPSTREAM_README.md", README_SHA256), ("ATTRIBUTION.md", manifest["attribution_sha256"])):
            if archive.read(name) != Path(__file__).with_name(name).read_bytes() or sha(archive.read(name)) != digest:
                raise ValueError("speech attribution mismatch")
        result = {}
        for split, count in COUNTS.items():
            record = manifest["splits"][split]
            if record["count"] != count or record["speakers"] != SPEAKERS[split] or [x["filename"] for x in record["records"]] != selected[split]:
                raise ValueError("fixed speaker-disjoint subset mismatch")
            values = {}
            for suffix, size in (("pcm.s16le", count*PREFIX_SAMPLES*2), ("valid.u32le", count*4), ("digits.u8", count)):
                name = split + "." + suffix
                if archive.getinfo(name).file_size != size:
                    raise ValueError("speech payload shape mismatch")
                data = archive.read(name)
                if record["files"][name] != dict(bytes=size, sha256=sha(data)):
                    raise ValueError("speech payload identity mismatch")
                values[suffix] = data
            lengths = struct.unpack("<" + "I"*count, values["valid.u32le"])
            for index, item in enumerate(record["records"]):
                piece = values["pcm.s16le"][index*PREFIX_SAMPLES*2:(index+1)*PREFIX_SAMPLES*2]
                if not 0 < lengths[index] <= PREFIX_SAMPLES or lengths[index] != item["valid_samples"] or sha(piece) != item["pcm_prefix_sha256"]:
                    raise ValueError("speech prefix identity mismatch")
                if piece[lengths[index]*2:] != b"\0"*((PREFIX_SAMPLES-lengths[index])*2) or values["digits.u8"][index] != item["digit"]:
                    raise ValueError("speech padding or label mismatch")
            result[split] = values
    return manifest, result


def tensors(path, expected_sha256):
    import torch
    manifest, payload = load_subset(path, expected_sha256)
    result = {}
    for split, values in payload.items():
        pcm = torch.frombuffer(bytearray(values["pcm.s16le"]), dtype=torch.int16).reshape(-1, PREFIX_SAMPLES).float().div(32768)
        lengths = torch.tensor(struct.unpack("<" + "I"*COUNTS[split], values["valid.u32le"]), dtype=torch.long)
        labels = torch.frombuffer(bytearray(values["digits.u8"]), dtype=torch.uint8).long()
        result[split] = pcm, lengths, labels
    return manifest, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-zip", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source_zip, args.source_sha256, args.output), sort_keys=True, indent=2))
