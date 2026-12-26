"""Generate public replay requests for four roles and verify the returned labels."""
from base64 import b64encode
from pathlib import Path
import json
import struct
import sys

import numpy as np

import device_math as dm
from fleet_frames import projection, check_answer
from probe_worker import PROFILE, TASKS, expand
from teachers import HERE, NAMES, prepare, require, summarize, weights
from tele_data import TOPICS, archive, partition


def studies(folder, tele):
    out = {domain: prepare(folder, domain) for domain in dm.DOMAINS}
    records = archive(tele)
    out.update({key: partition(records, key) for key in TOPICS})
    require({k: v.actions for k, v in out.items()} == TASKS, "domain contract")
    return out


def public_panel(study):
    # Public calibration *features* only. Per-source masks index the combined stateless batch.
    sets = [set(s.x for s in study.collect(n, 1)) for n in NAMES]
    bank = sorted(set.union(*sets))
    xs = np.array([(*s, 1) for s in bank], np.int64)
    take = [np.array([j for j, x in enumerate(bank) if x in group]) for group in sets]
    require(all(len(k) > 0 for k in take) and np.isin(xs, (0, 1)).all(), "unlabeled public panel")
    block = b"".join(struct.pack("<Q", sum(v << j for j, v in enumerate(x))) for x in bank)
    return xs, take, dm.encode(block)


def plan(material):
    probes = {k: public_panel(v) for k, v in material.items()}
    documents = []
    for i, name in enumerate(NAMES):
        jobs = {k: dict(own=projection(study, name), public=probes[k][2])
                for k, study in material.items()}
        documents.append(dict(role=i, version=PROFILE, work=jobs))
    return probes, documents


def program(request):
    math = (HERE/"device_math.py").read_bytes()
    worker = (HERE/"probe_worker.py").read_bytes()
    imports = b"from device_math import check, decode, identifier, moments, solve"
    require(worker.count(imports) == 1, "portable import")
    script = math+b"\n"+worker.replace(imports, b"")+b"\nprint(reply('"+b64encode(dm.canonical(request))+b"'))\n"
    require(len(script) < 1024*1024, "stdin")
    return script


def verify(study, xs, index, returned):
    expected = weights(summarize(study.collect(NAMES[index], 0, True), study.actions))
    offline = (xs@expected).argmax(1)
    if returned is None:
        return offline
    received = np.array(expand(returned, len(xs), study.actions), dtype=np.int64)
    require(np.array_equal(received, offline), "reply mismatch")
    return received


def responses(data, probes, jobs, directory):
    replies = []
    for i, req in enumerate(jobs):
        answer = None
        if directory:
            base = directory/("vote"+str(i))
            require(base.with_suffix(".py").read_bytes() == program(req), "input drift")
            answer = check_answer(req, json.loads(base.with_suffix(".json").read_bytes()))
            require(set(answer) == set(TASKS), "response coverage")
        replies.append({key: verify(study, probes[key][0], i, None if answer is None else answer[key])
                        for key, study in data.items()})
    return replies


if __name__ == "__main__":
    tau, tele, destination = map(Path, sys.argv[1:])
    destination.mkdir(parents=True, exist_ok=True)
    panels, requests = plan(studies(tau, tele))
    print({k: len(p[0]) for k, p in panels.items()})
    for req in requests:
        script = program(req)
        with (destination/("vote%d.py" % req["role"])).open("xb") as f:
            f.write(script)
        print(req["role"], len(script))
