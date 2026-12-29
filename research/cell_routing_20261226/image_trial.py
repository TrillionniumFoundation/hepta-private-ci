"""Repeat the original image experiment and compare fixed-feature solutions."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import torch

from image_readout import require,Readout

HERE = Path(__file__).resolve().parent
PLAN = "7f5e6565a0469191eada7c67964d8e121ef01973"
REPLAY = "c6bb3d88cfd814378001b4cadb3b8681b710b8e326d26dcb896058d92ffe8cad"
SUBSET = "db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84"
ORDERS = {2953:"ABCDEFG",2954:"BCDEFGA",2955:"CAGFDEB",2956:"GFEBDAC"}
KINDS = dict(A="hcsn_state",B="mlp",C="hcsn_state",D="mlp",F="hcsn_state")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def arrayid(t):
    return sha256(t.contiguous().numpy().tobytes()).hexdigest()


def save(path,d):
    with path.open("x") as f:
        print(json.dumps(d,sort_keys=True,separators=(",",":"),allow_nan=False),file=f)


def setup(src,subset,proof):
    require(digest(proof)==REPLAY and digest(subset)==SUBSET,"archive")
    p = json.loads(proof.read_bytes())
    require(p["plan"]==PLAN and all(x["same_stream"] and x["same_validation"] and
            x["same_test"] and x["same_weights"] for x in p["checks"]),"replication")
    for k,h in p["sources"].items():
        require(digest(src/k)==h,k)
    require(digest(src/"vision/FASHION_MNIST_LICENSE.txt")==
            "13ef4788476d292858fa60eb9a5f74aeca5c65770bc885ccaa05823a17ef7be1","license")
    sys.path[:0] = [str(src/"vision"),str(src)]
    import train_image
    import image_models
    import fashion_data
    for module in (train_image,image_models,fashion_data):
        require(Path(module.__file__).resolve()==src/"vision"/(module.__name__+".py"),"import")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    require(torch.__version__=="2.9.1+cpu","torch")
    types = image_models.pinned_types(src)
    _,data = fashion_data.tensors(subset,SUBSET)
    return train_image,types,data


def draws(s):
    gen = torch.Generator().manual_seed(s+10000)
    x = torch.stack([torch.randint(2048,(32,),generator=gen) for _ in range(100)])
    return x,arrayid(x.to(torch.int32))


def brief(m):
    return {k:m[k] for k in ("mse","mae","per_image_p90_mse","psnr_from_global_mse_db")}


def bp(module,types,data,s,key,out):
    kind = KINDS[key]
    a = SimpleNamespace(seed=s,steps=100,eval_every=50)
    r = module.train_arm(kind,types,data,a,out,SUBSET)
    row = dict(selected_step=r["selected_step"],cases=[
                dict(step=z["step"],mse=z["validation"]["mse"]) for z in r["validation_history"]],
               weights=r["checkpoint"]["sha256"],training_ns=round(r["train_and_validation_seconds"]*1.e9))
    model = module.make_model(kind,types)
    model.load_state_dict(torch.load(out/(kind+".pt"),map_location="cpu",weights_only=True),strict=True)
    model.eval()
    pred,_ = module.predictions(model,data["test"][0])
    require(module.metrics(pred,*data["test"])==r["test"]["normal"],"reload")
    row.update(zero=r["test"]["zero_state"]["mse"],
               swapped=r["test"]["cyclic_swapped_state"]["mse"])
    return row,pred,r["training_batch_index_sha256"]


def analytic(module,types,data,s,key,indices,out):
    torch.manual_seed(s)
    model = module.make_model(KINDS[key],types) if key in KINDS else None
    kernel = Readout(key,model,s)
    fit,row,z = kernel.fit(data["train"][0],indices,data["validation"][0])
    row["design"] = arrayid(z)
    state = out/(key+".pt")
    torch.save(fit,state)
    row["weights"] = digest(state)
    prev = kernel.evaluate(fit,data["test"][0])
    again = torch.load(state,map_location="cpu",weights_only=True)
    current = kernel.evaluate(again,data["test"][0])
    require(all(torch.equal(a,b) for a,b in zip(prev,current,strict=True)),"repeat")
    pred,zero,swapped = current
    row.update(zero=module.metrics(zero,*data["test"])["mse"],
               swapped=module.metrics(swapped,*data["test"])["mse"])
    return row,pred,arrayid(indices.to(torch.int32))


def run(s,src,subset,proof,out):
    train,types,data = setup(src,subset,proof)
    indices,stream = draws(s)
    order = ORDERS[s]
    require(sorted(order)==list("ABCDEFG"),"schedule")
    out.mkdir(mode=0o700)
    report = []
    for key in order:
        folder = out/key
        folder.mkdir()
        r,pred,ident = (bp(train,types,data,s,key,folder) if key in "AB" else
                        analytic(train,types,data,s,key,indices,folder))
        require(ident==stream,"input order")
        metrics = train.metrics(pred,*data["test"])
        per = (pred.double()-data["test"][0].double()).square().mean(dim=(1,2))
        require(float(per.mean())==metrics["mse"] and len(per)==256,"test")
        torch.save(per,folder/"residuals.pt")
        by = [metrics["per_class"][str(k)] for k in range(10)]
        row = dict(**r,key=key,indices=ident,output=arrayid(pred),errors=arrayid(per),
                   **brief(metrics),by_class=[v["mse"] for v in by],counts=[v["count"] for v in by])
        report.append(row)
        save(folder/"record.json",row)
        print(s,key,row["selected_step"],round(row["mse"],8),round(row["training_ns"]/1.e9,4),
              flush=True)
    arms = {r["key"]:r for r in report}
    require(arms["C"]["design"]==arms["F"]["design"],"same design")
    for c,f in zip(arms["C"]["cases"],arms["F"]["cases"],strict=True):
        require((c["step"],c["rate"])==(f["step"],f["rate"]) and
                c["obj"]<=f["obj"]+1.e-9,"matching objective")
    save(out/("image_"+str(s)+".json"),dict(seed=s,plan=PLAN,order=order,subset=SUBSET,proof=REPLAY,
          images=3200,distinct=int(indices.unique().numel()),training_index=stream,
          sources={k:digest(HERE/k) for k in ("image_trial.py","image_readout.py")},
          rows=report,production=False,settlement=False))


if __name__=="__main__":
    run(int(sys.argv[1]),*(Path(v).resolve() for v in sys.argv[2:]))
