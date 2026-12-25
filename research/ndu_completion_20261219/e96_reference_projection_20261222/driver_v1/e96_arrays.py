"""Bounded NPZ decoding; exact old array and trace comparison."""
import hashlib
import io
import math
import time
import zipfile
import numpy as np
from e96_arithmetic import need

NAMES = ("moment", "quality", "pixel_error")
LEAVES = ("probability", "quality", "pixel", "reward")


def npz(reader, role, inventory=None):
    raw = reader.read(role)
    event = dict(role=role, complete=False)
    reader.npz_events.append(event)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            names = [v.filename for v in entries]
            total = sum(v.file_size for v in entries)
            need(0 < len(entries) <= 128 and len(set(names)) == len(names)
                 and all(v.filename.endswith(".npy") and "/" not in v.filename
                     and not v.is_dir() and not v.flag_bits & 1
                     and v.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and 0 < v.file_size <= 16 << 20 for v in entries)
                 and total <= 16 << 20, "bounded_NPZ_directory")
            for entry in entries:
                with archive.open(entry) as stream:
                    version = np.lib.format.read_magic(stream)
                    need(version in ((1,0),(2,0)), "bounded_NPY_version")
                    header = (np.lib.format.read_array_header_1_0 if version == (1,0)
                              else np.lib.format.read_array_header_2_0)
                    width = 2 if version == (1,0) else 4
                    prefix = stream.read(width)
                    need(len(prefix) == width, "complete_NPY_header_length")
                    length = int.from_bytes(prefix,"little")
                    need(length <= 10000, "NPY_header_length_cap_before_read")
                    body = stream.read(length)
                    need(len(body) == length, "complete_bounded_NPY_header")
                    shape, order, dtype = header(io.BytesIO(prefix+body),max_header_size=10000)
                    need(type(shape) is tuple and len(shape) <= 8
                         and all(type(v) is int and 0 <= v <= 1 << 24 for v in shape)
                         and type(order) is bool and not dtype.hasobject
                         and 0 < dtype.itemsize <= 16 << 20, "bounded_NPY_header")
                    payload = math.prod(shape)*dtype.itemsize
                    need(payload <= 16 << 20 and stream.tell()+payload == entry.file_size,
                         "NPY_shape_matches_directory_before_allocation")
        reader.npz_declared_bytes += total
        need(reader.npz_declared_bytes <= 64 << 20, "NPZ_total_declared_cap")
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            need(len(archive.files) == len(set(archive.files))
                 and {n + ".npy" for n in archive.files} == set(names), "exact_NPZ_members")
            if inventory is not None:
                need(set(archive.files) == set(inventory), "expected_NPZ_inventory")
            values = {name: archive[name].copy() for name in archive.files}
        need(all(not v.dtype.hasobject for v in values.values()), "no_object_array")
        event.update(declared_member_bytes=total, payload_bytes=sum(v.nbytes for v in values.values()),
            members={k:dict(shape=list(v.shape), dtype=v.dtype.str, bytes=v.nbytes) for k,v in values.items()})
        reader.checkpoint()
        event["complete"] = True
        return values
    except BaseException as error:
        event.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        event.update(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)


def identical(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(identical(a[k], b[k]) for k in a)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(identical(x, y) for x, y in zip(a, b))
    return a == b


def raw(value):
    return np.ascontiguousarray(value).tobytes()


class Replay:
    def __init__(self, seed, arrays, ids):
        need(set(arrays) == {"ids", "moments", "gradients", *LEAVES}, "seven_original_reference_arrays")
        for name, shape in dict(ids=(512,), moments=(512, 3), gradients=(512, 3, 64),
                                **{n:(512,320) for n in LEAVES}).items():
            v, dtype = arrays[name], np.int64 if name == "ids" else np.float64
            need(v.shape == shape and v.dtype == dtype and np.isfinite(v).all(), "old_reference_layout:" + name)
        need(raw(arrays["ids"]) == raw(ids) and len(set(ids.tolist())) == 512, "old_reference_ID_order")
        self.seed, self.arrays, self.ids, self.rows = seed, arrays, ids, 0

    def row(self, index, old, new, values, gradients, arrays, hidden):
        need(type(index) is int and index == self.rows and index < 512, "reference_replay_order")
        tag = dict(seed=self.seed, input_index=index, identifier=int(self.ids[index]))
        need(old["schema"] == "hepta.root-law-bias.reference-row.v1"
             and old["complete"] is True and old["completed"] is True
             and old["observer_restored"] is True and identical(old["tag"], tag)
             and all(type(old[k]) is int and old[k] == tag[k] for k in tag)
             and new["completed"] is True and new["observer_restored"] is True
             and identical(new["tag"], tag) and old["input_sha256"] == new["input_sha256"],
             "same_complete_reference_context")
        moments = np.asarray([values[n] for n in NAMES], dtype=np.float64)
        gradient = np.asarray([gradients[n] for n in NAMES], dtype=np.float64)
        need(moments.shape == (3,) and gradient.shape == (3,96)
             and raw(moments) == raw(self.arrays["moments"][index])
             and raw(gradient[:,:64]) == raw(self.arrays["gradients"][index]),
             "exact_each_old_moment_and_64_gradient_word")
        need(identical(old["moment_values_hex"], {n:values[n].hex() for n in NAMES})
             and identical(old["gradient_values_hex"], {n:[v.hex() for v in gradients[n][:64]] for n in NAMES}),
             "old_trace_matches_same_64_words")
        need(set(arrays) == set(LEAVES), "same_four_leaf_arrays")
        for name in LEAVES:
            value = arrays[name]
            need(value.shape == (1,320) and value.dtype == np.float64
                 and raw(value) == raw(self.arrays[name][index]), "exact_each_old_leaf_word:" + name)
        before, after = old["forward"]["calls"], new["forward"]["calls"]
        fields = ("index","tag","kind","name","input_shape","weight_shape","bias_shape","input_sha256",
                  "rows","macs","operation_returned","returned","cumulative_before","cumulative_after",
                  "output_shape","output_sha256")
        need(len(before) == len(after) == 15 and all(identical(
             {k:a[k] for k in fields}, {k:b[k] for k in fields}) for a,b in zip(before,after)),
             "same_fifteen_forward_inputs_outputs")
        need(hidden.shape == (10,32) and hidden.dtype == np.float64
             and before[7]["name"] == "image_refiner.2" and before[7]["input_shape"] == [1,10,32]
             and hashlib.sha256(raw(hidden)).hexdigest() == before[7]["input_sha256"]
             == new["hidden_source"]["sha256"], "same_actual_I_hidden_word_array")
        self.rows += 1
        return dict(old_moment_words=3, old_gradient_words=192, old_leaf_words=1280,
                    hidden_words=320, same_forward_calls=15, exact=True)
