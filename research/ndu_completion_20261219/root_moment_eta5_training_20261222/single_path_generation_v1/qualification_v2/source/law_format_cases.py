"""Four fixed NPZ boundary examples for the new snapshot layout; no model or real data."""
import io
import math
import struct
import zipfile
import law_snapshot_decode as d

NAMES = ("complete_14_member_C_snapshot", "fortran_snapshot_rejected",
         "short_snapshot_member_rejected", "wrong_snapshot_dtype_rejected")


def artifact(change=None):
    ids = struct.pack("<1078q", *range(1078))
    labels = bytes(1078 * 8)
    output, constructed = io.BytesIO(), 0
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, shape in d.SHAPES.items():
            if name == "id":
                payload = ids
            elif name == "label":
                payload = labels
            elif name == "leaf_cost":
                payload = struct.pack("<320d", *map(float, d.COSTS))
            else:
                payload = bytes(8 * math.prod(shape))
            dtype = "<f4" if change == "dtype" and name == "p0" else d.DTYPES[name]
            header = repr(dict(descr=dtype, fortran_order=(change == "fortran" and name == "at"),
                               shape=shape)).encode("latin1")
            header += b" " * ((15 - (10 + len(header)) % 16) % 16) + b"\n"
            if change == "short" and name == "leaf_mass":
                payload = payload[:-8]
            raw = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload
            constructed += len(raw)
            assert constructed <= 20 << 20
            archive.writestr(name + ".npy", raw)
    raw = output.getvalue()
    assert len(raw) <= d.FILE_CAP
    return raw, ids, labels, constructed


def run_format_cases():
    reports = []
    for index, change in enumerate((None, "fortran", "short", "dtype")):
        raw, ids, labels, constructed = artifact(change)
        work = d.new_decode_work()
        expected = (None, "exact_C_snapshot_layout", "exact_snapshot_payload_length",
                    "exact_C_snapshot_layout")[index]
        try:
            decoded = d.decode_snapshot(raw, ids, labels, work)
        except ValueError as error:
            assert expected is not None and str(error) == expected
            assert work["first_error"]["message"] == expected and not work["archives"][0]["complete"]
        else:
            assert expected is None and set(decoded) == set(d.SHAPES)
            assert work["member_count"] == 14 and work["archives"][0]["complete"]
            assert work["member_reserved"] == work["member_returned"] == constructed
            row = d.row_payload(decoded, 0, bytes(1078 * 32), bytes(1078 * 8), work)
            assert sum(map(len, row.values())) == 17400
            assert work["row_copy_reserved"] == work["row_copy_returned"] == 17400
        reports.append(dict(name=NAMES[index], expected_rejection=expected,
                            constructed_member_bytes=constructed, archive_bytes=len(raw), work=work))
    return dict(schema="hepta.internal-law.snapshot-format-cases.v1", names=NAMES,
                passed=True, reports=reports, model_calls=0, exp_calls=0, log_calls=0)
