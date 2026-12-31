"""New blind transfer. This process receives anonymous samples in independent permutations."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
GATE = "c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sense(base, data):
    import numpy as np
    calibration, trials, pages = json.loads(data)
    require((len(calibration), len(trials), len(pages)) == (60, 40, 1593), "shape")
    pen, ear = base.frozen()
    pictures, starts = pen.bank()
    fixed = base.features(pictures)
    bank = tuple(ear._features(base64.b64decode(row, validate=True),(1.,))[0] for row in calibration)
    acoustic, optical = [], []
    for u in trials:
        pcm = base64.b64decode(u, validate=True)
        require(ear._features(bytes(len(pcm)), ear.WARP) is None, "silence")
        x = ear._features(pcm, ear.WARP)
        if x is None:
            acoustic.append(None)
        else:
            distance, _ = ear._distances(x, bank)
            acoustic.append(np.rint(ear._pool(distance)*(1<<24)).astype("i8").tolist())
    # One example at a time. Never infer a category from neighboring images or solve an assignment.
    def visual(v):
        image = np.frombuffer(v, dtype="u1").reshape(1,8,8)
        require(image.max() <= 16 and not (image % 4).any(), "coverage")
        if not image.any():
            return None
        vectors = base.features(image)
        cost = sum(w*np.rint(4096*np.clip(1-a @ b.T,0,2)).astype("i8")
                   for w,a,b in zip((6,4,3),vectors,fixed,strict=True))
        return np.minimum.reduceat(cost,starts,axis=1)[0].tolist()
    require(visual(bytes(64)) is None, "blank")
    for encoded in pages:
        optical.append(visual(base64.b64decode(encoded, validate=True)))
    return acoustic, optical


def infer(root, data):
    require(sha256((HERE/"audcard_gate.py").read_bytes()).hexdigest() == GATE, "frozen gate")
    sys.path.insert(0, str(HERE))
    import audcard_gate as g
    for k,v in g.PINS.items():
        require(g.sha((HERE/k).read_bytes()) == v, k)
    import audcard_predict as base
    require(g.key(json.loads(data))+b"\n" == data, "canonical signal")
    call, log, src = g.compile_ops(root)
    audio, image = sense(base, data)
    proposals = {}
    for profile in ("full", "joint"):
        a,v = g.SETTINGS[profile]
        voices = [g.order(call, x, True, a) for x in audio]
        digits = [g.order(call, x, False, v) for x in image]
        eyes = digits[:40]
        missing_audio = [g.order(call, None, True, a)]*40
        missing_image = [g.order(call, None, False, v)]*40
        modes = dict(main=(voices,eyes), no_audio=(missing_audio,eyes), no_image=(voices,missing_image),
                     silence=(missing_audio,eyes), empty=(voices,missing_image),
                     swap_audio=(voices[1:]+voices[:1],eyes), swap_image=(voices,eyes[1:]+eyes[:1]))
        arms, checks = {}, {}
        for arm, (x,y) in modes.items():
            rows = [g.bind(call,i,s,d) for i,(s,d) in enumerate(zip(x,y,strict=True))]
            arms[arm] = [r[0] for r in rows]
            checks[arm] = [r[1] for r in rows]
        proposals[profile] = dict(
            blind=g.sha(data), arms=arms, checks=checks, digits=digits, pins=base.PINS,
            gate=dict(program=log["program"], profile=profile, permille=[a,v], audio_limit=g.A_MAX,
                      source=GATE, adapter=g.sha(Path(__file__).read_bytes())))
    require(log["rank"] == 3270 and log["bind"] == 560 and log["denied"] == 0, "VM calls")
    src.check()
    return g.key(dict(predictions=proposals, vm=log, costs=g.sha(g.key([audio,image]))))+b"\n"


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 2, "use -IB VM_ROOT")
    data = sys.stdin.buffer.read(1500001)
    require(len(data)<=1500000, "length")
    sys.stdout.buffer.write(infer(Path(sys.argv[1]), data))
