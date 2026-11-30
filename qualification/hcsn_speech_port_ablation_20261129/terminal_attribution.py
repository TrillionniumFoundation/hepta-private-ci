"""Read sealed float32 state dicts without torch; zero the final risk readout only."""
from collections import OrderedDict
import argparse
import hashlib
import io
import json
from pathlib import Path
import pickle
import zipfile

import numpy as np
from scipy.special import logsumexp


class TorchFloat:
    pass


def tensor_view(storage, offset, size, stride, requires_grad, hooks, *rest):
    return np.ndarray(size, np.dtype('<f4'), buffer=storage, offset=4*offset, strides=tuple(4*s for s in stride)).copy()


class TensorReader(pickle.Unpickler):
    def __init__(self, data, archive, prefix):
        super().__init__(io.BytesIO(data))
        self.archive = archive
        self.prefix = prefix
    def find_class(self, module, name):
        return {("collections","OrderedDict"):OrderedDict, ("torch._utils","_rebuild_tensor_v2"):tensor_view,
                ("torch","FloatStorage"):TorchFloat}[(module,name)]
    def persistent_load(self, key):
        kind, dtype, slot, device, size = key
        assert kind=="storage" and dtype is TorchFloat and device=="cpu" and str(slot).isdigit()
        raw=self.archive.read(self.prefix+"/data/"+str(slot))
        assert len(raw)==4*size
        return raw


def read_head(path):
    with zipfile.ZipFile(path) as archive:
        file=next(n for n in archive.namelist() if n.endswith("/data.pkl"))
        prefix=file.split("/")[0]
        assert archive.read(prefix+"/byteorder")==b"little"
        obj=TensorReader(archive.read(file),archive,prefix).load()
    return obj["head.weight"].astype(float), obj["head.bias"].astype(float)


def run(paths):
    rows=[]
    for seed,root in zip((71,137,263),paths):
        report=json.loads((root/"result.json").read_text())
        for arm in ("credit_loss","american_put","off"):
            row=report["arms"][arm]
            model=root/(arm+".pt")
            assert hashlib.sha256(model.read_bytes()).hexdigest()==row["weights_sha256"]
            weights,bias=read_head(model)
            with np.load(root/(arm+"_features.npz")) as record:
                f=record["held"].astype(float)
            with np.load(root/(arm+"_held.npz")) as record:
                logits,labels=record["logits"].astype(float),record["label"]
            reconstruction=f@weights.T+bias
            error=np.max(np.abs(reconstruction-logits))
            assert error<2e-5 and np.array_equal(reconstruction.argmax(1),logits.argmax(1))
            removed=f[:,18:]@weights[:,18:].T
            changed=logits-removed
            observed=logits.argmax(1)==labels
            counter=changed.argmax(1)==labels
            def nll(z):
                return float((logsumexp(z,axis=1)-z[np.arange(len(z)),labels]).mean())
            rows.append({"seed":seed,"arm":arm,"original_correct":int(observed.sum()),
                        "terminal_only_zero_correct":int(counter.sum()),"terminal_only_zero_nll":nll(changed),
                        "nll_change_on_removing_terminal_risk":nll(changed)-nll(logits),
                        "all_argmax_changed":int(np.count_nonzero(changed.argmax(1)!=logits.argmax(1))),
                        "only_original_correct":int((observed&~counter).sum()),"only_removed_correct":int((~observed&counter).sum()),
                        "max_full_logits_reconstruction_error":float(error),"removed_logits_rms":float(np.mean(removed**2)**.5)})
    return {"analysis":"post-hoc final linear head only; original trained recurrent trajectories and all other features fixed","rows":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories",nargs=3,type=Path)
    print(json.dumps(run(parser.parse_args().directories),indent=2,allow_nan=False))
