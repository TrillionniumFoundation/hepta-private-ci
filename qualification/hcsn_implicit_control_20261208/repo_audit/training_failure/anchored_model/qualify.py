"""Small source-bound anchored-model qualification; never reads task data."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import model
import sealed_classifier as original
from extended_oracle import ExtendedPrimal

HERE = Path(__file__).resolve().parent
STEPS = (.002, .001, .0005)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def synthetic(rng, count):
    xy = rng.normal(0, .6, (count,8,2))
    delta = np.concatenate((np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)),axis=1)
    position = np.broadcast_to(np.linspace(-1,1,8)[None,:,None],(count,8,1))
    return np.repeat(np.concatenate((xy,delta,position),axis=-1),2,axis=1)


def scaled_error(actual, expected):
    return float(np.max(abs(actual-expected)/np.maximum(1.,abs(expected))))


def oracle_logits(oracle, params, x, anchor):
    f = oracle.forward(params,np.concatenate((x,anchor),axis=0))["features"]
    return ((f[:-1]-f[-1])/params["scale"])@params["readout"]+params["offset"]


def run_case(pricing, rng):
    ref = original.Network(pricing=pricing)
    net = model.Network(pricing=pricing)
    params = original.initialize(85101)
    calibration = synthetic(rng,32)
    phi = ref.forward(params,calibration)["features"]
    params["center"] = phi.mean(0)
    params["scale"] = np.maximum(phi.std(0),1e-9)
    anchored = net.to_anchored(params)
    restored = net.to_original(anchored)
    x = synthetic(rng,3)
    target = np.eye(10)[[1,3,8]]
    old = ref.forward(params,x,target,gradient=True)
    new = net.forward(anchored,x,target,gradient=True)
    original_calibration = ref.forward(params,calibration)
    anchored_calibration = net.forward(anchored,calibration)
    errors = dict(
        initial_logits=max(float(abs(old["prediction"]-new["prediction"]).max()),
                           float(abs(original_calibration["prediction"]-anchored_calibration["prediction"]).max())),
        initial_features=float(abs(old["features"]-new["features"]).max()),
        inverse_mapping=max(float(abs(restored[k]-params[k]).max()) for k in params),
        input_vjp=scaled_error(old["input_gradient"],new["input_gradient"]),
    )
    # Chain rule of the coordinate transformation, using a genuine feature VJP.
    anchor_out, context = net.kernel.primal(anchored,net.anchor,record=True)
    anchor_gradient, _ = net.kernel.pullback(anchored,context,new["anchor_feature_cotangent"])
    chain = {}
    for key in anchor_gradient:
        chain[key] = scaled_error(old["gradient"][key],new["gradient"][key]-anchor_gradient[key])
    shift = (anchor_out["features"][0]-params["center"])/params["scale"]
    translated_readout = new["gradient"]["readout"]+shift[:,None]*new["gradient"]["offset"]
    chain["readout"] = scaled_error(old["gradient"]["readout"],translated_readout)
    chain["offset"] = scaled_error(old["gradient"]["offset"],new["gradient"]["offset"])
    errors["coordinate_chain_rule"] = max(chain.values())

    cotangent = rng.normal(size=(len(x),10))
    differential = net.forward(anchored,x,cotangent=cotangent)
    oracle = ExtendedPrimal(pricing=pricing)
    oracle_base = oracle_logits(oracle,anchored,x,net.anchor)
    errors["extended_oracle_logit_difference"] = float(abs(oracle_base-differential["prediction"]).max())
    rows = []
    for key in model.trainable_keys(pricing):
        direction = rng.normal(size=anchored[key].shape)
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(differential["gradient"][key]*direction))
        estimates = []
        for h in STEPS:
            plus, minus = dict(anchored),dict(anchored)
            plus[key], minus[key] = anchored[key]+h*direction,anchored[key]-h*direction
            high = np.sum(oracle_logits(oracle,plus,x,net.anchor)*cotangent,dtype=np.longdouble)
            low = np.sum(oracle_logits(oracle,minus,x,net.anchor)*cotangent,dtype=np.longdouble)
            fd = float((high-low)/(2*np.longdouble(h)))
            estimates.append(dict(step=h,finite_difference=fd,absolute_error=abs(fd-analytic),
                                  scaled_error=abs(fd-analytic)/max(1.,abs(analytic))))
        rows.append(dict(group=key,analytic=analytic,estimates=estimates))
    for name, base, bar in (("input",x,differential["input_gradient"]),
                            ("anchor_input",net.anchor,differential["anchor_input_gradient"])):
        direction = rng.normal(size=base.shape)
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(bar*direction))
        estimates = []
        for h in STEPS:
            if name == "input":
                high = np.sum(oracle_logits(oracle,anchored,x+h*direction,net.anchor)*cotangent,dtype=np.longdouble)
                low = np.sum(oracle_logits(oracle,anchored,x-h*direction,net.anchor)*cotangent,dtype=np.longdouble)
            else:
                high = np.sum(oracle_logits(oracle,anchored,x,net.anchor+h*direction)*cotangent,dtype=np.longdouble)
                low = np.sum(oracle_logits(oracle,anchored,x,net.anchor-h*direction)*cotangent,dtype=np.longdouble)
            fd = float((high-low)/(2*np.longdouble(h)))
            estimates.append(dict(step=h,finite_difference=fd,absolute_error=abs(fd-analytic),
                                  scaled_error=abs(fd-analytic)/max(1.,abs(analytic))))
        rows.append(dict(group=name,analytic=analytic,estimates=estimates))
    cut = {k:v.copy() for k,v in anchored.items()}
    cut["level"][model.CELLS:] = 0.
    disconnected = net.forward(cut,x,cotangent=cotangent)
    cut_check = dict(logit_spread=float(np.ptp(disconnected["prediction"],axis=0).max()),
                     input_vjp_max=float(abs(disconnected["input_gradient"]).max()),
                     anchor_input_vjp_max=float(abs(disconnected["anchor_input_gradient"]).max()))
    invalid_rejected = []
    for bad in (2*target,-target,np.zeros_like(target)):
        try:
            net.forward(anchored,x,bad,gradient=True)
        except ValueError:
            invalid_rejected.append(True)
        else:
            invalid_rejected.append(False)
    frozen_control_zero = (pricing != "frozen" or
                           bool(np.all(differential["gradient"]["initial_control"]==0)))
    gates = dict(
        exact_source_equivalence=max(errors[k] for k in ("initial_logits","initial_features","inverse_mapping"))<=1e-10,
        coordinate_chain_rule=max(errors[k] for k in ("input_vjp","coordinate_chain_rule"))<=1e-9,
        finite_differences=all(max(e["scaled_error"] for e in row["estimates"])<=2e-5 and
                               min(e["scaled_error"] for e in row["estimates"])<=2e-6 for row in rows),
        cut_topology=cut_check["logit_spread"]<=1e-12 and cut_check["input_vjp_max"]==0. and cut_check["anchor_input_vjp_max"]==0.,
        simplex_targets=all(invalid_rejected),
        frozen_initial_control_inactive=frozen_control_zero,
    )
    return dict(pricing=pricing,trainable_parameters=sum(anchored[k].size for k in model.trainable_keys(pricing)),
                scale_min=float(params["scale"].min()),scale_max=float(params["scale"].max()),
                errors=errors,coordinate_chain_rule_by_group=chain,finite_difference_directions=rows,
                cut=cut_check,invalid_target_rejected=invalid_rejected,gates=gates,success=all(gates.values()))


def main():
    start = time.perf_counter()
    output = HERE/"qualification"
    output.mkdir(exist_ok=False)
    if not np.finfo(np.longdouble).eps < np.finfo(float).eps/16:
        raise RuntimeError("This qualification requires genuinely extended arithmetic")
    rng = np.random.default_rng(85101999)
    rows = [run_case(pricing,rng) for pricing in ("live","frozen")]
    sources = ("model.py","kernel.py","sealed_classifier.py","extended_oracle.py","qualify.py",
               "QUALIFICATION_PROTOCOL.json","train_validation.py","TRAINING_PROTOCOL.json",
               "upstream/varpro_pilot/source/model.py","upstream/varpro_pilot/source/geometry.npz",
               "DATA_PROVENANCE.json","data/pendigits_train_only.npz")
    result = dict(success=all(row["success"] for row in rows),cases=rows,
                  extended_dtype=dict(name=np.dtype(np.longdouble).name,mantissa_bits=np.finfo(np.longdouble).nmant+1),
                  scope="Synthetic fixed-horizon primal, coordinate-change, full parameter/input/reference VJP qualification; no task training or test access",
                  source_sha256={name:digest(HERE/name) for name in sources},
                  elapsed_seconds=time.perf_counter()-start)
    (output/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"success":result["success"],"cases":[{k:v for k,v in row.items() if k in
                ("pricing","trainable_parameters","errors","gates")} for row in rows],
                     "elapsed_seconds":result["elapsed_seconds"]},indent=2),flush=True)
    if not result["success"]:
        raise ArithmeticError("Anchored model qualification failed")


if __name__=="__main__":
    main()
