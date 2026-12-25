"""Four fixed in-memory NPY layout cases; no model, random draw, or file I/O."""
import io
import struct
import sys
import time
import types
import zipfile
import numpy as np
from rescore_arrays import decode, need, pin

NAMES = ("layout_cf_matches_np_load_copy", "layout_flag_requires_bool",
         "layout_stride_metadata_rejected", "layout_payload_length_exact")


def run(ledger, deadline, report):
    report.update(expected_names=list(NAMES), cases=[], passed=False, first_error=None,
                  generated_archives=0, generated_bytes=0, decode_calls=0,
                  legacy_np_load_calls=0, legacy_copy_bytes=0, model_calls=0,
                  training_updates=0, reverse_calls=0, file_reads=0, file_writes=0)
    before = {k: ledger[k] for k in ("members", "reserved_bytes", "returned_bytes")}

    def checkpoint():
        if time.monotonic() >= deadline:
            raise TimeoutError("layout_qualification_deadline")

    def packed(header, payload):
        text = repr(header).encode("latin1")
        pad = (-(10 + len(text) + 1)) % 64
        text += b" " * pad + b"\n"
        need(len(text) <= 256 and len(payload) <= 48, "fixed_small_layout_fixture")
        npy = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(text)) + text + payload
        stream = io.BytesIO()
        info = zipfile.ZipInfo("x.npy", date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_STORED
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(info, npy)
        raw = stream.getvalue()
        need(len(raw) <= 1024 and report["generated_archives"] < 5
             and report["generated_bytes"] + len(raw) <= 8192, "layout_fixture_byte_cap")
        report["generated_archives"] += 1
        report["generated_bytes"] += len(raw)
        return raw

    def actual(raw, label):
        checkpoint()
        report["decode_calls"] += 1
        return decode(raw, "synthetic_layout:" + label, ledger)

    def reject(name, header, payload, expected):
        case = dict(name=name, status="started", expected_error=expected, observed_error=None)
        report["cases"].append(case)
        raw = packed(header, payload)
        try:
            actual(raw, name)
        except ValueError as error:
            case["observed_error"] = str(error)
            need(str(error) == expected, "wrong_layout_rejection:" + name)
        else:
            raise AssertionError("missing_layout_rejection:" + name)
        checkpoint()
        case["status"] = "passed_specified_rejection"

    try:
        checkpoint()
        canonical = struct.pack("<6d", 1, 2, 3, 4, 5, 6)
        column_major = struct.pack("<6d", 1, 4, 2, 5, 3, 6)
        case = dict(name=NAMES[0], status="started", layouts=[])
        report["cases"].append(case)
        for flag, payload in ((False, canonical), (True, column_major)):
            raw = packed(dict(descr="<f8", fortran_order=flag, shape=(2, 3)), payload)
            value = actual(raw, "F" if flag else "C")["x"]
            checkpoint()
            report["legacy_np_load_calls"] += 1
            with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
                original = archive["x"]
                need(bool(original.flags.f_contiguous) == flag
                     and bool(original.flags.c_contiguous) != flag, "genuine_C_or_F_fixture")
                legacy = original.copy()
                report["legacy_copy_bytes"] += legacy.nbytes
            need(value.dtype.str == "<f8" and value.shape == (2, 3)
                 and value.flags.c_contiguous and legacy.flags.c_contiguous
                 and value.tobytes(order="C") == legacy.tobytes(order="C") == canonical,
                 "C_F_legacy_copy_equivalence")
            case["layouts"].append(dict(fortran_order=flag, decoded=pin(value), legacy=pin(legacy)))
            checkpoint()
        case["status"] = "passed_return"
        header = dict(descr="<f8", fortran_order=False, shape=(2, 3))
        reject(NAMES[1], dict(header, fortran_order=1), canonical, "plain_numeric_NPY_header")
        reject(NAMES[2], dict(header, strides=(24, 8)), canonical, "plain_numeric_NPY_header")
        reject(NAMES[3], header, canonical[:-1], "exact_NPY_shape_payload")
        need([c["name"] for c in report["cases"]] == list(NAMES)
             and report["decode_calls"] == report["generated_archives"] == 5
             and report["legacy_np_load_calls"] == 2 and report["legacy_copy_bytes"] == 96,
             "complete_four_layout_cases")
        checkpoint()
        report["passed"] = True
    except BaseException as error:
        report["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
    finally:
        report["shared_decode_delta"] = {k: ledger[k] - before[k] for k in before}
        report["not_started"] = list(NAMES[len(report["cases"]):])

MODULE_NAMES = ("torch_virtual_exact_singletons", "torch_virtual_clone_rejected",
                "other_relative_module_rejected", "module_static_dictionary_only",
                "global_read_reservation_before_update")


def run_modules(epoch, deadline, report):
    from rescore_runtime import VIRTUAL, Epoch, ReaderBook, BYTE_CAP
    report.update(expected_names=list(MODULE_NAMES), cases=[], passed=False, first_error=None,
                  module_inspections=0, synthetic_book_updates=0, payload_file_reads=0, model_calls=0)

    def checkpoint():
        if time.monotonic() >= deadline:
            raise TimeoutError("module_qualification_deadline")

    def begin(name):
        checkpoint()
        case = dict(name=name, status="started")
        report["cases"].append(case)
        return case

    def inspect(name, module, table):
        checkpoint()
        report["module_inspections"] += 1
        return epoch._module(name, module, table)

    def rejection(call, expected, case):
        checkpoint()
        try:
            call()
        except ValueError as error:
            case["observed_error"] = str(error)
            need(str(error) == expected, "wrong_module_rejection")
        else:
            raise AssertionError("missing_module_rejection")
        checkpoint()
        case["status"] = "passed_specified_rejection"

    try:
        table = dict(sys.modules)
        case = begin(MODULE_NAMES[0]); case["virtual"] = {}
        for name, (sentinel, owner, kind, _) in VIRTUAL.items():
            row = inspect(name, table[name], table)
            need(row["kind"] == "virtual" and row["sentinel"] == sentinel
                 and row["type_module"] == owner and row["type_name"] == kind,
                 "two_real_Torch_aliases")
            case["virtual"][name] = row
        case["status"] = "passed_return"
        case = begin(MODULE_NAMES[1])
        real = table["torch.classes"]
        clone = types.ModuleType.__new__(type(real))
        types.ModuleType.__init__(clone, "torch.classes")
        vars(clone)["__file__"] = "_classes.py"
        altered = dict(table); altered["torch.classes"] = clone
        rejection(lambda: inspect("torch.classes", clone, altered),
                  "fixed_torch_virtual_singleton", case)
        case = begin(MODULE_NAMES[2])
        relative = types.ModuleType("bounded_relative_fixture")
        vars(relative)["__file__"] = "relative.py"
        rejection(lambda: inspect("bounded_relative_fixture", relative, table),
                  "absolute_loaded_member", case)
        case = begin(MODULE_NAMES[3])
        probe = types.ModuleType("bounded_static_fixture")
        calls = []
        def forbidden(name):
            calls.append(name)
            raise AssertionError("dynamic_module_getattr_called")
        vars(probe)["__getattr__"] = forbidden
        row = inspect("bounded_static_fixture", probe, table)
        need(row == dict(kind="namespace_or_intrinsic", locations=[], origin=None)
             and calls == [], "only_static_dictionary_reads")
        case.update(status="passed_return", dynamic_getattr_calls=0)
        case = begin(MODULE_NAMES[4])
        scratch = Epoch(epoch.source, epoch.output, epoch.historical, epoch.system, deadline, deadline)
        book = ReaderBook(dict(reserved_bytes=0, read_calls=0, opens=0), scratch)
        book["opens"] = 1; book["read_calls"] = 1; book["reserved_bytes"] = 17
        report["synthetic_book_updates"] += 3
        before = dict(book); before_global = dict(scratch.obs["actual_IO_reservations"])
        def exceed():
            report["synthetic_book_updates"] += 1
            book["reserved_bytes"] = BYTE_CAP + 1
        rejection(exceed, "current_epoch_actual_pre_IO_cap", case)
        need(dict(book) == before and scratch.obs["actual_IO_reservations"] == before_global
             == dict(bytes=17, calls=1, opens=1), "reject_before_book_update_and_payload_IO")
        case["scope"] = "synthetic reservation counters, no old.Reader.read or file payload I/O"
        need([c["name"] for c in report["cases"]] == list(MODULE_NAMES)
             and report["module_inspections"] == 5 and report["synthetic_book_updates"] == 4,
             "complete_five_module_boundary_cases")
        checkpoint()
        report["passed"] = True
    except BaseException as error:
        report["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
    finally:
        report["not_started"] = list(MODULE_NAMES[len(report["cases"]):])
