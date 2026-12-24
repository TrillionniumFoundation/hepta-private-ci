"""Bounded byte IO and the fixed model/input representation; no NumPy/Torch."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import zipfile

MAX_READ = 128 << 20
MAX_WRITE = 8 << 20


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Bytes:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.read_calls = self.read_bytes = self.write_calls = self.write_bytes = 0
        self.identities = {}

    def read(self, path, size, sha):
        self.checkpoint()
        path = Path(path)
        if not path.is_absolute() or path.resolve(strict=True) != path or not 0 <= size <= 16 << 20:
            raise ValueError("read_path_or_size")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.read_calls += 1
        primary = None
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size != size:
                raise ValueError("read_regular_size")
            chunks, count = [], 0
            while True:
                self.checkpoint()
                request = min(65536, size + 1 - count)
                if request <= 0 or self.read_bytes + request > MAX_READ:
                    raise ValueError("read_byte_budget")
                raw = os.read(fd, request)
                self.read_bytes += len(raw)
                count += len(raw)
                if count > size:
                    raise ValueError("read_extent")
                if not raw:
                    break
                chunks.append(raw)
            after = os.fstat(fd)
            current = os.stat(path, follow_symlinks=False)
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
            if any(getattr(before, k) != getattr(after, k) or
                   getattr(after, k) != getattr(current, k) for k in fields):
                raise ValueError("read_changed")
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note("close failed: " + repr(cleanup))
        result = b"".join(chunks)
        if len(result) != size or digest(result) != sha:
            raise ValueError("read_identity:" + str(path))
        identity = {"path": str(path), "bytes": size, "sha256": sha}
        old = self.identities.get(str(path))
        if old is not None and old != identity:
            raise ValueError("read_rebinding")
        self.identities[str(path)] = identity
        return result

    def write(self, path, raw):
        self.checkpoint()
        if type(raw) is not bytes or len(raw) > 4 << 20 or self.write_bytes + len(raw) > MAX_WRITE:
            raise ValueError("new_study_write_budget")
        self.write_calls += 1
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        primary = None
        try:
            offset = 0
            while offset < len(raw):
                self.checkpoint()
                sent = os.write(fd, raw[offset:offset + 65536])
                if sent <= 0:
                    raise OSError("short_write")
                self.write_bytes += sent
                offset += sent
            os.fsync(fd)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note("close failed: " + repr(cleanup))
        return {"bytes": len(raw), "sha256": digest(raw)}

    def json(self, path, value):
        return self.write(path, (json.dumps(value, indent=2, sort_keys=True,
                                           allow_nan=False) + "\n").encode())

    def recheck(self):
        for item in tuple(self.identities.values()):
            self.read(item["path"], item["bytes"], item["sha256"])

    def report(self):
        return {"read_calls": self.read_calls, "returned_read_bytes": self.read_bytes,
                "write_calls": self.write_calls, "returned_write_bytes": self.write_bytes,
                "scope": "This thin entry's IO only; unchanged NativeBuild/byte-runner IO is separate.",
                "read_cap": MAX_READ, "write_cap": MAX_WRITE}


def npy(raw, descr, shape):
    if raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("npy_version")
    header_size = int.from_bytes(raw[8:10], "little")
    if not 0 < header_size <= 1024 or 10 + header_size > len(raw):
        raise ValueError("npy_header_bound")
    header = ast.literal_eval(raw[10:10 + header_size].decode("ascii"))
    if header != {"descr": descr, "fortran_order": False, "shape": shape}:
        raise ValueError("npy_header")
    elements = 1
    for extent in shape:
        elements *= extent
    width = 4 if descr == "<f4" else 8
    payload = raw[10 + header_size:]
    if len(payload) != elements * width:
        raise ValueError("npy_payload")
    return payload


def model_origin(book, binding):
    origin = binding["model_generation_source"]
    root = Path(origin["root"])
    expected = ("RESULT.json", "OUTPUT_MANIFEST.json", "transaction/RESULT.json",
                "transaction/MODEL_MAPPING.json", "transaction/INITIAL_HEAD.json")
    if set(origin["files"]) != set(expected):
        raise ValueError("model_origin_inventory")
    records = {name: json.loads(book.read(root / name, origin["files"][name]["bytes"],
                                         origin["files"][name]["sha256"])) for name in expected}
    outer, manifest = records["RESULT.json"], records["OUTPUT_MANIFEST.json"]
    child, mapping, head = (records[name] for name in expected[2:])
    observed = outer["actual_child"]
    if (outer["schema"] != "ndu.hia.mixed96-model-copy-owned-run.v1" or
            outer["passed"] is not True or outer["first_error"] is not None or outer["cleanup_errors"] or
            observed["returncode"] != 0 or observed["first_error"] is not None or
            observed["cleanup_error"] is not None or observed["eof"] != {"stdout": True, "stderr": True} or
            any(observed[name] is not True for name in
                ("started", "passed", "wait_returned", "waitpid_ECHILD", "process_group_absent")) or
            outer["after_inputs"]["source_and_runtime_unchanged"] is not True):
        raise ValueError("model_origin_actual_child")
    child_pin = origin["files"]["transaction/RESULT.json"]
    if (outer["child"] != {"path": "transaction/RESULT.json", **child_pin, "summary": child} or
            child["schema"] != "ndu.hia.mixed96-model-copy-transaction.v1" or
            child["passed"] is not True or child["transaction_complete"] is not True or
            child["first_error"] is not None or child["cleanup_errors"] or
            len(child["checks"]) != 13 or any(value is not True for value in child["checks"].values()) or
            child["checks"]["restore_all_21_roles_and_119864_bytes"] is not True):
        raise ValueError("model_origin_transaction")
    manifest_pin = origin["files"]["OUTPUT_MANIFEST.json"]
    if (manifest["count"] != 562 or len(manifest["files"]) != 562 or
            manifest["excludes"] != ["OUTPUT_MANIFEST.json", "RESULT.json"] or
            manifest["bytes"] != sum(pin["bytes"] for pin in manifest["files"].values()) or
            outer["complete_pre_result_output"] != {
                "bytes": manifest["bytes"], "files": manifest["count"],
                "manifest_bytes": manifest_pin["bytes"], "manifest_sha256": manifest_pin["sha256"]}):
        raise ValueError("model_origin_manifest")
    for name in expected[2:]:
        if manifest["files"][name] != origin["files"][name]:
            raise ValueError("model_origin_manifest_member:" + name)
    model = binding["model"]
    artifact = "transaction/state/artifacts/" + model["sha256"]
    if (str(root / artifact) != model["path"] or
            manifest["files"][artifact] != {"bytes": model["bytes"], "sha256": model["sha256"]}):
        raise ValueError("model_origin_parent_artifact")
    identity = {role["name"]: {key: role[key] for key in ("dtype", "sha256", "shape")}
                for role in model["roles"]}
    checkpoint = {key: binding["checkpoint"][key] for key in ("path", "bytes", "sha256")}
    layout = {key: binding["model_layout_source"][key] for key in ("bytes", "sha256")}
    saved_layout = {key: mapping["model_inputs"]["base_spec"][key] for key in layout}
    if (len(identity) != 21 or mapping["original_identity"] != identity or
            mapping["full_parent_sha256"] != model["sha256"] or
            mapping["candidate_seed"] != binding["selection"]["seed"] or
            mapping["model_inputs"]["checkpoint"] != checkpoint or saved_layout != layout):
        raise ValueError("model_origin_mapping")
    if (head["state"] != "ready" or head["generation"] != 0 or head["epoch"] != 0 or
            head["byte_length"] != model["bytes"] or head["artifact"]["sha256"] != model["sha256"] or
            any(head[name] is not None for name in ("candidate_artifact", "pending_stage", "reservation")) or
            head["model_binding"]["schema"] != "ndu.hia.isolated-mixed96-model-binding.v1" or
            head["model_binding"]["byte_length"] != model["bytes"] or
            head["model_binding"]["parent_sha256"] != model["sha256"] or
            head["model_binding"]["original_identity"] != identity or
            head["model_binding"]["model_inputs"] != mapping["model_inputs"]):
        raise ValueError("model_origin_initial_head")
    return {"actual_result_sha256": origin["files"]["RESULT.json"]["sha256"],
            "actual_manifest_sha256": manifest_pin["sha256"],
            "parent_artifact": artifact, "role_count": 21, "initial_generation": 0}


def inputs(book, binding):
    model = binding["model"]
    raw_model = book.read(model["path"], model["bytes"], model["sha256"])
    layout_pin = binding["model_layout_source"]
    layout = json.loads(book.read(layout_pin["path"], layout_pin["bytes"], layout_pin["sha256"]))
    # This fixed preflight predates materialization; its null is historical evidence.
    if layout["layout"] != model["roles"] or layout["full_flat_parent_sha256"] is not None:
        raise ValueError("model_layout_source")
    end = 0
    for role in model["roles"]:
        if role["offset"] != end or role["dtype"] != "torch.float64":
            raise ValueError("model_role_layout")
        end += role["bytes"]
        if digest(raw_model[role["offset"]:end]) != role["sha256"]:
            raise ValueError("model_role_identity")
    if end != 119864 or len(model["roles"]) != 21:
        raise ValueError("model_complete_roles")
    origin_report = model_origin(book, binding)
    data_pin = binding["data"]
    raw_data = book.read(data_pin["path"], data_pin["bytes"], data_pin["sha256"])
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw_data)) as archive:
        entries = archive.infolist()
        if len(entries) != 4 or {e.filename for e in entries} != {"x.npy", "id.npy", "target.npy", "label.npy"}:
            raise ValueError("fixed_npz_inventory")
        expected_sizes = {"x.npy": 262272, "id.npy": 4224, "target.npy": 131200, "label.npy": 4224}
        if any(e.flag_bits != 0 or e.compress_type != 8 or e.is_dir() or
               e.file_size != expected_sizes[e.filename] for e in entries):
            raise ValueError("fixed_npz_format")
        for name in ("x.npy", "id.npy"):
            with archive.open(name) as handle:
                payload = handle.read(expected_sizes[name] + 1)
                if len(payload) != expected_sizes[name] or handle.read(1):
                    raise ValueError("bounded_npy_member")
            if digest(payload) != binding["data_members"][name]["member_sha256"]:
                raise ValueError("npy_member_identity")
            members[name] = payload
    x = npy(members["x.npy"], "<f4", (512, 128))[:512]
    ids = npy(members["id.npy"], "<i8", (512,))
    if struct.unpack_from("<q", ids)[0] != 1059 or binding["selection"] != {
            "seed": 7103, "original_row_index": 0, "original_input_id": "1059"}:
        raise ValueError("predeclared_first_row")
    if digest(x) != binding["x_first_f32"]["sha256"]:
        raise ValueError("first_f32_identity")
    values = struct.unpack("<128f", x)
    if not all(0 <= v <= 1 for v in values) or any(v not in (0, 1) for v in values[64:]):
        raise ValueError("first_row_physical_range")
    if any(values[k] != 0 and values[k + 64] == 0 for k in range(64)):
        raise ValueError("first_row_mask")
    row = struct.pack("<128d", *values)
    if digest(row) != binding["x_first_f64"]["sha256"] or row.hex() != binding["x_first_f64"]["hex_le"]:
        raise ValueError("exact_f32_to_f64")
    # This wide bound proves that the modified x[127]=2 control cannot overflow
    # an earlier ordinary row; only its one explicit max-finite product can.
    for offset in range(6424, 39448, 8):
        word = int.from_bytes(raw_model[offset:offset + 8], "little") & ((1 << 63) - 1)
        if word > 0x40f0000000000000:
            raise ValueError("encoder_scalar_absolute_bound_65536")
    wire = raw_model + row
    if len(wire) != binding["wire"]["bytes"] or digest(wire) != binding["wire"]["sha256"]:
        raise ValueError("wire_identity")
    return wire, {"seed": 7103, "row_index": 0, "input_id": 1059,
                  "model_roles": 21, "model_bytes": 119864, "input_bytes": 1024,
                  "wire_sha256": digest(wire), "targets_labels_decoded": False,
                  "model_generation_source": origin_report}


def inventory(root, checkpoint):
    result, total = {}, 0
    for path in sorted(Path(root).rglob("*")):
        checkpoint()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("output_regular_single_link")
        total += info.st_size
        if len(result) >= 512 or total > 64 << 20 or info.st_size > 16 << 20:
            raise ValueError("output_inventory_cap")
        raw = path.read_bytes()
        if len(raw) != info.st_size:
            raise ValueError("output_inventory_changed")
        result[path.relative_to(root).as_posix()] = {"bytes": len(raw), "sha256": digest(raw)}
    return result, total
