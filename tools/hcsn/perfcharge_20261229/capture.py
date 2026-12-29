"""Read-only post-check. Keep only clocks, numeric counters and fixed digests."""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib

TRIAL = "2dc22900727997967d89dcae010c09b70a6dfd0b"
DRIVER = "5e295fb77338c3b92c265b5a2971cea2e1d3ebbe586bb6981531ff3f65c879a5"
PROTOCOL = "f45b73a1a4a8684e7000eea99a98d2e519c7f1375a7ea65adc5f800e8824444d"
PROFILE = "1bf3ebfa7c3323155d36c8c6f4f58c8c2175e18cc593f4467a92a4b95ddf4af4"
NUMBERS = """lanes window_ns total_ns to_B_ns after_B_ns actor_us actor_pre_B_us actor_post_B_us
scorer_us template_builder_us template_builder_ns throttle_us memory_peak task_peak scorer_mem_peak
scorer_task_peak scorer_throttle_us driver_ns collected_lane_us builder_process_us live_B_ns
live_B2_ns live_C_ns inspection_ns""".split()
ORDER = "RTRTTRTRRT"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def wire(value):
    return (json.dumps(value,separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def body(path):
    check(path.is_file() and path.resolve()==path and path.stat().st_size <= 4<<20, "file")
    return path.read_bytes()


def get(path):
    buf = body(path)
    record = json.loads(buf)
    check(wire(record)==buf, "noncanonical")
    return record


def setup(tree, pin):
    folder = tree/"protocol"
    manifest = folder/"pin130.json"
    check(sha(body(manifest))==pin, "pin")
    info = get(manifest)
    check(info["revision"]==TRIAL and info["profile"]==PROFILE, "build")
    check(sha(wire(info["scripts"]))==PROTOCOL, "script set")
    for name,h in info["scripts"].items():
        check(sha(body(folder/name))==h, "script")
    sys.path.insert(0,str(folder))
    from prepare130 import verify_installation
    check(verify_installation("controller",None,pin)==info,"installation")
    for name in ("unit","cli","cases","junit","log"):
        check(re.fullmatch("[a-f0-9]{64}",info[name]), "identity")
    return info


def capture(tree, journal, pin, n, mode, actor, scorer):
    check(mode in ("local","link") and 1<=n<=len(ORDER) and actor != scorer, "input")
    info = setup(tree,pin)
    from review130 import examine
    from reg72_contract import ids
    from reg96_tickcheck import ORDER as stages
    rows, nonces = [], set()
    for i in range(n):
        arm = ORDER[i]
        batch = 6 if i<2 else 8
        label = mode.title()+f"Trial{i:02d}"
        expected = dict(pin=pin, mode=arm, program=info["program"], slot=i, driver=DRIVER, kind=mode)
        check(wire(get(journal/(label+".intent")))==wire(expected), "intent")
        ctl = get(journal/(label+".relay"))
        check(ctl["driver"]==DRIVER and ctl["kind"]==mode and ctl["label"]==label
              and ctl["ix"]==batch and ctl["variant"]=="RT".index(arm), "relay")
        a,b = actor/label, scorer/label
        rec = examine(ctl,a,b,pin,info["program"])
        checked = dict(rec, pin=pin, driver=DRIVER, qualification=False,
                       transport=mode, diagnostic=True)
        data = wire(checked)
        check(data==body(journal/(label+".checked")), "checked replay")
        charge = get(a/"charge.json")
        if arm=="T":
            nonce = charge["template"]["nonce"]
            check(nonce not in nonces, "batch reuse")
            nonces.add(nonce)
        # Keys in the original protocol are fixed synthetic assignments.
        clocks = []
        for key,log_hash in zip(ids(batch),rec["log_hashes"],strict=True):
            log = body(a/(key+".log"))
            check(sha(log)==log_hash, "log")
            ticks = [s.split() for s in log.decode().splitlines() if s.startswith("ACCOUNT ")]
            check([v[1] for v in ticks]==stages, "trajectory")
            clocks.append([[int(x) for x in values[2:]] for values in ticks])
        process = charge["process"]
        phase = [process["phases"][key][0] for key in ("B","B2","C")]
        check(all(type(x) is int and x>=0 for seq in phase for x in seq), "phase")
        costs = {k:rec[k] for k in NUMBERS}
        check(all(type(x) is int and x>=0 for x in costs.values()), "counter")
        rows.append(dict(slot=i, arm=arm, clocks=clocks, live_ns=phase, costs=costs,
                         replay_sha=sha(data), mutations=len(set(rec["refused"]))))
    return dict(qualification=False, mode=mode, pin=pin, driver=DRIVER, trial=TRIAL,
                build={k:info[k] for k in ("cli","unit","cases","junit","log","profile")},
                protocol=PROTOCOL, rows=rows)


def compress(report):
    b = wire(report)
    return sha(b)+" "+base64.b64encode(zlib.compress(b,9)).decode()


def unpack(raw):
    h,enc = raw.split()
    buf = zlib.decompress(base64.b64decode(enc,validate=True))
    check(sha(buf)==h and len(buf)<1<<20, "digest or length")
    return json.loads(buf)


if __name__ == "__main__":
    _, tree, journal, pin, count, *paths = sys.argv
    root, journal = [Path(x).resolve(strict=True) for x in (tree,journal)]
    if paths:
        a,b = [Path(x).resolve(strict=True) for x in paths]
        kind = "link"
    else:
        a,b = journal/"actor", journal/"scorer"
        kind = "local"
    print(compress(capture(root,journal,pin,int(count),kind,a,b)))
