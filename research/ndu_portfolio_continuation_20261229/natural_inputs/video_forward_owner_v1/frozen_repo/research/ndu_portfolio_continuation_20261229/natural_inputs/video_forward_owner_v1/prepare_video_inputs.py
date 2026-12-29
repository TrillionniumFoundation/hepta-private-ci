"""Extract the fixed four past RGB frames and original selected weights, privately.

Standard library only. This reads no validation/test split and never loads a
model, decodes JPEGs, scores quality, or changes a selected checkpoint.
"""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import zipfile


SOURCE_FILES = {
    "DATA_MANIFEST.json": (2858, "c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d"),
    "train.npz": (1302584, "8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0"),
    "SEALED_SELECTION.json": (1801, "745d4cbda47f265e4a036d7aebf142fbf6c4fee08fe271fba1b76370c20ace21"),
    "video_v2_private_hcsn_2993.zip": (274710, "a9615b1db6f7fe349606d81d75fadfc9d8585f7afaf2670e4dbac430a7c4dfdb"),
}
CHECKPOINT_SHA = "8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6"
PARAMETER_SHA = "a830a48f9b786f1fd89807a42aedf1d8fa09c1d794fdfc97d72f767ea1d86f1e"
CHECKPOINT_MEMBER = "results/hcsn_2993/step_0400.pt"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_source(path, name):
    path = Path(path)
    expected = dict(zip(("bytes", "sha256"), SOURCE_FILES[name]))
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("original bounded source file: " + name)
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("original source bytes changed: " + name)
    return raw


def past_frames(npz_bytes):
    with zipfile.ZipFile(io.BytesIO(npz_bytes)) as archive:
        if archive.namelist() != ["frames.npy"]:
            raise ValueError("single frozen frame array required")
        info = archive.getinfo("frames.npy")
        if info.flag_bits & 1 or not 21*24*32*32*3 < info.file_size < 21*24*32*32*3+4096:
            raise ValueError("bounded original NPY member")
        with archive.open(info) as handle:
            prefix = handle.read(8)
            if prefix[:6] != b"\x93NUMPY" or prefix[6:] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("original NPY encoding")
            count = 2 if prefix[6] == 1 else 4
            length_raw = handle.read(count)
            if len(length_raw) != count:
                raise ValueError("truncated NPY header length")
            length = struct.unpack("<H" if count == 2 else "<I", length_raw)[0]
            if not 0 < length <= 2048:
                raise ValueError("bounded NPY header")
            header_raw = handle.read(length)
            if len(header_raw) != length:
                raise ValueError("truncated NPY header")
            header = ast.literal_eval(header_raw.decode("utf8" if prefix[6] == 3 else "latin1"))
            if header != dict(descr="|u1", fortran_order=False, shape=(21,24,32,32,3)):
                raise ValueError("train capture array shape/order/dtype changed")
            if info.file_size != 8+count+length+21*24*32*32*3:
                raise ValueError("NPY member has unrelated trailing content")
            frames = handle.read(4*32*32*3)
            if len(frames) != 12288:
                raise ValueError("incomplete four historical frames")
    return frames, dict(npy_header_bytes=8+count+length, pixel_prefix_bytes_read=len(frames),
        full_npz_sha256_verified=True, full_npy_member_crc_not_recomputed=True,
        future_frame_payloads_returned=False)


def dump(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def main():
    parser = argparse.ArgumentParser()
    for name in ("dataset", "selection", "weight-archive", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    source_paths = {"DATA_MANIFEST.json": Path(args.dataset)/"DATA_MANIFEST.json",
        "train.npz": Path(args.dataset)/"train.npz", "SEALED_SELECTION.json": Path(args.selection),
        "video_v2_private_hcsn_2993.zip": Path(args.weight_archive)}
    originals = {name:read_source(path, name) for name,path in source_paths.items()}
    data, seal = (json.loads(originals[name]) for name in ("DATA_MANIFEST.json", "SEALED_SELECTION.json"))
    expected_checkpoint = dict(bytes=33313, sha256=CHECKPOINT_SHA)
    choice = seal["choices"]["hcsn_2993"]
    train_identity = {name:data["files"]["train.npz"][name] for name in ("bytes", "sha256")}
    if (data["splits"]["train"][0] != "bear" or train_identity != identity(originals["train.npz"])
            or seal["test_split_loaded"] is not False or seal["all_training_and_qualification_complete"] is not True
            or choice["step"] != 400 or choice["checkpoint_identity"] != expected_checkpoint
            or choice["state_dict_digest"] != PARAMETER_SHA):
        raise ValueError("prespecified training capture or original validation selection changed")
    frames, npy_receipt = past_frames(originals["train.npz"])
    with zipfile.ZipFile(io.BytesIO(originals["video_v2_private_hcsn_2993.zip"])) as archive:
        if len(archive.namelist()) != 6 or len(set(archive.namelist())) != 6:
            raise ValueError("original selected-model archive members")
        info = archive.getinfo(CHECKPOINT_MEMBER)
        if info.file_size != 33313 or info.flag_bits & 1:
            raise ValueError("original selected checkpoint member")
        weights = archive.read(info)
    if identity(weights) != expected_checkpoint:
        raise ValueError("original selected checkpoint identity")
    files = {"video.context.u8":frames, "video.pt":weights,
        "DATA_MANIFEST.json":originals["DATA_MANIFEST.json"],
        "SEALED_SELECTION.json":originals["SEALED_SELECTION.json"]}
    manifest = dict(schema="hepta.video-forward-private-inputs.v1",
        files={name:identity(raw) for name,raw in files.items()},
        selected_model=dict(kind="hcsn",seed=2993,selected_step=400,checkpoint_file="video.pt",
            checkpoint_sha256=CHECKPOINT_SHA,selected_state_dict_digest=PARAMETER_SHA),
        input_selection=dict(split="train",capture="bear",capture_index=0,frame_indices=[0,1,2,3],
            encoding="uint8-C-NTHWC",shape=[1,4,32,32,3],file="video.context.u8",
            source_split_sha256=SOURCE_FILES["train.npz"][1]),
        source_identities={name:identity(raw) for name,raw in originals.items()},
        checkpoint_archive_member=CHECKPOINT_MEMBER, same_context_multimodal_claim=False,
        model_execution=False, validation_or_test_split_read=False,
        license_name="CC-BY-NC-4.0-DAVIS_private-trained-checkpoint")
    destination = Path(args.output)
    destination.mkdir(parents=True, mode=0o700, exist_ok=False)
    for name,raw in files.items():
        dump(destination/name, raw)
    raw_manifest = json_bytes(manifest)
    dump(destination/"VIDEO_INPUT_MANIFEST.json", raw_manifest)
    before_after = {name:identity(read_source(path,name)) == identity(originals[name])
                    for name,path in source_paths.items()}
    receipt = dict(schema="hepta.video-forward-input-prepare.v1", passed=all(before_after.values()),
        inputs_unchanged=before_after, input_manifest=identity(raw_manifest),
        private_files=manifest["files"], private_total_bytes=sum(map(len,files.values())),
        source_paths={name:str(path) for name,path in source_paths.items()}, npy_read=npy_receipt,
        selected_member_crc_verified_by_full_member_read=True, model_calls=0,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    dump(destination/"PREPARE_RECEIPT.json", json_bytes(receipt))
    print(json.dumps(dict(passed=receipt["passed"],manifest=receipt["input_manifest"],
        private_total_bytes=receipt["private_total_bytes"],model_calls=0)), flush=True)


if __name__ == "__main__":
    main()
