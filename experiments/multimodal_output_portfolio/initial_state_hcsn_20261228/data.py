"""Private feature ingress with context-level splits and train-only normalization."""
import hashlib,json
from pathlib import Path
import numpy as np
import torch
from model import MODALITIES

def load_bank(manifest):
    spec=json.loads(manifest.read_text())
    if spec.get("schema")!="hepta.private-feature-bank.v1":raise ValueError("manifest schema")
    names,dimension=spec["modality_order"],spec["dimension"]
    if len(names)!=4 or set(names)!=set(MODALITIES):raise ValueError("modality mapping")
    if type(dimension) is not int or not 1<=dimension<=4096:raise ValueError("dimension")
    records=spec["records"]
    if not 12<=len(records)<=1024:raise ValueError("context count")
    arrays,splits,ids=[],[],set()
    occupied,feature_identities={},set()
    for row in records:
        identity=row["context_id"]
        if not isinstance(identity,str) or not identity or identity in ids:raise ValueError("context ID")
        ids.add(identity)
        relative=Path(row["file"])
        if relative.is_absolute() or ".." in relative.parts:raise ValueError("private input path")
        container=(manifest.parent/relative).read_bytes()
        if hashlib.sha256(container).hexdigest()!=row["sha256"]:raise ValueError("feature file identity")
        offset=row.get("offset_bytes",0)
        if type(offset) is not int or offset<0 or offset+4*dimension*4>len(container):raise ValueError("feature range")
        end=offset+4*dimension*4
        intervals=occupied.setdefault(row["sha256"],[])
        if any(offset<hi and end>lo for lo,hi in intervals):raise ValueError("overlapping context bytes")
        intervals.append((offset,end))
        raw=container[offset:end]
        feature_identity=hashlib.sha256(raw).hexdigest()
        if feature_identity in feature_identities:raise ValueError("duplicate context feature bytes")
        feature_identities.add(feature_identity)
        array=np.frombuffer(raw,dtype="<f4").reshape(4,dimension).astype(np.float64)
        if not np.isfinite(array).all():raise ValueError("nonfinite feature")
        arrays.append(array[[names.index(m) for m in MODALITIES]])
        if row["split"] not in ("train","eval"):raise ValueError("preserve source split")
        splits.append(row["split"])
    bank=np.stack(arrays)
    train=np.flatnonzero(np.array(splits)=="train");evaluation=np.flatnonzero(np.array(splits)=="eval")
    if len(train)<6 or len(evaluation)<4:raise ValueError("whole-context split too small")
    fit,validation=train[:-2],train[-2:]
    mean=bank[fit].mean(0);scale=np.sqrt(((bank[fit]-mean)**2).mean(axis=(0,2)))
    if (scale<1e-10).any():raise ValueError("degenerate training modality")
    bank=(bank-mean)/scale[None,:,None]
    info=dict(contexts=len(bank),fit_contexts=len(fit),validation_contexts=len(validation),
        evaluation_contexts=len(evaluation),dimension=dimension,modality_order=list(MODALITIES),
        source_encoder_frozen=True,source_provenance_verified_by_loader=False,independent_unit="context, not input masks or random seeds",
        task="one observed modality predicts three held-out encoder vectors",
        normalization="fit-context per-feature mean and per-modality RMS only",
        source_split_preserved=True,validation_from="last two source-training contexts")
    return bank,fit,validation,evaluation,info

def requests(bank,indices):
    return (torch.tensor(np.repeat(bank[indices],4,axis=0),dtype=torch.float64),
            torch.tensor(np.tile(np.arange(4),len(indices)),dtype=torch.int64))
