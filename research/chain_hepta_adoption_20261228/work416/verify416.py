"""Offline comparison of the recorded P414 transfer with the frozen P413 Rust input."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import zlib

INDEX = "bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785"
STRIPE = "95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9"
READER = "26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d"
TARGET = "af1f3d53f387eeeee6b6d0b2e2dd3140c440a751f722232cbc5875f5b34b6371"
COLD = "fc4751f56bff4778ced2cb6a8831cd0da8ef2fbc87ac2a19b68a7a93a1eb7e77"
END = [462, 924, 1383, 1772, 2090, 2899]
CALLS = [{"A":3, "B":5, "C":6}, {"A":8, "C":8}, {"B":16, "C":16}, {"A":32, "B":32}]


def ck(value, name):
    if not value:
        raise ValueError(name)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def stat(blob):
    return dict(bytes=len(blob), sha256=sha(blob))


def load(path, pin):
    raw = path.read_bytes()
    ck(sha(raw) == pin, path.name)
    return raw


def rebuild(rows, directory):
    # Independently reconstruct each two-share stripe. Check all three share identities.
    packed = bytearray()
    total = 0
    complete = []
    for j, (end, selected) in enumerate(zip(END, rows)):
        ck(len(selected) == 2, "two observed shares per stripe")
        lo = len(packed)
        values = list(selected.values())
        missing, = set("ABC") - set(selected)
        selected[missing] = bytes(a ^ b for a,b in zip(*values))
        total += len(values[0]) * 2
        for k, who in enumerate("ABC"):
            address = 52+32*(j*3+k)
            ck(hashlib.sha256(selected[who]).digest() == directory[address:address+32], "share pin")
        joined = selected["A"] + selected["B"]
        ck(joined[end-lo:] == bytes((end-lo)%2), "canonical alignment")
        packed += joined[:end-lo]
        complete.append(selected)
    ck(total == 2902 and len(packed) == 2899, "three bytes padding")
    return bytes(packed), complete


def fixed_gzip(data):
    # CPython 3.12 gzip.compress(..., mtime=0), explicit Unix header.
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    block = c.compress(data) + c.flush()
    return bytes.fromhex("1f8b0800000000000203") + block + struct.pack("<II", zlib.crc32(data), len(data))


def compare(host, prior, p398):
    root = host/"responses"
    directory = load(root/"index.bin", INDEX)
    ck(len(directory) == 628 and struct.unpack_from(">4sHBB", directory) == (b"HSD2", 2899, 6, 60),
       "HSD2 parallel directory")
    ck(list(struct.unpack_from(">6H", directory, 40)) == END, "frame boundaries")
    load(host/"stripe412.py", STRIPE)
    load(host/"reader408.py", READER)
    load(prior/"assemble413.py", "47b49d65d14e37b4e662bc505278c428acef9d6737a02647a30603661ee0e941")
    p413 = runpy.run_path(str(prior/"assemble413.py"))
    first = json.loads(load(prior/"projection413.json", "9c770ecf4d70286af40f781735a6a1f75ffcc294a1a8d8e39720e0040de29d76"))
    ck(first["object"] == directory[8:40].hex(), "same approved HRS1 object")
    pins = json.loads(load(p398/"cold398.json", COLD))
    pin = load(p398/"owner396.pin", "818ae4785ba16e8dc5079cedd4154f1684889b88e727a0c1742b8c4f98cbdf8b")
    ref = pins["control"]
    ck(ref == pins["resumed"] == first["frames"], "same checkpoint identities")
    report = json.loads((root/"run414.json").read_bytes())
    receiver = runpy.run_path(str(host/"stripe412.py"))["Receiver"](directory, INDEX)
    Reader = runpy.run_path(str(host/"reader408.py"))["Reader"]
    reader = Reader.from_receiver(receiver, 2899, first["object"], pin, [k["checkpoint"] for k in ref])
    observations, frames, roles, rows = [], [], {}, [{} for _ in range(6)]
    for seq, calls in enumerate(CALLS, 1):
        for name, mask in calls.items():
            title = str(seq)+name
            query = (root/(title+".req")).read_bytes()
            reply = (root/(title+".reply")).read_bytes()
            data = json.loads((root/(title+".json")).read_bytes())
            entry, stats = data["provider"], data["reply"]
            ck((entry["sequence"], entry["role"], entry["module"], entry["query"]) ==
               (seq, name, STRIPE, sha(query)), "provider identity")
            ck(query == struct.pack(">4s32scI", b"HSQ2", bytes.fromhex(INDEX), name.encode(), mask), "request")
            ck(reply[:41] == b"HSR2" + query[4:] and reply == base64.b64decode(data["encoded"], validate=True),
               "response bytes")
            ck(stats["request"] == stat(query) and stats["response"] == stat(reply) and stats["mask"] == mask,
               "reported response")
            ck(roles.setdefault(name, entry["package"]) == entry["package"] == stats["package"]["sha256"], "role")
            at = 41
            for j, end in enumerate(END):
                if not mask & (1 << j):
                    continue
                width = (end-([0]+END)[j]+1)//2
                ck(name not in rows[j], "no repeat")
                rows[j][name] = reply[at:at+width]
                at += width
            ck(at == len(reply), "share bytes")
            receiver.accept(reply, query)
            observations.append(dict(role=title, mask=mask, request=stat(query), response=stat(reply)))
        frame = reader.switch(seq)
        old, event = ref[seq-1], report["steps"][seq-1]
        ck(receiver.ledger == event["cumulative"] and frame.read_bytes == event["read"], "incremental ledger")
        ck(sha(frame.frame) == old["checkpoint"] == event["frame"], "same transferred checkpoint")
        ck(frame.frame[-32:].hex() == old["checkpoint_id"], "inner identifier")
        ck(sha(frame.hidden) == old["hidden"] == event["hidden"] and
           sha(frame.visible) == old["visible"] == event["visible"], "all numerical references")
        frames.append(frame.frame)
    blob, expanded = rebuild(rows, directory)
    ck(receiver.full() == blob and reader.verify_all() == sha(blob) == report["archive"], "independent object")
    for name, package in roles.items():
        head = b"HSP2" + bytes.fromhex(INDEX) + name.encode() + directory[6:8] + directory[40:52]
        ck(sha(head+b"".join(parts[name] for parts in expanded)) == package, "provider package reconstructed")
    ck(receiver.ledger == report["ledger"] and report["directory_bytes"] == len(directory), "ledger")
    packet = pin + blob[10:906]
    ck(stat(blob[10:906]) == first["hrq"], "HRQ1")
    for keys, wire in zip(ref, frames):
        packet += b"".join(bytes.fromhex(keys[k]) for k in ("checkpoint", "checkpoint_id", "hidden", "visible"))
        packet += wire
    tick = p413["tick"](frames[-1])
    packet += tick
    reference = load(prior/"packet413.gz", "380bed78e8a35ff75a8915fc188402c329f5417f3b1f643d004f78bd2280e983")
    ck(packet == gzip.decompress(reference) and sha(packet) == TARGET, "every Rust input byte")
    ck(fixed_gzip(packet) == reference, "deterministic compressed projection")
    _, fifth = p413["fifth"](frames[-1], tick, p413["rates"](blob[10:906], pin))
    ck(fifth == first["reference5"], "same independent mathematical target")
    direct = 2440+first["ledger"]["wire_B"]
    compact = len(directory)+receiver.ledger["wire_B"]
    return dict(response_records=observations, independent_role_sha256=roles, index=stat(directory),
        object=stat(blob), first_index=first["index"], shares_received=12, shares_derived=6,
        ledger=receiver.ledger, charged_index_plus_frames=[direct, compact], saved_B=direct-compact,
        packet_bytes_equal=len(packet), packet=stat(packet), compressed_bytes_equal=len(reference),
        compressed=stat(reference), matched_frames=len(frames), reused_kernel_input=True,
        arithmetic_target=fifth["bytes"], additional_native_runs=0)


if __name__ == "__main__":
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
