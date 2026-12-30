"""Pure-stdlib preparation of frozen real training batches; no Torch or models."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import traceback
import zipfile

FASHION_CONTAINER = (4935850, "4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b")
FASHION_SUBSET = (1148663, "db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84")
FASHION_MANIFEST = (3709, "f157a225920223a25a38632fab358c051023ad5c78132ff9b12d4988d1483258")
SPEECH_SUBSET = (1944999, "a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9")
SPEECH_MANIFEST = (217728, "0d3ee2696636b4a56bc2e1eefc8bfc6d6dabccf603f95a42b3660d7e2647ef4c")
MODELS = {
    "image.pt": (282357, "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185"),
    "image.config.json": (1267, "15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"),
    "speech.pt": (1148085, "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018"),
    "speech.config.json": (1388, "d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"),
}
IMAGE_ROWS, IMAGE_INDICES = (0, 1, 2, 3), (31757, 9225, 47149, 11167)
SPEECH_ROWS = (0, 64, 128, 192)
SPEECH_NAMES = ("4_george_13.wav", "4_jackson_3.wav", "2_lucas_14.wav", "5_nicolas_27.wav")
SPEECH_LENGTHS = (3942, 3249, 3629, 3028)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def require_identity(raw, expected):
    if (len(raw), hashlib.sha256(raw).hexdigest()) != tuple(expected):
        raise ValueError("frozen byte identity mismatch")
    return raw


def exact_file(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected[0]:
        raise ValueError("exact regular input required: " + str(path))
    return require_identity(path.read_bytes(), expected)


def exact_member(archive, name, expected):
    info = archive.getinfo(name)
    if info.is_dir() or info.file_size != expected[0]:
        raise ValueError("bounded exact archive member required: " + name)
    return require_identity(archive.read(name), expected)


def manifest_member(archive, name, declaration, expected_size):
    if declaration["bytes"] != expected_size:
        raise ValueError("declared training member size")
    return exact_member(archive, name, (expected_size, declaration["sha256"]))


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_private(root, name, raw, written):
    path = root / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    written[name] = identity(raw)


def image_payload(container_raw, context):
    with zipfile.ZipFile(io.BytesIO(container_raw)) as outer:
        subset = exact_member(outer, "data/fashion_subset.zip", FASHION_SUBSET)
    with zipfile.ZipFile(io.BytesIO(subset)) as archive:
        raw = exact_member(archive, "manifest.json", FASHION_MANIFEST)
        manifest = json.loads(raw)
        if manifest["schema"] != "hepta.fashion-pixel-subset.v1":
            raise ValueError("image manifest schema")
        train = manifest["splits"]["train"]
        if train["count"] != 2048:
            raise ValueError("image train count")
        indices_raw = manifest_member(archive, "train.indices.u32le",
                                      train["files"]["train.indices.u32le"], 2048 * 4)
        indices = struct.unpack("<" + "I" * 2048, indices_raw)
        if tuple(indices[row] for row in IMAGE_ROWS) != IMAGE_INDICES:
            raise ValueError("frozen image training rows")
        pixels = manifest_member(archive, "train.images.u8",
                                 train["files"]["train.images.u8"], 2048 * 784)
    context["image_source"] = dict(archive=identity(subset), manifest=identity(raw),
        publisher_commit=manifest["publisher_commit"], license=manifest["license"],
        rows=list(IMAGE_ROWS), official_train_indices=list(IMAGE_INDICES),
        original_member_sha256=train["files"]["train.images.u8"]["sha256"])
    context["decoded_training_members"] += ["image/train.images.u8", "image/train.indices.u32le"]
    return b"".join(pixels[row * 784:(row + 1) * 784] for row in IMAGE_ROWS)


def speech_payload(subset, context):
    with zipfile.ZipFile(io.BytesIO(subset)) as archive:
        raw = exact_member(archive, "manifest.json", SPEECH_MANIFEST)
        manifest = json.loads(raw)
        if manifest["schema"] != "hepta.fsdd-pcm-prefix-subset.v1":
            raise ValueError("speech manifest schema")
        train = manifest["splits"]["train"]
        if train["count"] != 256 or len(train["records"]) != 256:
            raise ValueError("speech train count")
        names = tuple(train["records"][row]["filename"] for row in SPEECH_ROWS)
        if names != SPEECH_NAMES:
            raise ValueError("frozen speech training rows")
        pcm = manifest_member(archive, "train.pcm.s16le",
                              train["files"]["train.pcm.s16le"], 256 * 4096 * 2)
        lengths_raw = manifest_member(archive, "train.valid.u32le",
                                      train["files"]["train.valid.u32le"], 256 * 4)
        all_lengths = struct.unpack("<" + "I" * 256, lengths_raw)
    lengths = tuple(all_lengths[row] for row in SPEECH_ROWS)
    if lengths != SPEECH_LENGTHS:
        raise ValueError("speech valid lengths")
    pieces, records = [], []
    for row, valid in zip(SPEECH_ROWS, lengths):
        item = train["records"][row]
        piece = pcm[row * 8192:(row + 1) * 8192]
        if (item["valid_samples"] != valid or
                identity(piece)["sha256"] != item["pcm_prefix_sha256"] or
                piece[valid * 2:] != b"\0" * ((4096 - valid) * 2)):
            raise ValueError("speech prefix hash or padding")
        pieces.append(piece)
        records.append(dict(training_row=row, **item))
    context["speech_source"] = dict(archive=identity(subset), manifest=identity(raw),
        publisher_commit=manifest["publisher_commit"], license=manifest["source_license"],
        attribution_sha256=manifest["attribution_sha256"], records=records,
        original_member_sha256=train["files"]["train.pcm.s16le"]["sha256"])
    context["decoded_training_members"] += ["speech/train.pcm.s16le", "speech/train.valid.u32le"]
    return b"".join(pieces), struct.pack("<IIII", *lengths)


def prepare(args):
    output = Path(args.output).resolve()
    if output.exists() or Path(__file__).resolve().parent in output.parents:
        raise ValueError("new private output outside source directory required")
    output.mkdir(parents=True, mode=0o700)
    context = dict(schema="hepta.content-gradient-batch4-prepare.v1", status="STARTED",
                   stage="source-identities", files={}, decoded_training_members=[],
                   torch_imported=False, checkpoint_deserialized=False,
                   model_calls=0, native_calls=0, training_updates=0,
                   validation_or_test_content_decoded=False)
    try:
        container = exact_file(args.fashion_container, FASHION_CONTAINER)
        speech = exact_file(args.fsdd_subset, SPEECH_SUBSET)
        originals = {"fashion_container": identity(container), "speech_subset": identity(speech)}
        context["stage"] = "image-training-members"
        image = image_payload(container, context)
        if len(image) != 3136:
            raise ValueError("image batch size")
        write_private(output, "image.batch.u8", image, context["files"])
        context["stage"] = "speech-training-members"
        pcm, lengths = speech_payload(speech, context)
        if len(pcm) != 32768 or len(lengths) != 16:
            raise ValueError("speech batch size")
        write_private(output, "speech.batch.s16le", pcm, context["files"])
        write_private(output, "speech.valid.u32le", lengths, context["files"])
        context["stage"] = "original-checkpoint-bytes"
        for name, expected in MODELS.items():
            raw = exact_file(Path(args.model_directory) / name, expected)
            originals[name] = identity(raw)
            write_private(output, name, raw, context["files"])
        context["stage"] = "original-inputs-after"
        if identity(exact_file(args.fashion_container, FASHION_CONTAINER)) != originals["fashion_container"]:
            raise ValueError("source changed")
        if identity(exact_file(args.fsdd_subset, SPEECH_SUBSET)) != originals["speech_subset"]:
            raise ValueError("source changed")
        for name, expected in MODELS.items():
            if identity(exact_file(Path(args.model_directory) / name, expected)) != originals[name]:
                raise ValueError("model/config changed")
        context["original_input_identities"] = originals
        manifest = dict(schema="hepta.content-gradient-batch4-inputs.v1", is_private=True,
                        files=dict(context["files"]), image=context["image_source"],
                        speech=context["speech_source"], batch=4,
                        normalization="image and PCM: original float32 division, then cast to float64 in qualifier",
                        labels_fed_to_model=False, quality_confirmation_set=False)
        write_private(output, "INPUT_MANIFEST.json", canonical(manifest), context["files"])
        context.update(status="PREPARED", stage="complete", original_inputs_unchanged=True)
        receipt = canonical(context)
        write_private(output, "PREPARE_RECEIPT.json", receipt, {})
        print(json.dumps(dict(status="PREPARED", output=str(output),
                              receipt=identity(receipt), files=context["files"]), sort_keys=True))
    except BaseException as error:
        context.update(status="FAILED", error_type=type(error).__name__,
                       error=str(error)[:512], traceback=traceback.format_exc()[-4096:])
        try:
            write_private(output, "PREPARE_FAILED.json", canonical(context), {})
        except BaseException:
            pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fashion-container", required=True)
    parser.add_argument("--fsdd-subset", required=True)
    parser.add_argument("--model-directory", required=True)
    parser.add_argument("--output", required=True)
    prepare(parser.parse_args())
