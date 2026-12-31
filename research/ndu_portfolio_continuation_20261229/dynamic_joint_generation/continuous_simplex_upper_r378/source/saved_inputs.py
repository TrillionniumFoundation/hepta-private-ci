"""Read and bind the original saved experiment; never import its Python source."""
import hashlib
import io
import json
import os
import stat
import zipfile
from fractions import Fraction as Q
from fixed_spec import (ARCHIVE_PIN, ROWS_PIN, RESULT_PIN, ORIGINAL_SOURCES,
                        PROFILE, LABELS, label_index)

def identity(data):
    return {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}

def checked_bytes(data, pin, scope):
    actual = identity(data)
    if (actual["bytes"], actual["sha256"]) != tuple(pin):
        raise ValueError("saved identity mismatch: "+scope)
    return actual

def read_regular(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > maximum:
            raise ValueError("bounded single-link regular file required")
        chunks = []
        total = 0
        while True:
            part = os.read(fd, min(1 << 20, maximum+1-total))
            if not part:
                break
            chunks.append(part)
            total += len(part)
            if total > maximum:
                raise ValueError("file byte bound")
        data = b"".join(chunks)
        after = os.fstat(fd)
        if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) != (
                after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError("input changed during read")
        return data
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as close_error:
            if primary is None:
                raise
            primary.add_note("additional close failure: "+repr(close_error))

def rational(value):
    if type(value) is not str or len(value) > 512:
        raise ValueError("canonical saved rational string required")
    q = Q(value)
    if str(q) != value or max(abs(q.numerator).bit_length(),q.denominator.bit_length()) > 256:
        raise ValueError("saved rational encoding or bit bound")
    return q

def interval(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("saved interval shape")
    lo, hi = map(rational,value)
    if not -1 <= lo <= hi <= 0:
        raise ValueError("saved value outside original common box")
    return (lo,hi)

def state_key(value):
    if type(value) is not list or len(value) != 4 or value[0] != 0:
        raise ValueError("saved state shape/context")
    bits,b,n = value[1:]
    if type(bits) is not list or tuple(bits) not in LABELS:
        raise ValueError("saved progress label")
    if type(b) is not int or type(n) is not int or not 0 <= b <= 2 or not 0 <= n <= 2:
        raise ValueError("saved physical budget/clock")
    return (tuple(bits),b,n)

def load_original(path):
    data = read_regular(path, ARCHIVE_PIN[0])
    archive_pin = checked_bytes(data,ARCHIVE_PIN,"original archive")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [x.filename for x in z.infolist()]
        if len(names) != 31 or len(set(names)) != 31:
            raise ValueError("original archive member set")
        if any(name.startswith("/") or ".." in name.split("/") for name in names):
            raise ValueError("unsafe archive name")
        def member(name,pin):
            info = z.getinfo(name)
            if info.file_size != pin[0] or info.flag_bits & 1:
                raise ValueError("original member length/encryption")
            b = z.read(info)
            checked_bytes(b,pin,name)
            return b
        rows_raw = member("result/ROWS.part000.jsonl",ROWS_PIN)
        result_raw = member("result/RESULT.json",RESULT_PIN)
        source_pins = {}
        for name,pin in ORIGINAL_SOURCES.items():
            source_pins[name] = checked_bytes(member("source/"+name,pin),pin,name)
    result = json.loads(result_raw)
    if result.get("status") != "COMPLETE_FINITE_REFERENCE" or result.get("primary_failure") is not None:
        raise ValueError("original result not successful")
    if result.get("cases_started") != 2 or result.get("cases_completed") != 2:
        raise ValueError("original case completion")
    if result.get("cleanup_failures") != [] or result.get("source_before") != result.get("source_after"):
        raise ValueError("original cleanup/source identity")
    for name,pin in source_pins.items():
        if result["source_before"].get(name) != pin:
            raise ValueError("original source-to-result join")
    if result.get("native_decoder_calls") != 0 or result.get("neural_forward_calls") != 0 or result.get("training_calls") != 0:
        raise ValueError("original reference scope")
    originals = result.get("cases")
    if type(originals) is not list or [x.get("case") for x in originals] != [
            "direct_stop","two_tick_joint_feedback"]:
        raise ValueError("original ordered cases")
    active = None
    states = {"direct_stop":{}, "two_tick_joint_feedback":{}}
    row_types = {}
    selected_rows = []
    completions = []
    for line_number,line in enumerate(rows_raw.splitlines(),1):
        row = json.loads(line)
        kind = row.get("type")
        row_types[kind] = row_types.get(kind,0)+1
        if kind == "CASE_START":
            if active is not None or row.get("case") not in states:
                raise ValueError("nested or unknown original case")
            active = row["case"]
        elif kind == "CASE_COMPLETE":
            if active != row.get("case"):
                raise ValueError("original completion case")
            expected = originals[len(completions)]
            if row["result"] != expected["result"] or row["work"] != expected["work"]:
                raise ValueError("saved completion/result join")
            completions.append(active)
            active = None
        elif kind == "PREFLIGHT":
            if active is None or row.get("profile") != PROFILE:
                raise ValueError("original preflight profile")
            if row.get("original_stage_full_box_sufficient_condition") is not True:
                raise ValueError("original common-box equivalence missing")
            if row.get("original_free_density_lower_bound") != "741/1024":
                raise ValueError("original full-box density bound")
        elif kind == "STATE":
            if active is None:
                raise ValueError("state outside original case")
            key = state_key(row["state"])
            if key in states[active]:
                raise ValueError("duplicate original state")
            for field in ("grid_value","fixed_policy_value","selected_with_optimal_continuation"):
                interval(row[field])
            if rational(row["stop"]) != -Q(4-sum(key[0]),4):
                raise ValueError("original STOP table")
            if key[1] == 0 or key[2] == 0 or sum(key[0]) == 4:
                target = rational(row["stop"])
                if interval(row["grid_value"]) != (target,target) or interval(row["fixed_policy_value"]) != (target,target):
                    raise ValueError("original analytic STOP endpoint")
            states[active][key] = row
            if active == "two_tick_joint_feedback" and (key[1],key[2]) in ((1,1),(2,2)):
                selected_rows.append({"original_line":line_number,"row":row})
    expected_types = {"REJECTION":4,"CASE_START":2,"PREFLIGHT":2,"STATE":192,
                      "CASE_COMPLETE":2,"BACKUP":316}
    if active is not None or row_types != expected_types or len(rows_raw.splitlines()) != 518:
        raise ValueError("original complete row menu")
    expected_keys = {(k,b,n) for k in LABELS for b in range(3) for n in range(3)}
    if set(states["two_tick_joint_feedback"]) != expected_keys or len(states["direct_stop"]) != 48:
        raise ValueError("original complete finite state domain")
    table = tuple(interval(states["two_tick_joint_feedback"][(k,1,1)]["grid_value"])
                  for k in LABELS)
    if table[15] != (Q(0),Q(0)):
        raise ValueError("completed continuation must be exactly zero")
    second = tuple(states["two_tick_joint_feedback"][(k,2,2)] for k in LABELS)
    initial = originals[1]["result"]
    if initial["initial_policy_interval"] != second[0]["fixed_policy_value"]:
        raise ValueError("original initial policy binding")
    return {"theta":table,"second":second,"selected_rows":selected_rows,
            "archive_identity":archive_pin,"rows_identity":identity(rows_raw),
            "result_identity":identity(result_raw),"source_identities":source_pins,
            "row_type_counts":row_types,"original_result":result,
            "original_input_bytes":len(data)}

def verify_original_unchanged(path):
    return checked_bytes(read_regular(path,ARCHIVE_PIN[0]),ARCHIVE_PIN,"original after")
