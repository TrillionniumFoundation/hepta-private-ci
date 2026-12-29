"""Optional receiver-side content check when exact leaf digests are provided independently."""
from readout import digest,tag,require,np


def fingerprint(leaf):
    def matrix(x):
        values=np.ascontiguousarray(x,dtype='<f8')
        require(np.isfinite(values).all(),'nonfinite')
        return [list(values.shape),digest(values.tobytes())]
    return tag(['summary-f64-le-v1',leaf.coordinate_id,leaf.row_ids,
                matrix(leaf.r),matrix(leaf.rhs),float(leaf.residual_squared).hex()])


def check(leaf,expected):
    # expected is supplied by a trusted source independent of the received payload.
    require(fingerprint(leaf)==expected,'leaf contents changed')
    return leaf
