"""Predeclared five-epoch full-BP pilot; only train/validation data exist here."""
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import numpy as np

import model
import sealed_classifier as original

HERE = Path(__file__).resolve().parent
SEED, EPOCHS, BATCH, LR = 85101, 5, 256, .01
ORDER = (("live","original"),("live","anchored"),("frozen","original"),("frozen","anchored"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert(rows):
    xy = rows[:,:16].astype(np.float64).reshape(-1,8,2)/50.-1.
    change = np.concatenate((np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)),axis=1)
    position = np.broadcast_to(np.linspace(-1,1,8)[None,:,None],(*xy.shape[:2],1))
    x = np.repeat(np.concatenate((xy,change,position),axis=-1),2,axis=1)
    return x,np.eye(10)[rows[:,-1].astype(int)]


def score(net,params,x,y):
    predictions = []
    mass,minimum = 0.,0.
    for start in range(0,len(x),BATCH):
        result = net.forward(params,x[start:start+BATCH])
        predictions.append(result["prediction"])
        mass = max(mass,result["mass_error"])
        minimum = min(minimum,result["minimum_state"])
    logits = np.concatenate(predictions)
    shift = logits-logits.max(1,keepdims=True)
    logprob = shift-np.log(np.exp(shift).sum(1,keepdims=True))
    metrics = dict(cross_entropy=float(-np.mean(np.sum(y*logprob,axis=1))),
                   accuracy=float(np.mean(logits.argmax(1)==y.argmax(1))),
                   maximum_mass_error=mass,minimum_state=minimum)
    if not np.isfinite(list(metrics.values())).all() or mass>1e-9 or minimum<-1e-13:
        raise ArithmeticError("Original FP64 qualification gate failed")
    return metrics,logits


def calibrate(pricing,train):
    started = time.perf_counter()
    net = original.Network(pricing=pricing)
    params = original.initialize(SEED)
    phi = np.concatenate([net.forward(params,train[0][i:i+BATCH])["features"]
                          for i in range(0,len(train[0]),BATCH)])
    params["center"] = phi.mean(0)
    params["scale"] = np.maximum(phi.std(0),1e-9)
    calibration_seconds = time.perf_counter()-started
    conversion_start = time.perf_counter()
    anchored = model.Network(pricing=pricing).to_anchored(params)
    conversion_seconds = time.perf_counter()-conversion_start
    return {"original":params,"anchored":anchored},dict(
        pricing=pricing,shared_original_initialization_and_fit_only_calibration_seconds=calibration_seconds,
        anchored_offset_conversion_seconds=conversion_seconds,
        scale_min=float(params["scale"].min()),scale_max=float(params["scale"].max()))


def train_one(pricing,coordinates,initial,train,validation,out):
    start = time.perf_counter()
    net = original.Network(pricing=pricing) if coordinates=="original" else model.Network(pricing=pricing)
    params = {k:v.copy() for k,v in initial.items()}
    keys = model.trainable_keys(pricing)
    moments = {k:np.zeros_like(params[k]) for k in keys}
    variances = {k:np.zeros_like(params[k]) for k in keys}
    rng = np.random.default_rng(SEED+1000000)
    stem = f"{pricing}_{coordinates}"
    np.savez_compressed(out/f"{stem}_initial.npz",**params)
    history,steps,clipped = [],0,0
    best_loss,best_epoch = float("inf"),0
    first_step = None
    for epoch in range(EPOCHS+1):
        if epoch:
            order = rng.permutation(len(train[0]))
            for first in range(0,len(order),BATCH):
                ids = order[first:first+BATCH]
                result = net.forward(params,train[0][ids],train[1][ids],gradient=True)
                gradients = {k:result["gradient"][k] for k in keys}
                norm = np.sqrt(sum(np.sum(g*g) for g in gradients.values()))
                if not np.isfinite(norm):
                    raise ArithmeticError("Nonfinite full-network gradient")
                factor = min(1.,5./max(norm,1e-300))
                clipped += int(factor<1.)
                steps += 1
                if steps==1:
                    first_step = dict(before_ce=result["loss"],gradient_norm=float(norm),
                                      clipping_factor=float(factor),
                                      gradient_norm_by_group={k:float(np.linalg.norm(g)) for k,g in gradients.items()})
                for key,g in gradients.items():
                    g = factor*g
                    moments[key] = .9*moments[key]+.1*g
                    variances[key] = .999*variances[key]+.001*g*g
                    params[key] -= LR*(moments[key]/(1-.9**steps))/(np.sqrt(variances[key]/(1-.999**steps))+1e-8)
                if steps==1:
                    first_step["after_ce"] = net.forward(params,train[0][ids],train[1][ids])["loss"]
        metric,logits = score(net,params,*validation)
        if epoch==0:
            np.savez_compressed(out/f"{stem}_initial_validation.npz",logits=logits)
        row = dict(epoch=epoch,elapsed_seconds=time.perf_counter()-start,**metric)
        history.append(row)
        np.savez_compressed(out/f"{stem}_epoch{epoch}.npz",**params)
        if metric["cross_entropy"]<best_loss:
            best_loss,best_epoch = metric["cross_entropy"],epoch
            np.savez_compressed(out/f"{stem}_selected.npz",**params)
        report = dict(pricing=pricing,coordinates=coordinates,seed=SEED,epochs_completed=epoch,
                      trainable_parameters=sum(params[k].size for k in keys),
                      optimizer_steps=steps,gradient_clipped_steps=clipped,
                      selected_epoch=best_epoch,history=history,first_step=first_step,
                      fit_and_validation_seconds=time.perf_counter()-start,
                      selected_sha256=digest(out/f"{stem}_selected.npz"),
                      source_parameterization="Sealed original implementation" if coordinates=="original" else "Anchored feature VJP with one batched reference row")
        (out/f"{stem}_REPORT.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(dict(pricing=pricing,coordinates=coordinates,**row)),flush=True)
    assert steps==120
    np.savez_compressed(out/f"{stem}_final.npz",**params)
    evaluation_start = time.perf_counter()
    final_train,_ = score(net,params,*train)
    report.update(final_fit_metrics=final_train,final_fit_evaluation_seconds=time.perf_counter()-evaluation_start,
                  final_parameter_change_by_group={k:float(np.linalg.norm(params[k]-initial[k])) for k in keys},
                  final_sha256=digest(out/f"{stem}_final.npz"))
    (out/f"{stem}_REPORT.json").write_text(json.dumps(report,indent=2)+"\n")
    return report


def main():
    start = time.perf_counter()
    declaration = json.loads((HERE/"TRAINING_PROTOCOL.json").read_text())
    qualified = json.loads((HERE/"qualification/RESULT.json").read_text())
    if qualified.get("success") is not True:
        raise RuntimeError("The exact anchored model must qualify before task training")
    for name,expected in qualified["source_sha256"].items():
        if digest(HERE/name)!=expected:
            raise RuntimeError("Qualification source changed: "+name)
    provenance = json.loads((HERE/"DATA_PROVENANCE.json").read_text())
    data_path = HERE/"data/pendigits_train_only.npz"
    if digest(data_path)!=provenance["train_only_sha256"]:
        raise RuntimeError("Packaged training data changed")
    with np.load(data_path,allow_pickle=False) as data:
        if data.files != ["train"]:
            raise ValueError("Only official training rows may be packaged")
        raw = data["train"].copy()
    rng = np.random.default_rng(20261208851)
    fit,validation = [],[]
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(raw[:,-1]==label))
        count = len(indices)//5
        validation.extend(indices[:count]);fit.extend(indices[count:])
    fit,validation = np.sort(fit),np.sort(validation)
    if len(fit)!=5999 or len(validation)!=1495 or len(np.intersect1d(fit,validation)):
        raise RuntimeError("Predeclared split mismatch")
    train,val = convert(raw[fit]),convert(raw[validation])
    out = HERE/"validation_pilot"
    out.mkdir(exist_ok=False)
    np.savez_compressed(out/"split.npz",fit=fit,validation=validation)
    protocol = dict(declaration=declaration,data_preparation_seconds=time.perf_counter()-start,
                    source_sha256=qualified["source_sha256"],
                    data_sha256=digest(data_path),qualification_sha256=digest(HERE/"qualification/RESULT.json"),
                    runtime=dict(python=platform.python_version(),numpy=np.__version__,platform=platform.platform(),
                                 processor=platform.processor(),threads={k:os.environ.get(k) for k in
                                     ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}))
    (out/"PROTOCOL.json").write_text(json.dumps(protocol,indent=2)+"\n")
    initial,setup = {},[]
    for pricing in ("live","frozen"):
        initial[pricing],row = calibrate(pricing,train)
        preflight_start = time.perf_counter()
        _,old_logits = score(original.Network(pricing=pricing),initial[pricing]["original"],*val)
        _,new_logits = score(model.Network(pricing=pricing),initial[pricing]["anchored"],*val)
        row["paired_initial_validation_logit_maximum_difference"] = float(abs(old_logits-new_logits).max())
        row["paired_initial_function_preflight_seconds"] = time.perf_counter()-preflight_start
        if row["paired_initial_validation_logit_maximum_difference"]>1e-10:
            raise ArithmeticError("Paired initial functions disagree before any optimizer step")
        setup.append(row)
    (out/"SHARED_INITIALIZATION.json").write_text(json.dumps(setup,indent=2)+"\n")
    rows = [train_one(pricing,coordinates,initial[pricing][coordinates],train,val,out)
            for pricing,coordinates in ORDER]
    equality = {}
    for pricing in ("live","frozen"):
        with np.load(out/f"{pricing}_original_initial_validation.npz",allow_pickle=False) as data:
            original_logits = data["logits"].copy()
        with np.load(out/f"{pricing}_anchored_initial_validation.npz",allow_pickle=False) as data:
            anchored_logits = data["logits"].copy()
        equality[pricing] = float(abs(original_logits-anchored_logits).max())
        if equality[pricing]>1e-10:
            raise ArithmeticError("Paired initial functions disagree")
    result = dict(success=True,scope=declaration["claim_limit"],rows=rows,shared_initialization=setup,
                  initial_validation_logit_maximum_differences=equality,
                  protocol=protocol,elapsed_seconds=time.perf_counter()-start,
                  official_test_accessed=False)
    (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(success=True,elapsed_seconds=result["elapsed_seconds"])),flush=True)


if __name__=="__main__":
    main()
