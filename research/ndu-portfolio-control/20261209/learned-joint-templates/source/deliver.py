import csv
import re
import shutil
import wave
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from base import ARMS, D, DATA, OUT, cat, chk, read, sha, uniform, write

FILES={"text":"text.txt","image":"image.png","audio":"audio.wav","video":"video.apng"}
def decode(path):
    raw=(path/"text.txt").read_text("utf-8")
    mt=re.fullmatch(r"action=(\d+);sound=(\d+)\n?",raw);chk(mt is not None,"Text codec content malformed")
    with wave.open(str(path/"audio.wav"),"rb") as w:
        chk((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,2048,1024),"PCM shape mismatch")
        audio=np.frombuffer(w.readframes(1024),dtype="<i2").copy()
    with Image.open(path/"image.png") as p:
        chk(p.format=="PNG" and p.mode=="RGB" and p.size==(16,16) and p.n_frames==1,"PNG identity differs")
        image=np.array(p).transpose(2,0,1)
    with Image.open(path/"video.apng") as p:
        chk(p.format=="PNG" and p.n_frames==4 and p.size==(16,16) and p.mode=="RGB","APNG identity differs")
        frames=[]
        for index in range(4):
            p.seek(index);frames.append(np.array(p.convert("RGB")).transpose(2,0,1))
    return {"text":np.array([int(mt.group(1)),int(mt.group(2))],dtype=np.int64),"image":image,"audio":audio,"video":np.stack(frames)}

def main():
    preds=OUT/"frozen-predictions";root=OUT/"delivered";root.mkdir()
    seal=read(preds/"PREDICTIONS_SEALED.json");chk(all(sha(preds/k)==v for k,v in seal['file_sha256'].items()),"Frozen prediction bytes changed")
    q=np.load(preds/"PREDICTIONS.npy",allow_pickle=False);groups=read(OUT/"allowed-inputs/PUBLIC_GROUPS.json")
    roots=[];media=[];observations=[]
    for i in range(64):
        directory=DATA/"templates"/f"config-{i:03}";receipt=read(directory/"BUNDLE.json")
        chk(sha(directory/"OBSERVATION.npz")==receipt["raw_npz_sha256"],"Catalog observation changed")
        chk(all(sha(directory/"media"/v)==receipt["media_sha256"][k] for k,v in FILES.items()),"Catalog media changed")
        with np.load(directory/"OBSERVATION.npz") as f:obs={k:f[k].copy() for k in FILES}
        decoded=decode(directory/"media")
        chk(all(decoded[k].dtype==obs[k].dtype and np.array_equal(decoded[k],obs[k]) for k in obs),"Original encoded file and retained observation differ")
        roots.append(directory/"media");media.append(receipt["media_sha256"]);observations.append(obs)
    counts=Counter();bundles=0;total_bytes=0
    with (root/"DELIVERIES.csv").open("x",newline="") as handle:
        writer=csv.writer(handle);writer.writerow(["rep","group","mask","outer","arm","uniform48","template","relative_dir","text_sha256","image_sha256","audio_sha256","video_sha256"])
        for rep in range(4):
            for i,g in enumerate(groups):
                u=uniform(D,["delivery",rep,g['public_sha256']])
                for k,arm in enumerate(ARMS):
                    c=cat(q[rep,k,i],u);relative=f"rep-{rep}/{arm}/group-{i:03}";dest=root/relative;dest.mkdir(parents=True)
                    for name,filename in FILES.items():
                        target=dest/filename;shutil.copyfile(roots[c]/filename,target)
                        chk(sha(target)==media[c][name],"Delivered bytes changed");total_bytes+=target.stat().st_size
                    decoded=decode(dest)
                    chk(all(decoded[k].dtype==observations[c][k].dtype and np.array_equal(decoded[k],observations[c][k]) for k in FILES),"Decoded delivery differs from chosen single template")
                    writer.writerow((rep,i,g["mask"],g["fold"],arm,u,c,relative,*[media[c][n] for n in FILES]))
                    counts[arm]+=1;bundles+=1
    chk(bundles==11200 and all(counts[a]==2240 for a in ARMS),"Incomplete deliveries")
    write(root/"DELIVERY_SEALED.json",{"status":"complete","draws":bundles,"media_files":4*bundles,"each_file_hashed_and_decoded":True,"source_templates":64,"copied_media_bytes":total_bytes,
        "frozen_probabilities_sha256":seal["file_sha256"]["PREDICTIONS.npy"],"delivery_ledger_sha256":sha(root/"DELIVERIES.csv"),"per_arm":dict(counts),"new_neural_generations":0})
if __name__=="__main__":main()
