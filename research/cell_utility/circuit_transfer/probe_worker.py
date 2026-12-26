"""Independent public probe labels. The standalone program uses the unmodified device arithmetic."""
from base64 import b64decode, b64encode
import json
import struct
from time import process_time_ns

from device_math import check, decode, identifier, moments, solve

PROFILE = "hepta-public-votes-v1"
TASKS = {"airline": 15, "retail": 16, "mms_issue": 14, "mobile_data_issue": 14, "service_issue": 14}


def compact(labels):
    check(all(type(v) is int and 0 <= v < 16 for v in labels), "indices")
    raw = bytes(labels[k] | ((labels[k+1] if k+1 < len(labels) else 0) << 4)
                for k in range(0, len(labels), 2))
    return b64encode(raw).decode("ascii")


def expand(body, n, classes):
    data = b64decode(body, validate=True)
    check(len(data) == (n+1)//2 and (not n % 2 or data[-1] < 16), "packed length")
    out = [(data[j//2] >> (4*(j % 2))) & 15 for j in range(n)]
    check(all(v < classes for v in out), "action")
    return out


def ask(raw, queries, classes):
    # Keep the old worker's 16-class interface. Dummy columns never participate in prediction.
    check(2 <= classes <= 16 and all(x < classes for x in raw[8::9]), "target domain")
    check(0 < len(queries) <= 8*65535 and not len(queries) % 8, "probes")
    counts = moments(raw, 16)
    exact = solve(counts, 16)
    model = decode(exact["model"], 65*16*4)
    weights = list(struct.iter_unpack("<16i", model))
    check(len(weights) == 65 and not any(any(row[classes:]) for row in weights), "auxiliary columns")
    out = []
    for bits, in struct.iter_unpack("<Q", queries):
        values = list(weights[-1][:classes])
        while bits:
            row = weights[(bits & -bits).bit_length()-1]
            for j in range(classes):
                values[j] += row[j]
            bits &= bits-1
        out.append(values.index(max(values)))
    return compact(out)


def reply(blob):
    payload = json.loads(b64decode(blob, validate=True))
    check(payload["version"] == PROFILE and payload["role"] in range(4)
          and set(payload["work"]) == set(TASKS), "profile")
    start = process_time_ns()
    labels = {}
    for task, c in TASKS.items():
        record = payload["work"][task]
        labels[task] = ask(decode(record["own"], 9*65535), decode(record["public"], 8*65535), c)
    elapsed = process_time_ns()-start
    return json.dumps(dict(role=payload["role"], input=identifier(payload), data=labels, cpu_ns=elapsed),
                      sort_keys=True, separators=(",", ":"))
