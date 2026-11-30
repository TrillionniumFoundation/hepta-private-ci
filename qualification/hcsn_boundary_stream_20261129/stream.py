"""Observe and decode the stream that actually leaves the second HCSN layer."""
import argparse
from pathlib import Path

import numpy as np
import torch
from study import BATCH, STEPS, design, fit_head, make_model, read_inputs, save_json, scores, sha
from hepta_spiking.network import HeptaContinuousSpikingNetwork

EXPECTED = {
    71: ("5106b67de5d8218683892993135ab56927313723daf77bcb6c0670e2177277d3",
         "8e0943d1efcbaed6a2b17e29df0cfe391eff12a7e9b99a27e6abdc325cf2b438"),
    137: ("710f3a5be3aca5538cc1dd15047f9269e9e28919871c2dbe1c681e5b20c85f2c",
          "b27fbd94c0358af2f16e697445fa93a27c56ea3979d699083c8314dc8f8fdc92"),
    263: ("892b952a8b6efc7efc2bee74128138717eb40bb88c023d8987522df7bedf7044",
          "b1040ef6d5e419dd87b7c9d07e6623e2a27a62d5c5dd771603f11f810b2b1695"),
}

def trajectory(model, x):
    states = [c.initial_state(len(x)) for c in model.cells]
    features, diagonal = [], []
    for frame in x.unbind(dim=1):
        wire = frame
        spatial = []
        for i, cell in enumerate(model.cells):
            old = states[i]
            drive = cell.input_projection(wire) + cell.recurrent(old.log_boundary) + cell.flow_feedback * old.refractory
            u = torch.tanh(drive)
            derivative = cell.log_wall_gain * (1 - u.square()) / (1 + cell.log_wall_gain * u)
            spatial.append(derivative.unsqueeze(-1) * cell.input_projection.weight)
            states[i] = cell.step(wire, old)
            wire = states[i].log_boundary
        last = states[-1]
        features.append(torch.cat((wire,last.refractory,last.equity/20,last.credit_loss/20),-1))
        diagonal.append(spatial[1] @ spatial[0])
    return torch.stack(features,1), torch.stack(diagonal,1)


@torch.no_grad()
def decode(model, x):
    # The decoder receives only terminal boundary marks, initial conditions and parameters.
    full, _ = trajectory(model, x)
    terminal = full[:,:,:model.cells[-1].width]
    states = [c.initial_state(len(x)) for c in model.cells]
    inverses = [torch.linalg.pinv(c.input_projection.weight.T) for c in model.cells]
    first_projection = []
    by_time = []
    max_projection = 0.
    for t, mark in enumerate(terminal.unbind(1)):
        layer_inputs = []
        projected = []
        wire = mark
        for i in reversed(range(len(model.cells))):
            c, old = model.cells[i], states[i]
            u = torch.expm1(wire) / c.log_wall_gain
            if (torch.abs(u) >= 1).any() or not torch.isfinite(u).all():
                return {"saturated": True, "time": t, "layer": i, "max_abs_u": float(u.abs().max())}
            p = torch.atanh(u) - c.recurrent(old.log_boundary) - c.flow_feedback*old.refractory - c.input_projection.bias
            wire = p @ inverses[i]
            projected.append(p)
            layer_inputs.append(wire)
        for i,c in enumerate(model.cells):
            states[i] = c.step(layer_inputs[-(i+1)],states[i])
        diff = torch.abs(projected[-1] - x[:,t] @ model.cells[0].input_projection.weight.T)
        max_projection = max(max_projection, float(diff.max()))
        first_projection.append(layer_inputs[-1])
        by_time.append(float(diff.max()))
    return {"saturated":False, "projection_max_error":max_projection,"projection_max_error_by_time":by_time,
            "least_norm_raw_vs_original_max": float((torch.stack(first_projection,1)-x).abs().max()),
            "spectrum":[torch.linalg.svdvals(c.input_projection.weight).tolist() for c in model.cells],
            "ranks":[int(torch.linalg.matrix_rank(c.input_projection.weight)) for c in model.cells]}


def dispatch_test():
    torch.manual_seed(20261129)
    net = HeptaContinuousSpikingNetwork(3,3,2,layers=2,atoms=7,dtype=torch.float64)
    with torch.no_grad():
        for c in net.cells:
            c.input_projection.weight.add_(1.5 * torch.eye(3, dtype=torch.float64))
    x = .11*torch.randn(4,3,dtype=torch.float64)
    def send(z):
        return trajectory(net,z.unsqueeze(0))[0][0,:,:3]
    jac = torch.autograd.functional.jacobian(send,x).reshape(12,12)
    _, diagonal = trajectory(net,x.unsqueeze(0))
    analytic = diagonal[0].detach()
    diagerr = max(float((jac[3*i:3*i+3,3*i:3*i+3]-analytic[i]).abs().max()) for i in range(4))
    future = max(float(jac[3*i:3*i+3,3*i+3:].abs().max()) for i in range(3))
    jac_sign, jac_log = torch.linalg.slogdet(jac)
    sign, logdet = torch.linalg.slogdet(analytic)
    inverse = decode(net,x.unsqueeze(0))
    rect = HeptaContinuousSpikingNetwork(5,3,2,layers=2,atoms=7,dtype=torch.float64)
    xx = .15*torch.randn(2,4,5,dtype=torch.float64)
    null = torch.linalg.svd(rect.cells[0].input_projection.weight.detach(),full_matrices=True).Vh[-1]
    shifts = torch.linspace(.05,.40,8,dtype=torch.float64).reshape(2,4,1)*null
    f1,_ = trajectory(rect,xx)
    f2,_ = trajectory(rect,xx+shifts)
    err=float((f1-f2).abs().max().detach())
    delta=float(abs(jac_log-logdet.sum()))
    assert future == 0 and diagerr < 1e-13 and delta < 1e-12
    assert float(jac_sign) == float(sign.prod()) and err < 1e-12 and inverse["least_norm_raw_vs_original_max"] < 1e-12
    return {"diagonal_jacobian_max_error":diagerr,"future_jacobian_max":future,
            "full_and_diagonal_logdet_discrepancy":delta,"null_shift_max_raw":float(shifts.abs().max()),
            "null_shift_max_all_terminal_features":err,"square_inverse":inverse}


@torch.no_grad()
def capture(model,x):
    rows = []
    for batch in x.split(48):
        history,_ = trajectory(model,batch)
        width = model.cells[-1].width
        rows.append({"projected_all":model.cells[0].input_projection(batch).flatten(1),
                     "boundary_all":history[:,:,:width].flatten(1),"boundary_last":history[:,-1,:width],
                     "physical_all":history.flatten(1),"physical_last":history[:,-1]})
    return {k:torch.cat([row[k] for row in rows]).double() for k in rows[0]}


def main(args):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out = args.out
    out.mkdir()
    assert sha(Path(__file__).with_name("STREAM_PROTOCOL.md").read_bytes())=="45d16b93f70281ea5015d9e6eec2ee56be93d2f700ed21cb31615a29e59cd0c8"
    assert tuple(sha(p.read_bytes()) for p in (args.parent,args.ids))==EXPECTED[args.seed]
    synthetic = dispatch_test()
    train,labels,held,targets,source=read_inputs(args.data_dir)
    assert source["archive_sha256"]=="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
    ids=torch.from_numpy(np.load(args.ids)).flatten()
    assert ids.numel()==STEPS*BATCH
    unique,inverse=torch.unique(ids,sorted=True,return_inverse=True)
    models={mode:make_model("original",args.seed).eval() for mode in ("frozen","trained")}
    models["trained"].load_state_dict(torch.load(args.parent,weights_only=True),strict=True)
    def produce(xs):
        raw={"raw":xs.flatten(1).double()}
        for name,m in models.items():
            raw.update({name+"_"+k:v for k,v in capture(m,xs).items()})
        return raw
    train_features=produce(train[unique])
    seal={}
    fits={}
    for name,raw in train_features.items():
        w,norm,info=fit_head(raw[inverse],labels[ids],"ridge")
        path=out/(name+".npz")
        np.savez_compressed(path,weight=w.numpy(),mean=norm[0].numpy(),scale=norm[1].numpy())
        seal[name]={"sha256":sha(path.read_bytes()),"d":raw.shape[1],"train_quadratic":info["train_quadratic"]}
        fits[name]=(w,norm)
    save_json(out/"seal.json",seal)
    held_features=produce(held)
    results={}
    for name,(w,norm) in fits.items():
        result=scores(design(held_features[name],norm) @ w,targets,name,out)
        results[name]={**seal[name],**result}
    decoded=decode(models["trained"].double(),held[:64].double())
    save_json(out/"result.json",{"seed":args.seed,"decoding":decoded,"synthetic":synthetic,"corpus":source,
                                  "models":results,"parent_sha256":EXPECTED[args.seed][0],"label_exposures":ids.numel()})
    print({k:round(v["accuracy"],6) for k,v in results.items()},flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--seed",required=True,type=int)
    for field in ("parent","ids","data-dir","out"):
        p.add_argument("--"+field,required=True,type=Path)
    main(p.parse_args())
