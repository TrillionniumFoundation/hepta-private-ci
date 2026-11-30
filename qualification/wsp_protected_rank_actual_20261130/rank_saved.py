"""Read only original GEN slices from complete authenticated hidden archives."""
import hashlib
import io
from pathlib import Path, PurePosixPath
import zipfile
import numpy as np

CAP = 32 << 20
H_CAP = 128 << 20
ONE = bytes.fromhex("000000000000f03f")


def inc(work, key, count=1):
    work[key] = work.get(key, 0) + count


def member(inputs, spec, pins):
    relative = PurePosixPath(spec["path"])
    if relative.is_absolute() or ".." in relative.parts or str(relative) != spec["path"]:
        raise ValueError("canonical original input member")
    pin = pins["inputs/" + str(relative)]
    if spec["sha256"] != pin["sha256"] or spec["bytes"] != pin["bytes"]:
        raise ValueError("original and normalized complete member differ")
    path = Path(inputs)
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("regular original input member")
    return path, pin


def audit(original, fit, inputs, pins, rank, work, budget):
    if original["fit_ids"] != [11, 23, 37, 53, 71] or fit not in original["fit_ids"]:
        raise ValueError("five original parent identities")
    case = original["fits"][str(fit)]
    path, pin = member(inputs, case["hidden"], pins)
    budget(); inc(work, "hidden_archive_reads_attempted")
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    if len(raw) > CAP or len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("complete hidden archive bytes")
    inc(work, "hidden_archive_reads_completed"); inc(work, "hidden_archive_bytes_read", len(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist() != ["H.npy"] or archive.getinfo("H.npy").file_size > H_CAP + 4096:
            raise ValueError("single bounded original H array")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        hidden = archive["H"]
    if (hidden.ndim != 2 or hidden.shape[1] != 49 or hidden.dtype != np.dtype("<f8")
            or hidden.nbytes > H_CAP or not hidden.shape[0]):
        raise ValueError("bounded complete binary64 H49")
    inc(work, "hidden_arrays_decoded"); inc(work, "hidden_decoded_bytes", hidden.nbytes)
    graphs = case["graphs"]
    if len(graphs) != 32 or len({row["world_index"] for row in graphs}) != 32:
        raise ValueError("original complete32 GEN list")
    intervals = []
    for row in graphs:
        a, b = row["row_start"], row["row_end"]
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(hidden)
                or type(row["world_index"]) is not int):
            raise ValueError("original GEN slice bounds")
        member(inputs, row["graph"], pins)
        order = row["state_order_sha256"]
        if not isinstance(order, str) or len(order) != 64 or any(x not in "0123456789abcdef" for x in order):
            raise ValueError("original complete state order identity")
        intervals.append((a, b))
    ordered = sorted(intervals)
    if any(a[1] > b[0] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("distinct original GEN slices")
    inc(work, "gen_slice_headers_verified", 32)
    def rows():
        for index, row in enumerate(graphs):
            for absolute in range(row["row_start"], row["row_end"]):
                raw_row = hidden[absolute].tobytes(order="C")
                if raw_row[-8:] != ONE:
                    raise ValueError("original affine bias word")
                inc(work, "gen_rows_yielded")
                yield dict(gen_index=index, world_index=row["world_index"],
                    hidden_row=absolute, row_in_graph=absolute-row["row_start"],
                    graph_sha256=row["graph"]["sha256"], state_order_sha256=row["state_order_sha256"]), raw_row
    result = rank.witness(rows(), width=49, max_rows=2048, budget=budget)
    result.update(fit=fit, original_hidden_sha256=pin["sha256"],
        original_model_sha256=case["model"]["sha256"], complete_hidden_shape=list(hidden.shape),
        gen_rows_available=sum(b-a for a,b in intervals), original_gen_headers_verified=32,
        row_alignment_scope="Original protocol slices and source state-order pins; no graph reconstruction or new alignment replay.",
        model_forwards=0, head_forwards=0, graph_builds=0, bellman_DPs=0,
        gradients=0, parameter_writes=0, new_worlds=0, work=dict(work))
    budget()
    return result
