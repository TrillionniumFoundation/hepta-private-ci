"""Cross-language replay of locked validation selections, with corrupted input controls."""
import csv, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

from flow.paired import load
from flow.kernel import LOOK
from adaptive.fit import fit, predict
import numpy as np

HERE=Path(__file__).resolve().parent
def run(root):
    result={}
    with tempfile.TemporaryDirectory() as td:
        exe=Path(td)/"encoder"
        subprocess.run([os.environ.get("RUSTC","rustc"),"--edition=2024","-O",str(HERE/"encoder.rs"),"-o",str(exe)],check=True)
        for kind,task in enumerate(["av","har"]):
            x,y,who,n,t=load(root,task,13)
            with (HERE.parent/"adaptive"/(task+"_lock.csv")).open()as file:
                lock=next(row for row in csv.DictReader(file) if row['mode']=='hx')
            meta,w=fit(x[:t],y[:t],n,'hx',float(lock['amplitude']))
            pack=lambda arr:arr.astype("<f8").tobytes()
            blob=b"".join(map(pack,w))
            assert lock["weight_sha256"]==hashlib.sha256(blob).hexdigest()
            z=predict(x[t:],"hx",w)
            inputs=b"HXENC001"+bytes([kind])+bytes(7)+pack(LOOK)+blob+pack(x[t:])
            def score(buf):
                out=subprocess.run([exe],input=buf,check=True,capture_output=True)
                return np.frombuffer(out.stdout,"<f8").reshape(-1,z.shape[1])
            rust=score(inputs)
            step=len(pack(x[t]))
            single=score(inputs[:-len(z)*step]+inputs[-step:])
            np.testing.assert_array_equal(single[0],rust[-1])
            for corrupt in (inputs[:-1],b"HXENC002"+inputs[8:],inputs[:-8]+pack(np.array(np.nan))):
                p=subprocess.run([exe],input=corrupt,capture_output=True)
                assert p.returncode!=0 and not p.stdout
            np.testing.assert_allclose(rust,z,atol=2e-12,rtol=1e-12)
            np.testing.assert_array_equal(z.argmax(1),rust.argmax(1))
            result[task]=dict(weights=meta['parameters'],scores=int(z.size),rows=len(z),
                max_abs=float(abs(rust-z).max()),correct=int(sum(z.argmax(1)==y[t:].argmax(1))),
                changed=int(sum(rust.argmax(1)!=z.argmax(1))),rejected=3)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    run(sys.argv[1])
