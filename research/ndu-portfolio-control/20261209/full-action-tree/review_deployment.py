"""Read delivered media and original prefixes. No neural/model imports or forward calls."""
import hashlib
import io
import json
import math
import random
import re
import sys
import tarfile
import wave
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import torch
from PIL import Image


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def decode(path):
    with Image.open(path/"image.png") as image:
        assert image.mode=="RGB" and image.format=="PNG"
        still=np.asarray(image).copy().transpose(2,0,1)
    with Image.open(path/"video.apng") as movie:
        frames=[]
        for i in range(movie.n_frames):
            movie.seek(i)
            ticks=F(movie.info["duration"])/120
            assert ticks.denominator==1 and 1 <= ticks <= 4
            frames.extend([np.array(movie.convert("RGB")).transpose(2,0,1)]*int(ticks))
        assert len(frames)==4
    with wave.open(str(path/"audio.wav"),"rb") as wav:
        assert (wav.getnframes(),wav.getsampwidth(),wav.getnchannels(),wav.getframerate())==(1024,2,1,2048)
        audio=np.frombuffer(wav.readframes(1024),dtype="<i2").copy()
    labels=re.fullmatch(r"action=(\d+);sound=(\d+)\n",(path/"text.txt").read_text())
    assert labels is not None
    return {"text":np.array([int(x) for x in labels.groups()]),"audio":audio,"image":still,"video":np.stack(frames)}


def similarity(a,b):
    # Integer sums of squared differences before normalization.
    distance=F(int(np.count_nonzero(a["text"]!=b["text"])))
    for name,scale in (("image",255),("video",255),("audio",32767)):
        delta=a[name].astype(np.int64)-b[name].astype(np.int64)
        distance+=F(int(np.sum(delta*delta,dtype=np.int64)),delta.size*scale**2)
    return math.fsum(math.exp(-float(distance/(2*s*s))) for s in (F(1,10),F(3,10),F(1)))/3


def verify(root, data, output):
    manifest = read(root / "ORIGINALS.json")
    reported = read(root / "RESULT.json")
    assert sha(root / "ORIGINALS.json") == reported["index_sha"]
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert names == set(manifest) | {"ORIGINALS.json", "RESULT.json", "BLOCK_RECORDS.json"}
    for name, pin in manifest.items():
        path = root / name
        assert (path.stat().st_size, sha(path)) == (pin["bytes"], pin["sha256"])
    target = decode(data / "templates/config-000/media")
    keys = ["feedback", "static"]
    policies = {k: read(root / f"POLICY-{k}.json") for k in keys}
    assert all(len(table["rows"]) == 1111 for table in policies.values())
    scores = {k: [] for k in keys}
    payoffs = {k: [[], []] for k in keys}
    selected = {k: [0, 0] for k in keys}
    largest = 0.
    random_draws = 0
    unique_seeds = set()
    for n in range(128):
        block = root / f"block-{n:03d}"
        record = read(block / "BLOCK.json")
        all_obs = {k: [] for k in keys}
        for j in range(2):
            prefix = []
            streams = []
            for key in keys:
                d = block / f"rep-{j}" / key
                r = read(d / "PATH.json")
                owned = r["owned_streams"]
                streams.append(owned)
                rng = random.Random(owned["policy_seed"])
                events = []
                for step in range(3):
                    decision = read(d / f"DECISION-{step:02d}.json")
                    history = json.dumps(events, separators=(",", ":"))
                    row = policies[key]["rows"][history]
                    assert history == decision["history_key"] and row == decision["probability_numerators"]
                    positive = [a for a in row if int(row[a]) > 0]
                    if len(positive) == 1:
                        expected = positive[0]
                        assert decision["draw"]["deterministic_row"]
                    else:
                        draw = rng.getrandbits(48)
                        assert str(draw) == decision["draw"]["random_integer"]
                        random_draws += 1
                        cumulative = 0
                        for expected in decision["legal_actions"]:
                            cumulative += int(row[expected])
                            if draw < cumulative:
                                break
                    assert expected == decision["action"]
                    if step == 2:
                        assert expected == "stop"
                        break
                    packet = torch.load(d / f"CORE-{step:02d}.pt", weights_only=True, map_location="cpu")
                    event = int(packet["after_state"]["core"][0]["event"][0, 0].item())
                    assert [expected, event] == r["history_word"][step]
                    events.append([expected, event])
                bit = events[0][1]
                assert r["service_account"]["spent_service_credits"] == 130
                assert events[0][0] == "shared" and bit == record["bits"][j]
                assert events[1][0] == record["actions"][key][j]
                selected[key][bit] += int(events[1][0] == "audio")
                prefix.append(sha(d / "CORE-00.pt"))
                obs = decode(d / "media")
                with np.load(d / "OBSERVATION.npz", allow_pickle=False) as original:
                    assert all(np.array_equal(v, original[k]) for k,v in obs.items())
                k = similarity(obs, target)
                largest = max(largest, abs(k - record["scores"][key]["target"][j]))
                payoffs[key][bit].append(1/(1+k))
                all_obs[key].append((obs,k))
            assert streams[0] == streams[1] and prefix[0] == prefix[1]
            vals = [streams[0]["policy_seed"], *streams[0]["core_seeds"], streams[0]["emission_seed"]]
            for v in vals:
                assert v not in unique_seeds
                unique_seeds.add(v)
        for key in keys:
            (a,ka),(b,kb) = all_obs[key]
            k = similarity(a,b)
            largest = max(largest, abs(k - record["scores"][key]["cross"]))
            scores[key].append(k-ka-kb+1)
    differences = np.asarray(scores["static"])-np.asarray(scores["feedback"])
    assert abs(differences.mean()-reported["actual_static_minus_feedback_risk"]) < 1e-13
    for key in keys:
        values = payoffs[key]
        inner = math.fsum(len(v)*np.mean(v)/(1+np.mean(v)/4) for v in values)/256
        inverse = inner/(1+inner/8)
        row = reported["policy_summary"][key]
        assert abs(inverse-row["recursive_inverse_W"]) < 1e-13
        assert abs(np.mean(scores[key])-row["joint_R"]) < 1e-13
        assert selected[key] == row["actual_audio_selections_by_bit"]
    assert largest < 2e-14
    report = dict(original_payloads_verified=len(manifest), actual_paths=512, decoded_files=2048,
                  prefix_pairs=256, actual_core_packets=1024, decisions=1536, random_draws_reconstructed=random_draws,
                  unique_owned_seeds=len(unique_seeds), kernel_evaluations=768, maximum_kernel_abs_error=largest,
                  selected_audio_by_bit=selected, paired_static_minus_feedback_risk=float(differences.mean()),
                  additional_fits=0)
    output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(report)

if __name__ == "__main__":
    verify(*(Path(arg) for arg in sys.argv[1:]))
