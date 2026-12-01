"""Fixed five-arm research domain; never broadens the original four R0 gates."""
from fractions import Fraction
import hashlib
import numpy as np

ARMS = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH", "FIXED48")
FIXED48_HEAD = "f496b0befe53073459d5ca14f5979cdd230f0e5691e246cce7de0c3aba6d5a8a"
FIXED48_Q = "f1150eae665868a885cd262678d5aebb98b27da4f92537ad4e512c41376572bc"
FIXED48_MODEL = dict(bytes=162385, sha256="5a0a644587c9fc9572dd19016edfe07c2b49b58cdd4a6b9031092a7ad034fe2d")
FIXED48_NORM2 = Fraction(50183761624479285295651341983202514009,
                        85070591730234615865843651857942052864)
EXPECTED_B0 = Fraction(3751239478885964779, 576460752303423488)
EXPECTED_R0_SQUARED = Fraction(299732900221546776066747731729961943,
                               664613997892457936451903530140172288)

def pair(x):
    return dict(numerator=str(x.numerator), denominator=str(x.denominator))

def words(x):
    return np.ascontiguousarray(x, dtype="<f8").tobytes()

def radial_contract(parent, candidate, arm, dc):
    if arm not in ARMS:
        raise ValueError("exact five predeclared arms")
    p, q = np.asarray(parent), np.asarray(candidate)
    if any(x.dtype != np.dtype("<f8") or x.shape != (4,49) or
           not np.isfinite(x).all() for x in (p,q)):
        raise ValueError("complete finite represented196 heads")
    if words(q[3]) != words(p[3]):
        raise ValueError("protected Belief49 words")
    old = dc.exact_radius(p,q)
    if arm != "FIXED48":
        if not old["within_shared_ball"]:
            raise ValueError("unchanged original R0 gate for original four arms")
        return dict(family="ORIGINAL_R0", original_radius=old)
    raw = words(q)
    if (hashlib.sha256(raw).hexdigest()!=FIXED48_HEAD or
            hashlib.sha256(raw[:1176]).hexdigest()!=FIXED48_Q):
        raise ValueError("sole fixed represented48-support candidate")
    anchor=[Fraction.from_float(float(v)) for v in p[:3].flat]
    delta=[Fraction.from_float(float(v))-a for v,a in zip(q[:3].flat,anchor)]
    b0=sum(map(abs,anchor),Fraction())/2
    r0=sum((a*a for a in anchor),Fraction())/4
    norm2=sum((d*d for d in delta),Fraction())
    if (b0!=EXPECTED_B0 or r0!=EXPECTED_R0_SQUARED or norm2!=FIXED48_NORM2
            or max(map(abs,delta))>b0 or norm2>b0*b0 or old["within_shared_ball"]):
        raise ValueError("fixed B0 coordinate/L2 witness and original R0 refusal")
    return dict(family="FIXED48_B0_RESEARCH_ONLY", original_radius=old,
        B0=pair(b0), exact_delta_squared=pair(norm2),
        maximum_exact_coordinate=pair(max(map(abs,delta))),
        within_B0_coordinate=True, within_B0_L2=True,
        original_R0_adoption_eligible=False, production_adoption=False)
