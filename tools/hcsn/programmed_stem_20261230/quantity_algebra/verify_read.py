"""Verify the single-layer patch, its compact decoded program and zeroing rollback."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from program import field, Reader, LEX, RULES, formula, MAXF, RECORD, MAXR
from compose import digest,summary
from synthetic import cases

D=Path(__file__).resolve().parent
EXPECTED="406db34e24043e556cc8a18cf26eac200aec6a1f454c29ff9964ea3345ee5aeb"
PATCH="8fb89898b6156c4c0f9a16be7ce0e90e6e9aa6a1056d2e741e3d0df2e3fe77ff"


def probe(root,dense):
    info=json.loads((root/"algebra.json").read_bytes())
    layer=field()
    assert digest(layer.tobytes())==EXPECTED==info["installed"]
    assert digest((root/"layer34.f32").read_bytes())==PATCH==info["layers"]["blocks.34.out.weight"]
    assert info["wrong"]==0
    prev=np.fromfile(root/"entities_image.u8","u1").reshape(38,2560,28)
    image=np.fromfile(root/"algebra_image.u8","u1").reshape(38,2560,28)
    assert digest(prev.tobytes())==info["parent"] and digest(image.tobytes())==info["image"]
    assert not prev[34].any()
    assert np.array_equal(layer,image[34])
    old=np.fromfile(root/"entities_scores.f32","<f4").reshape(64,2560,28)
    new=np.fromfile(root/"algebra_scores.f32","<f4").reshape(64,2560,28)
    assert np.array_equal(new[:38]>0,image)
    other=np.arange(64)!=34
    drift=abs(new[other]-old[other]).max()
    assert drift==info["old_max_drift"]
    restored=image.copy()
    restored[34]=prev[34]
    assert np.array_equal(restored,prev)
    packed=np.packbits(layer.ravel(),bitorder="little")
    assert np.array_equal(np.unpackbits(packed,bitorder="little").reshape(2560,28),layer)
    emitted=json.loads((D/"PREDICTIONS.json").read_bytes())
    checks={}
    for trial in (["algebra.u8","algebra_dense.u8"] if dense else ["algebra.u8"]):
        bits=np.fromfile(root/trial,"u1").reshape(2560,28)
        assert np.array_equal(bits,layer)
        assert summary(bits,root)==emitted["arms"]
        checks[trial]=dict(bits=int(bits.size),positive=int(bits.sum()),mismatches=0,
                           arms_reproduced=len(emitted["arms"]))
    rows=layer.ravel()[:MAXR*RECORD].reshape(MAXR,RECORD)
    # Ephemeral operation edit. No change to the published layer or problem set.
    j=next(i for i,x in enumerate(RULES) if x.key=="join")
    site=j*RECORD+28+2*MAXF+2*7
    beta=layer.copy()
    beta.ravel()[site]^=1
    a,b=Reader(layer),Reader(beta)
    assert a.ops[j]==["a","b","plus"] and b.ops[j]==["a","b","sub"]
    assert np.array_equal(a.W,b.W)
    affected=0
    outside=0
    for _,q,_ in cases():
        active={i for i,_ in a.candidates(q)}
        if j not in active:
            assert a.answer(q)==b.answer(q)
            outside+=1
        elif a.answer(q)!=b.answer(q):
            affected+=1
    beta.ravel()[site]^=1
    assert np.array_equal(beta,layer)
    return dict(logical_hash=EXPECTED,matrix_hash=PATCH,checks=checks,
                prior_hash=info["parent"],child_hash=info["image"],
                actual_address_projection_drift_elsewhere=float(drift),changed_f32=info["changed"],
                min_margin_34=float(abs(new[34]).min()),existing_bits_changed_elsewhere=0,
                logical_rollback_exact=True,packed_bytes=packed.size,programs=len(RULES),
                symbols=sum(len(formula(r.expr)) for r in RULES),clues=len(LEX),
                nonzero_trigger_coefficients=int(rows[:,28:28+2*MAXF].sum()),
                synthetic_logical_edit=dict(bits=1,changed=affected,untouched=outside,
                                            affected_rule=RULES[j].key,rollback_exact=True))


if __name__=="__main__":
    if not __debug__:raise ValueError("checks required")
    print(json.dumps(probe(Path(sys.argv[1]),"--dense" in sys.argv),indent=2,sort_keys=True))
