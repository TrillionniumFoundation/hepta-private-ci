"""Build or load the fixed experiment pack. Loading does not require training data or a MILP."""
import base64
import hashlib
import io
import json
import sys
from pathlib import Path

from online import Generator, Prefix, Portfolio, train, torch, np, ROOT, build, spectral, MARGIN

DEFAULT = ROOT / "bundle.json"
CHECKPOINT = ROOT.parent / "joint/checkpoint.json"


def prepare():
    network = Portfolio(CHECKPOINT)
    raw = [t.double().numpy() for t in network.tables]
    x,y,k = train.make("train")
    _,ref,_ = spectral([t.double().numpy() for t in x],[t.double().numpy() for t in y],k.numpy())
    decoder = Prefix(raw,MARGIN,ref)
    buf = io.BytesIO()
    np.savez_compressed(buf, **{f"anchors{m}":np.asarray(a,dtype="<f8") for m,a in enumerate(ref)},
                        **{f"digits{m}":np.stack(a).astype(np.uint8) for m,a in enumerate(decoder.layers)})
    data = buf.getvalue()
    return dict(version=1,checkpoint=train.checksum(network.net.state_dict().values()),
                sha256=hashlib.sha256(data).hexdigest(),
                arrays=base64.b64encode(data).decode("ascii"))


def load(call, path=DEFAULT):
    payload = json.loads(Path(path).read_bytes())
    data = base64.b64decode(payload["arrays"],validate=True)
    if payload["version"]!=1 or hashlib.sha256(data).hexdigest()!=payload["sha256"]:
        raise ValueError("wrong payload")
    model = Generator.__new__(Generator)
    model.network = Portfolio(CHECKPOINT)
    if train.checksum(model.network.net.state_dict().values())!=payload["checkpoint"]:
        raise ValueError("model mismatch")
    model.call = call
    model.decoder = Prefix.__new__(Prefix)
    model.decoder.layers = []
    anchors = []
    with np.load(io.BytesIO(data),allow_pickle=False) as saved:
        for m,width in enumerate((32,32,36,108)):
            a, d = saved[f"anchors{m}"],saved[f"digits{m}"]
            if (a.shape!=(64,width) or not np.isfinite(a).all() or d.dtype!=np.uint8
                    or d.shape!=(3,64,width) or d.max()>3):
                raise ValueError("bad anchor or packet array")
            anchors.append(a)
            model.decoder.layers.append(tuple(d))
    model.compile(anchors)
    return model


def predict(backend, requests):
    torch.set_num_threads(1)
    with build(backend) as (call,_,_):
        model = load(call)
        for row in requests:
            event = json.loads(row)
            flags = event["completed"]
            if len(flags)!=4 or any(type(t)!=bool for t in flags):
                raise ValueError("expected four boolean completion bits")
            stream = iter(flags)
            response = model(event["inputs"],lambda m:next(stream))
            response["outputs"] = [v.tolist() for v in response["outputs"]]
            print(json.dumps(response,allow_nan=False),flush=True)


if __name__ == "__main__":
    torch.set_num_threads(1)
    if sys.argv[1]=="--compile":
        print(json.dumps(prepare(),separators=(",",":")))
    elif sys.argv[1]=="--sample":
        x, _ = train.dataset(1,47492555,True,"cpu")
        print(json.dumps(dict(inputs=[v[0].tolist() for v in x],completed=[True,False,True,True])))
    else:
        predict(Path(sys.argv[1]),sys.stdin)
