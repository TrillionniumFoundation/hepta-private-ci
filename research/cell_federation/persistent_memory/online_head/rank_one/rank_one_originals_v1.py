"""Read original rank-one evidence; never invokes a solver, model or test."""
import hashlib
import json
from pathlib import Path
import re
import stat
import struct

Q = 4096
K = 4

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_regular(path):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "single-link regular original required: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(before) == fields(after), "original changed while reading")
    return raw

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate original JSON key")
        result[key] = value
    return result

def bad_constant(value):
    raise ValueError("nonfinite original JSON constant: " + value)

def json_value(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)

def integer_string(value, positive=False):
    need(type(value) is str and re.fullmatch(r"0|[1-9][0-9]*", value) is not None,
         "unsigned decimal original string required")
    result = int(value)
    need(not positive or result > 0, "positive measured duration required")
    return result

def digest(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
         "canonical original digest required")
    return value

def inventory_originals(root):
    root = Path(root)
    need(root.is_absolute(), "absolute original root required")
    result = {"root":str(root), "exists":root.exists(), "files":[],
              "reconstructed_or_reexecuted":False}
    if not root.exists():
        return result
    need(not root.is_symlink() and root.is_dir(), "original root is not a directory")
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "symlink in original tree")
        if path.is_dir():
            continue
        raw = read_regular(path)
        result["files"].append({"path":str(path.relative_to(root)),
                                "bytes":len(raw), "sha256":sha(raw)})
    return result

def read_journal(path):
    raw = read_regular(path)
    need(raw and raw.endswith(b"\n"), "journal missing complete LF tail")
    rows, previous = [], -1
    for sequence, line in enumerate(raw.splitlines(keepends=True)):
        need(line.endswith(b"\n") and b"\r" not in line, "journal framing differs")
        value = json_value(line)
        need(type(value) is dict and set(value) == {"sequence","stage","elapsed_wall_ns","actual"},
             "journal field set differs")
        need(type(value["sequence"]) is int and value["sequence"] == sequence,
             "journal sequence differs")
        clock = integer_string(value["elapsed_wall_ns"])
        need(clock >= previous, "journal elapsed time moved backwards")
        previous = clock
        need(type(value["stage"]) is str and type(value["actual"]) is dict,
             "journal event type differs")
        rows.append(value)
    return rows, {"path":str(path), "bytes":len(raw), "sha256":sha(raw),
                  "records":len(rows), "last_record_elapsed_wall_ns":previous}

def nearest(num, den):
    need(type(num) is int and type(den) is int and den > 0, "oracle integer domain")
    magnitude, rem = divmod(abs(num), den)
    need(2 * rem != den, "registered basis oracle has no half tie")
    result = magnitude + (2 * rem > den)
    return -result if num < 0 else result

def expected_head(h, prefix):
    words = [0] * ((h+1)*K)
    for output in range(K):
        total = sum(12 if (j+output) % 2 == 0 else -12 for j in range(prefix))
        den = prefix + 2
        for j in range(prefix):
            target = 12 if (j+output) % 2 == 0 else -12
            words[j*K+output] = nearest(target*den-total, 2*den)
        words[h*K+output] = nearest(total, den)
    return words

def expected_predictions(head, h, prefix):
    return [[Q*(head[j*K+o]+head[h*K+o]) for o in range(K)]
            for j in range(prefix)] + [[Q*head[h*K+o] for o in range(K)]]

def objective(head, h, prefix):
    data = sum((Q*(head[j*K+o]+head[h*K+o])
                - (12*Q if (j+o) % 2 == 0 else -12*Q))**2
               for j in range(prefix) for o in range(K))
    regularizer = Q*Q*sum(word*word for word in head)
    return data, regularizer, prefix*K*(12*Q)**2

def read_artifact(path, record, h, prefix, step):
    raw = read_regular(path)
    need(record["persisted"] is True and record["path"] == str(path)
         and record["prefix"] == prefix and record["bytes"] == len(raw),
         "candidate original record differs")
    need(sha(raw) == digest(record["artifact_digest"]) == digest(step["candidate"]),
         "original candidate digest differs")
    need(len(raw) >= 24 and raw[:8] == b"HMCELL3\0", "full HMCELL3 header required")
    version, inputs, hidden, outputs, scale, count = struct.unpack("<HHHHII", raw[8:24])
    need((version,inputs,hidden,outputs,scale,count) ==
         (1,h,h,K,Q,(h+1)*(h+K)), "artifact dimensions or parameter count differ")
    need(len(raw) == 24+2*count, "artifact byte length differs")
    words = list(struct.unpack("<" + "h"*count, raw[24:]))
    first = [Q if j == k else 0 for j in range(h+1) for k in range(h)]
    need(words[:(h+1)*h] == first, "identity first layer differs")
    head = words[(h+1)*h:]
    need(head == expected_head(h,prefix) == step["head_words"],
         "independent rational head oracle differs")
    predictions = expected_predictions(head,h,prefix)
    need(step["predictions_q24"] == predictions, "independent integer predictions differ")
    data, regularizer, anchor = objective(head,h,prefix)
    need(integer_string(step["candidate_data_objective"]) == data
         and integer_string(step["candidate_anchor_objective"]) == regularizer
         and integer_string(step["candidate_objective"]) == data+regularizer
         and integer_string(step["anchor_objective"]) == anchor
         and data+regularizer < anchor, "exact original quadratic objectives differ")
    need(step["owner_adoptions"] == 0, "paired basis workload must not adopt")
    return raw, predictions
