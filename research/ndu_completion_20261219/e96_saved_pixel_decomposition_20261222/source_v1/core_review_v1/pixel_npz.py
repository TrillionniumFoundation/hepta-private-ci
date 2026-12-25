"""Fixed saved NPZ shapes. The only new width adapter is the original f32 target."""
import ast
import io
import math
import stat
import zipfile
from baseline_io import close_preserving
from bounded_npz import identity, HEADER_LIMIT, PAYLOAD_LIMIT
from pixel_exact import need

PHYSICAL = {}
for name, shape in {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
                    "actor_0": (10, 3), "actor_1": (10, 10, 3), "actor_2": (10, 3)}.items():
    PHYSICAL[name + "_probability"] = ("<f8", shape)
    PHYSICAL[name + "_counts"] = ("<i8", shape)
    if name.startswith("actor_"):
        PHYSICAL[name + "_logits"] = ("<f8", shape)
PHYSICAL.update(feature_0=("<f8", (10, 96)), feature_1=("<f8", (10, 10, 96)),
                feature_2=("<f8", (10, 96)), images=("<f8", (111, 64)), h=("<f8", (16,)),
                text0_logits=("<f8", (10,)), image0_logits=("<f8", (64,)))
PHYSICAL.update({"leaf_" + n: ("<i8", (320,)) for n in ("token", "macs", "image_index", "route")})
DERIVED = {n: ("<f8", (320,)) for n in ("quality", "reward", "correct", "pixel_error")}
DERIVED["qplus_numerators_u64"] = ("<u8", (320, 4))
SELECTED = dict(PHYSICAL, pixel_error=("<f8", (320,)), qplus_numerators_u64=("<u8", (320, 4)))
INVENTORY = {"input_index.npy", "ids.npy"} | {
    role + "_" + name + ".npy" for role in ("baseline", "candidate") for name in PHYSICAL | DERIVED}
LAYOUTS = {"input_index.npy": ("<i8", (32,)), "ids.npy": ("<i8", (32,))}
LAYOUTS.update({role + "_" + name + ".npy": (dtype, (32,) + shape)
               for role in ("baseline", "candidate") for name, (dtype, shape) in SELECTED.items()})
REFERENCE_INVENTORY = {n + ".npy" for n in
    ("ids", "moments", "gradients", "hidden", "probability", "quality", "pixel", "reward", "returned", "qualified")}
REFERENCE_LAYOUTS = {"ids.npy": ("<i8", (512,)), "gradients.npy": ("<f8", (512, 3, 96))}
DATA_INVENTORY = {"x.npy", "id.npy", "target.npy", "label.npy"}


def row(values, role, offset):
    need(role in ("baseline", "candidate") and type(offset) is int and 0 <= offset < 32, "fixed_array_row")
    result = {}
    for name, (dtype, shape) in SELECTED.items():
        extent = 8 * math.prod(shape)
        payload = values[role + "_" + name + ".npy"][offset*extent:(offset+1)*extent]
        need(len(payload) == extent, "complete_selected_physical_row")
        result[name] = payload
    return result


def target_header(member):
    need(member[:6] == b"\x93NUMPY" and member[6:8] in (b"\x01\x00", b"\x02\x00"),
         "target_NPY_magic_version")
    width = 2 if member[6] == 1 else 4
    need(len(member) >= 8 + width, "target_header_prefix")
    length = int.from_bytes(member[8:8+width], "little")
    end, extent = 8 + width + length, 512 * 64 * 4
    need(0 < length <= HEADER_LIMIT and len(member) == end + extent
         and member[end-1:end] == b"\n", "target_exact_f32_extent_EOF")
    tree = ast.parse(member[8+width:end].decode("ascii").strip(), mode="eval")
    need(isinstance(tree.body, ast.Dict) and len(tree.body.keys) == 3
         and all(isinstance(k, ast.Constant) and type(k.value) is str for k in tree.body.keys)
         and {k.value for k in tree.body.keys} == {"descr", "fortran_order", "shape"},
         "target_unique_literal_header_keys")
    value = ast.literal_eval(tree)
    need(type(value) is dict and value["descr"] == "<f4" and value["fortran_order"] is False
         and value["shape"] == (512, 64) and type(value["shape"]) is tuple
         and all(type(v) is int for v in value["shape"]), "original_target_f32_layout")
    return member[end:]


def data(raw, reads, checkpoint):
    values, first = reads.selected(raw, DATA_INVENTORY, {"id.npy": ("<i8", (512,))}, checkpoint)
    reads.bump("NPZ_open_attempts", 1)
    archive = stream = primary = ticket = None
    member_complete = archive_complete = False
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = archive.infolist()
        need(len(infos) == 4 and {v.filename for v in infos} == DATA_INVENTORY,
             "same_immutable_four_member_target_archive")
        info = archive.getinfo("target.npy")
        need(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
             and not info.flag_bits & 1 and info.compress_type in (0, 8)
             and 512*64*4 <= info.file_size <= 512*64*4 + HEADER_LIMIT + 12,
             "bounded_original_f32_member")
        reads.bump("NPY_member_read_attempts", 1)
        ticket = reads.admit("NPY_uncompressed_bytes_read", info.file_size + 1, "target.npy")
        stream = archive.open(info)
        parts = []
        while True:
            checkpoint()
            block = stream.read(min(1 << 20, ticket["reserved"] - ticket["returned"]))
            reads.consume(ticket, len(block))
            if not block:
                break
            need(ticket["returned"] <= info.file_size, "target_extent_including_EOF_sentinel")
            parts.append(block)
        member = b"".join(parts)
        need(len(member) == info.file_size, "complete_original_target_member")
        values["target.npy"] = target_header(member)
        first["target.npy"] = dict(npy=identity(member), payload=identity(values["target.npy"]),
                                  dtype="<f4", shape=[512, 64], crc32=info.CRC)
        reads.bump("NPY_member_read_returned", 1)
        member_complete = True
    except BaseException as error:
        primary = error
    finally:
        error = close_preserving(stream, reads.cleanup_failures, "target_member")
        if error is not None and primary is None:
            primary = error
        if ticket is not None:
            reads.release(ticket, member_complete and error is None)
        error = close_preserving(archive, reads.cleanup_failures, "target_archive")
        if error is not None and primary is None:
            primary = error
        if primary is None:
            reads.bump("NPZ_open_returned", 1)
            archive_complete = True
    if primary is not None:
        raise primary
    need(archive_complete, "closed_target_NPZ")
    return values, first
