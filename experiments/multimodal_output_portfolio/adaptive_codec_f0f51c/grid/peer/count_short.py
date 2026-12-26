"""Re-read failed official members and compare full decoded lengths in two readers."""

import argparse
import hashlib
import io
import json
import os
import subprocess
from pathlib import Path

import av
import catalogue as c
import extract_grid as x
import numpy as np
import resume_range


def read_limits(raw, reason):
    try:
        x.decode(raw)
    except ValueError as e:
        if str(e)!=reason:
            raise ValueError("changed reason") from e
    else:
        raise ValueError("unexpected admission")
    with av.open(io.BytesIO(raw)) as f:
        rate = f.streams.video[0].average_rate
        sr = f.streams.audio[0].rate
        if reason == "clock" and rate == 25 and sr == 44100:
            raise ValueError("clock recheck")
        frames = samples = 0
        bad_video = bad_audio = 0
        for part in f.decode(video=0,audio=0):
            if isinstance(part, av.VideoFrame):
                bad_video += int(frames<70 and abs(float(part.time)-frames*0.04)>0.001)
                frames += 1
            else:
                if part.sample_rate != sr:
                    raise ValueError("sample rate")
                bad_audio += int(samples<123480 and abs(round(part.time*sr)-samples)>1)
                samples += part.samples
    def count(command, stride):
        result = subprocess.run(
            ["ffmpeg","-nostdin","-v","error","-threads","1","-i","pipe:0",
             *command,"pipe:1"], input=raw,capture_output=True,timeout=60,check=True
        )
        if len(result.stdout)%stride:
            raise ValueError("partial decoded element")
        return len(result.stdout)//stride, len(result.stderr)
    other, video_err = count([
        "-map","0:v:0","-vf","scale=32:32:flags=area","-pix_fmt","rgb24",
        "-fps_mode","passthrough","-f","rawvideo"
    ],3072)
    audio, audio_err = count([
        "-map","0:a:0","-ac","1","-ar",str(sr),"-f","s16le"
    ],2)
    if frames!=other or samples!=audio:
        raise ValueError(("decoder count",frames,other,samples,audio))
    if reason=="too short" and frames >= 5*x.TICKS and samples >= 8820*x.TICKS:
        raise ValueError("inspect eligibility")
    return {
        "video_rate":str(rate),"sample_rate":sr,
        "video_clock_offsets":bad_video,"audio_clock_offsets":bad_audio,
        "av_video_frames":frames, "av_audio_samples":samples,
        "cli_video_frames":other, "cli_audio_samples":audio,
        "cli_error_bytes":[video_err,audio_err],
        "length_reaches_scoring_window":frames>=51 and samples>=88200,
        "length_reaches_14_blocks":frames>=70 and samples>=123480,
    }


def inspect(home, work, memo):
    memo.mkdir(mode=0o700,exist_ok=True)
    c.get = resume_range.read_range
    rows = []
    groups = 0
    for n in c.GROUPS["final"]:
        for i in range(16):
            file = work/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            if not file.exists():
                continue
            groups+=1
            with np.load(file,allow_pickle=False) as saved:
                if saved["version"].item()!=x.code():
                    raise ValueError("version")
                for k in np.flatnonzero(~saved["good"]):
                    reason = str(saved["reason"][k])
                    if reason not in ("too short","clock","video gap","sound gap"):
                        raise ValueError("inspect reason")
                    member = c.selected(home,n)[i][k]
                    target = memo/f"check_{n}_{i}_{k}.json"
                    if not target.exists():
                        raw, = c.download(home,n,[member])
                        if hashlib.sha256(raw).hexdigest()!=saved["sha"][k]:
                            raise ValueError("MPEG differs")
                        record = {"source":str(saved["sha"][k]),"length":read_limits(raw,reason),"reason":reason}
                        with target.open("x") as f:
                            json.dump(record,f)
                    record = json.loads(target.read_text())
                    if record["source"]!=saved["sha"][k]:
                        raise ValueError("stale memo")
                    if record["reason"]!=reason:
                        raise ValueError("stale reason")
                    rows.append({"reason":reason,**record["length"]})
    receipt={"batches_checked":groups,"omissions":rows}
    with (memo/f"lengths{groups}.json").open("x") as f:
        json.dump(receipt,f,indent=2)
    print(json.dumps(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("home","work","memo"):
        p.add_argument(name,type=Path)
    os.umask(0o077)
    inspect(**vars(p.parse_args()))
