"""Emit from the frozen HIA assignment and its two actual checksum outputs."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
GATE = "c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb"
EMITTER = "873af29858c3adb59366521f79c8a6a80347bab128d2807e3288665abd7a54f8"
PROFILES = dict(full=[0,0],audio=[35,0],image=[0,120],joint=[35,120],strict=[70,240])


def render(raw, anchor):
    if sha256((HERE/"audcard_emit.py").read_bytes()).hexdigest() != EMITTER:
        raise ValueError("renderer")
    sys.path.insert(0, str(HERE))
    import audcard_emit as e
    src = json.loads(raw)
    e.need(raw == e.key(src)+b"\n" and e.sha(raw) == anchor, "prediction")
    spec = src["gate"]
    e.need(spec["source"] == GATE and PROFILES[spec["profile"]] == spec["permille"], "profile")
    e.need(set(src["checks"]) == set(src["arms"]) == {"main","no_audio","no_image","silence",
                                                        "empty","swap_audio","swap_image"}, "arms")
    out = {}
    for name, rows in src["arms"].items():
        e.need(len(rows) == 40, "rows")
        cases = out[name] = []
        for i, ((slot,qty),checks) in enumerate(zip(rows,src["checks"][name],strict=True)):
            pair = []
            cases.append(pair)
            if slot is None or qty is None:
                e.need(checks is None, "withdraw encoding on abstention")
                continue
            e.need(type(slot) is type(qty) is int and 0 <= slot <= 9 and 1 <= qty <= 10 and
                   type(checks) is list and len(checks) == 2, "assignment")
            prev = e.sha(e.key([anchor,name,i]))
            for g, check in enumerate(checks, 1):
                e.need(type(check) is int and 0 <= check <= 9, "check")
                s = f"{i:02d}{slot}{qty:02d}{g}{check}"
                e.need(s == e.code(i,slot,qty,g), "checksum mismatch")
                text = f"E{s[:2]} SLOT {s[2]} QTY {s[3:5]} STEP {s[5]} CHECK {s[6]}\n".encode()
                media = {k:base64.b64encode(b).decode("ascii") for k,b in (
                         ("txt",text),("wav",e.waveform(s)),("png",e.draw(s,False)),("apng",e.draw(s,True)))}
                row = [g,prev,media]
                pair.append(row)
                prev = e.sha(e.key(row))
    return e.key(dict(anchor=anchor, arms=out))+b"\n"


if __name__ == "__main__":
    if not (sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 2):
        raise ValueError("use -IB PREDICTION_SHA")
    sys.stdout.buffer.write(render(sys.stdin.buffer.read(50001),sys.argv[1]))
