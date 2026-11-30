"""Authenticate two complete original input objects; decode only fixed fit53."""
import gzip
import io
from pathlib import Path
import zipfile
from records import parsed, sha

FITS = (11, 23, 37, 53, 71)


def checked(raw, pin):
    if dict(bytes=len(raw), sha256=sha(raw)) != {k: pin[k] for k in ("bytes", "sha256")}:
        raise ValueError("complete input byte pin differs")
    return raw


def safe_name(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("relative original member path")
    return name


def read_objects(config, p, work, budget):
    if set(config) != {"other_archive", "hidden"}:
        raise ValueError("two original whole-object locations only")
    objects = {}
    for name in ("other_archive", "hidden"):
        budget()
        path = Path(config[name])
        if path.is_symlink() or not path.is_file() or path.stat().st_size != p["objects"][name]["bytes"]:
            raise ValueError("owned regular original object")
        objects[name] = checked(path.read_bytes(), p["objects"][name])
        work["whole_input_bytes_verified"] = work.get("whole_input_bytes_verified", 0) + len(objects[name])
        budget()
    with zipfile.ZipFile(io.BytesIO(objects["other_archive"])) as z:
        names = z.namelist()
        if (len(names) != 173 or len(set(names)) != 173 or sum(x.file_size for x in z.infolist()) > 16 << 20
                or any(x.is_dir() or (x.external_attr >> 16) & 0o170000 == 0o120000 for x in z.infolist())):
            raise ValueError("complete original173 archive")
        original_raw = checked(z.read("ORIGINAL_PROTOCOL.json"), p["extras"]["ORIGINAL_PROTOCOL.json"])
        original = parsed(original_raw)
        if original["fit_ids"] != list(FITS) or set(original["fits"]) != set(map(str, FITS)):
            raise ValueError("original five-parent protocol")
        expected = dict(p["extras"])
        for fit in FITS:
            spec = original["fits"][str(fit)]
            if len(spec["graphs"]) != 32 or len({x["world_index"] for x in spec["graphs"]}) != 32:
                raise ValueError("original32 membership per parent")
            for item in [spec["model"]] + [x["graph"] for x in spec["graphs"]]:
                name = "inputs/" + safe_name(item["path"])
                if name in expected:
                    raise ValueError("duplicate original member")
                expected[name] = {k: item[k] for k in ("bytes", "sha256")}
        if set(names) != set(expected):
            raise ValueError("exact173 names; no invented input substitution")
        members = {}
        for name in names:
            budget()
            members[name] = checked(z.read(name), expected[name])
            work["original_archive_members_verified"] = work.get("original_archive_members_verified", 0) + 1
        checked(objects["hidden"], original["fits"]["53"]["hidden"])
    return original, members, objects["hidden"], expected


def decode_json(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        body = stream.read((32 << 20) + 1)
    if len(body) > 32 << 20:
        raise OverflowError("decoded original JSON cap")
    return parsed(body)


def decode_fit(original, members, hidden_raw, np, dc, work, budget):
    spec = original["fits"]["53"]
    base = decode_json(members["inputs/" + spec["model"]["path"]])
    work["original_model_decodes_completed"] = 1
    with zipfile.ZipFile(io.BytesIO(hidden_raw)) as z:
        if z.namelist() != ["H.npy"] or z.getinfo("H.npy").file_size > 32 << 20 or z.testzip() is not None:
            raise ValueError("whole original hidden NPZ")
    with np.load(io.BytesIO(hidden_raw), allow_pickle=False) as z:
        hidden = z["H"]
    if (hidden.dtype != np.dtype("<f8") or hidden.ndim != 2 or hidden.shape[1] != 49
            or not hidden.flags.c_contiguous or not np.isfinite(hidden).all()
            or np.any(abs(hidden) > 1) or not np.all(hidden[:, -1] == 1)):
        raise ValueError("complete original tanh48 plus bias1 cache")
    bank = parsed(members["bank/RESULT.json"])["parents"]["53"]
    if bank["status"] != "BANK83_GENERATION_DIAGNOSTIC_COMPLETE":
        raise ValueError("old Bank source not complete")
    rows = bank["source_reconstruction"]
    if len(rows) != 32 or len({r["world_index"] for r in rows}) != 32:
        raise ValueError("old Bank32 identities")
    bank_rows = {r["world_index"]: r for r in rows}
    if {k: r["graph_sha256"] for k, r in bank_rows.items()} != {
            r["world_index"]: r["graph"]["sha256"] for r in spec["graphs"]}:
        raise ValueError("Bank original graph binding")
    envelope_raw = members["envelope/53/ENVELOPE_ACTIONS.npz"]
    with zipfile.ZipFile(io.BytesIO(envelope_raw)) as z:
        if len(z.namelist()) != 96 or sum(x.file_size for x in z.infolist()) > 1 << 20 or z.testzip() is not None:
            raise ValueError("bounded original envelope NPZ")
    expected_keys = {str(x["world_index"]) + "/" + k for x in spec["graphs"]
                     for k in ("terminal_winners", "fixed_b_actions", "all_actions")}
    with np.load(io.BytesIO(envelope_raw), allow_pickle=False) as z:
        if set(z.files) != expected_keys:
            raise ValueError("exact envelope keys")
        envelope = {k: z[k] for k in z.files}
    worlds = []
    for item in spec["graphs"]:
        budget()
        graph = decode_json(members["inputs/" + item["graph"]["path"]])
        keys = [dc.canonical(s) for s in graph["states"]]
        if (graph["keys"] != keys or dc.digest(dc.canonical(keys).encode()) != item["state_order_sha256"]
                or graph["state_order_sha256"] != item["state_order_sha256"]):
            raise ValueError("original graph/H ordering")
        start, end = item["row_start"], item["row_end"]
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(hidden)
                or end-start != len(graph["states"])):
            raise ValueError("complete original hidden slice")
        index = item["world_index"]
        saved = {k: envelope[str(index)+"/"+k] for k in ("terminal_winners", "fixed_b_actions", "all_actions")}
        if any(v.dtype != np.dtype("i1") or v.shape != (len(keys),) or np.any((v < 0) | (v > 5)) for v in saved.values()):
            raise ValueError("saved envelope action words")
        worlds.append(dict(world_index=index, graph=graph, h=hidden[start:end],
            score_sha256=bank_rows[index]["scores_sha256"]["original_belief"], envelope=saved))
        work["original_graphs_decoded"] = work.get("original_graphs_decoded", 0) + 1
    return base, worlds
