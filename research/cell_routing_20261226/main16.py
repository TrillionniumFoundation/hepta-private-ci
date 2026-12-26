"""External diagnostics on the implications of a protected shallow tanh readout."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import HERE,require

BASE = Path("research/wsp_continuation_20261226_e044")
RECORD = BASE/"literature/fixed_representation_bound/run_once/RESULT.json"
EXPECTED = "bd00d82c0289a53b39ba2c29ce2f6e35a1018f03f3a28f081947dafd9ece7fef"


def verify(root,old):
    files = json.loads((HERE/"main_files16.json").read_bytes())
    for name,digest in files.items():
        data = (root/name).read_bytes()
        require(sha1(b"blob %d\0"%len(data)+data).hexdigest()==digest,"different snapshot")
    data = (old/RECORD).read_bytes()
    require(sha256(data).hexdigest()==EXPECTED,"E6 record")
    s = json.loads(data)["E6_structure"]
    require(s["network_shape"]=={"w1":[48,85],"w2":[4,48],"b1":[48],"b2":[4]}
            and s["w1_fee_column_all_exact_zero"] is True and s["w1_fee_column_index"]==3
            and s["hidden_affine_pair_count_checked"]==48*47//2
            and not any(s[k] for k in ("belief_w2_row_3_zero_indices","constant_hidden_affine_rows",
                "hidden_affine_exact_equal_pairs","hidden_affine_exact_opposite_pairs")),"record")
    protected,other = 48*(85+2)+1,49*3
    require(protected+other==s["finite_network_parameter_words"],"counts")
    return dict(manifest_entries=len(files),record=EXPECTED,checkpoint_read=False,
                protected=protected,other=other,record_checks_only=True)


def rectangle():
    c = (np.tanh(1.)+np.tanh(2.))/np.tanh(2.)
    def pair(x,z):
        u,w = np.tanh(x+z),np.tanh(x-z)
        return float(c*(u+w)-(np.tanh(x)+np.tanh(2*x))),float(u-w)
    seen = [pair(x,z) for x in (-1,1) for z in (-1,1)]
    error = max(abs(d) for d,_ in seen)
    outside = abs(pair(1,0)[0])
    require(error<1e-14 and outside>.1 and all(q*z>0 for (_,q),z in zip(seen,[-1,1]*2)),
            "finite counterexample")
    return dict(anchors=4,largest_difference=error,outside_absolute=outside,
                min_action_margin=min(abs(q) for _,q in seen))


def perturb():
    rng = np.random.default_rng(826238)
    out = []
    for scale in (.001,.01,.1,1.,10.):
        z,v = rng.standard_normal((2,4096,48))
        dz,dv = rng.standard_normal((2,4096,48))*scale
        h = np.tanh(z)
        linear = (v*(1-h*h)*dz+dv*h).sum(axis=1)
        dd = -linear
        change = np.abs(dd+((v+dv)*np.tanh(z+dz)-v*h).sum(axis=1))
        cross = np.abs(dv*dz)
        curvature = np.abs(v)*dz**2
        old = (.4*curvature+cross).sum(axis=1)
        amp = 2*np.tanh(np.abs(dz)/2)
        proposed = (np.minimum(2/(3*np.sqrt(3))*curvature,
                               np.abs(v)*(amp+np.abs(dz)*(1-h*h)))+np.abs(dv)*amp).sum(axis=1)
        direct = np.abs(dd)+(np.abs(v)*amp+np.abs(dv)).sum(axis=1)
        new = np.minimum(proposed,direct)
        require(np.all((change<=new+1e-11)&(new<=old+1e-11)),"remainder")
        out.append(dict(scale=scale,anchors=len(z),median_ratio=float(np.median(new/old)),
                        max_actual_over_bound=float((change/new).max()),
                        actual_over_point01=int((change>.01).sum())))
    return out


if __name__=="__main__":
    print(json.dumps(dict(source=verify(Path(sys.argv[1]),Path(sys.argv[2])),rectangle=rectangle(),
                          nonlinear_remainder=perturb()),indent=2,sort_keys=True))
