"""Reassemble P410 replies and P398 identities. Separate exact Python reference for step 5."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import base64
import gzip
import json
import runpy
import sys

S = 1 << 102
U = 1 << 48
Q = 1 << 24
W = 256
INDEX = "2a4001310e1b9142a3909e68f9a026832496e012b7af63cb72e0df473431791a"
MODULE = "892787e5ce2a32cb11002dd0e5aba465fd02ae8fbb985d59e517b81ea9878776"
DOMAIN = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"


def ck(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return sha256(b).hexdigest()


def stat(b):
    return dict(bytes=len(b), sha256=sha(b))


def pinned(p, h):
    data = p.read_bytes()
    ck(sha(data) == h, p.name)
    return data


def rates(hrq, pin):
    # This fixture uses mode 5. Expand using explicit bit strings independently of P408.
    ck(hrq[:6] == b"HRQ1\x05\xff" and hrq[110:142] == pin, "HRQ1 geometric")
    table = []
    offset = 142
    while offset < len(hrq):
        n, w = hrq[offset]+1, hrq[offset+1]
        offset += 2
        length = (n*w+7)//8
        bits = "".join(format(x, "08b") for x in hrq[offset:offset+length])
        offset += length
        pos = len(bits)-n*w
        ck(pos >= 0 and "1" not in bits[:pos], "padded words")
        for _ in range(n):
            z = int(bits[pos:pos+w] or "0", 2)
            pos += w
            pred = table[-1] if table else 0
            if len(table) > 1 and table[-2]:
                pred = min(2**128-1, pred**2//table[-2])
            table.append(pred + (z//2 if z%2 == 0 else -(z+1)//2))
    raw = b"".join(x.to_bytes(16, "big") for x in table)
    ck(offset == len(hrq) and len(table) == W, "256 rates")
    ck(sha256(DOMAIN + hrq[6:110] + pack(">Q", len(table)) + raw).digest() == pin,
       "independent identity")
    return table


def at(a, d, r, dt):
    if dt == 0:
        return a
    if r*dt > 64*S:
        return d*U
    power = min(i for i in range(9) if r*dt <= (S//4)*(2**i))
    z = round(Fraction(r*dt, 2**power))
    factor = S
    for k in reversed(range(1, 21)):
        factor = S-round(Fraction(factor*z, S*k))
    for _ in range(power):
        factor = round(Fraction(factor*factor, S))
    return d*U+round(Fraction((a-d*U)*factor, S))


def tick(frame):
    # Fixed before the native run. Every third coordinate changes to a signed quarter.
    raw = bytearray()
    for j in range(W):
        old, = unpack_from(">i", frame, 285+26*j+18)
        drive = old if j%3 else (-Q//4 if j%2 else Q//4)
        prediction = (j%5-2)*(Q//4)
        raw.extend(pack(">ii", drive, prediction))
    clock = pack(">QQ", 5, 97)
    return (clock + sha256(b"synthetic-ndu-413"+clock).digest()
            + sha256(b"input-413"+clock+raw).digest() + raw)


def fifth(frame, call, table):
    seq, now = unpack_from(">QQ", call)
    prior, = unpack_from(">Q", frame, 269)
    head = frame[:69]+frame[-32:]+frame[101:197]+call[16:80]+pack(">QQQ", seq, now, W)
    ck(prior == 65 and (seq, now) == (5, 97) and len(head) == 285, "clock")
    rows, hidden, shown = bytearray(), bytearray(), bytearray()
    active = error = changed = predicted_changes = 0
    for i, rate in enumerate(table):
        off = 285+26*i
        anchor = int.from_bytes(frame[off:off+10], "big", signed=True)
        started, old, y0 = unpack_from(">Qii", frame, off+10)
        drive, pred = unpack_from(">ii", call, 80+i*8)
        predicted_changes += int(y0 != pred)
        if old != drive:
            changed += 1
            anchor = at(anchor, old, rate, prior-started)
            started = prior
        value = at(anchor, drive, rate, now-started)
        visible = round(Fraction(value, U))
        active += int(visible > 0)
        error += abs(visible-pred)
        rows += anchor.to_bytes(10, "big", signed=True) + pack(">Qii", started, drive, pred)
        hidden += value.to_bytes(16, "big", signed=True)
        shown += pack(">q", visible)
    frame5 = head + rows
    frame5 += sha256(frame5).digest()
    output = frame5 + hidden + shown + pack(">Iq", active*10**6//W, error//W)
    ref = dict(sequence=seq, micros=now, checkpoint=sha(frame5), checkpoint_id=frame5[-32:].hex(),
               predecessor=frame[-32:].hex(), rows=sha(rows), hidden=sha(hidden), visible=sha(shown),
               active_fraction_ppm=active*10**6//W, prediction_error_q24=error//W,
               changed_drives=changed, changed_predictions=predicted_changes, bytes=stat(output))
    return output, ref


def assemble(receiver, source):
    root = receiver/"responses"
    archived = pinned(root/"run410.json", "dbf5565531870ad20b01c5e0186550bc6ace1c531a9f1bf76f8e637b6c330d1a")
    report = json.loads(archived)
    baseline = pinned(source/"cold398.json", "fc4751f56bff4778ced2cb6a8831cd0da8ef2fbc87ac2a19b68a7a93a1eb7e77")
    original = json.loads(baseline)
    pin = pinned(source/"owner396.pin", "818ae4785ba16e8dc5079cedd4154f1684889b88e727a0c1742b8c4f98cbdf8b")
    ref = original["control"]
    ck(original["complete"] and original["resumed"] == ref and len(ref) == 4, "P398")
    pinned(receiver/"stripe409.py", MODULE)
    pinned(receiver/"reader408.py", "26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d")
    stripe = runpy.run_path(str(receiver/"stripe409.py"))["Receiver"]((root/"index.bin").read_bytes(), INDEX)
    Reader = runpy.run_path(str(receiver/"reader408.py"))["Reader"]
    reader = Reader.from_receiver(stripe, 2899, report["archive"], pin, [x["checkpoint"] for x in ref])
    messages = []
    wire = []
    for step, roles in enumerate(("ABC", "AC", "BC", "AB"), 1):
        previous = reader.current()
        for role in roles:
            name = str(step)+role
            req = (root/(name+".req")).read_bytes()
            res = (root/(name+".reply")).read_bytes()
            row = json.loads((root/(name+".json")).read_bytes())
            meta = row["provider"]
            ck(row["reply"]["request"] == stat(req) and row["reply"]["response"] == stat(res), name)
            ck((meta["sequence"], meta["role"], meta["module"], meta["query"]) ==
               (step, role, MODULE, sha(req)), "recorded provider")
            ck(row["reply"]["package"]["sha256"] == meta["package"], "package id")
            ck(req == stripe.request(role, row["reply"]["mask"]), "role and stripe request")
            ck(res == base64.b64decode(row["encoded"], validate=True), "recorded reply")
            stripe.accept(res, req)
            messages.append(dict(label=name, request=stat(req), response=stat(res)))
        ck(reader.current() is previous, "no partial switch")
        snapshot = reader.switch(step)
        frame = snapshot.frame
        old = ref[step-1]
        event = report["steps"][step-1]
        ck(stripe.ledger == event["cumulative"] and snapshot.read_bytes == event["read"], "P410 ledger")
        ck(sha(frame) == old["checkpoint"] == event["frame"] and frame[-32:].hex() == old["checkpoint_id"], "frame")
        ck(sha(snapshot.hidden) == old["hidden"] == event["hidden"], "hidden states")
        ck(sha(snapshot.visible) == old["visible"] == event["visible"], "display")
        wire.append(frame)
    ck(reader.verify_all() == report["archive"] and stripe.ledger == report["ledger"], "final assembly")
    hrq = stripe.read(10, 896)
    ck(sha(hrq) == "a79d765d46891fc19343e32dac066b0bd7c93021f1d016635174d827deaefb34", "HRQ1 exact")
    call = tick(wire[-1])
    target, new = fifth(wire[-1], call, rates(hrq, pin))
    packet = pin + hrq
    for old, frame in zip(ref, wire):
        packet += b"".join(bytes.fromhex(old[k]) for k in ("checkpoint", "checkpoint_id", "hidden", "visible"))
        packet += frame
    packet += call
    ck(len(packet) == 31460 and len(call) == 2128 and len(target) == 13129, "size")
    return packet, target, dict(index=INDEX, object=report["archive"], messages=messages,
            receipt398=sha(baseline), receipt410=sha(archived), ledger=stripe.ledger, pin=pin.hex(),
            hrq=stat(hrq), frames=ref, request5=stat(call), reference5=new, packet=stat(packet))


if __name__ == "__main__":
    packet, _, result = assemble(Path(sys.argv[1]), Path(sys.argv[2]))
    if len(sys.argv) == 4:
        with Path(sys.argv[3]).open("xb") as f:
            f.write(gzip.compress(packet, mtime=0))
    print(json.dumps(result, indent=2, sort_keys=True))
