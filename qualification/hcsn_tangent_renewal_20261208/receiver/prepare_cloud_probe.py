"""Package an unlabelled, frozen-input JVP probe; never fit on test data."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import zipfile
import numpy as np


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--receiver',type=Path,required=True)
    ap.add_argument('--law',type=Path,required=True);ap.add_argument('--models',type=Path,required=True)
    ap.add_argument('--data',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    spec=importlib.util.spec_from_file_location('receiver_source',a.receiver)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    law=mod.Cell(a.law);raw=[];inputs=[]
    for name in ('old_test.npz','new_test.npz'):
        path=a.data/name
        with np.load(path,allow_pickle=False) as f:
            x=f['x'].astype(np.float64) # Only this array is accessed; y/speaker are never read.
        ids=np.linspace(0,len(x)-1,120,dtype=int)
        raw.append(x[ids]);inputs.append({'name':name,'sha256':digest(path),'indices':ids.tolist()})
    x=np.concatenate(raw)
    # Interleave source/target inputs; no labels are used for ordering.
    x=x[np.column_stack([np.arange(120),120+np.arange(120)]).ravel()]
    entries=[]
    for seed in (271,577,911):
        src=a.models/f'parent_{seed}.npz'
        with np.load(src,allow_pickle=False) as f:p={k:f[k] for k in f.files}
        keys=mod.encode(x,p,law)
        np.savez_compressed(a.out/f'keys_{seed}.npz',keys=keys)
        np.savez_compressed(a.out/f'parent_{seed}.npz',**{k:p[k] for k in ('W','hm','head','bias')})
        entries.append({'seed':seed,'original_parent_sha256':digest(src),
                        'probe_parent_sha256':digest(a.out/f'parent_{seed}.npz'),
                        'keys_sha256':digest(a.out/f'keys_{seed}.npz')})
    shutil.copy2(a.receiver,a.out/'receiver_original.py');shutil.copy2(a.law,a.out/'law.npz')
    for name in ('receiver_jvp.py','validate_receiver_jvp.py','run_cloud_probe.py'):
        shutil.copy2(Path(__file__).with_name(name),a.out/name)
    protocol={'intent':'Unlabelled same-input kernel and derivative probe only. No fitting, checkpoint selection, labels, or task metrics.',
              'inputs':inputs,'parents':entries,'receiver_sha256':digest(a.receiver),'law_sha256':digest(a.law),
              'implementation_sha256':{n:digest(a.out/n) for n in ('receiver_jvp.py','validate_receiver_jvp.py','run_cloud_probe.py')},
              'sample_count':240,'sample_order':'deterministic equal-spaced 120 old + 120 new, alternating',
              'labels_loaded':False,'numpy_version':np.__version__}
    (a.out/'PROBE_MANIFEST.json').write_text(json.dumps(protocol,indent=2)+'\n')
    path=a.out.with_suffix('.zip')
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(a.out.iterdir()):
            if f.is_file():z.write(f,f.name)
    print(json.dumps({'zip':str(path),'bytes':path.stat().st_size,'sha256':digest(path),'files':len(list(a.out.iterdir()))}))


if __name__=='__main__':main()
