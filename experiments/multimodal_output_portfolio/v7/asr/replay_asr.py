"""Read-only GRID acoustic replay on the licensed data host, no wheel extension required."""
# Cap dependencies before PyTorch and NumPy load their CPU backends.
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "1"

import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
from time import perf_counter as clock
from types import ModuleType

import numpy as np
import torch

SOURCE = Path("PRETRAINED_AUDIO_PUBLIC_SOURCE_V1")
WEIGHTS = "488fd4f16de84438ffc945334278c1b9fb9b7159a806c1080b16111a958c945d"
MODULES = {
    "wavlm_attention": "d4353fa64a0b09e1d0c12178949d3a71ecf43ec315a1737189828fd18bf4a854",
    "components": "0d1996f861d87fe25178283fd25d68bcd58906701abde3cedd2daf3d8fb5cdee",
    "model": "67654de8a6c338e76ae49b4fee5c4f41e6f062ab312a6b3512ee088c326d65a4",
    "ctc_prefix_events": "b008bf5e2241285444e3a804fa19360d92beb274239ae789d2d01f300734f5d5",
    "censored_ctc_tree": "80890cb6fc4d13993cba5c95d9a40631bc3a97ef8fd408e8e86f27dd0ba5ce11",
}
SETS = {"external": ("EIGHT_SPEAKERS", "ASR_EXTERNAL_128", 128),
        "replica": ("REPLICA_256_PACKETS", "REPLICA_256_FULL", 256)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def setup():
    src = SOURCE / "private_python/torchaudio/models/wav2vec2"
    package = ModuleType("replay_wave")
    package.__path__ = []
    sys.modules[package.__name__] = package
    for key, digest in MODULES.items():
        path = (Path() if "ctc" in key else src)/(key+".py")
        require(sha(path) == digest, "source mismatch")
        name = package.__name__+"."+key
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        setattr(package, key, mod)
    file = SOURCE / "model/wav2vec2_fairseq_base_ls960_asr_ls960.pth"
    admitted = json.loads((SOURCE/"ADMITTED.json").read_bytes())
    require(sha(file) == WEIGHTS == admitted["weights_sha256"], "checkpoint mismatch")
    net = package.model.wav2vec2_base(aux_num_out=29)
    state = torch.load(file, map_location="cpu", weights_only=True)
    for key in ("aux.weight", "aux.bias"):
        state[key] = state[key][[0, *range(4, 32)]]
    net.load_state_dict(state, strict=True)
    require(sum(p.numel() for p in net.parameters()) == 94393245, "model shape")
    return net.eval(), tuple(admitted["labels"]), package


def kernel():
    # 441:160 polyphase Hann-windowed sinc, six zero crossings and 0.99 roll-off.
    idx = torch.arange(-17, 458, dtype=torch.float32)/441
    shift = torch.arange(0, -160, -1, dtype=torch.float32)/160
    x = ((shift[:, None, None] + idx) * 158.4).clamp(-6, 6)
    window = torch.cos(x*math.pi/6/2).square()
    y = x*math.pi
    return torch.where(y == 0, 1., y.sin()/y) * (window*(158.4/441))


def pcm(path, case, seconds):
    timing = {s["codec_type"]: s for s in case["streams"]}
    require(timing["audio"]["sample_rate"] == "44100", "sample rate")
    offset = float(timing["video"]["start_time"])-float(timing["audio"]["start_time"])
    start, end = round(offset*44100), round((offset+seconds)*44100)
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i",
        str(path), "-map", "0:a:0", "-af", f"atrim=end_sample={end}", "-ac", "1", "-ar", "44100",
        "-f", "s16le", "-"], stderr=subprocess.PIPE, timeout=20)
    cut = np.frombuffer(raw, dtype="<i2")[max(start, 0):end]
    head = np.pad(cut, (max(0, -start), 0))
    require(len(head) == int(seconds*44100), "physical prefix")
    return head


@torch.inference_mode()
def replay(mode, plan=None):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    start = clock()
    net, labels, backend = setup()
    filt = kernel()
    report = dict(mode=mode, torch=str(torch.__version__), weights=WEIGHTS, threads=1,
                  load_seconds=clock()-start, rows={})
    if mode == "late":
        plan = Path(plan)
        report["plan_sha256"] = sha(plan)
        allocation = json.loads(plan.read_bytes())
    else:
        require(mode in ("probe", "early"), "mode")
    for split, (directory, bank, n) in SETS.items():
        root = Path(directory)
        cases = json.loads((root/"PACKETS.json").read_bytes())["cases"]
        early = json.loads(Path(f"CENSORED_CTC_{split.upper()}_V1/PUBLIC.json").read_bytes())
        late = json.loads((Path(bank)/"ASR.json").read_bytes())["rows"]
        late = {(r["speaker"], r["stem"]): r for r in late}
        require(len(cases) == len(early) == len(late) == n, "case count")
        if mode == "late":
            route = allocation[split]["learned"]
            require(len(route) == n and set(route) <= {0, 1} and
                    all(sum(route[i:i+32]) == 16 for i in range(0, n, 32)), "quota")
        for seconds in ([1., 1.5] if mode == "probe" else [1. if mode == "early" else 1.5]):
            errors, times, top, identical = [], [], 0, 0
            for i, row in enumerate(cases):
                if mode == "probe" and i > 0:
                    break
                if mode == "late" and not route[i]:
                    continue
                src = root/"originals"/row["speaker"]/(row["stem"]+".mpg")
                packet = root/"PACKETS"/row["packet"]
                ref = late[row["speaker"], row["stem"]]
                require(sha(packet) == row["sha256"] == early[i]["packet"] == ref["packet_sha256"], "identity")
                require(sha(src) == row["original_video_sha256"], "video digest")
                with np.load(packet, allow_pickle=False) as p:
                    cmd = ("bin", "lay", "place", "set")[int(p["public_tokens"][0])-1]
                require(cmd == early[i]["command"] == ref["command"], "public command")
                expected = early[i]["clocks"]["1.0"] if seconds == 1. else ref
                t0 = clock()
                head = pcm(src, row, seconds)
                t1 = clock()
                raw = torch.from_numpy(head.astype("float32") / 32768.)
                padded = torch.nn.functional.pad(raw[None, None], (17, 458))
                wave = torch.nn.functional.conv1d(padded, filt, stride=441).transpose(1, 2)
                x = wave.reshape(1, -1)[:, :int(seconds*16000)]
                t2 = clock()
                logits, _ = net(x)
                logp = logits[0].double().log_softmax(-1).numpy()
                t3 = clock()
                if seconds == 1.:
                    masses, _ = backend.censored_ctc_tree.grid(labels, cmd).run(logp)
                    law = np.exp(masses - np.logaddexp.reduce(masses))
                    q, pcm_hash = expected["law"], expected["pcm"]
                    identical += int(hashlib.sha256(logp.astype("<f8").tobytes()).hexdigest() == expected["frame_sha256"])
                else:
                    masses, cover = backend.ctc_prefix_events.grid_law(logp, labels, cmd)
                    law = np.exp(masses - cover)
                    q, pcm_hash = expected["joint_law"], expected["prefix_pcm_sha256"]
                t4 = clock()
                require(hashlib.sha256(head.tobytes()).hexdigest() == pcm_hash, "PCM")
                require(np.isfinite(law).all() and abs(law.sum()-1.) < 1e-10, "normalization")
                errors.append(float(abs(law-q).max()))
                top += int(law.argmax() == np.argmax(q))
                times.append([t1-t0, t2-t1, t3-t2, t4-t3, t4-t0])
                if len(errors)%32 == 0:
                    print(split, seconds, len(errors), round(clock()-start, 3), flush=True)
            report["rows"][f"{split}_{seconds}"] = dict(rows=len(errors), max_error=max(errors),
                mean_linf=float(np.mean(errors)), top_matches=top, frame_matches=identical if seconds == 1. else None,
                sum_sec=np.sum(times, 0).tolist(), p95_ms=(1000*np.percentile(times, 95, axis=0)).tolist())
    print(json.dumps(report, allow_nan=False), flush=True)


if __name__ == "__main__":
    replay(*sys.argv[1:])
