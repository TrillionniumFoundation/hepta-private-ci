"""Revalidate donor context evidence from raw per-target scores; build compact exact archives."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np


def summarize(root,target):
    target.mkdir(parents=True,exist_ok=True)
    summary={}
    for arm in ("physical","lif","transformer","hybrid"):
        source=root/f"{arm}.json"
        if not source.is_file():continue
        receipt=json.loads(source.read_text())
        assert receipt["arm"]==arm and receipt["seed"]==17
        assert receipt["updates"]==(2048 if arm=="hybrid" else 8192)
        record={"seed":receipt["seed"],"updates":receipt["updates"],
                "checkpoint_sha256":receipt["checkpoint_sha256"],"raw_receipt_sha256":hashlib.sha256(source.read_bytes()).hexdigest()}
        archive=target/f"context_{arm}.zip"
        with zipfile.ZipFile(archive,"w") as dest:
            for split in ("validation","test"):
                info=receipt[split];idx=np.rint(np.linspace(0,info["source_blocks"]-1,4096)).astype("<i8")
                assert hashlib.sha256(idx.tobytes()).hexdigest()==info["indices_i64_sha256"]
                history=info["history"]
                base=np.asarray(history["64"]["per_target_loss"])
                rows={}
                for k in ("1","2","4","8","16","32","64"):
                    r=history[k];loss=np.asarray(r["per_target_loss"],dtype="<f8");kl=np.asarray(r["per_target_kl"],dtype="<f8")
                    assert len(kl)==len(loss)==4096
                    assert abs(loss.mean()-r["bpb"])<1e-12
                    assert abs((loss-base).mean()-r["delta_vs_full"]["mean"])<1e-12
                    assert abs(kl.mean()-r["prediction_KL_bits"]["mean"])<1e-12
                    assert np.all(kl>=-1e-14)
                    if k=="64":assert not np.any(kl)
                    rows[k]={j:r[j] for j in ("bpb","delta_vs_full","prediction_KL_bits")}
                    buf=io.BytesIO();np.save(buf,np.stack([loss,kl]),allow_pickle=False)
                    member=zipfile.ZipInfo(f"{split}_{k}.npy",(2026,11,30,0,0,0))
                    member.compress_type=zipfile.ZIP_DEFLATED;dest.writestr(member,buf.getvalue(),compresslevel=9)
                record[split]={"metrics":rows,"source_blocks":info["source_blocks"],"indices_i64_sha256":info["indices_i64_sha256"]}
        record["archive_sha256"]=hashlib.sha256(archive.read_bytes()).hexdigest()
        summary[arm]=record
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("target",type=Path)
    a=p.parse_args();r=summarize(a.root,a.target)
    (a.target/"context_summary.json").write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
