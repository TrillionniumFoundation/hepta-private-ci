"""Extract the pinned record method for synthetic transport/FS admission cases only."""
import ast
import base64
import csv
import hashlib
import io
import json
import re
import struct
from types import MethodType, SimpleNamespace
import zlib


def functions(text, names, scope):
    tree = ast.parse(text)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != names:
        raise ValueError("fixed_official_record_functions")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "pinned-official-record-functions", "exec"), scope)


def record_fixture(helper, fs, raw, official, source, fault=""):
    tree = ast.parse(source)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OfficialWheels")
    selected = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "record"]
    if len(selected) != 1:
        raise ValueError("fixed_official_record_method")
    scope = {"base64": base64, "csv": csv, "hashlib": hashlib, "io": io, "json": json, "re": re,
        "struct": struct, "zlib": zlib, "time": fs.clock, "PurePosixPath": __import__("pathlib").PurePosixPath,
        "TAIL": 8 << 20, "RECORD_CAP": 4 << 20, "WHEEL_CAP": 1 << 30,
        "CUDA_REFERENCE_NAME": helper.NAME, "CUDA_REFERENCE_VERSION": helper.VERSION,
        "CUDA_REFERENCE_IDENTITY": helper.IDENTITY, "prepare_reference": helper.prepare_reference}
    functions(source, {"require", "normalized", "top_level_dist_info", "extract_record", "parse_record"}, scope)
    exec(compile(ast.Module(body=selected, type_ignores=[]), "pinned-official-record-method", "exec"), scope)
    value = SimpleNamespace()
    value.record = MethodType(scope["record"], value)
    value.output, value.deadline = fs.path("/owned/qualification/official_wheels"), 1.0
    value.cache, value.protected_reference_attempts = {}, []
    value.retained_record_bytes = value.retained_reference_bytes = 0
    value.events, value.requests, value.response_close_attempts = [], [], 0
    value.select = lambda dist: dict(official["receipt"])
    def emit(event):
        value.events.append(event)
        if fault == "emit_and_response" and event["event"] == "official_wheel_verification_failed":
            raise OSError("fixture_emit_error")
    value.emit = emit
    class Response:
        def close(self):
            value.response_close_attempts += 1
            if fault == "emit_and_response":
                raise OSError("fixture_response_close_error")
    response = Response()
    def opened(url, maximum):
        row = {"url": url, "body_bytes": 0, "synthetic": True}
        value.requests.append(row)
        return response, len(raw), row
    def body_stream(response, size, row):
        for start in range(0, len(raw), 1 << 20):
            block = raw[start:start + (1 << 20)]
            row["body_bytes"] += len(block)
            yield block
    value._open, value._body = opened, body_stream
    value._verified_window = lambda *args: (_ for _ in ()).throw(ValueError("fixture_no_window_fetch"))
    return value, SimpleNamespace(metadata={"Name": helper.NAME}, version=helper.VERSION)
