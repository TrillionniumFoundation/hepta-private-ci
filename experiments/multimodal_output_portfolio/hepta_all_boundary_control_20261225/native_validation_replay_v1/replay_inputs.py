"""Read only retained validation output fields; never open the full digits input."""
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
PANELS, MODES, COUNT = ("cold", "warm"), (0, 1), 256
ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
ROUTE_NAMES = ("static_Emit", "static_A", "static_B", "static_AA", "static_AB", "static_BA", "static_BB")
VISIBLE = (np.arange(64)//8+np.arange(64)%8) % 2 == 0
HISTORY_FIELDS = ("outputs", "image_u8", "routes", "generations", "charged_work", "sampled_tokens")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def words(value):
    return np.asarray(value, dtype="<f8", order="C").tobytes()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def source_identity():
    raw = (HERE/"SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    for name, expected in manifest["files"].items():
        if identity((HERE/name).read_bytes()) != expected:
            raise ValueError("Frozen replay source changed: "+name)
    return identity(raw)["sha256"]


def pins():
    return json.loads((HERE/"INPUT_PINS.json").read_bytes())


def read_arrays(raw, fields):
    # NPZ is lazy: labels, targets and reward members are never requested.
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in fields}


def validate_history(history):
    shapes = {"outputs": (COUNT, 42), "image_u8": (COUNT, 64), "routes": (COUNT, 2),
              "generations": (COUNT,), "charged_work": (COUNT,), "sampled_tokens": (COUNT,)}
    for name, shape in shapes.items():
        value = history[name]
        expected = np.dtype("float64") if name == "outputs" else np.dtype("uint8") if name == "image_u8" else np.dtype("int64")
        if value.shape != shape or value.dtype != expected or not np.isfinite(value).all():
            raise ValueError("Retained validation output layout differs: "+name)
    depth, route = history["generations"], history["routes"]
    if (np.any(depth < 0) or np.any(depth > 2) or np.any(history["sampled_tokens"] < 0)
            or np.any(history["sampled_tokens"] > 9)
            or not np.array_equal(history["charged_work"], 4+17*depth)):
        raise ValueError("Retained finite route or fee differs")
    for i, d in enumerate(depth):
        if tuple(route[i, :d]) not in ROUTES or np.any(route[i, d:] != 0):
            raise ValueError("Retained complete route differs")


def exact_observed(images):
    lookup = {}
    for level in range(17):
        whole, remainder = divmod(255*level, 16)
        pixel = whole+int(remainder > 8 or (remainder == 8 and whole % 2 == 1))
        if pixel in lookup:
            raise AssertionError("The declared 17-level RNE map is not injective")
        lookup[pixel] = level
    observed = np.zeros((COUNT, 64), dtype=np.float64)
    for i in range(COUNT):
        for j in np.flatnonzero(VISIBLE):
            value = int(images[i, j])
            if value not in lookup:
                raise ValueError("Visible output is not an exact legal original grid word")
            observed[i, j] = lookup[value]/16.
    return observed


def load_originals(path):
    declared, history, provenance = pins(), {}, []
    raw = Path(path).read_bytes()
    if identity(raw) != declared["validation_archive"]:
        raise ValueError("Original complete validation archive differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        manifest_raw = archive.read("MANIFEST.json")
        if (len(names) != 455 or len(set(names)) != 455
                or identity(manifest_raw)["sha256"] != declared["validation_manifest_sha256"]):
            raise ValueError("Original validation archive extent differs")
        manifest = {r["path"]: {k: r[k] for k in ("bytes", "sha256")}
                    for r in json.loads(manifest_raw)["files"]}

        def member(name):
            data = archive.read(name)
            if identity(data) != declared["members"][name] or manifest[name] != identity(data):
                raise ValueError("Original retained validation member differs: "+name)
            return data

        selection = json.loads(member("validation/results/selection.json"))
        if (selection["seed"] != 17 or selection["validation_rows"] != COUNT
                or selection["confirmation_forward_examples"] != 0
                or selection["confirmation_metrics_computed"] is not False):
            raise ValueError("Original validation provenance differs")
        for panel in PANELS:
            if selection["models"][panel+"__joint"]["model_checkpoint_sha256"] != declared["models"][panel]["binding"]["checkpoint_digest"]:
                raise ValueError("Saved validation did not use the pinned trained model")

        for panel in PANELS:
            prefix = f"validation/results/{panel}__joint/"
            sampled = read_arrays(member(prefix+"sampled_execution.npz"),
                HISTORY_FIELDS+("token_uniforms", "policy_uniforms"))
            greedy = read_arrays(member(prefix+f"{panel}__joint__greedy.npz"),
                HISTORY_FIELDS+("indices", "png_sha256", "atom_probability", "controller_calls"))
            sampled_png = read_arrays(member(prefix+f"{panel}__joint__sampled.npz"), ("indices", "png_sha256"))
            for mode, current in enumerate((sampled, greedy)):
                validate_history(current)
                if np.bincount(current["generations"], minlength=3).tolist() != declared["historical_depth_counts"][panel][str(mode)]:
                    raise ValueError("Historical depth coverage differs")
                history[panel, mode] = current
                kind = "sampled" if mode == 0 else "greedy"
                with zipfile.ZipFile(io.BytesIO(member(prefix+f"{panel}__joint__{kind}.png.zip"))) as pngs:
                    indices = greedy["indices"]
                    if (indices.shape != (COUNT,) or indices.dtype != np.dtype("int64")
                            or len(set(indices.tolist())) != COUNT or np.any(indices < 0) or np.any(indices >= 1797)
                            or not np.array_equal(indices, sampled_png["indices"])):
                        raise ValueError("Retained validation context order differs")
                    expected_names = {f"{int(i):04d}.png" for i in indices} if mode == 1 else {
                        f"{name}/{int(i):04d}.png" for name in ROUTE_NAMES for i in indices}
                    if set(pngs.namelist()) != expected_names or len(pngs.namelist()) != len(expected_names):
                        raise ValueError("Complete original PNG namespace differs")
                    for row, index in enumerate(indices):
                        route = tuple(current["routes"][row, :current["generations"][row]])
                        route_index = ROUTES.index(route)
                        name = f"{int(index):04d}.png" if mode else f"{ROUTE_NAMES[route_index]}/{int(index):04d}.png"
                        data = pngs.read(name)
                        expected = str(greedy["png_sha256"][row] if mode else sampled_png["png_sha256"][row, route_index])
                        if identity(data)["sha256"] != expected:
                            raise ValueError("Original PNG does not match its retained law digest")
                        with Image.open(io.BytesIO(data)) as image:
                            image.load()
                            if image.format != "PNG" or image.mode != "L" or image.size != (8, 8):
                                raise ValueError("Original validation PNG format differs")
                            decoded = np.asarray(image).ravel()
                        if not np.array_equal(decoded, current["image_u8"][row]):
                            raise ValueError("Original PNG pixels differ from the saved lazy output")
                        provenance.append({"panel": panel, "mode": mode, "row": row,
                            "index": int(index), "png_member": name, **identity(data)})
            if (greedy["atom_probability"].shape != (COUNT, 10)
                    or not np.array_equal(greedy["controller_calls"], greedy["generations"]+1)):
                raise ValueError("Retained greedy output law or controller count differs")
    first = history["cold", 0]
    for current in history.values():
        if not np.array_equal(current["image_u8"][:, VISIBLE], first["image_u8"][:, VISIBLE]):
            raise ValueError("The four original executions do not copy the same visible words")
    for key, shape in (("token_uniforms", (COUNT,)), ("policy_uniforms", (COUNT, 2))):
        values = first[key]
        if (values.shape != shape or values.dtype != np.dtype("float64") or not np.isfinite(values).all()
                or np.any(values < 0) or np.any(values >= 1)
                or words(values) != words(history["warm", 0][key])):
            raise ValueError("Original common random uniforms differ")
    if not np.array_equal(history["cold", 1]["indices"], history["warm", 1]["indices"]):
        raise ValueError("Cold/warm validation order differs")
    inputs = {"observed": exact_observed(first["image_u8"]), "indices": history["cold", 1]["indices"],
              "token_uniforms": first["token_uniforms"], "policy_uniforms": first["policy_uniforms"]}
    return inputs, history, provenance


def request_bytes(inputs, row, mode):
    pixels = words(inputs["observed"][row])
    source = hashlib.sha256(b"hepta.retained-validation.observed-image.v1\0"
        +struct.pack(">I", int(inputs["indices"][row]))+pixels).digest()
    controls = inputs["policy_uniforms"][row] if mode == 0 else (0., 0.)
    return b"HCSNI002"+struct.pack(">I", mode)+source+pixels+struct.pack(
        "<ddd", float(inputs["token_uniforms"][row]), *controls)
