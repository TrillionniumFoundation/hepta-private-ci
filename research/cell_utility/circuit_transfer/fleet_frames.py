"""Prepare, route and verify only the pinned simulation inputs. Never choose a host automatically."""
from base64 import b64encode
import json
from pathlib import Path
import struct
import sys

import numpy as np

import device_math as dm
from teachers import HERE, NAMES, prepare, require, summarize


def script(payload):
    worker = (HERE/"device_math.py").read_bytes()
    line = b"\nprint(execute('"+b64encode(dm.canonical(payload))+b"'))\n"
    require(len(worker)+len(line) < 1024*1024, "script length")
    return worker+line


def projection(study, name):
    out = bytearray()
    labels = study.collect(name, 0, True)
    for s in labels:
        require(len(s.x) == 64 and set(s.x) <= {0, 1} and s.teacher == name, "feature")
        mask = sum(v << j for j, v in enumerate(s.x))
        out.extend(struct.pack("<QB", mask, s.y))
    return dm.encode(out)


def proposals(folder):
    rows = [{} for _ in NAMES]
    for domain in dm.DOMAINS:
        study = prepare(folder, domain)
        for role, name in enumerate(NAMES):
            rows[role][domain] = projection(study, name)
    return [dict(version=dm.VERSION, mode="summarize", role=i, rows=row) for i, row in enumerate(rows)]


def check_answer(request, answer):
    require(set(answer) == {"input", "role", "data", "cpu_ns"} and answer["input"] == dm.identifier(request)
            and answer["role"] == request["role"] and type(answer["cpu_ns"]) is int
            and answer["cpu_ns"] > 0, "receipt")
    return answer["data"]


def requests(leaves):
    out = []
    for role in range(len(NAMES)):
        tasks = []
        for held in range(len(NAMES)):
            if role not in ((held+1) % 4, (held+2) % 4):
                continue
            for domain in dm.DOMAINS:
                parts = [leaves[t][domain] for t in range(len(NAMES)) if t != held]
                tasks.append(dict(domain=domain, held=held, drop=(held+3) % 4, parts=parts))
        out.append(dict(version=dm.VERSION, mode="aggregate", role=role, tasks=tasks))
    return out


def save(directory, name, requests):
    for index, request in enumerate(requests):
        payload = script(request)
        p = directory/(name+str(index)+".py")
        with p.open("xb") as f:
            f.write(payload)
        print(name, index, len(payload), dm.identifier(request))


def read(directory, name, requests):
    result = []
    for i, request in enumerate(requests):
        prefix = directory/(name+str(i))
        require(prefix.with_suffix(".py").read_bytes() == script(request), "changed job")
        answer = json.loads(prefix.with_suffix(".json").read_bytes())
        result.append(check_answer(request, answer))
    return result


def check_leaves(folder, values):
    for domain, c in dm.DOMAINS.items():
        study = prepare(folder, domain)
        for role, name in enumerate(NAMES):
            part = values[role][domain]
            require(part["source"] == role, "different source")
            raw = dm.unpack(part, c)
            base = summarize(study.collect(name, 0, True), c)
            require(np.array_equal(raw, np.column_stack((base.g, base.h))), "moment mismatch")


def main(folder, directory, stage):
    directory.mkdir(parents=True, exist_ok=True)
    pending = proposals(folder)
    if stage == "first":
        save(directory, "leaf", pending)
        return
    require(stage == "second", "stage")
    leaves = read(directory, "leaf", pending)
    check_leaves(folder, leaves)
    save(directory, "root", requests(leaves))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
