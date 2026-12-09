"""Read delivered media and original prefixes. No neural/model imports or forward calls."""
import hashlib
import io
import json
import math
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


def score(row, a, b):
    prob=[(a,b)[bit] for bit in row["bits"]]
    w=[[1-u,u] for u in prob]
    return (sum(w[0][i]*w[1][j]*row["cross_kernel"][2*i+j] for i in (0,1) for j in (0,1))
            - sum(w[j][i]*row["target_expectations"][j][i] for i in (0,1) for j in (0,1)))


def main(root,data,review):
    review.mkdir(exist_ok=False)
    inv=read(root/"ORIGINAL_FILES.json")
    assert len(inv)==12777 and sha(root/"ORIGINAL_FILES.json")==read(root/"RESULT.json")["all_files_sha"]
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert actual==set(inv)|{"ORIGINAL_FILES.json","RESULT.json"}
    for name,pin in inv.items():
        p=root/name
        assert (p.stat().st_size,sha(p))==(pin["bytes"],pin["sha256"])
    target=decode(data/"templates/config-000/media")
    with np.load(data/"templates/config-000/OBSERVATION.npz",allow_pickle=False) as originals:
        assert all(np.array_equal(originals[k],v) for k,v in target.items())
    summary={}
    maximum_difference=0.0
    prefix_matches=0
    for fold, nblocks in (("fit",32),("test",64)):
        rows=[]
        for n in range(nblocks):
            block=root/fold/f"block-{n:03d}"
            observations=[]
            bits=[]
            for rep in range(2):
                pair=[]
                bit_pair=[]
                first_digest=[]
                for action in ("text","audio"):
                    d=block/f"rep-{rep}"/action
                    receipt=read(d/"PATH.json")
                    assert receipt["representation"]=="score-free" and receipt["service_account"]["spent_service_credits"]==130
                    assert [r["action"] for r in receipt["core_transitions"]]==["shared",action]
                    for j in (0,1):
                        packet=torch.load(d/f"CORE-{j:02d}.pt",map_location="cpu",weights_only=True)
                        bit=packet["after_state"]["core"][0]["event"][0,0].item()
                        assert bit in (0,1) and int(bit)==receipt["history_word"][j][1]
                        if j==0: bit_pair.append(int(bit))
                    first_digest.append(sha(d/"CORE-00.pt"))
                    delivered=decode(d/"media")
                    with np.load(d/"OBSERVATION.npz",allow_pickle=False) as obs:
                        assert set(obs.files)==set(delivered) and all(np.array_equal(obs[k],v) for k,v in delivered.items())
                    pair.append(delivered)
                assert bit_pair[0]==bit_pair[1] and first_digest[0]==first_digest[1]
                prefix_matches+=1
                bits.append(bit_pair[0])
                observations.append(pair)
            left,right=observations
            k=[similarity(a,b) for a in left for b in right]
            t=[[similarity(y,target) for y in pair] for pair in observations]
            actual=read(block/"KERNEL.json")
            assert bits==actual["bits"]
            error=max(np.max(np.abs(np.array(k)-actual["cross_kernel"])),np.max(np.abs(np.array(t)-actual["target_expectations"])))
            maximum_difference=max(maximum_difference,float(error))
            assert error<2e-14
            rows.append({"bits":bits,"cross_kernel":k,"target_expectations":t})
        def mean(a,b):
            return math.fsum(score(r,a,b) for r in rows)/len(rows)
        # Infer the one-dimensional polynomial from endpoints and midpoint.
        c,h,e=mean(0,0),mean(.5,.5),mean(1,1)
        quadratic=2*(c+e-2*h)
        linear=e-c-quadratic
        static_candidates=[0.,1.]
        if quadratic>0: static_candidates.append(min(1.,max(0.,-linear/(2*quadratic))))
        static=min(static_candidates,key=lambda v:mean(v,v))
        policy=read(root/"FIT_POLICY.json")["audio_probability_by_bit"]
        policy=list(map(lambda s:float(F(s)),policy))
        static_fit=float(F(read(root/"FIT_POLICY.json")["training_best_static"][0]))
        feedback=mean(*policy)
        delta_fit=[score(r,static_fit,static_fit)-score(r,*policy) for r in rows]
        extra={"whole_static_audio_probability":static,"frozen_dynamic_minus_oracle_static":feedback-mean(static,static),
            "frozen_static_minus_frozen_dynamic":math.fsum(delta_fit)/len(delta_fit),
            "frozen_comparison_block_standard_error_descriptive":float(np.std(delta_fit,ddof=1)/math.sqrt(len(delta_fit))),
            "static_text_minus_frozen_dynamic":mean(0,0)-feedback,"static_audio_minus_frozen_dynamic":mean(1,1)-feedback}
        if fold=="test":assert abs(extra["frozen_dynamic_minus_oracle_static"]+read(root/"RESULT.json")["heldout"]["signed_test_advantage"])<2e-14
        summary[fold]=extra
    result={"status":"verified","original_raw_files":len(inv),"raw_bytes":sum(p["bytes"] for p in inv.values()),
            "matched_prefix_packet_bytes_in_pairs":prefix_matches,"actual_event_bits_from_packets":768,
            "all_decoded_media":1536,"kernel_scores_cross_and_target":768,"maximum_recomputed_kernel_abs_difference":maximum_difference,
            "risk_comparisons":summary,"additional_nn_or_optimizer_calls":0}
    (review/"REVIEW.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
