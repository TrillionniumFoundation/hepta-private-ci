"""Projection-only verification of the supplied F32 files. No page labels used for addressing."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
E = D.parent
PINS = {
    "joint_export/arithmetic.py": "b84c986a6506d1345b12d565123e142040c6fbdecac7594fb1a78cb3d7d1b3fe",
    "joint_portable/kernels.py": "439e035dc1b82a96d80a6e833854baa22aa55509627876487d5147c65783b540"
}
GRID = "282283d6bd30f78d57ca617e8c2d06a19f64cf7f6fb757d2f7698e4a51cb24f6"
OLD = "f01fee4b572a449212ea8c7ef1513c674e7255e41154206e38077ea77306d731"
sha = lambda s: hashlib.sha256(s).hexdigest()


def check(path, digest):
    data = path.read_bytes()
    assert sha(data) == digest, path.name
    return data


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def reports():
    grid = json.loads(check(E/'joint_grid/RESULTS.json', GRID))
    for k, digest in grid["freeze"]["files"].items():
        check(E/'joint_grid'/k, digest)
    old = json.loads(check(E/'joint_adopt/RESULTS.json', OLD))
    check(E/'joint_adopt/design.py', "bcf12c917cb8a6d538d0875617188c3a4572d92fed833882da8810b9d6c440c7")
    return old, grid


def physical(work):
    for name, digest in PINS.items():
        check(E/name, digest)
    if (work/'np').exists():
        sys.path.insert(0, str(work/'np'))
    import numpy as np
    K = module('kernels', E/'joint_portable/kernels.py')
    A = module('arithmetic', E/'joint_export/arithmetic.py')
    old, grid = reports()
    seed = K.load('10')

    def read(ref):
        # Restrict project() to manufacturing drive/time/gate factors only.
        # Its tensor consumer is supplied the actual byte-pinned F32 matrix.
        # No generated projection matrix can be used for classification here.
        folder = work/'grid31'
        raw = check(folder/(ref['matrix']+'.f32'), ref['matrix'])
        expected = check(folder/(ref['matrix']+'.u8'), ref['page'])
        matrix = np.frombuffer(raw, '<f4').reshape(2560,2560)
        assert np.isfinite(matrix).all()
        m, b, q, inv, c = seed
        b = np.zeros_like(b)
        seen = []
        def physical_tensor(_pages, shape):
            assert shape == matrix.shape
            seen.append(True)
            return matrix
        A.tensor = physical_tensor
        out, scores = A.project((m,b,q,inv,c),None,34)
        assert seen == [True] and out is matrix
        page = (scores>0).astype('u1').ravel()
        assert page.tobytes() == expected and abs(scores).min()>.90
        return matrix, page

    parent, child = (grid['freeze'][k] for k in ('parent','child'))
    a, before = read(parent)
    b, after = read(child)
    change = a.view('<u4') != b.view('<u4')
    cols = np.flatnonzero(change.any(0))
    bits = np.flatnonzero(before!=after)
    assert 70328 <= min(bits) and max(bits)<71008
    assert (len(bits),len(cols),int(change.sum())) == (child["bits"],child["columns"],child["scalars"])
    rebuilt = a.copy()
    rebuilt[:,cols] = b[:,cols]
    assert rebuilt.tobytes()==b.tobytes()
    rebuilt[:,cols] = a[:,cols]
    assert rebuilt.tobytes()==a.tobytes()
    assert parent["matrix"]==old["rounds"][1]["active"]["matrix"]
    targets = [old["rounds"][0]["freeze"]["old"], old["rounds"][0]["active"],parent,
               old["rounds"][2]["freeze"]["trial"],child]
    pages = []
    for i,t in enumerate(targets):
        if i == 4:
            page = after
        else:
            page = before.copy()
            # Restore previous modes solely from registered bytes. Require original page identities.
            field = np.packbits(page[70328:70816],bitorder='little')
            field[4:8] = np.frombuffer((1000000 if t["mode"][0] else 16<<24).to_bytes(4,"little"),'u1')
            field[18::7] = t['mode'][1:]
            page[70328:70816] = np.unpackbits(field,bitorder='little')
        assert sha(page.tobytes()) == t['page']
        code = np.packbits(page[70328:71008 if i==4 else 70816],bitorder='little').tobytes()
        assert sha(code)==t["code"]
        pages.append(page.tobytes())
    return b''.join(pages),dict(bits=len(bits),columns=len(cols),scalars=int(change.sum()),
        projected_bits=2*71680,sign_errors=0,minimum_gt_090=True,restored=True,
        matrices=[parent['matrix'],child['matrix']],pages=[t['page'] for t in targets])
