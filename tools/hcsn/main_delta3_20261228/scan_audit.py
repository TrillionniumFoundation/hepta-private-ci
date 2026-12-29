"""Independent CPU checks for the linear-work scan and upstream artifacts."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'research/hcsn_main_delta3_20261228'


def need(condition, detail):
    if not condition:
        raise ValueError(detail)


def verify(upstream):
    pin = json.loads((DATA / 'SOURCES.json').read_bytes())
    rows = pin['changes'] + pin['dependencies']
    for row in rows:
        raw = (upstream / row['filename']).read_bytes()
        need(hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
             == row['sha'], row['filename'])
    module = 'experiments.multimodal_output_portfolio.general_ndu_sensitivity_20261228'
    sub = Path(*module.split('.'))
    folder = upstream / sub
    files = json.loads((folder / 'ARTIFACTS_SHA256.json').read_bytes())['files']
    for name, spec in files.items():
        raw = (folder / name).read_bytes()
        need(len(raw) == spec['bytes'] and hashlib.sha256(raw).hexdigest() == spec['sha256'], name)
    with tempfile.TemporaryDirectory() as d:
        dest = Path(d) / sub
        dest.mkdir(parents=True)
        for name in ('affine_bsde.py', 'qualify.py'):
            shutil.copyfile(folder / name, dest / name)
        subprocess.run([sys.executable, '-B', '-m', module + '.qualify'], cwd=d,
                       check=True, capture_output=True, timeout=120)
        run = json.loads((dest / 'QUALIFICATION.json').read_bytes())
    original = json.loads((folder / 'qualification_local.json').read_bytes())
    need(run['source_sha256'] == original['source_sha256'], 'NDU dependency')
    err = max(run['max_adjoint_error_by_parameter'])
    fd = max(run['max_five_point_difference_error_by_parameter'])
    need(err < 1e-12 and fd < 1e-8 and run['invalid_times_rejected'] and
         run['alpha_zero_extension'] == 'passed', 'NDU')
    return dict(objects=len(rows), manifest=len(files), main=pin['main'],
                numpy=run['runtime']['numpy'], configurations=len(run['cases']),
                raw_inputs=len(run['input_law']['raw_inputs']),
                max_adjoint=err, max_difference=fd, torch_reexecuted=False)


def generate(n):
    # Seven simultaneous perturbations, all coefficients and both initial values.
    rng = np.random.default_rng(919 + n)
    base = rng.uniform(0.04, 0.18, (n, 5))
    base[:, [0, 3]] += .725
    direction = rng.uniform(-.25, .25, (n, 5))
    initial = np.array([[.7, .35], [-.11, .09], [0., 0.]])
    return np.stack([base, direction], axis=1), initial


def sequential(x, initial):
    rows = []
    (b,a),(u,v),(w,z) = initial
    for (db,g,rb,da,ra),(p,q,r,s,t) in x:
        b, a, u, v, w, z = (db*b+g*a+rb, da*a+ra,
            p*b+db*u+q*a+g*v+r, s*a+da*v+t,
            2*p*u+db*w+2*q*v+g*z, 2*s*v+da*z)
        rows.append([[b,a],[u,v],[w,z]])
    return np.asarray(rows)


def multiply(right, left):
    a,b,c = right
    d,e,f = left
    return np.array([a@d, b@d+a@e, c@d+2*(b@e)+a@f])


def tree(x, initial):
    # Inclusive affine scan using disjoint subtrees and one shared prefix per subtree.
    matrices = np.zeros((len(x),3,3,3))
    matrices[:, :2, 0, :] = x[:, :, :3]
    matrices[:, :2, 1, 1:] = x[:, :, 3:]
    matrices[:, 0, 2, 2] = 1
    def build(lo,hi):
        if hi-lo == 1:
            return matrices[lo], None, None
        m=(lo+hi)//2
        l,r=build(lo,m),build(m,hi)
        return multiply(r[0],l[0]), l,r
    rows=[]
    def descend(node, incoming):
        P,l,r=node
        if l is None:
            rows.append(multiply(P,incoming)[:,:2])
        else:
            descend(l,incoming)
            descend(r,multiply(l[0],incoming))
    descend(build(0,len(x)), np.column_stack((initial,[1.,0.,0.])))
    return np.asarray(rows)


def polynomial(x, initial):
    # Don't truncate to degree two. Propagate all powers for the small cases.
    plus=np.polynomial.polynomial.polyadd
    b,a=initial[:2].T
    out=[]
    for db,g,rb,da,ra in x.transpose(0,2,1):
        b,a=(plus(plus(np.convolve(db,b),np.convolve(g,a)),rb),
             plus(np.convolve(da,a),ra))
        out.append([[b[0],a[0]],[b[1],a[1]],[2*b[2],2*a[2]]])
    return np.array(out)


def experiment(n):
    x, initial = generate(n)
    truth=sequential(x,initial)
    def discrepancy(y):
        e=np.max(abs(y-truth),axis=(0,2))
        need(np.max(e)<1e-11, [n,e])
        return e.tolist()
    state=initial
    parts=[]
    for i in range(0,n,13):
        chunk=tree(x[i:i+13],state)
        state=chunk[-1]
        parts.append(chunk)
    record = dict(length=n, tree=discrepancy(tree(x,initial)),
                  resumed=discrepancy(np.concatenate(parts)))
    if n<=47:
        record['polynomial']=discrepancy(polynomial(x,initial))
    if n>=13:
        # Negative control: lose the tangent and curvature at a restart.
        k=n//2
        reset=truth[k-1].copy()
        reset[1:]=0
        bad=sequential(x[k:],reset)
        record['detached_peak']=np.max(abs(bad-truth[k:]),axis=(0,2)).tolist()
        need(record['detached_peak'][0]==0 and min(record['detached_peak'][1:])>1e-7,'reset')
    return record


if __name__ == '__main__':
    print(json.dumps(dict(verified=verify(Path(sys.argv[1])),
                         scan=[experiment(n) for n in (1,2,3,7,17,47,257,4093,16381)]),indent=2))
