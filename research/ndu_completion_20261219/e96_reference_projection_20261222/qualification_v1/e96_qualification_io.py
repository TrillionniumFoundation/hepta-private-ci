"""Synthetic capped IO counterexamples; all files are new local qualification fixtures."""
import gzip
import hashlib
import io
import warnings
import zipfile
import numpy as np
import e96_input_io as input_source
from e96_arithmetic import need
from e96_arrays import npz, raw
from e96_input_io import Lines, ReadSet, strict_json


def run(h):
    def reader(name, content):
        path,pin = h.file(name,content)
        return path,ReadSet({"fixture":pin},h.checkpoint)
    def pinned():
        _,r = reader("I01",b"abc")
        need(r.read("fixture") == b"abc","initial_fixture_bytes")
        r.recheck(h.checkpoint)
        need(r.calls == 2 and r.bytes == 6 and r.before == r.after,"exact_fixture_reads")
        return r.report()
    h.case("I01_pinned_before_after",pinned)
    def mutation():
        path,r = reader("I02",b"abc")
        r.read("fixture")
        h.change(path,b"abd")
        try:
            return r.recheck(h.checkpoint)
        finally:
            h.observe("io",r.report())
    h.case("I02_changed_final_bytes",mutation,"complete_input_pin")
    def failed_once():
        _,r = reader("I03",b"abc")
        r.pins["fixture"] = dict(r.pins["fixture"],sha256="0"*64)
        for expected in ("complete_input_pin","each_declared_input_once_per_phase"):
            try:
                r.read("fixture")
            except ValueError as error:
                need(str(error) == expected,"specific_read_failure")
            else:
                raise ValueError("missing_read_rejection")
        need(r.calls == 1 and r.bytes == 3,"failed_read_not_replayed")
        return r.report()
    h.case("I03_failed_read_is_latched",failed_once)

    def gz(name,content,expected,cap=16384,corrupt=False):
        encoded = bytearray(gzip.compress(content,mtime=0))
        if corrupt:
            encoded[-8] ^= 1
        _,r = reader(name,bytes(encoded))
        stream = r.lines("fixture",expected,cap)
        try:
            values = [stream.next() for _ in range(expected)]
            stream.finish()
            return dict(values=values,reader=r.report())
        finally:
            try:
                stream.close()
            finally:
                h.observe("io",r.report())
            report = stream.report()
            need(report["data_returned_decompressed_bytes"] <= cap
                 and report["eof_probe_returned_bytes"] <= 1
                 and report["returned_decompressed_bytes"]
                     == report["data_returned_decompressed_bytes"]+report["eof_probe_returned_bytes"],
                 "actual_gzip_returned_byte_budget")
            if name == "I05":
                need(report["data_returned_decompressed_bytes"] == cap == 16
                     and report["eof_probe_attempted"] is True
                     and report["eof_probe_returned_bytes"] == 1
                     and report["returned_decompressed_bytes"] == 17,
                     "separately_recorded_extra_EOF_byte")
            if name == "I14":
                need(report["data_returned_decompressed_bytes"] == 1
                     and report["eof_probe_attempted"] is False
                     and report["eof_probe_returned_bytes"] == 0,
                     "failure_path_hard_remaining_budget")
    def complete_gzip():
        result = gz("I04",b'{"n":1}\n{"n":2}\n',2)
        need(result["values"] == [{"n":1},{"n":2}],"exact_two_saved_JSON_rows")
        return result
    h.case("I04_gzip_exact_EOF",complete_gzip)
    h.case("I05_gzip_extra_row",lambda:gz("I05",b'{"n":1}\n{"n":2}\n{"n":3}\n',2,cap=16),
           "saved_stream_exact_EOF")
    h.case("I06_gzip_missing_row",lambda:gz("I06",b'{"n":1}\n',2),
           "complete_bounded_saved_JSON_line")
    h.case("I07_gzip_line_cap",lambda:gz("I07",b" "*131073+b"\n",1,1 << 20),
           "complete_bounded_saved_JSON_line")

    def archive(npy, duplicate=False):
        sink = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(sink,"w",compression=zipfile.ZIP_STORED) as out:
                out.writestr("x.npy",npy)
                if duplicate:
                    out.writestr("x.npy",npy)
        return sink.getvalue()
    def header(shape=(2,),descr="<f8",payload=None):
        body = (repr(dict(descr=descr,fortran_order=False,shape=shape))+"\n").encode("ascii")
        return b"\x93NUMPY\x01\x00"+len(body).to_bytes(2,"little")+body+(b"\0"*16 if payload is None else payload)
    def npz_case(name,npy,inventory=("x",),duplicate=False):
        _,r = reader(name,archive(npy,duplicate))
        h.synthetic_npz_admissions += 1
        try:
            values = npz(r,"fixture",inventory)
            return values,r.report()
        finally:
            h.observe("io",r.report())
    def valid_npz():
        data = np.array([0.0,-0.0],dtype=np.float64)
        values,report = npz_case("I08",header(payload=data.tobytes()))
        need(values["x"].dtype == np.float64 and values["x"].shape == (2,)
             and raw(values["x"]) == data.tobytes(),"exact_synthetic_NPZ_signed_words")
        return report
    h.case("I08_valid_NPZ",valid_npz)
    h.case("I09_NPY_shape_before_allocation",
           lambda:npz_case("I09",header(shape=(1 << 22,),payload=b"")),
           "NPY_shape_matches_directory_before_allocation")
    h.case("I10_NPY_header_before_read",
           lambda:npz_case("I10",b"\x93NUMPY\x01\x00"+(10001).to_bytes(2,"little")),
           "NPY_header_length_cap_before_read")
    h.case("I11_object_header_rejected",lambda:npz_case("I11",header(descr="|O",payload=b"")),
           "bounded_NPY_header")
    h.case("I12_duplicate_NPZ_member",lambda:npz_case("I12",header(),duplicate=True),
           "bounded_NPZ_directory")
    h.case("I13_gzip_footer_CRC",lambda:gz("I13",b'{"n":1}\n',1,corrupt=True),
           ("BadGzipFile","CRC check failed"))
    h.case("I14_gzip_total_raw_cap",lambda:gz("I14",b'{"n":1}\n',1,cap=1),
           "complete_bounded_saved_JSON_line")
    h.case("I15_duplicate_JSON_key",lambda:gz("I15",b'{"n":1,"n":2}\n',1),
           "duplicate_JSON_key")
    h.case("I16_wrong_NPZ_inventory",lambda:npz_case("I16",header(),inventory=("other",)),
           "expected_NPZ_inventory")

    def close_primary():
        _,r = reader("I17",b"abc")
        r.pins["fixture"] = dict(r.pins["fixture"],sha256="0"*64)
        original,attempts,caught = input_source.os.close,[],None
        def close_then_raise(fd):
            attempts.append(fd)
            original(fd)
            raise OSError("synthetic_close_error")
        try:
            input_source.os.close = close_then_raise
            try:
                r.read("fixture")
            except BaseException as error:
                caught = dict(type=type(error).__name__,message=str(error))
        finally:
            input_source.os.close = original
        event = r.events[0]
        h.observe("io",r.report())
        need(caught == dict(type="ValueError",message="complete_input_pin")
             and event["error_type"] == "ValueError" and event["error"] == "complete_input_pin"
             and event["close_failure"] == dict(type="OSError",message="synthetic_close_error")
             and event["close_attempted"] is True and event["close_returned"] is False
             and len(attempts) == 1 and event["complete"] is False
             and all(type(event[k]) is int and event[k] >= 0 for k in ("wall_ns","cpu_ns"))
             and r.calls == 1 and r.bytes == 3 and not r.before,
             "preserved_read_primary_close_secondary_and_timing")
        return r.report()
    h.case("I17_read_and_close_failures",close_primary)

    def stream_latch():
        stream = Lines(gzip.compress(b'{"n":1}\n',mtime=0),"memory",1,1,h.checkpoint)
        try:
            try:
                stream.next()
            except ValueError as error:
                need(str(error) == "complete_bounded_saved_JSON_line","first_stream_budget_failure")
            else:
                raise ValueError("missing_stream_failure")
            first = stream.report()
            h.observe("stream",first)
            for action in (stream.next,stream.finish):
                try:
                    action()
                except ValueError as error:
                    need(str(error) == "saved_stream_failed_no_retry","specific_stream_retry_rejection")
                else:
                    raise ValueError("stream_retry_was_permitted")
                need(stream.report() == first,"failed_stream_did_not_read_or_replace_primary")
            need(first["data_returned_decompressed_bytes"] == 1
                 and first["eof_probe_attempted"] is False
                 and first["eof_probe_returned_bytes"] == 0,"bounded_failed_stream_bytes")
            return first
        finally:
            stream.close()
    h.case("I18_failed_stream_is_latched",stream_latch)
