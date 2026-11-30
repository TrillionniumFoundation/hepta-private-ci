"""Authenticate the fixed old world and the already sealed four-head cohort."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def parsed(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def checked(raw, expected):
    if pin(raw) != expected:
        raise ValueError("frozen complete bytes changed")
    return raw


def read(path, expected, work, budget):
    budget(); path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular original input required")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
    checked(raw, expected)
    work["input_files_authenticated"] = work.get("input_files_authenticated", 0) + 1
    work["input_bytes_authenticated"] = work.get("input_bytes_authenticated", 0) + len(raw)
    budget()
    return raw


def authenticate(config, p, work, budget):
    if set(config) != set(p["input_pins"]):
        raise ValueError("exact five whole inputs required")
    raw = {name: read(config[name], expected, work, budget)
           for name, expected in p["input_pins"].items()}
    original = parsed(raw["original_protocol"])
    row = original["fits"]["53"]["graphs"][0]
    if ({k: row[k] for k in ("row_start", "row_end", "state_order_sha256", "world_index")}
            != p["world"]["original_index"] or original["state_cap"] != p["world"]["state_cap"]
            or {k: row["graph"][k] for k in ("bytes", "sha256")} != p["input_pins"]["graph"]
            or {k: original["fits"]["53"]["hidden"][k] for k in ("bytes", "sha256")} != p["input_pins"]["hidden"]
            or original["semantic_sources"] != p["semantic_sources"]):
        raise ValueError("original protocol, complete graph and H row binding")
    decoded = gzip.decompress(raw["graph"])
    checked(decoded, p["world"]["original_graph_json"])
    graph = parsed(decoded)
    if (len(graph["states"]) != p["world"]["states"]
            or graph["state_order_sha256"] != row["state_order_sha256"]):
        raise ValueError("original complete state order")
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    checked(canonical(graph), p["world"]["canonical_graph"])
    checked(canonical(graph["public"]), p["world"]["canonical_public"])
    with zipfile.ZipFile(io.BytesIO(raw["cohort_archive"])) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or z.testzip() is not None:
            raise ValueError("complete cohort archive CRC")
        manifest = parsed(z.read("COMPLETE_MEMBERS.json"))
        if set(names) != set(manifest) | {"COMPLETE_MEMBERS.json"}:
            raise ValueError("complete cohort member coverage")
        members = {}
        for name, expected in manifest.items():
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("safe retained member name")
            members[name] = checked(z.read(name), expected)
            work["cohort_members_authenticated"] = work.get("cohort_members_authenticated", 0) + 1
            budget()
    seal_raw = checked(members["cohort/COHORT_SEAL.json"], p["cohort_seal"])
    seal = parsed(seal_raw)
    if seal["arms"] != p["arms"] or seal["fit"] != 53 or seal["status"] != "FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY":
        raise ValueError("fixed four arms; no fresh authorization inferred")
    for arm in p["arms"]:
        for suffix, key in (("HEAD.f64", "head196"), ("MODEL.json.gz", "model_gzip")):
            checked(members["cohort/" + arm + "." + suffix], seal["arm_records"][arm][key])
    heads_raw = checked(members["cohort/HEADS.f64"], seal["heads"])
    if heads_raw != b"".join(members["cohort/" + arm + ".HEAD.f64"] for arm in p["arms"]):
        raise ValueError("four whole196 heads in frozen order")
    if seal["arm_records"]["KEEP"]["model_gzip"] != {k: original["fits"]["53"]["model"][k] for k in ("bytes", "sha256")}:
        raise ValueError("original parent identity")
    return raw, graph, row, seal, members


def numerical_inputs(raw, graph, row, seal, members, world, np, dc, work, budget):
    with np.load(io.BytesIO(raw["hidden"]), allow_pickle=False) as archive:
        if set(archive.files) != {"H"}:
            raise ValueError("original H-only archive schema")
        all_hidden = archive["H"]
    if all_hidden.dtype != np.dtype("<f8") or list(all_hidden.shape) != world["complete_hidden_shape"]:
        raise ValueError("original complete hidden array")
    H = all_hidden[row["row_start"]:row["row_end"]].copy()
    if H.shape != (len(graph["states"]), 49) or not np.isfinite(H).all():
        raise ValueError("original hidden slice")
    checked(H.tobytes(), world["hidden_slice"])
    models, heads, pins, radius = {}, {}, {}, {}
    for arm in seal["arms"]:
        models[arm] = parsed(gzip.decompress(members["cohort/" + arm + ".MODEL.json.gz"]))
        work["model_decodes"] = work.get("model_decodes", 0) + 1
        heads[arm] = dc.head(models[arm]); pins[arm] = seal["arm_records"][arm]["head196"]["sha256"]
        checked(heads[arm].tobytes(), seal["arm_records"][arm]["head196"])
        protected = parsed(dc.canonical(models[arm]))
        protected["network"]["w2"] = models["KEEP"]["network"]["w2"]
        protected["network"]["b2"] = models["KEEP"]["network"]["b2"]
        if (dc.canonical(protected) != dc.canonical(models["KEEP"])
                or heads[arm][3].tobytes() != heads["KEEP"][3].tobytes()):
            raise ValueError("all nonhead fields and Belief49 must be identical")
        radius[arm] = dc.exact_radius(heads["KEEP"], heads[arm])
        work["exact_radius_checks"] = work.get("exact_radius_checks", 0) + 1
        if radius[arm] != seal["arm_records"][arm]["radius"] or not radius[arm]["within_shared_ball"]:
            raise ValueError("original exact shared parameter ball")
        budget()
    return models["KEEP"], H, heads, pins, radius
