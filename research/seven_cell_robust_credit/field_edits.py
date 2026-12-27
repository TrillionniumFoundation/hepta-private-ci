"""Test explicit protected edits in fresh processes on all seven parameter families."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from artifact_set import sealed_load
from field_compact import require
from field_duo import Checked, Duo
from field_live import prepare

HERE = Path(__file__).resolve().parent


def child(root, native, work, create):
    pin = json.loads((HERE/"compact_pin.json").read_bytes())
    for name, digest in pin["inputs"].items():
        require(sha256((root/name).read_bytes()).hexdigest()==digest)
    sys.path.insert(0,str(root.resolve()))
    from tools.hcsn.foundation_20261227.compact import CompactProgrammableStem, write_compact_model
    from tools.hcsn.foundation_20261227.program import FAMILIES
    from tools.hcsn.foundation_20261227.editor import apply
    from tools.hcsn.foundation_20261227.benchmarks import field_probes
    manifest = (native/"manifest.json").read_bytes()
    require(manifest==(HERE/"fieldduo.json").read_bytes())
    item = json.loads(manifest)["artifacts"]["fieldduo_cells"]
    fds = []
    kernel = Checked(sealed_load(native/"fieldduo_cells.so",item,fds,{"field_duo":4})["field_duo"])
    fast = Duo("1B",kernel)
    path = work/"weights"
    if create:
        write_compact_model(path)
    model = CompactProgrammableStem(path)
    _, predict = prepare(model)
    base = model.model_digest
    initial = model.snapshot(model.initial_state())
    original = work/"original.json"
    if create:
        model.save_heads(original)
    results = []
    fixtures = [(r.role,np.asarray(r.coordinates)) for r in field_probes()]
    ids = np.array([i for i,_ in fixtures])
    truth = np.stack([model.field(FAMILIES[i],x) for i,x in fixtures])
    truth_hia = np.array([fast.field(i,x) for i,x in fixtures])
    eye = np.eye(14)
    keys = eye[:,6:7]
    protected = np.delete(eye,6,axis=1)
    delta = (1,-2,3,-4,5,-6,7)
    for j, name in enumerate(FAMILIES):
        patch = work/(name+".json")
        change = delta[j]/64
        if create:
            target = keys + change*eye[:,0:1]
            new,receipt = apply(model.heads[j],keys,target,protected)
            require(receipt["protected_rank"]==13 and receipt["changed_coefficients"]==1)
            require(receipt["retention_residual"]==0 and receipt["target_residual"]==0)
            # Incompatible target on a protected column must not change parent storage.
            try:
                apply(model.heads[j],keys,target,eye)
            except ValueError:
                require(model.model_digest==base)
            else:
                raise AssertionError("inconsistent anchor was accepted")
            model.heads[j] = new
            model.generation = 1
            model.save_heads(patch)
        else:
            model.load_heads(patch)
        require(model.model_digest!=base and model.generation==1)
        try:
            model.restore(initial)
        except ValueError:
            pass
        else:
            raise AssertionError("previous generation was accepted")
        observed = np.stack([predict(i,x) for i,x in fixtures])
        standard = np.stack([model.field(FAMILIES[i],x) for i,x in fixtures])
        require(np.array_equal(observed,standard))
        current = np.stack([model.heads[i].astype(np.float64)@fast.field(i,x) for i,x in fixtures])
        maxima = []
        for parent,edited in ((truth,observed),(truth_hia,current)):
            require(np.array_equal(edited[ids!=j],parent[ids!=j]))
            require(np.array_equal(edited[:,1:],parent[:,1:]))
            expected = change*parent[ids==j,6]
            actual = edited[ids==j,0]-parent[ids==j,0]
            require(np.max(np.abs(expected-actual)) < 1e-14 and np.any(actual))
            maxima.append(float(np.max(np.abs(actual))))
        require(np.max(np.abs(current-standard)) < .002)
        results.append(dict(role=name, digest=model.model_digest, coefficient=change,
                            cases=int(sum(ids==j)), effect=maxima,
                            exact=sha256(observed.astype("<f8").tobytes()).hexdigest(),
                            interpolated=sha256(current.astype("<f8").tobytes()).hexdigest()))
        model.load_heads(original)
        require(model.model_digest==base and model.generation==0)
        require(model.snapshot(model.restore(initial))==initial)
        restored = np.stack([predict(i,x) for i,x in fixtures])
        require(np.array_equal(restored,truth))
    model.reader.close()
    return dict(parent=base, per_process_calls=kernel.calls, edits=results)


def run(root,native):
    with TemporaryDirectory() as folder:
        def worker(mode):
            cmd = [sys.executable,"-B","-s",str(Path(__file__).resolve()),root,native,folder,mode]
            return subprocess.check_output(cmd,timeout=180)
        made = worker("create")
        read = worker("read")
        require(made == read)
        return json.loads(made)


if __name__=="__main__":
    if len(sys.argv)==3:
        report = run(*sys.argv[1:])
    else:
        require(len(sys.argv)==5 and sys.argv[4] in ("create","read"))
        report = child(*map(Path,sys.argv[1:4]),sys.argv[4]=="create")
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))
