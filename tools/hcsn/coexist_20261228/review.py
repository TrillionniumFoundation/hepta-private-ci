"""Offline verification and deterministic export without the native writer."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import math
import numpy as np

from .run import LOCK,MANIFEST,ROOT,PREVIOUS,encode,freeze,save
from .isolated import sha,archive_hashes
from ..retain_20261228.field import D,EMPTY,SOURCES,NUM,OFFSET,Stem,hash_array,require,symbols
from ..retain_20261228.protocol import operations
from ..retain_20261228.store import NONE,record
from ..standalone_20261228.hcsn import dct_modes,normalize,renewal,CONTRAST,levels,VALUES

PIN = "06e77ba78ac01439b904ae998dbecd5494fccf425935b53040489f958e63189a"


def coordinates():
    selected = []
    for block in range(20):
        selected.extend(range(block*16,block*16+(8 if block<19 else 2)))
    return np.array(selected,dtype="<i8")


def mapping():
    # Enumerate the surviving pairs from scratch, rather than masking existing weights.
    weights = np.zeros((4,D),dtype="<f4")
    for i in range(4):
        for shift,scale in [(0,.9),(8,.1)]:
            pairs = [2*i+shift+16*b for b in range(64) if shift or 4*b+i>=77]
            coeff = np.float32(scale/(2*CONTRAST*len(pairs)))
            for first in pairs:
                weights[i,first:first+2] = coeff,-coeff
    return weights


def lineages():
    values = [EMPTY]*NUM
    owners = [(0,NONE,EMPTY,EMPTY)]*SOURCES
    ledger = []
    yield 0,values.copy(),owners.copy(),None
    for gen,(stage,actor,key,op,symbol) in enumerate(operations(),1):
        offset = 80*actor+key
        before = values[offset]
        rev,last,src,after = owners[actor]
        if op=="undo":
            require(last==key and after==before,"undo")
            owners[actor] = rev+1,NONE,EMPTY,EMPTY
            now = src
        else:
            now = EMPTY if op=="delete" else symbol
            owners[actor] = rev+1,key,before,now
        require(before!=now,"no-op")
        values[offset] = now
        seen = set(values[key::80])-{EMPTY}
        merged = ("found",min(seen)) if len(seen)==1 else ("conflict" if seen else "empty",None)
        ledger.append([gen,rev+1,before,now,actor,key,op,(gen,merged)])
        if gen%20==0 or gen>4*NUM:
            yield gen,values.copy(),owners.copy(),sha(json.dumps(ledger).encode())


def reconstruct(model,bench,report,raw,export):
    rows = coordinates()
    matrix = mapping()
    require(hash_array(matrix)==report["readout"],"reconstructed mapping")
    if export:
        export.mkdir(parents=True,exist_ok=False)
        save(export/"mapping.f32",matrix.tobytes())
    card = json.loads(MANIFEST.read_bytes())["0.1B"]
    biases = []
    patch = []
    for key in ("drive","time"):
        path = bench/"patch"/"0.1B"/(key+".f32")
        field = np.fromfile(path,"<f4").reshape(154,D)
        require(hash_array(field)==card[key]["after"],"patch")
        patch.append(field)
        biases.append(model.cached["blocks.0."+key+".bias"])
    clock = model.cached["blocks.0.time.weight"].copy()
    clock[rows] = patch[1]
    if raw:
        require((raw/"mapping.f32").read_bytes()==matrix.tobytes(),"stored mapping")
        require((raw/"active_time.f32").read_bytes()==clock.tobytes(),"stored clock")
    if export:
        save(export/"active_time.f32",clock.tobytes())
    require(hash_array(clock)==card["time"]["post_tensor"],"clock")
    initial = model.origin.copy()
    initial[rows] = patch[0]
    parent = sha(b"ROWISO01"+initial.tobytes()+clock.tobytes()+matrix.tobytes()+
                 b"".join(b.tobytes() for b in biases))
    require(parent==report["combined_parent"] and hash_array(initial)==card["drive"]["post_tensor"],"parent")
    dep = sha(rows.tobytes()+b"".join(a.tobytes() for a in patch)+
              b"".join(b[rows].tobytes() for b in biases))
    synthetic = dct_modes(D,range(773,848))
    z = normalize((np.concatenate((synthetic,-synthetic))*32.).astype("<f4"))
    outputs = [hash_array((z@v.T+b[rows]).reshape(-1,77,2)) for v,b in zip(patch,biases,strict=True)]
    reference = archive_hashes(bench/"runtime/0.1B.npz")
    require(report["checkpoints"][0]["archived"]==[reference["drive"],reference["time"]],"archive binding")
    return rows,matrix,patch,clock,biases,dep,outputs,parent



def mat_input(model):
    ids = np.arange(D-40)
    x = np.zeros((len(ids),32),"<f4")
    x[:,4:8] = 1
    addr = (dct_modes(D,40+ids)*(math.sqrt(12*D)/8)).astype("<f4")
    proj = x@model.cached["input_projection.weight"].T+model.cached["input_projection.bias"]
    return normalize(proj+addr)


def direct(full,drive,clock,d_bias,t_bias):
    states = renewal((full@drive.T+d_bias)[:,None],(full@clock.T+t_bias)[:,None])[0][:,0]
    levels_by_lane = []
    for i in range(4):
        readings = []
        for offset in (0,8):
            lane = np.arange(offset+i*2,D,16)
            if not offset:
                lane = lane[(lane//16)*4+i>=77]
            readings.append((states[:,lane].astype(float)-states[:,lane+1]).mean(axis=1))
        levels_by_lane.append((.9*readings[0]+.1*readings[1])/(2*CONTRAST))
    logits = np.column_stack(levels_by_lane)
    distances = np.sort(np.abs(logits[:,:,None]-levels()),axis=-1)
    gap = distances[:,:,1]-distances[:,:,0]
    decoded = VALUES[np.argmin(abs(logits[:,:,None]-levels()),axis=-1)]
    return decoded,float(gap.min())


def review(data,models,supplement,bench,raw,export):
    require(sha(LOCK.read_bytes())==PIN and LOCK.read_bytes()==freeze(),"freeze pin")
    report = json.loads((data/"result.json").read_bytes())
    prior = json.loads(PREVIOUS.read_bytes())
    expected = prior["physical"]["ledger"]
    require(report["protocol"]==PIN and report["ledger"]==expected and report["checks"]==57 and
            report["calls"]==968 and report["rejections"]==7,"report")
    if models:
        model = Stem(models,supplement)
        rows,w,patch,clock,bias,dep,outputs,parent = reconstruct(model,bench,report,raw,export)
        full = mat_input(model)
        modes = dct_modes(D,np.arange(773,1013))
        scaled = np.rint(modes*(.4*(1<<40)/math.sqrt(.75*D))).astype("<i8")
    first = report["checkpoints"][0]
    history = {}
    checks = []
    gaps = []
    for (g,vals,meta,ledger),item in zip(lineages(),report["checkpoints"],strict=True):
        require(item["generation"]==g and item["slots"]==sha(bytes(vals)),"slot check")
        require(all(item[k]==first[k] for k in ("synthetic","archived","model_digest")),"protected trace")
        require(item["min_level_gap"]>0,"margin")
        if "controls" in item:
            require(g in (0,240,480,720,960,968),"control time")
            require(item["controls"]["patch_after_memory"]["edited_drive_words"]==0,"intent last")
        if models:
            require(item["model_digest"]==dep and item["synthetic"]==outputs,"dependency bytes")
            vector = np.array(vals)
            code = np.where(vector==EMPTY,0,2*((vector>>np.arange(4)[:,None])&1)-1)
            delta = code@scaled
            sign = (1-2*(np.arange(D)%2))[:,None]
            extra = delta[(np.arange(D)//2)%4]
            live = model.origin+(extra*sign/(1<<40)).astype("<f4")
            live[rows] = patch[0]
            body = delta.tobytes()+live.tobytes()
            require(sha(body)==item["body"] and hash_array(delta)==item["field"] and
                    hash_array(live)==item["drive"],"assembled snapshot")
            identities,margin = direct(full,live,clock,*bias)
            require(np.array_equal(identities[:OFFSET],model.lexicon) and
                    np.array_equal(symbols(identities[OFFSET:OFFSET+NUM]),vals) and
                    not identities[OFFSET+NUM:].any(),"alternative readout")
            gaps.append(margin)
            if g in (0,240,480,720,960,968):
                record_bytes = record(b"ROWISO01",parent,g,meta,body)
                if export:
                    save(export/("stage_%04d.bin"%g),record_bytes)
                if g==968:
                    require(sha(record_bytes)==report["current"],"final snapshot")
                    if raw:
                        require((raw/"store/current.bin").read_bytes()==record_bytes,"bytewise equality")
                checks.append(dict(generation=g,archive=sha(record_bytes)))
        history[g] = item["body"]
    require(len(history)==57 and g==968 and ledger==expected,"trace completion")
    require(history[0]==history[720] and history[240]==history[960]==history[964]==history[966],"versions")
    return dict(ledger=ledger,checked=len(history),decode_passes=len(gaps),stages=checks,
                min_independent_gap=min(gaps) if gaps else None,
                physical_coefficients_checked=len(gaps)*D*D,archive_reclassified=False)


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--data",type=Path,default=ROOT)
    for k in ("models","supplement","bench","raw","export"):
        p.add_argument("--"+k,type=Path)
    x = p.parse_args()
    require(all((x.models,x.supplement,x.bench)) or not any((x.models,x.supplement,x.bench,x.raw,x.export)),
            "provide optional physical inputs together")
    print(encode(review(**vars(x))).decode(),end="")
